// The reveal: calibration first, then forecasts, then the average brain.
import { api } from "/api.js";
import { h, s, safeLink, percent, days, tile } from "/dom.js";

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
  view.show(...[
    h("h1", { tabindex: "-1" }, "My forecast"),
    summary(data.skills),
    trippingSection(data.misconceptions),
    forecastSection(data),
    calibrationSection(view, data.calibration),
    brainSection(view, data),
  ].filter(Boolean));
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
      h("p", { class: "muted small" }, `${m.skill_name} · seen ${m.count} time${m.count === 1 ? "" : "s"}`),
      h("p", {}, m.confrontation)))));
}

function calibrationSection(view, rows) {
  const bins = rows.filter((r) => r.n > 0);
  const head = [
    h("h2", {}, "How sure you felt, and how often you were right"),
    h("p", { class: "muted small" }, "Dots on the dashed line mean your sureness matched your results. Below the line, you felt surer than you were; above it, less sure."),
  ];
  if (!bins.length) return h("section", { class: "card" }, head, h("p", {}, "Not enough answers yet."));

  const W = 420, H = 320, left = 60, right = 18, top = 12, bottom = 40;
  const x = (v) => left + v * (W - left - right);
  const y = (v) => H - bottom - v * (H - top - bottom);
  const tooltip = h("div", { class: "tooltip", hidden: true });
  const describe = (r) => `Said about ${percent(r.said_mean)} sure, right ${percent(r.right_rate)} of the time (${r.n} answer${r.n === 1 ? "" : "s"})`;

  const show = (r) => {
    tooltip.textContent = describe(r);
    tooltip.hidden = false; // before measuring
    const half = tooltip.offsetWidth / 2, width = tooltip.parentElement.clientWidth;
    tooltip.style.left = `${Math.max(half, Math.min(width - half, (x(r.said_mean) / W) * width))}px`;
    tooltip.style.top = `${(y(r.right_rate) / H) * 100}%`;
  };
  const hide = () => { tooltip.hidden = true; };
  // Leaving with the mouse gives the tooltip back to a point reached by keyboard.
  const leave = () => {
    const focused = points.findIndex((p) => p.matches(":focus-visible"));
    if (focused < 0) hide(); else show(bins[focused]);
  };
  // Touch has no hover: a tap opens a point, and a tap anywhere else closes it.
  const hover = (fn) => (event) => { if (event.pointerType !== "touch") fn(); };
  const outside = (event) => { if (!event.target.closest(".point")) hide(); };
  document.addEventListener("pointerdown", outside);
  view.onLeave(() => document.removeEventListener("pointerdown", outside));

  const points = bins.map((r) => {
    const open = () => show(r);
    return s("g", { class: "point", tabindex: 0, role: "img", "aria-label": describe(r),
      onpointerenter: hover(open), onpointerleave: hover(leave), onclick: open, onfocus: open, onblur: hide },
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
    h("div", { class: "table-scroll" }, h("table", { class: "forecast" },
      h("thead", {}, h("tr", {}, columns.map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, data.skills.map((k) => h("tr", {},
        h("th", { scope: "row" }, k.name),
        recallCell("Recall now", k.recall_now),
        recallCell("In 7 days", k.recall_7),
        recallCell("In 28 days", k.recall_28),
        h("td", { "data-label": "Half-life" }, days(k.half_life_days)),
        h("td", { "data-label": "Next review" }, k.next_review_days <= 0 ? "due now" : `in ${days(k.next_review_days)}`)))))),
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
    h("summary", {}, h("strong", {}, process), h("span", { class: "muted small" }, ` ${rows.length} regions · ${strengthText(rows[0].strength)}`)),
    h("ul", { class: "regions" }, rows.map((r) => h("li", {},
      h("span", {}, r.label), " · ",
      safeLink(r.evidence_url, "evidence", `Evidence for ${r.label}, ${r.process} (opens in a new tab)`))))));
}

function plainChart(items) {
  const groups = new Map();
  for (const r of items) {
    if (!groups.has(r.process)) groups.set(r.process, new Map());
    groups.get(r.process).set(r.region_id, r);
  }
  const most = Math.max(...[...groups.values()].map((g) => g.size));
  return h("div", { class: "table-scroll" }, h("table", {},
    h("caption", { class: "visually-hidden" }, "Mental processes your practised skills use, and how many brain regions studies link to each"),
    h("thead", {}, h("tr", {}, ["Process", "Regions lit", "Evidence"].map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", {}, [...groups].map(([process, regions]) => {
      const rows = [...regions.values()];
      const notes = new Map(rows.map((r) => [`${r.strength}|${r.evidence_url}`, r]));
      return h("tr", {},
        h("th", { scope: "row" }, process),
        h("td", {}, rows.length,
          h("span", { class: "meter", "aria-hidden": "true" }, h("span", { style: `width:${(rows.length / most) * 100}%` }))),
        h("td", {}, [...notes.values()].map((r) => h("div", {},
          `${strengthText(r.strength)} · `, safeLink(r.evidence_url, "source", `Source for ${process} (opens in a new tab)`)))));
    }))));
}

function brainSection(view, data) {
  const items = data.brain;
  const head = [
    h("h2", {}, "The brain networks your questions draw on"),
    h("p", { class: "brain-label" }, "Average brain, not yours"),
    h("p", { class: "small" }, "Lit regions come from published group studies of the kinds of thinking your questions use. Nothing here was measured from you, and it does not show your brain changing."),
    h("p", { class: "small note" }, wiringText(data.brain_in_forecast)),
  ];
  if (!items.length) return h("section", { class: "card" }, head, h("p", {}, "No regions are linked to your practised skills yet."));

  const status = h("p", { class: "small muted", role: "status" }, "The 3D view loads when you reach it.");
  const stage = h("div", { class: "viewer-stage" });
  const tag = h("span", { class: "viewer-tag" }, "Average brain, not yours");
  const threeD = h("div", {}, status, h("div", { class: "viewer" }, stage, tag));
  const plain = h("div", { hidden: true }, plainChart(items));

  // Lighting one process at a time keeps the brain readable.
  const groups = byProcess(items);
  const picker = h("select", { id: "process", disabled: true },
    h("option", { value: "" }, "All processes you practised"),
    [...groups.keys()].map((p) => h("option", { value: p }, p)));
  // Start with one process: with every region lit the brain is a single blue shape.
  const first = groups.keys().next().value;
  picker.value = first;
  const labels = h("input", { type: "checkbox", id: "labels" });
  labels.addEventListener("change", () => stage.classList.toggle("show-labels", labels.checked));
  threeD.prepend(h("div", { class: "controls" },
    h("label", { for: "process" }, "Light up"), picker,
    h("label", { class: "check" }, labels, " Region names")));

  const button = (text, pressed) => h("button", { type: "button", "aria-pressed": String(pressed) }, text);
  const show3d = button("3D brain", true);
  const showPlain = button("Plain chart", false);
  const select = (is3d) => {
    threeD.hidden = !is3d;
    plain.hidden = is3d;
    show3d.setAttribute("aria-pressed", String(is3d));
    showPlain.setAttribute("aria-pressed", String(!is3d));
  };
  show3d.addEventListener("click", () => { select(true); load(); });
  showPlain.addEventListener("click", () => select(false));

  let loading = false;
  async function load() {
    if (loading) return;
    loading = true;
    status.textContent = "Loading the 3D brain…";
    let viewer = null;
    try {
      const { createBrainViewer } = await import("/brain/viewer.js");
      if (!view.current()) return;
      viewer = await createBrainViewer(stage, { assetsBase: "/brain/assets/" });
      if (!view.current()) return viewer.dispose();
      const light = (rows) => viewer.highlight(rows.map(({ region_id, label, evidence_url, strength }) => ({ region_id, label, evidence_url, strength })));
      await light(groups.get(first));
      if (!view.current()) return viewer.dispose();
      picker.disabled = false;
      picker.addEventListener("change", () => {
        const rows = groups.get(picker.value) ?? items;
        light(rows);
        status.textContent = `${new Set(rows.map((r) => r.region_id)).size} regions lit.`;
      });
      view.onLeave(() => viewer.dispose());
      status.textContent = "Drag or use arrow keys to turn the brain. Each lit region is listed below with its evidence.";
    } catch (err) {
      console.warn("3D brain unavailable:", err);
      try { viewer?.dispose(); } catch { /* already broken */ }
      if (!view.current()) return;
      stage.parentElement.hidden = true;
      threeD.querySelector(".controls").hidden = true;
      status.textContent = "The 3D view is not available here. The plain chart shows the same information.";
      select(false);
      threeD.hidden = false; // keep the explanation visible next to the chart
      show3d.disabled = true;
    }
  }

  // Lazy: fetch three.js and assets only once the section is near the screen.
  const observer = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) { observer.disconnect(); load(); }
  }, { rootMargin: "100px" });
  observer.observe(stage);
  view.onLeave(() => observer.disconnect());

  return h("section", { class: "card" }, head,
    h("div", { class: "actions", role: "group", "aria-label": "Choose a view" }, show3d, showPlain),
    threeD, plain,
    h("h3", {}, "Lit regions and their evidence"),
    regionList(items));
}
