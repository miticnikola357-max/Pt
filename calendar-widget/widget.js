// Today: the day's events from Google Calendar on a line of dots. The event under way is a ring, the next one a yellow card.
const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const system = ({ ground = { light: "#FFFFFF", dark: "#1F1F1F" }, well = { light: "#F4F4F4", dark: "#2C2C2C" }, ink = { light: "#1A1A1A", dark: "#EFEFEF" }, gray = { light: "#1A1A1AB3", dark: "#EFEFEFB3" }, accent = ink, muted = { light: "#1A1A1A9E", dark: "#EFEFEF8C" } } = {}) => {
  const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: ink, lineLimit: 1, ...o });
  return { ground, well, ink, gray, accent, muted, t, second: (s, font = 15, o = {}) => t(s, font, "regular", { color: gray, ...o }),
    round: (icon, label, action, args, o) => Button({ action, args, hidden: o?.hidden }, Icon(icon, { label, font: 17, color: gray, width: 32, height: 32, ...o, hidden: undefined })),
    tile: (name, o = {}) => Icon(name, { font: 20, color: accent, width: 36, height: 36, background: well, cornerRadius: 12, ...o }),
    hero: (label, value, font = 34, o = {}) => VStack({ align: "leading", spacing: 2 }, t(label, 15, "regular", { color: gray }), t(value, font, "bold", { contentTransition: "numericText", accentable: true, ...o })),
    root: { containerBackground: { linear: [ground, ground] }, tint: accent, color: ink, lineGap: 3, padding: 4, ...FULL } }; };
const DAY = 86400000;
const dayAt = (year, month, day) => Date.UTC(year, month - 1, day) / DAY;
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const dayOf = (when, zone) => {
  if (typeof when === "string" && /^\d{4}-\d{2}-\d{2}([T ][\d:.]+)?$/.test(when)) return dayAt(+when.slice(0, 4), +when.slice(5, 7), +when.slice(8, 10));
  if (typeof when === "number" && Math.abs(when) < 1e7) return when;
  const date = new Date(typeof when === "number" && when >= 1e9 && when < 4e9 ? when * 1000 : when ?? NaN), p = {};
  if (isNaN(date)) return NaN;
  for (const { type, value } of formatOf("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date)) p[type] = +value;
  return dayAt(p.year, p.month, p.day);
};
const partsOf = day => { const d = new Date(day * DAY); return { year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, n: d.getUTCDate(), weekday: d.getUTCDay() }; };
const sayDay = (day, locale, options = { weekday: "short", month: "short", day: "numeric" }) => formatOf(locale, { ...options, timeZone: "UTC" }).format(new Date(day * DAY));

const GROUND = { light: "#03642B", dark: "#01421A" }, INK = "#FFFFFF", ACCENT = "#EFDD71", ON_ACCENT = "#1F2A05";
const { t, second, tile, hero, round, root } = system({ ground: GROUND, well: { light: "#015122", dark: "#003011" }, ink: INK, gray: { light: "#FFFFFFC7", dark: "#FFFFFFB8" }, accent: ACCENT, muted: { light: "#FFFFFFBF", dark: "#FFFFFF9E" } });
const LEFT = { maxWidth: "infinity", frameAlign: "leading" }, P = { privacy: true }, TEN = 600000, LINE = { color: INK, opacity: 0.25 };
const EVENT = /^https:\/\/www\.google\.com\/calendar\/event\?/, safe = u => (typeof u === "string" && EVENT.test(u) && !/[\\\s]/.test(u) ? u : "");
const stamp = day => { const p = partsOf(day), two = n => String(n).padStart(2, "0"); return p.year + "-" + two(p.month) + "-" + two(p.n) + "T00:00:00"; };

// Google leaves the list out when the day is empty. Another shape is a failure. Focus time, out of office and declined events are left out.
const rowsOf = ({ data: d }, zone) => {
  if (d && d.timeZone && d.events === undefined && !d.nextPageToken) return [];
  if (!d || !Array.isArray(d.events)) throw new Error("list_events gave another shape");
  return d.events.filter(e => e && e.status !== "cancelled" && !/^(focusTime|outOfOffice|workingLocation)$/i.test(e.eventType || "") && !e.attendees?.some?.(p => p?.self && p.responseStatus === "declined"))
    .map(e => {
      const base = { title: String(e.summary || "Busy").slice(0, 120), place: typeof e.location === "string" ? e.location.split("\n")[0].slice(0, 80) : "", open: safe(e.htmlLink) };
      if (e.start?.date) return { ...base, allDay: true, d: dayOf(e.start.date, zone), e: dayOf(e.end?.date || e.start.date, zone) };
      return { ...base, a: Date.parse(e.start?.dateTime), b: Date.parse(e.end?.dateTime) };
    }).filter(e => (e.allDay ? !isNaN(e.d) : e.b > e.a)).slice(0, 30);
};
// The one under way stays. The next takes its place 10 min before it begins, but not in the first 10 min of the one under way.
const pick = (list, now) => { const on = list.findLast(e => e.a <= now && e.b > now), next = list.find(e => e.a > now); return on && !(next && next.a - now <= TEN && now - on.a >= TEN) ? on : next; };
const dayView = ctx => {
  const now = ctx.now, today = dayOf(now, ctx.timeZone), all = ctx.state.events;
  const timed = all.filter(e => !e.allDay && e.b > now && dayOf(e.a, ctx.timeZone) <= today).sort((x, y) => x.a - y.a);
  const allDay = all.filter(e => e.allDay && e.d <= today && (e.e > today || e.d === today));
  return { today, timed, allDay, it: pick(timed, now) };
};

widget = {
  layout: 2,
  initialState: { events: [], at: 0 }, refreshMinutes: 30,
  leftOut: { small: ["refresh"] },
  async load(ctx) {
    const today = dayOf(ctx.now, ctx.timeZone);
    const r = await connector.call("list_events", { calendarId: "primary", startTime: stamp(today), endTime: stamp(today + 1), timeZone: ctx.timeZone, orderBy: "startTime", pageSize: 25 });
    ctx.state.events = rowsOf(r, ctx.timeZone); ctx.state.at = ctx.now;
  },
  timeline(ctx) {
    const at = ctx.state.events.filter(e => !e.allDay && e.b > ctx.now).slice(0, 8).flatMap(e => [e.a - TEN, e.a, e.a + TEN, e.b]);
    return [...new Set([...at, new Date(ctx.now).setHours(24, 0, 1)])].filter(x => x > ctx.now).sort((x, y) => x - y).slice(0, 40).map(at => ({ at, state: {} }));
  },
  relevantNow(ctx) { return ctx.state.events.some(e => !e.allDay && ctx.now >= e.a - TEN && ctx.now < e.a + TEN); },
  actions: { async refresh(ctx) { await widget.load(ctx); } },
  render(ctx) {
    const f = ctx.family, s = ctx.state, now = ctx.now, { today, timed, allDay, it } = dayView(ctx);
    const clock = formatOf(ctx.locale, { hour: "numeric", minute: "2-digit", hour12: ctx.units.hours === 12, timeZone: ctx.timeZone }), hm = x => clock.format(new Date(x));
    const when = e => (e.allDay ? "All day" : e.a <= now ? "Now · to " + hm(e.b) : dayOf(e.b, ctx.timeZone) === dayOf(e.a, ctx.timeZone) ? clock.formatRange(new Date(e.a), new Date(e.b)) : hm(e.a));
    const again = round("arrow-clockwise", "Refresh", "refresh", {}, { frameAlign: "trailing" });
    const short = f === "small" || f === "medium";
    // A row: its stretch of the day line with a dot, the title over the time and place.
    const dot = (e, h) => ZStack({ width: 12, height: h },
      Rectangle({ fill: LINE, width: 2, maxHeight: "infinity", padding: { vertical: 4 } }),
      e === it && e.a <= now ? ZStack({ width: 12, height: 12 }, Circle({ fill: GROUND }), Circle({ stroke: ACCENT, lineWidth: 3, padding: 1.5 }))
        : e === it ? Circle({ fill: ACCENT, width: 12, height: 12 })
        : e.allDay ? RoundedRectangle({ radius: 2, fill: INK, width: 9, height: 9 }) : Circle({ fill: INK, width: 9, height: 9 }));
    const row = (e, h, size) => {
      const past = !e.allDay && e.b <= now, fade = past ? { color: { color: INK, opacity: 0.55 } } : {};
      const meta = f === "small" ? (e.allDay ? "All day" : e.a <= now ? "Now" : hm(e.a)) : past ? "Done · " + hm(e.a) : when(e) + (e.place ? " · " + e.place : "");
      const long = f === "medium" && e.title.length > 30, one = f === "large";
      const tail = e.allDay ? "All day" : past ? "Done" : e.a <= now ? "Now" : hm(e.a);
      const words = one ? HStack({ spacing: 8, height: h - 4, ...LEFT }, t(e.title, size, "semibold", { ...P, ...fade, ...LEFT }), second(tail, size, { ...P, ...fade, fixedSize: true })) : VStack({ align: "leading", spacing: size > 13 ? 6 : 4, height: h - 8, ...LEFT },
        long ? t((e.allDay ? "All day" : e.a <= now ? "Now" : hm(e.a)) + " · " + e.title, size, "semibold", { ...P, lineLimit: 2 })
          : [t(e.title, size, "semibold", { ...P, ...fade }), second(meta, size, { ...P, ...fade })]);
      return HStack({ spacing: 10, height: h, ...LEFT }, past ? ZStack({ width: 12, height: h }, Rectangle({ fill: LINE, width: 2, maxHeight: "infinity", padding: { vertical: 4 } }), Circle({ fill: GROUND, width: 9, height: 9 }), Circle({ stroke: LINE, lineWidth: 2, width: 9, height: 9 })) : dot(e, h),
        e.open && size > 13 ? Link(e.open, words) : words);
    };
    const quiet = (icon, big, note) => VStack({ align: "leading", spacing: 8, ...FULL }, tile(icon), Spacer({ minLength: 0 }), hero(note, big, f === "small" ? 17 : 28, { weight: "semibold", minScale: 0.8, ...LEFT }));
    const empty = !s.at ? ["calendar", "Opening", "One moment"] : ctx.loadError && !s.events.length ? ["cloud-slash", "No events now", "Not loaded"] : ["calendar-check", "Free day", "Today"];
    const dateWord = sayDay(today, ctx.locale, short ? { month: "short", day: "numeric" } : { weekday: "long", month: "short", day: "numeric" });
    const list = (rows, head, size, h) => ZStack({ align: "topTrailing", ...FULL },
      List({ id: "events", spacing: 0 }, Header({ height: 32, padding: { trailing: f === "small" ? 0 : 32 } }, t(head, f === "small" ? 15 : 17, "semibold", { ...LEFT, minScale: 0.8 })), rows.map(e => row(e, h, size))),
      f === "small" ? null : HStack({ height: 32 }, again));

    if (short) {
      const ended = s.events.filter(e => !e.allDay && e.b <= now && dayOf(e.a, ctx.timeZone) === today).sort((x, y) => x.a - y.a);
      const rows = [...(it ? [it, ...timed.filter(e => e !== it)] : timed), ...allDay, ...ended];
      if (!rows.length) return ZStack({ ...root, align: "topTrailing" }, quiet(...empty), f === "small" ? null : HStack({ height: 32 }, again));
      const h = Math.floor((ctx.height - 68) / 2);
      const lst = List({ id: "events", spacing: 0 }, Header({ height: 32, padding: { trailing: f === "small" ? 0 : 32 } }, t(dateWord, 15, "semibold", { ...LEFT, minScale: 0.8 })), rows.map(e => row(e, h, 13)));
      return ZStack({ ...root, padding: { horizontal: 4 }, align: "topTrailing" }, lst, f === "small" ? null : HStack({ height: 32 }, again));
    }
    // Large and larger: the event under way or next on a yellow card, the rest of the day under it.
    const card = it ? VStack({ align: "leading", spacing: 8, padding: { horizontal: 12, vertical: 12 }, background: ACCENT, cornerRadius: "concentric", ...LEFT },
      t(it.a <= now ? "Now" : "Next", 15, "regular", { color: ON_ACCENT }),
      t(it.title, 20, "bold", { ...P, color: ON_ACCENT, lineLimit: 1 }),
      t(when(it) + (it.place ? " · " + it.place : ""), 15, "regular", { ...P, color: ON_ACCENT })) : null;
    const done = ctx.state.events.filter(e => !e.allDay && e.b <= now && dayOf(e.a, ctx.timeZone) === today).sort((x, y) => x.a - y.a);
    const rest = [...timed.filter(e => e !== it), ...allDay];
    const head = rest.length ? (rest.length === 1 ? "1 more today" : rest.length + " more today") : dateWord;
    const restBlock = rest.length + done.length ? list([...rest, ...done], head, 15, f === "large" ? 36 : 56) : VStack({ align: "leading", spacing: 8, ...FULL }, t(dateWord, 17, "semibold", { height: 32 }), second(it ? "Nothing else today" : empty[2], 15), Spacer({ minLength: 0 }));
    // Extra large: the whole day as a bar from midnight to midnight, each event a block, now a mark.
    const bar = () => {
      const w = f === "extraWide" ? Math.floor((ctx.width - 72) / 2) : ctx.width - 40, start = new Date(now).setHours(0, 0, 0, 0), x = ms => Math.max(0, Math.min(w, (ms - start) / DAY * w));
      return VStack({ align: "leading", spacing: 6 },
        ZStack({ align: "leading", width: w, height: 22 }, Capsule({ fill: { color: INK, opacity: 0.15 }, width: w, height: 14 }),
          timed.map(e => Capsule({ fill: e === it ? ACCENT : INK, width: Math.max(6, x(e.b) - x(e.a)), height: 14, offset: { x: x(e.a) }, ...P })),
          Rectangle({ fill: INK, width: 2, height: 22, offset: { x: x(now) - 1 } })),
        HStack({ width: w }, ["0", "6", "12", "18", "24"].map((h, i) => [i ? Spacer({ minLength: 0 }) : null, second(h, 13, { color: { color: INK, opacity: 0.7 } })])));
    };
    if (!it && !rest.length) return ZStack({ ...root, align: "topTrailing" }, quiet(...empty), HStack({ height: 32 }, again));
    if (f === "extraWide") return HStack({ ...root, spacing: 32, align: "top" },
      VStack({ align: "leading", spacing: 16, ...FULL }, hero(sayDay(today, ctx.locale, { weekday: "long" }), sayDay(today, ctx.locale, { month: "short", day: "numeric" })), card, Spacer({ minLength: 0 }), bar()),
      VStack({ spacing: 0, ...FULL }, restBlock));
    return VStack({ ...root, spacing: 16, align: "leading" }, card, f === "extraLarge" ? bar() : null, restBlock);
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => { const { it } = dayView(ctx), hm = x => formatOf(ctx.locale, { hour: "numeric", minute: "2-digit", hour12: ctx.units.hours === 12, timeZone: ctx.timeZone }).format(new Date(x));
      return VStack({ spacing: 2 }, Icon("calendar", { font: 17 }), Text(it ? (it.a <= ctx.now ? "Now" : hm(it.a)) : "Free", { font: 13, lineLimit: 1, minScale: 0.6, privacy: true })); },
    rectangular: ctx => { const { it } = dayView(ctx), hm = x => formatOf(ctx.locale, { hour: "numeric", minute: "2-digit", hour12: ctx.units.hours === 12, timeZone: ctx.timeZone }).format(new Date(x));
      return VStack({ align: "leading", spacing: 0, maxWidth: "infinity", frameAlign: "leading" },
        Text(it ? (it.a <= ctx.now ? "Now · to " + hm(it.b) : "Next · " + hm(it.a)) : "Today", { font: 15, weight: "semibold", lineLimit: 1, privacy: true }),
        Text(it ? it.title : "No more events", { font: 15, lineLimit: 1, privacy: true }),
        it?.place ? Text(it.place, { font: 15, lineLimit: 1, color: "secondary", privacy: true }) : null); },
    inline: ctx => { const { it } = dayView(ctx), hm = x => formatOf(ctx.locale, { hour: "numeric", minute: "2-digit", hour12: ctx.units.hours === 12, timeZone: ctx.timeZone }).format(new Date(x));
      return Text(it ? (it.a <= ctx.now ? "Now " : hm(it.a) + " ") + it.title : "No more events", { lineLimit: 1, privacy: true }); },
  },
};
