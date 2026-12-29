// The reveal: calibration first, then forecasts, then the average brain.
import { api } from "/api.js";
import { h, s, safeLink, percent, days, tile } from "/dom.js";
import { brainLayout } from "/brainstage.js";

const STRENGTH = { strong: "● Strong evidence", mixed: "◐ Mixed evidence", contested: "○ Contested evidence" };
const strengthText = (v) => STRENGTH[v] ?? "Evidence not rated";

export async function renderDashboard(view) {
  const data = await api.dashboard();
  if (!view.current()) return;
  if (!data.skills.length) {
    view.show(h("section", { class: "card" },
      h("h1", { tabindex: "-1" }, "No forecast yet"),
      h("p", {}, "Answer a few questions and your forecast appears here."),
      h("div", { class: "actions" }, h("a", { href: "#practice" }, "Start practising"))));
    return;
  }
  const panel = h("div", {});
  const layout = brainLayout(view, panel);
  panel.append(...[
    h("h1", { tabindex: "-1" }, "My forecast"),
    ideas(layout, data),
    summary(data.skills),
    trippingSection(data.misconceptions),
    forecastSection(data),
    calibrationSection(data.calibration),
    evidenceSection(data),
  ].filter(Boolean));
  view.show(layout.node);
}

const WHEN = [["Today", "recall_now"], ["In 7 days", "recall_7"], ["In 28 days", "recall_28"]];

/** The controls that drive the brain: which idea, and how far into the future. */
function ideas(layout, data) {
  // strongest first, so looking ahead shows it fade
  const order = [...data.skills].sort((a, b) => b.recall_now - a.recall_now || b.recall_7 - a.recall_7);
  let skill = order[0];
  let when = 0;
  const times = WHEN.map(([text], i) => h("button", { type: "button", onclick: () => { when = i; update(); } }, text));
  const list = order.map((k) => {
    const value = h("span", { class: "idea-value" });
    const bar = h("span", {});
    const button = h("button", { type: "button", class: "idea", onclick: () => { skill = k; update(); } },
      h("span", { class: "idea-name" }, k.name), value,
      h("span", { class: "meter", "aria-hidden": "true" }, bar));
    return { k, button, value, bar };
  });
  const uses = h("p", { class: "muted small" });

  function update() {
    const [text, key] = WHEN[when];
    times.forEach((b, i) => b.setAttribute("aria-pressed", String(i === when)));
    for (const row of list) {
      row.button.setAttribute("aria-pressed", String(row.k === skill));
      row.value.textContent = percent(row.k[key]);
      row.bar.style.width = `${Math.round(row.k[key] * 100)}%`;
    }
    uses.textContent = `Lit for this idea: ${(skill.processes ?? []).join(", ")}.`;
    layout.light(data.brain.filter((r) => (skill.processes ?? []).includes(r.process)), skill[key],
      `${skill.name}: ${percent(skill[key])} chance of recall, ${text.toLowerCase()}. The glow is that forecast, not a brain measurement.`);
  }
  update();

  const names = h("input", { type: "checkbox", id: "labels", onchange: (e) => layout.labels(e.target.checked) });
  return h("section", { class: "card" },
    h("h2", {}, "Watch what fades"),
    h("div", { class: "actions", role: "group", "aria-label": "When" }, times),
    h("div", { class: "ideas", role: "group", "aria-label": "Idea to light up" }, list.map((r) => r.button)),
    uses,
    h("label", { class: "check" }, names, " Region names"));
}

function summary(skills) {
  const mean = (key) => skills.reduce((sum, k) => sum + k[key], 0) / skills.length;
  const due = skills.filter((k) => k.next_review_days <= 0).length;
  return h("dl", { class: "tiles summary" },
    tile("Average recall today", percent(mean("recall_now"))),
    tile("In 28 days, with no more practice", percent(mean("recall_28"))),
    tile("Ideas tracked", skills.length),
    tile("Reviews due now", due));
}

function trippingSection(items) {
  if (!Array.isArray(items) || !items.length) return null;
  return h("section", { class: "card" },
    h("h2", {}, "What’s tripping you up"),
    h("p", { class: "muted small" }, "Common ideas that your wrong answers point to. A tag is a suggestion, not a diagnosis."),
    h("ul", { class: "tripping" }, items.map((m) => h("li", {},
      h("h3", {}, m.name),
      h("p", { class: "muted small" }, `${m.skill_name}, seen ${m.count} time${m.count === 1 ? "" : "s"}`),
      h("p", {}, m.confrontation)))));
}

function calibrationSection(rows) {
  const bins = rows.filter((r) => r.n > 0);
  const head = [
    h("h2", {}, "How sure you felt, and how often you were right"),
    h("p", { class: "muted small" }, "Dots on the dashed line mean your sureness matched your results. Below the line, you felt surer than you were; above it, less sure."),
  ];
  if (!bins.length) return h("section", { class: "card" }, head, h("p", {}, "Not enough answers yet."));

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
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "group", "aria-label": "Calibration chart: how sure you were against how often you were right" },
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
  return h("section", { class: "card" }, head,
    h("div", { class: "chart-wrap" }, svg, tooltip),
    total < 20 ? h("p", { class: "small muted" }, `Based on only ${total} answer${total === 1 ? "" : "s"}, so read it loosely.`) : null,
    h("details", {}, h("summary", {}, "Show as a table"),
      h("div", { class: "table-scroll" }, h("table", {},
        h("thead", {}, h("tr", {}, ["How sure", "How often right", "Answers"].map((t) => h("th", { scope: "col" }, t)))),
        h("tbody", {}, bins.map((r) => h("tr", {},
          h("td", {}, percent(r.said_mean)), h("td", {}, percent(r.right_rate)), h("td", {}, r.n))))))));
}

const wiringText = (inForecast) => inForecast
  ? "Brain wiring is part of this forecast: practice on one skill nudges related skills."
  : "Brain wiring is not part of this forecast. It does not change your numbers or which questions you get.";

function recallCell(label, value) {
  return h("td", { "data-label": label }, value < 0.005 ? "under 1%" : percent(value),
    h("span", { class: "meter", "aria-hidden": "true" },
      h("span", { style: `width:${Math.round(value * 100)}%` })));
}

function forecastSection(data) {
  const columns = ["Skill", "Recall now", "In 7 days", "In 28 days", "Half-life", "Next review"];
  return h("section", { class: "card" },
    h("h2", {}, "What you are likely to still know"),
    h("p", { class: "muted small" }, "Estimated chance of recalling each idea if you do no more practice. Half-life is how long until that chance falls to 50%. These are model estimates, not measurements."),
    h("details", {}, h("summary", {}, "Half-life and next review for every idea"), h("div", { class: "table-scroll" }, h("table", { class: "forecast" },
      h("thead", {}, h("tr", {}, columns.map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, data.skills.map((k) => h("tr", {},
        h("th", { scope: "row" }, k.name),
        recallCell("Recall now", k.recall_now),
        recallCell("In 7 days", k.recall_7),
        recallCell("In 28 days", k.recall_28),
        h("td", { "data-label": "Half-life" }, days(k.half_life_days)),
        h("td", { "data-label": "Next review" }, k.next_review_days <= 0 ? "due now" : `in ${days(k.next_review_days)}`))))))),
    h("p", { class: "small note" }, wiringText(data.brain_in_forecast)));
}

function byProcess(items) {
  const groups = new Map();
  for (const r of items) {
    if (!groups.has(r.process)) groups.set(r.process, []);
    groups.get(r.process).push(r);
  }
  return groups;
}

/** Every lit region with its evidence, folded away by process. */
function regionList(items) {
  return [...byProcess(items)].map(([process, rows]) => h("details", { class: "group" },
    h("summary", {}, h("strong", {}, process), h("span", { class: "muted small" }, ` ${strengthText(rows[0].strength)}`)),
    h("ul", { class: "regions" }, rows.map((r) => h("li", {},
      h("span", {}, r.label), " ",
      safeLink(r.evidence_url, "evidence", `Evidence for ${r.label}, ${r.process} (opens in a new tab)`))))));
}

function evidenceSection(data) {
  return h("section", { class: "card" },
    h("h2", {}, "Where the lit regions come from"),
    h("p", { class: "small" }, "Lit regions come from published group studies of the kinds of thinking your questions use. Nothing here was measured from you, and it does not show your brain changing."),
    h("p", { class: "small note" }, wiringText(data.brain_in_forecast)),
    data.brain.length ? regionList(data.brain) : h("p", {}, "No regions are linked to your practised skills yet."));
}
