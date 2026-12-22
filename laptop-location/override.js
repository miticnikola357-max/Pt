// Runs inside every page and answers location requests with the chosen place.
(() => {
  if (!window.isSecureContext || !navigator.geolocation) return; // browsers block location here anyway

  const proto = Geolocation.prototype;
  const real = {
    get: proto.getCurrentPosition.bind(navigator.geolocation),
    watch: proto.watchPosition.bind(navigator.geolocation),
    clear: proto.clearWatch.bind(navigator.geolocation),
  };
  const realQuery = Permissions.prototype.query;

  let place; // undefined until known, null when switched off
  let markReady;
  const ready = new Promise((resolve) => (markReady = resolve));
  const watches = new Map();
  let nextId = 1;

  function build(prototype, values) {
    const object = Object.create(prototype);
    for (const [key, value] of Object.entries({ ...values, toJSON: () => values })) {
      Object.defineProperty(object, key, { value, enumerable: key !== "toJSON" });
    }
    return object;
  }

  function position() {
    const coords = build(GeolocationCoordinates.prototype, {
      latitude: place.latitude,
      longitude: place.longitude,
      accuracy: 20,
      altitude: null,
      altitudeAccuracy: null,
      heading: null,
      speed: null,
    });
    return build(GeolocationPosition.prototype, { coords, timestamp: Date.now() });
  }

  function update(watch) {
    if (watch.realId !== undefined) real.clear(watch.realId);
    watch.realId = undefined;
    if (place) watch.success(position());
    else watch.realId = real.watch(watch.success, watch.error, watch.options);
  }

  // Listeners on the document are lost if the page rewrites itself with document.open(), so the two
  // scripts meet once on the document, then talk through an element that isn't part of the page.
  const channel = document.createElement("i");
  const connect = () =>
    document.dispatchEvent(new MouseEvent("location-changer:connect", { relatedTarget: channel }));

  channel.addEventListener("set", (event) => {
    place = JSON.parse(event.detail);
    markReady();
    // A page callback that throws must not stop the others.
    for (const watch of watches.values()) setTimeout(() => watches.has(watch.id) && update(watch));
  });

  proto.getCurrentPosition = function getCurrentPosition(success, error, options) {
    if (typeof success !== "function") return real.get(...arguments); // throws the usual error
    ready.then(() => setTimeout(() => (place ? success(position()) : real.get(success, error, options))));
  };

  proto.watchPosition = function watchPosition(success, error, options) {
    if (typeof success !== "function") return real.watch(...arguments);
    const watch = { id: nextId++, success, error, options, realId: undefined };
    // Before the first answer, the "set" event starts the watch.
    watches.set(watch.id, watch);
    if (place !== undefined) setTimeout(() => watches.has(watch.id) && update(watch));
    return watch.id;
  };

  proto.clearWatch = function clearWatch(id) {
    const watch = watches.get(id);
    if (watch?.realId !== undefined) real.clear(watch.realId);
    watches.delete(id);
  };

  Permissions.prototype.query = async function query(descriptor) {
    const status = await realQuery.apply(this, arguments);
    if (descriptor?.name === "geolocation") {
      await ready;
      if (place) Object.defineProperty(status, "state", { value: "granted" });
    }
    return status;
  };

  document.addEventListener("location-changer:ready", connect);
  connect();
})();
