// What-if explorer: pick practice days for a made-up learner. The server runs the model.
import { api } from "./api.js";
import { brainLayout } from "./brainstage.js";
import { h, s, percent, days as duration, tile } from "./dom.js";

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
    ["A week later", (p) => percent(p.recall_7)],
    ["Four weeks later", (p) => percent(p.recall_28)],
    ["Drops to 50% after", (p) => duration(p.half_life_days)],
  ];
  return [
    h("p", { class: "sim-label" }, label),
    h("p", {}, h("strong", {}, `A week after the last practice: ${percent(plan.recall_7)} chance of recall with your plan, ${percent(crammed.recall_7)} if the same ${plural(plan.answers, "answer")} had been given in one evening.`)),
    h("p", {}, advice(plan, crammed)),
    h("dl", { class: "tiles three" }, rows.map(([name, value]) => tile(name, value(plan)))),
    h("div", { class: "chart-wrap" }, chart(plan, crammed)),
    h("p", { class: "legend small" },
      h("span", { class: "key", "aria-hidden": "true" }), " Your plan ",
      h("span", { class: "key crammed", "aria-hidden": "true" }), " Same answers, one evening"),
    h("div", { class: "table-scroll" }, h("table", {},
      h("caption", { class: "visually-hidden" }, "Simulated results: your plan compared with the same number of answers in one evening"),
      h("thead", {}, h("tr", {}, ["Chance of recall", "Your plan", "Same answers, one evening"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, rows.map(([name, value]) => h("tr", {},
        h("th", { scope: "row" }, name), h("td", {}, value(plan)), h("td", {}, value(crammed))))))),
  ];
}

/** What the simulated numbers suggest doing. Cautious wording: the model is built to reward spacing. */
function advice(plan, crammed) {
  if (plan.days.length === 1) {
    return "All on one day fades fastest in this model. Move some of these answers to later days and compare.";
  }
  const gain = plan.recall_7 - crammed.recall_7;
  if (gain < 0.05) return "This is about the same as one evening in this model. Try wider gaps between practice days.";
  return "Spreading the same work out lasts longer in this model. To use it: plan your next practice for another day, not later tonight.";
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
    h("p", { class: "lead" }, "Pick practice days and see how much a made-up learner would still know a week and a month later."),
    h("p", { class: "note" }, h("strong", {}, "This is a simulation, not student data."),
      " The model is built to reward spacing and its settings were chosen by hand, so this shows what it assumes, not proof. It treats every answer as right, quick and fairly sure. For a quiz on a set date, practise again just before it."),
    h("div", { class: "actions", role: "group", "aria-label": "When to look at the brain" }, when),
    h("section", { class: "card" },
      h("h2", {}, "When would you practise?"),
      h("div", { class: "actions", role: "group", "aria-label": "Presets" }, presets),
      h("fieldset", {}, h("legend", {}, "Practice days (day 0 is the first)"),
        h("div", { class: "day-grid" }, dayButtons)),
      h("div", { class: "controls" }, h("label", { for: "per-day" }, "Right answers on each practice day"), perDay)),
    h("section", { class: "card" }, h("h2", {}, "What would last?"), output, status),
    h("p", {}, h("a", { href: "#practice" }, "Back to StillKnows")),
  ];
  const layout = brainLayout(view, panel);
  update();
  return [layout.node];
}
