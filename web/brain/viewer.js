// StillKnows brain viewer. An average brain from group data, never the student's.
// Data and licences: assets/ATTRIBUTION.txt. Built by scripts/viewer/build_assets.py.
import * as THREE from "./vendor/three.module.min.js";

const CAPTION = "Average brain from many people’s scans. This is not your brain.";
const NO_SHELL = "Cerebellum and brainstem fibres are shown without an outline.";

const TRACT_COLOURS = {
  association: [0.95, 0.56, 0.18],
  commissural: [0.98, 0.72, 0.40],
  projection: [0.86, 0.42, 0.14],
  cerebellum: [0.78, 0.50, 0.28],
};
const STRENGTH = { strong: 1.0, mixed: 0.8, contested: 0.62 };

const FIBRE_VERT = `
attribute vec3 color;
attribute vec3 tangent3;
varying vec3 vColor;
void main() {
  vec3 t = normalize(normalMatrix * tangent3);
  vec3 l = normalize(vec3(0.3, 0.6, 0.75));
  float s = sqrt(max(0.0, 1.0 - pow(dot(t, l), 2.0)));
  vColor = color * (0.55 + 0.45 * s) + vec3(0.30) * pow(s, 24.0);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;
const FIBRE_FRAG = `
uniform float opacity;
varying vec3 vColor;
void main() { gl_FragColor = vec4(vColor, opacity); }`;

const GLASS_VERT = `
varying vec3 vN;
varying vec3 vV;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vN = normalMatrix * normal;
  vV = -mv.xyz;
  gl_Position = projectionMatrix * mv;
}`;
const GLASS_FRAG = `
uniform vec3 tint;
uniform float base;
uniform float rim;
uniform float power;
varying vec3 vN;
varying vec3 vV;
void main() {
  float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), power);
  gl_FragColor = vec4(tint + vec3(0.10) * f, base + rim * f);
}`;

function glass(tint, base, rim, power, extra = {}) {
  return new THREE.ShaderMaterial({
    uniforms: {
      tint: { value: new THREE.Color().setRGB(...tint) },
      base: { value: base }, rim: { value: rim }, power: { value: power },
    },
    vertexShader: GLASS_VERT, fragmentShader: GLASS_FRAG,
    transparent: true, depthWrite: false, side: THREE.DoubleSide, ...extra,
  });
}

async function get(url, type) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Brain viewer: could not load ${url} (${res.status})`);
  return type === "json" ? res.json() : res.arrayBuffer();
}

function view(Type, buffer, ref) {
  return new Type(buffer, ref.offset, ref.length);
}

function positionsOf(buffer, ref, scale) {
  const q = view(Int16Array, buffer, ref);
  const out = new Float32Array(q.length);
  for (let i = 0; i < q.length; i++) out[i] = q[i] * scale;
  return out;
}

function meshGeometry(positions, indices) {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  g.setIndex(new THREE.BufferAttribute(indices, 1));
  g.computeVertexNormals();
  return g;
}

// Line segments for all streamlines, with a fixed pseudo-random shade per path.
function fibreGeometry(manifest, buffer) {
  const f = manifest.fibres;
  const points = positionsOf(buffer, f.points, manifest.scale);
  const lengths = view(Uint8Array, buffer, f.lengths);
  const tract = view(Uint8Array, buffer, f.tract);
  const nPoints = points.length / 3;
  const colour = new Float32Array(nPoints * 3);
  const tangent = new Float32Array(nPoints * 3);
  const index = new Uint32Array((nPoints - lengths.length) * 2);
  let start = 0, k = 0;
  for (let p = 0; p < lengths.length; p++) {
    const n = lengths[p];
    const h = Math.abs(Math.sin((p + 1) * 12.9898) * 43758.5453) % 1;
    let c = TRACT_COLOURS[manifest.tracts[tract[p]].category] || TRACT_COLOURS.association;
    if (h > 0.94) c = [1.0, 0.94, 0.84];
    const shade = 0.85 + 0.3 * ((h * 7.31) % 1);
    for (let i = 0; i < n; i++) {
      const v = start + i;
      const a = 3 * (start + Math.max(0, i - 1));
      const b = 3 * (start + Math.min(n - 1, i + 1));
      const dx = points[b] - points[a], dy = points[b + 1] - points[a + 1], dz = points[b + 2] - points[a + 2];
      const len = Math.hypot(dx, dy, dz) || 1;
      tangent.set([dx / len, dy / len, dz / len], 3 * v);
      colour.set([c[0] * shade, c[1] * shade, c[2] * shade], 3 * v);
      if (i < n - 1) { index[k++] = v; index[k++] = v + 1; }
    }
    start += n;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(points, 3));
  g.setAttribute("color", new THREE.BufferAttribute(colour, 3));
  g.setAttribute("tangent3", new THREE.BufferAttribute(tangent, 3));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  return g;
}

function el(tag, style, text) {
  const node = document.createElement(tag);
  if (style) node.style.cssText = style;
  if (text) node.textContent = text;
  return node;
}

function webLink(url) {
  try {
    const u = new URL(url, location.href);
    return u.protocol === "http:" || u.protocol === "https:" ? u.href : null;
  } catch {
    return null;
  }
}

export async function createBrainViewer(container, { assetsBase = "/brain/assets/" } = {}) {
  const base = assetsBase.endsWith("/") ? assetsBase : assetsBase + "/";
  const [manifest, surfBuf, fibreBuf] = await Promise.all([
    get(base + "manifest.json", "json"),
    get(base + "surfaces.bin"),
    get(base + "fibres.bin"),
  ]);

  // Throws if WebGL is unavailable; nothing has been added to the page yet.
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace; // colours are written as displayed
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(new THREE.Color().setRGB(0.051, 0.063, 0.078));
  renderer.autoClear = false;

  const root = el("div", "position:relative;width:100%;height:100%;min-height:240px;overflow:hidden;" +
    "background:#0d1014;color:#ece7dc;font:13px/1.35 \"Atkinson Hyperlegible Next\",system-ui,sans-serif;");
  const canvas = renderer.domElement;
  canvas.style.cssText = "display:block;position:absolute;inset:0;width:100%;height:100%;touch-action:none;cursor:grab;";
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label",
    "3D average human brain, not yours. Arrow keys rotate, plus and minus zoom, 0 resets the view.");
  const labelLayer = el("div", "position:absolute;inset:0;pointer-events:none;");
  labelLayer.setAttribute("data-brain-labels", ""); // lets a page hide the labels with CSS
  const notice = el("div", "position:absolute;left:0;right:0;bottom:0;padding:8px 12px;" +
    "background:rgba(13,16,20,0.82);pointer-events:auto;");
  notice.setAttribute("data-brain-notice", "");
  notice.append(el("strong", "display:block;font-size:13px;", CAPTION));
  const small = el("span", "font-size:11px;color:#a8a79e;", `${NO_SHELL} Arrows rotate, +/− zoom, 0 resets. `);
  const credit = el("a", "color:#a8a79e;", "Data: HCP1065 (CC BY-SA 4.0), ENIGMA Toolbox");
  credit.href = base + "ATTRIBUTION.txt";
  credit.target = "_blank";
  credit.rel = "noopener";
  small.append(credit);
  notice.append(small);
  root.append(canvas, labelLayer, notice);
  container.append(root);

  // Data are MNI RAS (z up); three.js is y up.
  const glassScene = new THREE.Scene();
  const litScene = new THREE.Scene();
  const brain = new THREE.Group();
  const lit = new THREE.Group();
  brain.rotation.x = lit.rotation.x = -Math.PI / 2;
  glassScene.add(brain);
  litScene.add(lit);

  const fibreMaterial = new THREE.ShaderMaterial({
    uniforms: { opacity: { value: 0.085 } },
    vertexShader: FIBRE_VERT, fragmentShader: FIBRE_FRAG,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
  const fibres = new THREE.LineSegments(fibreGeometry(manifest, fibreBuf), fibreMaterial);
  fibres.renderOrder = 1;
  brain.add(fibres);

  const cortexMaterial = glass([0.52, 0.58, 0.68], 0.010, 0.22, 2.6);
  const deepMaterial = glass([0.50, 0.54, 0.62], 0.0, 0.08, 2.0);
  const meshes = manifest.meshes.map((m) => {
    const positions = positionsOf(surfBuf, m.positions, manifest.scale);
    const indices = view(Uint16Array, surfBuf, m.indices);
    const mesh = new THREE.Mesh(meshGeometry(positions, indices),
      m.kind === "cortex" ? cortexMaterial : deepMaterial);
    mesh.renderOrder = 2;
    brain.add(mesh);
    return { positions, indices, region: view(Uint8Array, surfBuf, m.region) };
  });
  const regionIndex = new Map(manifest.regions.map((r, i) => [r.id, i]));

  brain.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(brain);
  const centre = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  const camera = new THREE.PerspectiveCamera(28, 1, 10, 3000);

  let azimuth = 0, elevation = 0.08, zoom = 1; // azimuth 0 = seen from the left
  let frame = 0, disposed = false;
  let labels = [];

  function placeCamera() {
    const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const distance = Math.max(size.y / 2 / half, size.z / 2 / half / camera.aspect) * 1.22 / zoom + size.x / 2;
    camera.position.set(
      -Math.cos(elevation) * Math.cos(azimuth),
      Math.sin(elevation),
      Math.cos(elevation) * Math.sin(azimuth),
    ).multiplyScalar(distance).add(centre);
    camera.lookAt(centre);
    camera.updateMatrixWorld();
  }

  function placeLabels() {
    const w = root.clientWidth, h = root.clientHeight;
    const floor = h - notice.offsetHeight;
    const placed = [];
    const items = labels.map((l) => {
      const p = l.anchor.clone().applyMatrix4(lit.matrixWorld).project(camera);
      return { l, x: (p.x + 1) / 2 * w, y: (1 - p.y) / 2 * h };
    }).sort((a, b) => a.y - b.y);
    for (const it of items) {
      const bw = it.l.node.offsetWidth, bh = it.l.node.offsetHeight;
      const x = Math.min(Math.max(it.x - bw / 2, 4), Math.max(4, w - bw - 4));
      let y = Math.min(Math.max(it.y - bh / 2, 4), floor - bh - 4);
      const clash = () => placed.find((o) => x < o.x + o.w && x + bw > o.x && y < o.y + o.h && y + bh > o.y);
      for (let other = clash(); other; other = clash()) y = other.y + other.h + 2;
      // ran off the bottom: search upwards instead
      if (y + bh > floor) {
        y = floor - bh - 4;
        for (let other = clash(); other && y > 4; other = clash()) y = other.y - bh - 2;
      }
      placed.push({ x, y, w: bw, h: bh });
      it.l.node.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
    }
  }

  function draw() {
    frame = 0;
    if (disposed) return;
    placeCamera();
    renderer.clear();
    renderer.render(glassScene, camera);
    renderer.clearDepth(); // highlighted regions show through the glass
    renderer.render(litScene, camera);
    placeLabels();
  }
  const redraw = () => { if (!frame && !disposed) frame = requestAnimationFrame(draw); };

  function resize() {
    const w = root.clientWidth || 1, h = root.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    redraw();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(root);

  function turn(dAzimuth, dElevation) {
    azimuth = (azimuth + dAzimuth) % (2 * Math.PI);
    elevation = Math.min(1.5, Math.max(-1.5, elevation + dElevation));
    redraw();
  }
  function scaleZoom(factor) {
    zoom = Math.min(3, Math.max(0.6, zoom * factor));
    redraw();
  }

  const events = new AbortController();
  const on = (target, type, fn, opts) => target.addEventListener(type, fn, { signal: events.signal, ...opts });
  const STEP = Math.PI / 18;
  const KEYS = {
    ArrowLeft: () => turn(-STEP, 0), ArrowRight: () => turn(STEP, 0),
    ArrowUp: () => turn(0, STEP), ArrowDown: () => turn(0, -STEP),
    "+": () => scaleZoom(1.15), "=": () => scaleZoom(1.15), "-": () => scaleZoom(1 / 1.15),
    "0": reset, Home: reset,
  };
  function reset() { azimuth = 0; elevation = 0.08; zoom = 1; redraw(); }
  on(canvas, "keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || !KEYS[e.key]) return;
    e.preventDefault();
    KEYS[e.key]();
  });
  on(canvas, "focus", () => { canvas.style.outline = "2px solid #ffb347"; canvas.style.outlineOffset = "-2px"; });
  on(canvas, "blur", () => { canvas.style.outline = "none"; });
  let drag = null;
  on(canvas, "pointerdown", (e) => {
    drag = { x: e.clientX, y: e.clientY };
    canvas.setPointerCapture(e.pointerId);
  });
  on(canvas, "pointermove", (e) => {
    if (!drag) return;
    turn((e.clientX - drag.x) * 0.008, (e.clientY - drag.y) * 0.008);
    drag = { x: e.clientX, y: e.clientY };
  });
  on(canvas, "pointerup", () => { drag = null; });
  on(canvas, "pointercancel", () => { drag = null; });
  // Zoom with the wheel only once focused, so page scrolling is not captured.
  on(canvas, "wheel", (e) => {
    if (document.activeElement !== canvas) return;
    e.preventDefault();
    scaleZoom(Math.exp(-e.deltaY * 0.001));
  }, { passive: false });

  function clearHighlights() {
    for (const mesh of [...lit.children]) {
      mesh.geometry.dispose();
      mesh.material.dispose();
      lit.remove(mesh);
    }
    labelLayer.replaceChildren();
    labels = [];
  }

  function regionGeometry(index) {
    const src = meshes.find((m) => m.region.includes(index));
    const remap = new Map();
    const positions = [], indices = [];
    const idx = src.indices;
    for (let f = 0; f < idx.length; f += 3) {
      const tri = [idx[f], idx[f + 1], idx[f + 2]];
      if (tri.filter((v) => src.region[v] === index).length < 2) continue;
      for (const v of tri) {
        if (!remap.has(v)) {
          remap.set(v, remap.size);
          positions.push(src.positions[3 * v], src.positions[3 * v + 1], src.positions[3 * v + 2]);
        }
        indices.push(remap.get(v));
      }
    }
    return meshGeometry(new Float32Array(positions), new Uint16Array(indices));
  }

  function labelNode(entries) {
    const node = el("div", "position:absolute;left:0;top:0;max-width:240px;padding:2px 7px;border-radius:5px;" +
      "background:rgba(13,16,20,0.85);pointer-events:auto;white-space:nowrap;text-shadow:0 1px 2px #000;");
    entries.forEach((entry, i) => {
      const href = webLink(entry.evidence_url);
      const text = i === 0 ? String(entry.label || entry.region_id) : `[${i + 1}]`;
      const part = el(href ? "a" : "span", "color:#fff;font-weight:600;margin-right:4px;", text);
      if (href) {
        part.href = href;
        part.target = "_blank";
        part.rel = "noopener noreferrer";
      }
      const strength = entry.strength ? `${entry.strength} evidence` : "evidence strength not stated";
      part.title = strength;
      part.setAttribute("aria-label", `${entry.label || entry.region_id}, ${strength}`);
      node.append(part);
      if (i === 0 && entry.strength) {
        node.append(el("span", "font-size:11px;color:#ffcf8a;margin-right:4px;", entry.strength));
      }
    });
    return node;
  }

  // level (0..1) dims the lit regions and fibres, for showing a forecast.
  function highlight(items = [], level = 1) {
    if (disposed) return;
    const glow = Math.min(1, Math.max(0, level));
    const tint = [0.42 + 0.54 * glow, 0.44 + 0.48 * glow, 0.50 + 0.34 * glow]; // ash to warm white
    clearHighlights();
    const byRegion = new Map();
    for (const item of items || []) {
      const i = regionIndex.get(item && item.region_id);
      if (i === undefined) continue; // regions not in the assets are ignored
      const list = byRegion.get(i) || [];
      if (!list.some((e) => e.evidence_url === item.evidence_url)) list.push(item);
      byRegion.set(i, list);
    }
    for (const [i, entries] of byRegion) {
      const weight = Math.max(...entries.map((e) => STRENGTH[e.strength] || STRENGTH.contested));
      const mesh = new THREE.Mesh(regionGeometry(i), glass(tint, 0.10 * weight * (0.35 + 0.65 * glow), 0.30 * weight * (0.35 + 0.65 * glow), 1.8,
        { depthWrite: true }));
      lit.add(mesh);
      const node = labelNode(entries);
      labelLayer.append(node);
      labels.push({ node, anchor: new THREE.Vector3(...manifest.regions[i].anchor) });
    }
    fibreMaterial.uniforms.opacity.value = (byRegion.size ? 0.06 : 0.085) * (0.14 + 0.86 * glow);
    redraw();
  }

  // Slow turning while idle; off for people who ask for less motion.
  let turning = 0;
  function spin(on) {
    cancelAnimationFrame(turning);
    turning = 0;
    if (!on || disposed || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let last = performance.now();
    const step = (now) => {
      if (!drag && document.activeElement !== canvas) turn(Math.min(50, now - last) * 0.00012, 0);
      last = now;
      turning = requestAnimationFrame(step);
    };
    turning = requestAnimationFrame(step);
  }

  function dispose() {
    if (disposed) return;
    cancelAnimationFrame(turning);
    disposed = true;
    cancelAnimationFrame(frame);
    observer.disconnect();
    events.abort();
    clearHighlights();
    fibres.geometry.dispose();
    for (const mesh of brain.children) if (mesh.isMesh) mesh.geometry.dispose();
    for (const m of [fibreMaterial, cortexMaterial, deepMaterial]) m.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
    root.remove();
  }

  resize();
  return { highlight, dispose, spin };
}
