// What to do next and why, then the forecast behind it. The brain shows the forecast as light.
import { api } from "./api.js";
import { h, s, safeLink, percent, days } from "./dom.js";
import { brainLayout } from "./brainstage.js";

const STRENGTH = { strong: "strong evidence", mixed: "mixed evidence", contested: "contested evidence" };
const strengthText = (v) => STRENGTH[v] ?? "evidence not rated";
const WHEN = [["Today", "recall_now", "right now"], ["In 7 days", "recall_7", "in 7 days"], ["In 28 days", "recall_28", "in 28 days"]];
const RANK = { fix: 0, review_now: 1, wait: 2 };
const chance = (v) => (percent(v).startsWith("under") ? percent(v) : `about ${percent(v)}`);

export async function renderDashboard(view) {
  const data = await api.dashboard();
  if (!view.current()) return;
  if (!data.skills.length) {
    view.show(h("section", { class: "card" },
      h("h1", { tabindex: "-1" }, "No forecast yet"),
      h("p", {}, "Answer a few questions and your next steps appear here."),
      h("div", { class: "actions" }, h("a", { class: "button primary", href: "#practice" }, "Start practising"))));
    return;
  }
  const panel = h("div", {});
  const layout = brainLayout(view, panel);
  const board = ideas(layout, data);
  panel.append(...[
    h("h1", { tabindex: "-1" }, "What to do next"),
    nextSteps(data, board.select),
    board.node,
    mixUps(data.misconceptions),
    confidenceSection(data),
    detailSection(layout, data),
  ].filter(Boolean));
  view.show(layout.node);
}

/** The first thing on the page: at most three instructions, each with its reason. */
function nextSteps(data, select) {
  const steps = data.next_steps ?? [];
  if (!steps.length) return null;
  const waiting = steps.every((x) => x.kind === "wait");
  return h("section", { "aria-label": "Next steps" },
    h("ol", { class: "steps-list" }, steps.map((x) => h("li", {}, h("div", {},
      h("button", { type: "button", class: "step", onclick: () => select(x.skill_id) },
        x.skill_name, h("span", { class: "step-do" }, x.do)),
      h("p", { class: "muted" }, x.why))))),
    waiting
      ? h("p", {}, "Nothing is due today. Waiting is part of the practice.")
      : h("div", { class: "actions" }, h("a", { class: "button primary", href: "#practice" }, "Start practising")));
}

function whenText(skill) {
  if (skill.action.kind === "fix") return "Fix a mix-up";
  return skill.action.kind === "review_now" ? "Practise today" : `Leave for ${days(skill.next_review_days)}`;
}

/** Every idea at a chosen moment. Picking one lights the brain and shows its reasons. */
function ideas(layout, data) {
  const order = [...data.skills].sort((a, b) =>
    RANK[a.action.kind] - RANK[b.action.kind] || a.recall_now - b.recall_now);
  let skill = order[0];
  let when = 0;
  const times = WHEN.map(([text], i) => h("button", { type: "button", onclick: () => { when = i; update(); } }, text));
  const rows = order.map((k) => {
    const value = h("span", { class: "idea-value" });
    const bar = h("span", {});
    const why = h("div", { class: "idea-why", hidden: true },
      h("p", {}, h("strong", {}, `${k.action.do}. `), k.action.why),
      h("p", { class: "muted" }, k.action.because));
    const button = h("button", { type: "button", class: "idea", onclick: () => { skill = k; update(); } },
      h("span", { class: "idea-name" }, k.name),
      h("span", { class: `idea-when${k.action.kind === "wait" ? "" : " now"}` }, whenText(k)),
      value,
      h("span", { class: "meter", "aria-hidden": "true" }, bar));
    return { k, button, value, bar, why };
  });

  function update() {
    const [, key, phrase] = WHEN[when];
    times.forEach((b, i) => b.setAttribute("aria-pressed", String(i === when)));
    for (const row of rows) {
      const chosen = row.k === skill;
      row.button.setAttribute("aria-pressed", String(chosen));
      row.button.setAttribute("aria-expanded", String(chosen));
      row.why.hidden = !chosen;
      row.value.textContent = percent(row.k[key]);
      row.bar.style.width = `${Math.round(row.k[key] * 100)}%`;
    }
    layout.light(data.brain.filter((r) => (skill.processes ?? []).includes(r.process)), skill[key],
      `${skill.name}: ${chance(skill[key])} chance you recall it ${phrase}. The brightness is that forecast: brighter means more likely to be remembered.`);
  }
  update();

  return {
    select(id) {
      const row = rows.find((r) => r.k.id === id);
      if (!row) return;
      skill = row.k;
      update();
      row.button.focus();
    },
    node: h("section", { class: "block" },
      h("h2", {}, "Chance you still know each idea"),
      h("div", { class: "actions seg", role: "group", "aria-label": "When" }, times),
      h("ul", { class: "ideas" }, rows.map((r) => h("li", {}, r.button, r.why)))),
  };
}

function mixUps(items) {
  if (!Array.isArray(items) || !items.length) return null;
  return h("section", { class: "block" },
    h("h2", {}, "Mix-ups to fix"),
    h("p", { class: "muted small" }, "Common ideas that your wrong answers point to. A suggestion, not a diagnosis."),
    h("ul", { class: "tripping" }, items.map((m) => h("li", {},
      h("h3", {}, m.name),
      h("p", { class: "muted small" }, `${m.skill_name}, seen ${m.count} time${m.count === 1 ? "" : "s"}`),
      h("p", {}, m.confrontation)))));
}

/** The conclusion in a sentence; the chart behind it is one click away. */
function confidenceSection(data) {
  const bins = data.calibration.filter((r) => r.n > 0);
  return h("section", { class: "block" },
    h("h2", {}, "How sure you felt, and how you did"),
    h("p", {}, data.confidence?.text ?? "Not enough answers yet."),
    bins.length ? h("details", {}, h("summary", {}, "Show the chart"), calibrationChart(bins)) : null);
}

function calibrationChart(bins) {
  const W = 420, H = 320, left = 60, right = 14, top = 12, bottom = 40;
  const x = (v) => left + v * (W - left - right);
  const y = (v) => H - bottom - v * (H - top - bottom);
  const tooltip = h("div", { class: "tooltip", hidden: true });
  const describe = (r) => `Said about ${percent(r.said_mean)} sure, right ${percent(r.right_rate)} of the time (${r.n} answer${r.n === 1 ? "" : "s"})`;

  const points = bins.map((r) => {
    const show = () => {
      tooltip.textContent = describe(r);
      tooltip.style.left = `${Math.min(75, Math.max(25, (x(r.said_mean) / W) * 100))}%`;
      tooltip.style.top = `${(y(r.right_rate) / H) * 100}%`;
      tooltip.hidden = false;
    };
    const hide = () => { tooltip.hidden = true; };
    return s("g", { class: "point", tabindex: 0, role: "img", "aria-label": describe(r),
      onmouseenter: show, onmouseleave: hide, onfocus: show, onblur: hide },
    s("circle", { class: "hit", cx: x(r.said_mean), cy: y(r.right_rate), r: 16 }),
    s("circle", { class: "dot", cx: x(r.said_mean), cy: y(r.right_rate), r: 7 }));
  });

  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "group", "aria-label": "How sure you were against how often you were right" },
    ticks.map((t) => [
      s("line", { class: "grid", x1: x(0), x2: x(1), y1: y(t), y2: y(t) }),
      s("text", { x: left - 8, y: y(t) + 4, "text-anchor": "end" }, percent(t)),
      s("text", { x: x(t), y: H - bottom + 16, "text-anchor": "middle" }, percent(t)),
    ]),
    s("line", { class: "ideal", x1: x(0), y1: y(0), x2: x(1), y2: y(1) }),
    s("text", { x: x(0.5), y: H - 6, "text-anchor": "middle" }, "How sure you said you were"),
    s("text", { transform: `translate(11 ${y(0.5)}) rotate(-90)`, "text-anchor": "middle" }, "How often right"),
    points);

  const total = bins.reduce((sum, r) => sum + r.n, 0);
  return [
    h("p", { class: "muted small" }, "Dots on the dashed line mean your sureness matched your results. Below it, you felt surer than you were."),
    h("div", { class: "chart-wrap" }, svg, tooltip),
    total < 20 ? h("p", { class: "small muted" }, `Based on only ${total} answer${total === 1 ? "" : "s"}, so read it loosely.`) : null,
    h("div", { class: "table-scroll" }, h("table", {},
      h("thead", {}, h("tr", {}, ["How sure", "How often right", "Answers"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, bins.map((r) => h("tr", {},
        h("td", {}, percent(r.said_mean)), h("td", {}, percent(r.right_rate)), h("td", {}, r.n)))))),
  ];
}

const wiringText = (inForecast) => inForecast
  ? "Brain wiring is part of this forecast: practice on one idea nudges related ideas."
  : "Brain wiring is not part of this forecast. It does not change your numbers or which questions you get.";

function recallCell(label, value) {
  return h("td", { "data-label": label }, percent(value));
}

function numbersTable(data) {
  const columns = ["Idea", "Now", "In 7 days", "In 28 days", "Lasts about", "Answers"];
  return [
    h("p", { class: "muted small" }, "Chance of recalling each idea with no more practice. “Lasts about” is the time until that chance falls to 50%. These are model estimates, not measurements, and the model has not been fitted to real students."),
    h("div", { class: "table-scroll" }, h("table", { class: "forecast" },
      h("thead", {}, h("tr", {}, columns.map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, data.skills.map((k) => h("tr", {},
        h("th", { scope: "row" }, k.name),
        recallCell("Now", k.recall_now),
        recallCell("In 7 days", k.recall_7),
        recallCell("In 28 days", k.recall_28),
        h("td", { "data-label": "Lasts about" }, days(k.half_life_days)),
        h("td", { "data-label": "Answers" }, `${k.action.right} of ${k.action.answers} right`)))))),
  ];
}

function byProcess(items) {
  const groups = new Map();
  for (const r of items) {
    if (!groups.has(r.process)) groups.set(r.process, []);
    groups.get(r.process).push(r);
  }
  return groups;
}

/** Every lit region with its evidence, folded away by kind of thinking. */
function regionList(items) {
  return [...byProcess(items)].map(([process, rows]) => h("details", { class: "group" },
    h("summary", {}, process, h("span", { class: "muted small" }, strengthText(rows[0].strength))),
    h("ul", { class: "regions" }, rows.map((r) => h("li", {},
      h("span", {}, r.label), " ",
      safeLink(r.evidence_url, "evidence", `Evidence for ${r.label}, ${r.process} (opens in a new tab)`))))));
}

/** Reference material: the numbers and where the brain picture comes from. */
function detailSection(layout, data) {
  const names = h("input", { type: "checkbox", id: "labels", onchange: (e) => layout.labels(e.target.checked) });
  return h("section", { class: "block" },
    h("details", {}, h("summary", {}, "The numbers behind this"), numbersTable(data)),
    h("details", {}, h("summary", {}, "What the brain picture shows"),
      h("p", { class: "small" }, "The brightness is your forecast. The lit areas are ones that published group studies link to the kinds of thinking each idea uses. Nothing here was measured from you, and it does not show your brain changing."),
      h("p", { class: "small" }, wiringText(data.brain_in_forecast)),
      h("label", { class: "check" }, names, " Show area names on the brain"),
      data.brain.length ? regionList(data.brain) : null));
}
