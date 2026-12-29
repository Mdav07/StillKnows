// The 3D backdrop: the average brain's fibre paths, lit in additive light with a bloom pass.
// Decorative. It is never a picture of the visitor's brain, and the page says so.
import * as THREE from "./brain/vendor/three.module.min.js";

const ASSETS = "./brain/assets/";

const FIBRE_VERT = `
attribute float along;
attribute float seed;
attribute float kind;
uniform float uTime;
uniform float uMemory;
uniform float uAlpha;
uniform vec3 uCool;
uniform vec3 uWarm;
varying vec3 vColor;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  float lit = smoothstep(uMemory - 0.04, uMemory + 0.04, seed);
  lit = 1.0 - lit;
  float head = fract(uTime * (0.10 + 0.12 * fract(seed * 7.13)) + seed * 13.7);
  float d = fract(head - along);
  float pulse = exp(-d * 16.0) * step(0.72, fract(seed * 31.7));
  vec3 base = mix(uCool, uWarm, kind);
  base = mix(base, vec3(1.0, 0.95, 0.86), step(0.93, fract(seed * 5.91)));
  vec3 alive = base * (0.62 + 0.38 * sin(along * 3.14159)) + vec3(1.0, 0.92, 0.78) * pulse * 3.0;
  vec3 gone = vec3(0.10, 0.13, 0.19); // cooled to ash
  // nearer paths are brighter, which gives the cloud its depth
  float depth = clamp(1.6 - (-mv.z - 380.0) / 300.0, 0.35, 1.35);
  vColor = mix(gone * 0.5, alive, lit) * uAlpha * depth;
  gl_Position = projectionMatrix * mv;
}`;
const FIBRE_FRAG = `
varying vec3 vColor;
void main() { gl_FragColor = vec4(vColor, 1.0); }`;

const SHELL_VERT = `
varying vec3 vN;
varying vec3 vV;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vN = normalMatrix * normal;
  vV = -mv.xyz;
  gl_Position = projectionMatrix * mv;
}`;
const SHELL_FRAG = `
uniform vec3 uTint;
uniform float uAlpha;
varying vec3 vN;
varying vec3 vV;
void main() {
  float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 3.2);
  gl_FragColor = vec4(uTint * f * uAlpha, 1.0);
}`;

const DUST_VERT = `
attribute float seed;
uniform float uTime;
uniform float uPixel;
varying float vA;
void main() {
  vec3 p = position;
  p.y += sin(uTime * 0.12 + seed * 20.0) * 14.0;
  p.x += cos(uTime * 0.09 + seed * 33.0) * 14.0;
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_PointSize = uPixel * (1.0 + 2.4 * seed) * 520.0 / -mv.z;
  vA = 0.10 + 0.35 * fract(seed * 9.0);
  gl_Position = projectionMatrix * mv;
}`;
const DUST_FRAG = `
varying float vA;
void main() {
  float d = length(gl_PointCoord - 0.5);
  if (d > 0.5) discard;
  gl_FragColor = vec4(vec3(0.85, 0.74, 0.58) * vA * smoothstep(0.5, 0.0, d), 1.0);
}`;

const QUAD_VERT = `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const BLUR_FRAG = `
uniform sampler2D tMap;
uniform vec2 uStep;
uniform float uThreshold;
varying vec2 vUv;
void main() {
  vec3 sum = texture2D(tMap, vUv).rgb * 0.227;
  sum += (texture2D(tMap, vUv + uStep * 1.385).rgb + texture2D(tMap, vUv - uStep * 1.385).rgb) * 0.316;
  sum += (texture2D(tMap, vUv + uStep * 3.231).rgb + texture2D(tMap, vUv - uStep * 3.231).rgb) * 0.070;
  gl_FragColor = vec4(max(sum - uThreshold, 0.0), 1.0);
}`;
const MIX_FRAG = `
uniform sampler2D tScene;
uniform sampler2D tNear;
uniform sampler2D tFar;
uniform float uTime;
uniform float uFade;
varying vec2 vUv;
void main() {
  vec3 c = texture2D(tScene, vUv).rgb + texture2D(tNear, vUv).rgb * 0.45 + texture2D(tFar, vUv).rgb * 0.7;
  c = 1.0 - exp(-c * 1.05); // soft highlight roll-off
  vec2 q = vUv - 0.5;
  c *= 1.0 - 0.55 * dot(q, q) * 1.6;
  c = vec3(0.051, 0.063, 0.078) + c * uFade;
  float grain = fract(sin(dot(gl_FragCoord.xy + fract(uTime) * 91.0, vec2(12.9898, 78.233))) * 43758.5453);
  gl_FragColor = vec4(c + (grain - 0.5) * 0.022, 1.0);
}`;

async function get(name, type) {
  const res = await fetch(ASSETS + name);
  if (!res.ok) throw new Error(`could not load ${name}`);
  return type === "json" ? res.json() : res.arrayBuffer();
}

function fibreGeometry(manifest, buffer) {
  const f = manifest.fibres;
  const q = new Int16Array(buffer, f.points.offset, f.points.length);
  const points = new Float32Array(q.length);
  for (let i = 0; i < q.length; i++) points[i] = q[i] * manifest.scale;
  const lengths = new Uint8Array(buffer, f.lengths.offset, f.lengths.length);
  const tract = new Uint8Array(buffer, f.tract.offset, f.tract.length);
  const n = points.length / 3;
  const along = new Float32Array(n), seed = new Float32Array(n), kind = new Float32Array(n);
  const index = new Uint32Array((n - lengths.length) * 2);
  const KIND = { association: 0, commissural: 0.55, projection: 1, cerebellum: 0.8 };
  let start = 0, k = 0;
  for (let p = 0; p < lengths.length; p++) {
    const len = lengths[p];
    const s = Math.abs(Math.sin((p + 1) * 12.9898) * 43758.5453) % 1;
    const c = KIND[manifest.tracts[tract[p]].category] ?? 0;
    for (let i = 0; i < len; i++) {
      const v = start + i;
      along[v] = i / Math.max(1, len - 1);
      seed[v] = s;
      kind[v] = c;
      if (i < len - 1) { index[k++] = v; index[k++] = v + 1; }
    }
    start += len;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(points, 3));
  g.setAttribute("along", new THREE.BufferAttribute(along, 1));
  g.setAttribute("seed", new THREE.BufferAttribute(seed, 1));
  g.setAttribute("kind", new THREE.BufferAttribute(kind, 1));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  return g;
}

function shellGeometries(manifest, buffer) {
  return manifest.meshes.filter((m) => m.kind === "cortex").map((m) => {
    const q = new Int16Array(buffer, m.positions.offset, m.positions.length);
    const positions = new Float32Array(q.length);
    for (let i = 0; i < q.length; i++) positions[i] = q[i] * manifest.scale;
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    g.setIndex(new THREE.BufferAttribute(new Uint16Array(buffer, m.indices.offset, m.indices.length), 1));
    g.computeVertexNormals();
    return g;
  });
}

const additive = { transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending };

/**
 * One shared stage behind the whole app.
 * set({ mode: "hero" | "compare" | "ambient", memory: [a, b], fade })
 */
function createStage() {
  const target = { mode: "ambient", memory: [1, 1], fade: 1 };
  const now = { split: 0, shift: 0, fade: 0, memory: [1, 1], x: 0, y: 0 };
  const pointer = { x: 0, y: 0 };
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  let kick = () => {};

  async function start() {
    const canvas = document.getElementById("cosmos");
    if (!canvas) return;
    const [manifest, surf, fib] = await Promise.all([
      get("manifest.json", "json"), get("surfaces.bin"), get("fibres.bin"),
    ]);
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" });
    renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    renderer.setClearColor(0x000000, 1);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(30, 1, 10, 4000);

    const fibres = fibreGeometry(manifest, fib);
    const shells = shellGeometries(manifest, surf);
    const centre = new THREE.Box3().setFromBufferAttribute(shells[0].getAttribute("position"));
    for (const g of shells) centre.union(new THREE.Box3().setFromBufferAttribute(g.getAttribute("position")));
    const mid = centre.getCenter(new THREE.Vector3());

    function brain(cool, warm) {
      const fibreMaterial = new THREE.ShaderMaterial({
        uniforms: {
          uTime: { value: 0 }, uMemory: { value: 1.05 }, uAlpha: { value: 0.06 },
          uCool: { value: new THREE.Vector3(...cool) }, uWarm: { value: new THREE.Vector3(...warm) },
        },
        vertexShader: FIBRE_VERT, fragmentShader: FIBRE_FRAG, ...additive,
      });
      const shellMaterial = new THREE.ShaderMaterial({
        uniforms: { uTint: { value: new THREE.Vector3(0.34, 0.40, 0.50) }, uAlpha: { value: 0.3 } },
        vertexShader: SHELL_VERT, fragmentShader: SHELL_FRAG, side: THREE.FrontSide, ...additive,
      });
      // data are MNI RAS (z up); shift to the centre, then turn upright
      const inner = new THREE.Group();
      inner.add(new THREE.LineSegments(fibres, fibreMaterial));
      for (const g of shells) inner.add(new THREE.Mesh(g, shellMaterial));
      inner.position.copy(mid).negate();
      const upright = new THREE.Group();
      upright.add(inner);
      upright.rotation.x = -Math.PI / 2;
      const spin = new THREE.Group();
      spin.add(upright);
      scene.add(spin);
      return { spin, fibreMaterial, shellMaterial };
    }
    // both brains share one warm light, so only the forecast differs
    const brains = [brain([1.0, 0.52, 0.14], [1.0, 0.78, 0.46]), brain([1.0, 0.52, 0.14], [1.0, 0.78, 0.46])];

    const count = 700;
    const dustPos = new Float32Array(count * 3), dustSeed = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      dustSeed[i] = Math.random();
      dustPos.set([(Math.random() - 0.5) * 1100, (Math.random() - 0.5) * 700, (Math.random() - 0.5) * 600], i * 3);
    }
    const dustGeometry = new THREE.BufferGeometry();
    dustGeometry.setAttribute("position", new THREE.BufferAttribute(dustPos, 3));
    dustGeometry.setAttribute("seed", new THREE.BufferAttribute(dustSeed, 1));
    const dustMaterial = new THREE.ShaderMaterial({
      uniforms: { uTime: { value: 0 }, uPixel: { value: 1 } },
      vertexShader: DUST_VERT, fragmentShader: DUST_FRAG, ...additive,
    });
    scene.add(new THREE.Points(dustGeometry, dustMaterial));

    // bloom: the scene, then two blurred copies at 1/4 and 1/8 size
    const rt = () => new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
    const main = rt(), a = rt(), b = rt(), c = rt(), d = rt();
    const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    const quadScene = new THREE.Scene();
    quadScene.add(quad);
    const blur = new THREE.ShaderMaterial({
      uniforms: { tMap: { value: null }, uStep: { value: new THREE.Vector2() }, uThreshold: { value: 0 } },
      vertexShader: QUAD_VERT, fragmentShader: BLUR_FRAG, depthTest: false,
    });
    const combine = new THREE.ShaderMaterial({
      uniforms: { tScene: { value: main.texture }, tNear: { value: b.texture }, tFar: { value: d.texture },
        uTime: { value: 0 }, uFade: { value: 0 } },
      vertexShader: QUAD_VERT, fragmentShader: MIX_FRAG, depthTest: false,
    });
    function pass(material, to) {
      quad.material = material;
      renderer.setRenderTarget(to);
      renderer.render(quadScene, flat);
    }
    function blurPass(from, to, x, y, threshold) {
      blur.uniforms.tMap.value = from.texture;
      blur.uniforms.uStep.value.set(x / to.width, y / to.height);
      blur.uniforms.uThreshold.value = threshold;
      pass(blur, to);
    }

    let width = 1, height = 1;
    function resize() {
      width = window.innerWidth;
      height = window.innerHeight;
      const ratio = Math.min(window.devicePixelRatio || 1, width < 700 ? 1.25 : 1.5);
      renderer.setPixelRatio(ratio);
      renderer.setSize(width, height, false);
      const w = Math.round(width * ratio), h = Math.round(height * ratio);
      main.setSize(w, h);
      a.setSize(w >> 2, h >> 2); b.setSize(w >> 2, h >> 2);
      c.setSize(w >> 3, h >> 3); d.setSize(w >> 3, h >> 3);
      dustMaterial.uniforms.uPixel.value = ratio;
      camera.aspect = width / height;
      kick();
    }

    let frame = 0, last = performance.now(), time = 0;
    function draw(stamp) {
      frame = 0;
      const dt = Math.min(0.05, (stamp - last) / 1000);
      last = stamp;
      const calm = still.matches;
      if (!calm) time += dt;
      const ease = calm ? 1 : 1 - Math.exp(-dt * 4.5);
      const wide = width / height > 1.05;
      const split = target.mode === "compare" ? 1 : 0;
      const shift = target.mode === "hero" && wide ? 1 : 0;
      now.split += (split - now.split) * ease;
      now.shift += (shift - now.shift) * ease;
      now.fade += (target.fade - now.fade) * ease;
      now.x += (pointer.x - now.x) * ease;
      now.y += (pointer.y - now.y) * ease;
      for (let i = 0; i < 2; i++) now.memory[i] += (target.memory[i] - now.memory[i]) * ease;

      // far enough to fit one brain, or two side by side (stacked on tall screens)
      const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      const fit = (w, h) => Math.max(h / 2 / half, w / 2 / half / camera.aspect);
      const one = target.mode === "hero" && !wide ? fit(190, 420) : fit(230, 215);
      const two = wide ? fit(480, 400) : fit(300, 590);
      const distance = one + (two - one) * now.split;
      camera.position.set(now.x * 40, -now.y * 26, distance);
      camera.lookAt(0, 0, 0);
      // slide the picture right of the headline on wide screens, down on tall ones
      const dx = -width * 0.21 * now.shift - (wide ? 0 : width * 0.17 * now.split);
      // (and up, clear of the captions, when comparing)
      const dy = target.mode === "hero" && !wide ? height * 0.2 : wide ? height * 0.13 * now.split : 0;
      camera.setViewOffset(width, height, dx, dy, width, height);

      brains.forEach((br, i) => {
        const side = i === 0 ? -1 : 1;
        br.spin.position.set(wide ? side * 118 * now.split : 0, wide ? 0 : -side * 120 * now.split, 0);
        br.spin.rotation.y = Math.PI / 2 - 0.55 + Math.sin(time * 0.16 + i) * 0.55 + now.x * 0.25;
        br.spin.rotation.x = 0.06 + now.y * 0.1;
        br.fibreMaterial.uniforms.uTime.value = time + i * 3;
        br.fibreMaterial.uniforms.uMemory.value = now.memory[i] * 1.1 - 0.05;
        const show = i === 0 ? 1 : now.split;
        br.fibreMaterial.uniforms.uAlpha.value = (0.062 - 0.004 * now.split) * show;
        br.shellMaterial.uniforms.uAlpha.value = 0.34 * show;
        br.spin.visible = show > 0.01;
      });
      dustMaterial.uniforms.uTime.value = time;

      renderer.setRenderTarget(main);
      renderer.render(scene, camera);
      blurPass(main, a, 1.5, 0, 0.22);
      blurPass(a, b, 0, 1.5, 0);
      blurPass(b, c, 2, 0, 0);
      blurPass(c, d, 0, 2, 0);
      combine.uniforms.uTime.value = calm ? 0 : time;
      combine.uniforms.uFade.value = now.fade;
      pass(combine, null);

      // a fully hidden backdrop needs no more frames
      if (!calm && !document.hidden && (target.fade > 0 || now.fade > 0.01)) kick();
    }
    kick = () => { if (!frame) frame = requestAnimationFrame(draw); };

    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", (e) => {
      if (still.matches) return;
      pointer.x = e.clientX / width - 0.5;
      pointer.y = e.clientY / height - 0.5;
    }, { passive: true });
    document.addEventListener("visibilitychange", () => { last = performance.now(); kick(); });
    still.addEventListener("change", () => kick());
    canvas.addEventListener("webglcontextlost", () => document.body.classList.add("no-3d"));
    resize();
  }

  // Without WebGL the page keeps its CSS background and everything still works.
  start().catch((err) => {
    console.warn("3D backdrop unavailable:", err);
    document.body.classList.add("no-3d");
  });

  return {
    set(next) {
      Object.assign(target, next);
      kick();
    },
  };
}

export const stage = createStage();
