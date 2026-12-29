// What-if explorer: pick practice days for a made-up learner. The server runs the model.
import { api } from "/api.js";
import { brainLayout } from "/brainstage.js";
import { h, s, percent, days as duration, tile } from "/dom.js";

const DAYS = Array.from({ length: 15 }, (_, day) => day); // 0..14, as the server allows
const PRESETS = [
  { name: "Cram: one evening", days: [0], perDay: 5 },
  { name: "Spaced: over two weeks", days: [0, 1, 3, 7, 14], perDay: 1 },
];

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

function chart(plan, crammed) {
  const W = 360, H = 260, left = 44, right = 12, top = 10, bottom = 40;
  const span = plan.curve[plan.curve.length - 1].t;
  const x = (t) => left + (t / span) * (W - left - right);
  const y = (v) => H - bottom - v * (H - top - bottom);
  const line = (curve, cls) => s("polyline", { class: cls, points: curve.map((p) => `${x(p.t)},${y(p.recall)}`).join(" ") });
  return s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Simulated chance of recall over ${span} days after the last practice. Your plan and the same answers crammed; the table below gives the values.` },
  [0, 0.25, 0.5, 0.75, 1].map((v) => [
    s("line", { class: "grid", x1: x(0), x2: x(span), y1: y(v), y2: y(v) }),
    s("text", { x: left - 6, y: y(v) + 4, "text-anchor": "end" }, percent(v)),
  ]),
  [0, 7, 14, 21, 28].map((t) => s("text", { x: x(t), y: H - bottom + 16, "text-anchor": "middle" }, t)),
  s("text", { x: x(span / 2), y: H - 4, "text-anchor": "middle" }, "Days after the last practice"),
  line(crammed.curve, "curve crammed"),
  line(plan.curve, "curve"),
  plan.curve.filter((p) => p.t === 7 || p.t === 28).map((p) => s("circle", { class: "dot", cx: x(p.t), cy: y(p.recall), r: 5 })));
}

function results({ label, plan, crammed }) {
  const rows = [
    ["Half-life", (p) => duration(p.half_life_days)],
    ["Recall after 7 days", (p) => percent(p.recall_7)],
    ["Recall after 28 days", (p) => percent(p.recall_28)],
  ];
  return [
    h("p", { class: "sim-label" }, label),
    h("p", { class: "small muted" }, `Your plan: ${plural(plan.answers, "correct answer")} on ${plural(plan.days.length, "day")}.`),
    h("dl", { class: "tiles three" }, rows.map(([name, value]) => tile(name, value(plan)))),
    h("div", { class: "chart-wrap" }, chart(plan, crammed)),
    h("p", { class: "legend small" },
      h("span", { class: "key", "aria-hidden": "true" }), " Your plan ",
      h("span", { class: "key crammed", "aria-hidden": "true" }), " Same answers, one evening"),
    h("div", { class: "table-scroll" }, h("table", {},
      h("caption", { class: "visually-hidden" }, "Simulated results: your plan compared with the same number of answers in one evening"),
      h("thead", {}, h("tr", {}, ["Forecast", "Your plan", "Same answers, one evening"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, rows.map(([name, value]) => h("tr", {},
        h("th", { scope: "row" }, name), h("td", {}, value(plan)), h("td", {}, value(crammed))))))),
  ];
}

export function whatifPage(view) {
  const chosen = new Set(PRESETS[1].days);
  let latest = 0; // replies to earlier choices are dropped
  let plan = null;
  let after = 7;
  const when = [7, 28].map((n) => h("button", {
    type: "button", "aria-pressed": String(n === after),
    onclick: () => {
      after = n;
      when.forEach((b, i) => b.setAttribute("aria-pressed", String([7, 28][i] === n)));
      glow();
    },
  }, `After ${n} days`));

  const output = h("div", {});
  const status = h("p", { class: "visually-hidden", role: "status" });
  const perDay = h("select", { id: "per-day" }, [1, 2, 3, 4, 5].map((n) => h("option", { value: n }, n)));

  const dayButtons = DAYS.map((day) => h("button", {
    type: "button", "aria-label": `Practise on day ${day}`,
    onclick: () => { if (!chosen.delete(day)) chosen.add(day); update(); },
  }, day));
  const presets = PRESETS.map((preset) => h("button", {
    type: "button",
    onclick: () => {
      chosen.clear();
      preset.days.forEach((day) => chosen.add(day));
      perDay.value = String(preset.perDay);
      update();
    },
  }, preset.name));
  perDay.value = String(PRESETS[1].perDay);
  perDay.addEventListener("change", () => update());

  function mark() {
    dayButtons.forEach((button, day) => button.setAttribute("aria-pressed", String(chosen.has(day))));
    presets.forEach((button, i) => {
      const p = PRESETS[i];
      button.setAttribute("aria-pressed", String(Number(perDay.value) === p.perDay
        && chosen.size === p.days.length && p.days.every((day) => chosen.has(day))));
    });
  }

  async function update() {
    mark();
    const request = ++latest;
    const stale = () => request !== latest || !view.current();
    if (!chosen.size) {
      output.replaceChildren(h("p", { class: "note" }, "Pick at least one practice day."));
      status.textContent = "Pick at least one practice day.";
      return;
    }
    output.setAttribute("aria-busy", "true");
    try {
      const data = await api.whatif([...chosen].sort((a, b) => a - b), Number(perDay.value));
      if (stale()) return;
      output.replaceChildren(...results(data));
      plan = data.plan;
      glow();
      status.textContent = `Simulation updated. Recall after 7 days ${percent(data.plan.recall_7)}, after 28 days ${percent(data.plan.recall_28)}.`;
    } catch (err) {
      if (stale()) return;
      output.replaceChildren(h("p", { class: "error", role: "alert" }, err.message));
      status.textContent = "";
    }
    output.removeAttribute("aria-busy");
  }

  function glow() {
    if (!plan) return;
    const recall = after === 7 ? plan.recall_7 : plan.recall_28;
    layout.light([], recall, `Glow: simulated chance of recall ${after} days after this plan, ${percent(recall)}. Not a brain measurement.`);
  }

  const panel = [
    h("h1", { tabindex: "-1" }, "Cram or space it?"),
    h("p", { class: "lead" }, "Choose when a made-up learner practises one idea, and see what our memory model forecasts."),
    h("p", { class: "note" }, h("strong", {}, "This is a simulation, not student data."),
      " Every answer is assumed right, quick and fairly sure. The model’s settings were chosen by hand, not fitted to students, and it is built to reward spacing, so this shows what it assumes, not proof that it is true."),
    h("div", { class: "actions", role: "group", "aria-label": "When to look at the brain" }, when),
    h("section", { class: "card" },
      h("h2", {}, "Practice plan"),
      h("div", { class: "actions", role: "group", "aria-label": "Presets" }, presets),
      h("fieldset", {}, h("legend", {}, "Practice days (day 0 is the first)"),
        h("div", { class: "day-grid" }, dayButtons)),
      h("div", { class: "controls" }, h("label", { for: "per-day" }, "Right answers on each practice day"), perDay)),
    h("section", { class: "card" }, h("h2", {}, "Forecast"), output, status),
    h("p", {}, h("a", { href: "#practice" }, "Back to StillKnows")),
  ];
  const layout = brainLayout(view, panel);
  update();
  return [layout.node];
}
