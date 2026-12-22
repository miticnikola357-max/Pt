"""Runs the real Phone class with the device library replaced by fakes."""

import asyncio
from types import SimpleNamespace

import pytest

import phone as module
from phone import Phone, PhoneError


class World:
    def __init__(self):
        self.version, self.developer_mode, self.mounted = "18.2", True, False
        self.devices = [SimpleNamespace(serial="A", is_usb=True)]
        self.log, self.fail_next, self.tunnel = [], False, None


@pytest.fixture
def world(monkeypatch):
    w = World()

    class Context:
        def __init__(self, *args, **kwargs):
            self.name = type(self).__name__

        async def __aenter__(self):
            w.log.append(f"open {self.name}")
            return self

        async def __aexit__(self, *_):
            w.log.append(f"close {self.name}")

    class Tunnel(Context):
        async def __aenter__(self):
            w.tunnel, self.rsd = self, object()
            return await super().__aenter__()

    class Dvt(Context):
        pass

    class Simulator(Context):
        async def set(self, *at):
            if w.fail_next:
                w.fail_next = False
                raise ConnectionError("gone")
            w.log.append(at)

        async def clear(self):
            w.log.append("clear")

    class Lockdown:
        product_version = property(lambda self: w.version)

        async def get_developer_mode_status(self):
            return w.developer_mode

        async def close(self):
            w.log.append("close Lockdown")

    class Amfi:
        def __init__(self, _):
            pass

        async def reveal_developer_mode_option_in_ui(self):
            w.log.append("reveal")

    async def list_devices():
        return w.devices

    async def create(**_):
        return Lockdown()

    async def mount(_):
        if w.mounted:
            raise module.pmd.AlreadyMountedError()
        w.log.append("mount")

    for name, fake in {
        "list_devices": list_devices, "create_using_usbmux": create, "auto_mount": mount, "AmfiService": Amfi,
        "UserspaceRsdTunnel": Tunnel, "DvtProvider": Dvt, "LocationSimulation": Simulator,
    }.items():
        monkeypatch.setattr(module, name, fake)
    return w


async def move():
    await Phone().set(1, 2)


def test_reuses_connection_and_restores_on_close(world):
    async def go():
        phone = Phone()
        await phone.set(1, 2)
        await phone.set(3, 4)
        assert (await phone.status())["location"] == [3, 4]
        await phone.close()

    asyncio.run(go())
    assert world.log == [
        "open Tunnel", "mount", "open Dvt", "open Simulator", (1, 2), (3, 4), "clear",
        "close Simulator", "close Dvt", "close Tunnel", "close Lockdown",
    ]


def test_older_ios_needs_no_tunnel(world):
    world.version, world.mounted = "15.8", True
    asyncio.run(move())
    assert world.log == ["open Dvt", "open Simulator", (1, 2)]


def test_developer_mode_off(world):
    world.developer_mode = False
    with pytest.raises(PhoneError, match="Developer Mode"):
        asyncio.run(move())
    assert world.log == ["reveal", "close Lockdown"]


def test_no_phone(world):
    world.devices = []
    with pytest.raises(PhoneError, match="No iPhone"):
        asyncio.run(move())


def test_reconnects_once_after_a_dropped_connection(world):
    async def go():
        phone = Phone()
        await phone.set(1, 2)
        world.fail_next = True
        await phone.set(3, 4)
        assert phone.location == (3, 4)

    asyncio.run(go())
    assert world.log.count("open Tunnel") == 2 and world.log.count("close Tunnel") == 1


@pytest.mark.parametrize("how", ["unplugged", "tunnel died"])
def test_status_notices_a_lost_phone(world, how):
    async def go():
        phone = Phone()
        await phone.set(1, 2)
        if how == "unplugged":
            world.devices = []
        else:
            world.tunnel.rsd = None
        assert (await phone.status())["location"] is None

    asyncio.run(go())
    assert "close Tunnel" in world.log
