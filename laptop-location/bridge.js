// Passes the chosen location to override.js, which runs inside the page and can't read extension storage.
(() => {
  let location; // undefined until storage has been read, null when switched off

  const send = () => {
    if (location === undefined) return;
    document.dispatchEvent(new CustomEvent("location-changer:set", { detail: JSON.stringify(location) }));
  };

  document.addEventListener("location-changer:ask", send);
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
