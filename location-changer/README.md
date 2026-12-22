# Location Changer

Pick a place on a map and your iPhone reports that place as its location in every app.

It runs on a Mac, Windows or Linux computer with the iPhone plugged in. Apple doesn't allow an app on
the iPhone itself to change the location other apps see, so this uses the location simulator Apple
provides for developers. No jailbreak or paid developer account is needed.

## Set up

1. Install [Python](https://www.python.org/downloads/) 3.9 or later.
2. On Windows, also install **Apple Devices** from the Microsoft Store and open it once.
3. Plug in the iPhone, unlock it, and tap **Trust**.
4. Start the app:
   - Mac: double-click `start.command`. If macOS blocks it, run `bash start.command` in Terminal.
   - Windows: double-click `start.bat`.
   - Linux: run `./start.command` (needs `usbmuxd`).
5. The map opens at http://127.0.0.1:8765. Pick a place and press **Move iPhone here**.
6. On iOS 16 or later, the first try asks you to turn on Developer Mode in
   **Settings > Privacy & Security > Developer Mode**. The iPhone restarts. Then press the button again.

The first move downloads a developer file from the internet, so it can take a minute.

## Good to know

- Keep the app running and the cable in. The real location comes back when you press
  **Restore real location**, close the app, or unplug. If it doesn't, restart the iPhone.
- It changes location for the whole phone, including Find My, Maps and Weather.
- Some apps also check your internet address or detect simulated locations, and may ban accounts for it.
- On iOS 17.0 to 17.3, the iPhone and computer must also be on the same Wi-Fi.
- Map and search come from OpenStreetMap, so the places you view and search for are sent there.

## Tests

    .venv/bin/python -m pip install pytest httpx
    .venv/bin/python -m pytest
