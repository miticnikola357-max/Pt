# Location Changer for laptops

A browser extension for Chrome, Edge and Brave (Mac, Windows or Linux). Pick a place on a map, and
websites that ask for your location get that place.

## Install

1. Download this folder and keep it somewhere permanent.
2. Open `chrome://extensions` (or `edge://extensions`, `brave://extensions`).
3. Turn on **Developer mode**.
4. Click **Load unpacked** and choose the `laptop-location` folder.
5. Refresh any tabs that were already open.

## Use

Click the Location Changer icon (it may be under the puzzle piece), pick a place, and press
**Change my location**. The icon shows **ON**. Press **Use my real location** to switch it off.

## Good to know

- It works for websites in that browser, not for other programs on the laptop.
- Many sites, such as Netflix, guess your location from your internet address. Only a VPN changes that.
- While it's on, websites get the chosen place without the browser asking you first.
- Map and search come from OpenStreetMap, so the places you view and search for are sent there.

## Test

`node test/test.js` (needs Playwright and Chromium)
