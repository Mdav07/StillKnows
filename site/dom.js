// DOM helpers. Strings always become text nodes, never HTML.
const SVG = "http://www.w3.org/2000/svg";

function build(node, attrs, children) {
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  node.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false)
    .map((c) => (c instanceof Node ? c : String(c))));
  return node;
}

export const h = (tag, attrs, ...children) => build(document.createElement(tag), attrs, children);
export const s = (tag, attrs, ...children) => build(document.createElementNS(SVG, tag), attrs, children);

export function announce(text) {
  const el = document.getElementById("status");
  el.textContent = "";
  setTimeout(() => { el.textContent = text; }, 50);
}

export const tile = (label, value) => h("div", { class: "tile" }, h("dt", {}, label), h("dd", {}, value));

/** Only http(s) links from the server are made clickable. */
export function safeLink(url, text, label) {
  let parsed;
  try { parsed = new URL(url); } catch { parsed = null; }
  if (!parsed || !["http:", "https:"].includes(parsed.protocol)) {
    return h("span", { class: "muted" }, "no evidence link");
  }
  return h("a", { href: parsed.href, target: "_blank", rel: "noopener noreferrer", "aria-label": label }, text);
}

export function percent(x) {
  const p = Math.min(1, Math.max(0, x)) * 100;
  return p > 0 && p < 0.5 ? "under 1%" : `${Math.round(p)}%`;
}

export function days(d) {
  if (d === null || d === undefined || !Number.isFinite(d)) return "unknown";
  if (d < 1) return "less than a day";
  const n = d < 10 ? Math.round(d * 10) / 10 : Math.round(d);
  return n === 1 ? "1 day" : `${n} days`;
}
