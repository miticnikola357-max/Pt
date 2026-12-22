// Passes the chosen location to override.js, which runs inside the page and can't read extension storage.
(() => {
  let channel; // an element shared with override.js, see there
  let location; // undefined until storage has been read, null when switched off

  const send = () => {
    if (!channel || location === undefined) return;
    channel.dispatchEvent(new CustomEvent("set", { detail: JSON.stringify(location) }));
  };

  document.addEventListener("location-changer:connect", (event) => {
    channel = event.relatedTarget;
    send();
  });
  document.dispatchEvent(new CustomEvent("location-changer:ready")); // in case override.js ran first
  chrome.storage.onChanged.addListener((changes) => {
    if (!changes.location) return;
    location = changes.location.newValue ?? null;
    send();
  });
  chrome.storage.local.get("location").then((stored) => {
    if (location === undefined) location = stored.location ?? null;
    send();
  });
})();
