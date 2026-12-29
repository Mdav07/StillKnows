// The brain at the centre of a page: one large 3D view beside the page's content.
// The viewer is made once and moved from page to page, so its data loads only once.
import { stage } from "./cinema.js";
import { h } from "./dom.js";

const host = h("div", { class: "viewer-stage" });
let viewer = null;
let loading = null;
let wanted = { items: [], level: 1 };

function load() {
  loading ??= (async () => {
    const { createBrainViewer } = await import("./brain/viewer.js");
    viewer = await createBrainViewer(host, { assetsBase: "./brain/assets/" });
    await viewer.highlight(wanted.items, wanted.level);
    return viewer;
  })();
  return loading;
}

/**
 * brainLayout(view, panel, { caption }) -> { node, light(items, level, text), labels(on) }
 * `level` (0..1) is how brightly the brain glows: a forecast, never a measurement.
 */
export function brainLayout(view, panel, { caption = "" } = {}) {
  stage.set({ mode: "ambient", fade: 0, memory: [1, 1] });
  const note = h("p", { class: "brain-caption", role: "status" }, caption);
  const column = h("div", { class: "brain-column" },
    h("div", { class: "viewer" }, host),
    note);
  const node = h("div", { class: "brain-layout" }, column, h("div", { class: "brain-panel" }, panel));

  load().then((v) => {
    if (view.current()) v.spin(true);
  }).catch((err) => {
    console.warn("3D brain unavailable:", err);
    column.replaceChildren(h("p", { class: "note" }, "The 3D brain is not available on this device. Everything else works."));
  });
  view.onLeave(() => viewer?.spin(false));

  return {
    node,
    light(items = [], level = 1, text) {
      wanted = {
        items: items.map(({ region_id, label, evidence_url, strength }) => ({ region_id, label, evidence_url, strength })),
        level,
      };
      viewer?.highlight(wanted.items, level);
      if (text !== undefined) note.textContent = text;
    },
    labels(on) { host.classList.toggle("show-labels", on); },
  };
}
