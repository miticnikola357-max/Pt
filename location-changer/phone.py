"""Talks to the iPhone: connects, prepares it, and sets or clears the simulated location."""

import asyncio
import logging
from contextlib import AsyncExitStack
from typing import Optional, Tuple

from pymobiledevice3 import exceptions as pmd
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.remote.userspace_tunnel import UserspaceRsdTunnel
from pymobiledevice3.services.amfi import AmfiService
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation
from pymobiledevice3.services.mobile_image_mounter import auto_mount
from pymobiledevice3.usbmux import list_devices

log = logging.getLogger(__name__)

TRUST_TIMEOUT = 60
COMMAND_TIMEOUT = 15

NO_PHONE = "No iPhone found. Plug it in with a USB cable and unlock it."


class PhoneError(Exception):
    """A problem the user can act on; the text is shown as is."""


def explain(error: BaseException) -> str:
    """Turn a library error into something the user can act on."""
    if isinstance(error, PhoneError):
        return str(error)
    if isinstance(error, pmd.ConnectionFailedToUsbmuxdError):
        return (
            "This computer can't talk to iPhones yet. On Windows, install the \"Apple Devices\" app "
            "from the Microsoft Store and open it once. On Linux, install and start usbmuxd."
        )
    if isinstance(error, (pmd.NoDeviceConnectedError, pmd.DeviceNotFoundError)):
        return NO_PHONE
    if isinstance(error, pmd.UserDeniedPairingError):
        return "The iPhone didn't trust this computer. Unplug it, plug it back in, and tap Trust."
    if isinstance(error, (pmd.PasswordRequiredError, pmd.PasscodeRequiredError)):
        return "The iPhone is locked. Unlock it and try again."
    if isinstance(error, (pmd.PairingError, pmd.NotPairedError, pmd.NotTrustedError, pmd.FatalPairingError)):
        return "Unlock the iPhone, tap Trust when it asks, then try again."
    if isinstance(error, pmd.DeveloperModeIsNotEnabledError):
        return DEVELOPER_MODE_HELP
    if isinstance(error, pmd.UserspaceTunnelUnavailableError):
        return (
            "Couldn't open a connection to this iPhone. iOS 17.0 to 17.3 also needs the iPhone and the "
            "computer on the same Wi-Fi. Updating to iOS 17.4 or later avoids this."
        )
    if isinstance(error, (asyncio.TimeoutError, TimeoutError)):
        return "The iPhone took too long to answer. Unlock it, replug the cable, and try again."
    return f"Something went wrong talking to the iPhone: {error or type(error).__name__}"


DEVELOPER_MODE_HELP = (
    "Developer Mode is off. On the iPhone, open Settings > Privacy & Security > Developer Mode, "
    "turn it on, and let the phone restart. Then try again."
)


class Phone:
    """One iPhone. The connection stays open, because iOS drops the simulated location when it closes."""

    def __init__(self) -> None:
        self.location: Optional[Tuple[float, float]] = None
        self._serial: Optional[str] = None
        self._tunnel: Optional[UserspaceRsdTunnel] = None
        self._simulator: Optional[LocationSimulation] = None
        self._stack: Optional[AsyncExitStack] = None
        self._lock = asyncio.Lock()

    async def status(self) -> dict:
        """What the page shows. Never starts a connection."""
        try:
            serials = {device.serial for device in await list_devices()}
            problem = None if serials else NO_PHONE
        except Exception as error:
            serials, problem = set(), explain(error)
        # While the lock is held a connection is being changed, so leave it alone.
        if self._stack is not None and not self._lock.locked() and not self._alive(serials):
            async with self._lock:
                await self._disconnect()
        return {
            "phone": bool(serials),
            "problem": problem,
            "location": list(self.location) if self.location else None,
        }

    async def set(self, latitude: float, longitude: float) -> None:
        async with self._lock:
            await self._command("set", latitude, longitude)
            self.location = (latitude, longitude)

    async def clear(self) -> None:
        async with self._lock:
            await self._command("clear")
            self.location = None

    async def close(self) -> None:
        """Put the real location back and disconnect."""
        async with self._lock:
            if self._simulator is not None and self.location is not None:
                try:
                    await asyncio.wait_for(self._simulator.clear(), COMMAND_TIMEOUT)
                    await asyncio.sleep(0.5)  # clear() isn't acknowledged; let it go out first
                except Exception:
                    log.warning("could not clear the location while closing", exc_info=True)
            await self._disconnect()

    def _alive(self, serials: set) -> bool:
        if self._tunnel is not None and self._tunnel.rsd is None:
            return False  # the tunnel noticed the cable was pulled
        return self._serial in serials

    async def _command(self, name: str, *args: float) -> None:
        reused = self._simulator is not None
        try:
            await self._send(name, *args)
        except Exception:
            await self._disconnect()
            if not reused:
                raise
            # An old connection may have died while idle, so try once with a new one.
            log.info("connection lost, reconnecting", exc_info=True)
            try:
                await self._send(name, *args)
            except Exception:
                await self._disconnect()
                raise

    async def _send(self, name: str, *args: float) -> None:
        if self._simulator is None:
            await self._connect()
        await asyncio.wait_for(getattr(self._simulator, name)(*args), COMMAND_TIMEOUT)

    async def _connect(self) -> None:
        devices = await list_devices()
        if not devices:
            raise PhoneError(NO_PHONE)
        # A phone synced over Wi-Fi is listed too; prefer the one on the cable.
        serial = next((d.serial for d in devices if d.is_usb), devices[0].serial)

        async with AsyncExitStack() as stack:
            lockdown = await create_using_usbmux(serial=serial, pair_timeout=TRUST_TIMEOUT)
            stack.push_async_callback(lockdown.close)
            major = int(lockdown.product_version.split(".")[0])

            if major >= 16 and not await lockdown.get_developer_mode_status():
                try:
                    # The switch is hidden in Settings until a computer asks for it.
                    await AmfiService(lockdown).reveal_developer_mode_option_in_ui()
                except Exception:
                    log.warning("could not reveal the Developer Mode switch", exc_info=True)
                raise PhoneError(DEVELOPER_MODE_HELP)

            provider, tunnel = lockdown, None
            if major >= 17:
                tunnel = UserspaceRsdTunnel(serial=serial)
                provider = await stack.enter_async_context(tunnel)

            try:
                await auto_mount(provider)  # downloads Apple's developer image the first time
            except pmd.AlreadyMountedError:
                pass

            dvt = await stack.enter_async_context(DvtProvider(provider))
            simulator = await stack.enter_async_context(LocationSimulation(dvt))
            self._stack = stack.pop_all()
        self._serial, self._tunnel, self._simulator = serial, tunnel, simulator

    async def _disconnect(self) -> None:
        stack, self._stack = self._stack, None
        self._serial = self._tunnel = self._simulator = self.location = None
        if stack is not None:
            try:
                await stack.aclose()
            except Exception:
                log.debug("error while disconnecting", exc_info=True)
