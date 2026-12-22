// Shows "ON" on the toolbar icon while the location is changed.
async function updateBadge() {
  const { location } = await chrome.storage.local.get("location");
  await chrome.action.setBadgeBackgroundColor({ color: "#11734b" });
  await chrome.action.setBadgeText({ text: location ? "ON" : "" });
}
chrome.storage.onChanged.addListener(updateBadge);
chrome.runtime.onStartup.addListener(updateBadge);
chrome.runtime.onInstalled.addListener(updateBadge);
