// Water: a ring that closes around a drop, glass by glass. 8 glasses a day.
const GOAL = 8;
const P = (light, dark) => ({ light, dark });
const GROUND = P("#0D2A4A", "#0A1E36"), INK = "#FFFFFF", SOFT = "#FFFFFFC7", MUTED = "#FFFFFFA6", ACCENT = "#5EC3FF";
const FAINT = { color: INK, opacity: 0.2 };

const dayKey = (ms, tz) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date(ms));
const hourOf = (ms, tz) => Number(new Intl.DateTimeFormat("en-US", { timeZone: tz, hour: "numeric", hourCycle: "h23" }).format(new Date(ms)));
const today = ctx => ctx.state.log[dayKey(ctx.now, ctx.timeZone)] ?? 0;
const due = ctx => Math.max(0, Math.min(GOAL, Math.floor(((hourOf(ctx.now, ctx.timeZone) - 8) / 14) * GOAL) + 1));
function verdict(ctx, n) {
  if (n >= GOAL) return "Done for today";
  if (n === 0) return "First glass";
  return n >= due(ctx) ? "On track" : due(ctx) - n + " behind";
}
function nextBy(ctx, n) {
  if (n >= GOAL) return "See you tomorrow";
  const d = new Date(ctx.now); d.setHours(8 + Math.ceil(((n + 1) * 14) / GOAL), 0, 0, 0);
  if (d.getTime() <= ctx.now) return "Have one now";
  return "Next by " + new Intl.DateTimeFormat(ctx.locale, ctx.units.hours === 12 ? { hour: "numeric", hour12: true } : { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(d);
}

// from parts.js, as it is
const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const system = ({ ground = { light: "#FFFFFF", dark: "#1F1F1F" }, well = { light: "#F4F4F4", dark: "#2C2C2C" }, ink = { light: "#1A1A1A", dark: "#EFEFEF" }, gray = { light: "#1A1A1AB3", dark: "#EFEFEFB3" }, accent = ink, muted = { light: "#1A1A1A9E", dark: "#EFEFEF8C" } } = {}) => {
  const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: ink, lineLimit: 1, ...o }), pill = (label, color, { icon, font = 15, ...o }) => HStack({ spacing: 6, clip: "capsule", ...o }, icon ? Icon(icon, { font: 17, weight: "semibold", color }) : null, t(label, font, "semibold", { color, padding: { trailing: icon ? 4 : 0 } }));
  return { ground, well, ink, gray, accent, muted, t, second: (s, font = 15, o = {}) => t(s, font, "regular", { color: gray, ...o }),
    hero: (label, value, font = 34, o = {}) => VStack({ align: "leading", spacing: 2 }, t(label, 15, "regular", { color: gray }), t(value, font, "bold", { contentTransition: "numericText", accentable: true, ...o })),
    pair: (title, line, font = 15, o = {}) => VStack({ align: "leading", spacing: font > 13 ? 6 : 4, maxWidth: "infinity", frameAlign: "leading" }, t(title, font, "semibold", o), line ? t(line, font, "regular", { color: gray, ...o }) : null),
    root: { containerBackground: { linear: [ground, ground] }, tint: accent, color: ink, lineGap: 3, padding: 4, ...FULL } }; };

const { t, second, hero, pair, root } = system({ ground: GROUND, ink: INK, gray: SOFT, accent: ACCENT, muted: MUTED });
const LEFT = { maxWidth: "infinity", frameAlign: "leading" };
const value = n => hero(n ? "Glasses today" : "Glasses", n ? n + " of " + GOAL : GOAL + " a day", 34, { minScale: 0.8, ...LEFT });

// The ring: a track, and an arc that closes with each glass.
const ring = (d, n, lw, center) => ZStack({ width: d, height: d },
  Circle({ stroke: FAINT, lineWidth: lw, padding: lw / 2 }),
  Circle({ stroke: ACCENT, lineWidth: lw, lineCap: "round", trim: [0, Math.min(n, GOAL) / GOAL], rotation: -90, padding: lw / 2, hidden: n === 0, accentable: true }),
  center);
const drop = font => Icon("drop", { font, style: "fill", color: ACCENT, label: "Water" });

const add = word => Button({ action: "add" }, HStack({ spacing: 6, maxWidth: "infinity", height: 40, background: ACCENT, clip: "capsule" },
  Icon("plus", { ...(word ? {} : { label: "Add a glass" }), font: 17, weight: "semibold", color: GROUND }), word ? t("Glass", 15, "semibold", { color: GROUND, padding: { trailing: 4 } }) : null));
const undo = n => Button({ action: "undo", hidden: n === 0 }, Icon("arrow-bend-up-left", { label: "Undo", font: 17, weight: "semibold", color: INK, width: 40, height: 40, border: { color: { color: INK, opacity: 0.4 }, width: 1 }, clip: "circle" }));
const buttons = (n, word, o) => HStack({ spacing: 8, margin: { horizontal: -4, bottom: -4 }, ...o }, word ? [undo(n), add(word)] : [add(), undo(n)]);

// The week: a bar for each day, as full as the day was.
function week(ctx, n, h) {
  const days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], dow = new Date(ctx.now).getDay();
  return HStack({ spacing: 0 }, days.map((day, i) => {
    const got = i === dow ? n : i < dow ? (ctx.state.log[dayKey(ctx.now - (dow - i) * 86400000, ctx.timeZone)] ?? 0) : 0;
    return [i ? Spacer({ minLength: 0 }) : null, VStack({ spacing: 6, width: 30 },
      ZStack({ align: "bottom", width: 18, height: h }, Capsule({ fill: got > 0 || i === dow ? ACCENT : FAINT, width: 18, height: Math.max(18, h * Math.min(got, GOAL) / GOAL) })),
      t(day[0], 13, i === dow ? "semibold" : "regular", { label: day + ", " + got + " of " + GOAL, color: i === dow ? INK : SOFT }))];
  }));
}

// The plan of the day: 8 glasses from 8 AM to 10 PM.
function plan(ctx, n, rows) {
  const marks = Array.from({ length: GOAL }, (_, i) => {
    const at = 8 + 2 * i, label = ctx.units.hours === 12 ? String(((at + 11) % 12) + 1) : String(at);
    return VStack({ spacing: 4, maxWidth: "infinity" }, Capsule({ height: rows ? 16 : 10, maxWidth: "infinity", fill: i < n ? ACCENT : FAINT, accentable: i < n }), second(label, 13));
  });
  return rows ? VStack({ spacing: 8 }, HStack({ spacing: 8 }, marks.slice(0, 4)), HStack({ spacing: 8 }, marks.slice(4))) : HStack({ spacing: 8 }, marks);
}

const head = s => t(s, 17, "semibold", { ...LEFT, padding: { bottom: 12 } });
const top = (ctx, n, d) => HStack({ spacing: 16, align: "center" }, ring(d, n, 12, drop(40)), VStack({ align: "leading", spacing: 10, ...LEFT }, value(n), pair(verdict(ctx, n), nextBy(ctx, n))));
const hasWeek = ctx => { const dow = new Date(ctx.now).getDay(); return Array.from({ length: dow + 1 }, (_, i) => ctx.state.log[dayKey(ctx.now - i * 86400000, ctx.timeZone)] ?? 0).some(v => v > 0); };
const fullDays = ctx => {
  const days = Object.values(ctx.state.log).filter(v => v >= GOAL).length;
  return days ? days + (days === 1 ? " full day" : " full days") : Object.keys(ctx.state.log).some(day => day < dayKey(ctx.now, ctx.timeZone)) ? "No full day yet" : "Day 1 of your log";
};

widget = {
  layout: 2,
  initialState: { log: {} }, refreshMinutes: 360,
  timeline(ctx) { const d = new Date(ctx.now); return Array.from({ length: 24 }, (_, i) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours() + i + 1)).filter(at => at.getHours() === 0 || at.getHours() >= 8).map(at => ({ at: at.getTime() + 1000, state: {} })); },
  actions: {
    add(ctx) { ctx.state.log[dayKey(ctx.now, ctx.timeZone)] = Math.min(99, today(ctx) + 1); },
    undo(ctx) { if (today(ctx) > 0) ctx.state.log[dayKey(ctx.now, ctx.timeZone)] = today(ctx) - 1; },
  },
  render(ctx) {
    const n = today(ctx), f = ctx.family, gap = Spacer({ minLength: 8 });
    if (f === "small") {
      const center = n ? t(n, 20, "bold", { contentTransition: "numericText", accentable: true, minScale: 0.7 }) : drop(17);
      return VStack({ ...root, design: "rounded", align: "leading", spacing: 0 },
        HStack({ spacing: 8 }, ring(52, n, 7, center), VStack({ align: "leading", spacing: 4, ...LEFT },
          second("Water"), t(n >= GOAL ? "Done" : n ? "of " + GOAL : "Goal " + GOAL, 15, "semibold"))),
        gap, buttons(n));
    }
    if (f === "medium") {
      return HStack({ ...root, design: "rounded", spacing: 16 }, ring(122, n, 12, drop(40)),
        VStack({ align: "leading", spacing: 0, ...FULL },
          second("Water · " + verdict(ctx, n), 15, LEFT),
          t(n ? n + " of " + GOAL : GOAL + " a day", 34, "bold", { contentTransition: "numericText", accentable: true, minScale: 0.8, ...LEFT }),
          gap, buttons(n, true, { margin: { trailing: -4, bottom: -4 } })));
    }
    if (f === "extraWide") {
      return HStack({ ...root, design: "rounded", spacing: 32, align: "top" },
        VStack({ align: "leading", spacing: 0, ...FULL }, top(ctx, n, 160), gap, head("Today's plan"), plan(ctx, n, false), gap, buttons(n, true)),
        VStack({ align: "leading", spacing: 0, ...FULL }, head("This week"), week(ctx, n, 180), gap,
          HStack({ spacing: 8 }, t(GOAL * 8 + " oz a day", 15, "semibold", LEFT), second(fullDays(ctx)))));
    }
    const big = f === "extraLarge", hist = hasWeek(ctx);
    return VStack({ ...root, design: "rounded", align: "leading", spacing: 0 },
      top(ctx, n, hist ? (big ? 140 : 120) : (big ? 150 : 140)), gap,
      big ? head("Today's plan") : null, plan(ctx, n, big), gap,
      hist ? [big ? head("This week") : null, week(ctx, n, big ? 72 : 44), gap] : null,
      big ? [HStack({ spacing: 8 }, t(GOAL * 8 + " oz a day", 15, "semibold", LEFT), second(fullDays(ctx))), gap] : null,
      buttons(n, true));
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => Gauge({ value: Math.min(today(ctx), GOAL), max: GOAL, valueLabel: String(today(ctx)), label: "Glasses", style: "circularCapacity" }),
    rectangular: ctx => VStack({ align: "leading", spacing: 3, maxWidth: "infinity", frameAlign: "leading" },
      HStack({ spacing: 4 }, Icon("drop", { font: 14, style: "fill" }), Text("Water", { font: 15, weight: "semibold" })),
      Text(today(ctx) + " of " + GOAL + " glasses", { font: 15, lineLimit: 1 }),
      Progress({ value: Math.min(today(ctx), GOAL), total: GOAL })),
    inline: ctx => Text(today(ctx) + " of " + GOAL + " glasses"),
  },
  control: ctx => ({ title: "Add a glass", value: today(ctx) + " of " + GOAL, icon: "drop", action: "add" }),
};
