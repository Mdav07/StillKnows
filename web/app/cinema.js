// Two average brains side by side for the landing comparison: the fibre paths dim as recall falls.
// Illustrative. It is never a picture of the visitor's brain, and the page says so.
let THREE = null; // three.js and the brain data load only when the comparison is near

const ASSETS = "/brain/assets/";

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
  base = mix(base, vec3(0.86, 0.95, 1.0), step(0.93, fract(seed * 5.91)));
  vec3 alive = base * (0.62 + 0.38 * sin(along * 3.14159)) + vec3(0.75, 0.9, 1.0) * pulse * 0.9;
  vec3 gone = vec3(0.13, 0.10, 0.085);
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
varying vec2 vUv;
void main() {
  vec3 c = texture2D(tScene, vUv).rgb + texture2D(tNear, vUv).rgb * 0.12 + texture2D(tFar, vUv).rgb * 0.12;
  c = 1.0 - exp(-c * 1.25); // soft highlight roll-off
  gl_FragColor = vec4(vec3(0.055, 0.075, 0.071) + c, 1.0);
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

/** set({ mode: "compare" | anything else, memory: [a, b] }). It draws only in "compare". */
function createStage() {
  const target = { mode: "off", memory: [1, 1] };
  const memory = [1, 1];
  const canvas = document.createElement("canvas");
  canvas.className = "brains";
  canvas.setAttribute("aria-hidden", "true");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  const showing = () => target.mode === "compare" && canvas.isConnected && !document.hidden;
  let kick = () => {};
  let started = false;

  async function start() {
    THREE = await import("/brain/vendor/three.module.min.js");
    const additive = { transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending };
    // first, so a browser without WebGL never downloads the brain
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "default" });
    const [manifest, surf, fib] = await Promise.all([
      get("manifest.json", "json"), get("surfaces.bin"), get("fibres.bin"),
    ]);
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
        uniforms: { uTint: { value: new THREE.Vector3(0.42, 0.50, 0.47) }, uAlpha: { value: 0.3 } },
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
    // one colour scheme for both, so the only difference is what is remembered
    const brains = [0, 1].map(() => brain([0.36, 0.72, 0.60], [0.88, 0.80, 0.62]));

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
      uniforms: { tScene: { value: main.texture }, tNear: { value: b.texture }, tFar: { value: d.texture } },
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
      if (!canvas.clientWidth || !canvas.clientHeight) return; // off the page
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      const ratio = Math.min(window.devicePixelRatio || 1, width < 700 ? 1.25 : 1.5);
      renderer.setPixelRatio(ratio);
      renderer.setSize(width, height, false);
      const w = Math.round(width * ratio), h = Math.round(height * ratio);
      main.setSize(w, h);
      a.setSize(w >> 2, h >> 2); b.setSize(w >> 2, h >> 2);
      c.setSize(w >> 3, h >> 3); d.setSize(w >> 3, h >> 3);
      camera.aspect = width / height;
      kick();
    }

    let frame = 0, last = performance.now(), time = 0, lost = false;
    function draw(stamp) {
      frame = 0;
      const dt = Math.min(0.05, (stamp - last) / 1000);
      last = stamp;
      const calm = still.matches;
      if (!calm) time += dt;
      const wide = width / height > 1.05;
      const ease = calm ? 1 : 1 - Math.exp(-dt * 6);

      // far enough to fit both: side by side, or stacked beside the captions on tall screens
      const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      const fit = (w, h) => Math.max(h / 2 / half, w / 2 / half / camera.aspect);
      camera.position.set(0, 0, wide ? fit(480, 400) : fit(350, 590));
      camera.lookAt(0, 0, 0);
      camera.setViewOffset(width, height, wide ? 0 : -width * 0.21, height * (wide ? 0.13 : 0.035), width, height);

      brains.forEach((br, i) => {
        const side = i === 0 ? -1 : 1;
        memory[i] += (target.memory[i] - memory[i]) * ease;
        br.spin.position.set(wide ? side * 118 : 0, wide ? 0 : -side * 120, 0);
        br.spin.rotation.y = Math.PI / 2 - 0.55 + Math.sin(time * 0.16) * 0.3;
        br.spin.rotation.x = 0.06;
        br.fibreMaterial.uniforms.uTime.value = time + i * 3;
        br.fibreMaterial.uniforms.uMemory.value = memory[i] * 1.1 - 0.05;
        br.fibreMaterial.uniforms.uAlpha.value = 0.062;
        br.shellMaterial.uniforms.uAlpha.value = 0.4;
      });

      renderer.setRenderTarget(main);
      renderer.render(scene, camera);
      blurPass(main, a, 1.5, 0, 0.22);
      blurPass(a, b, 0, 1.5, 0);
      blurPass(b, c, 2, 0, 0);
      blurPass(c, d, 0, 2, 0);
      pass(combine, null);

      if (!calm) kick();
    }
    kick = () => { if (!frame && !lost && showing()) frame = requestAnimationFrame(draw); };

    new ResizeObserver(resize).observe(canvas); // also fires when the canvas joins the page
    document.addEventListener("visibilitychange", () => { last = performance.now(); kick(); });
    still.addEventListener("change", () => kick());
    canvas.addEventListener("webglcontextlost", () => { lost = true; document.body.classList.add("no-3d"); });
    // three.js restores its own state first
    canvas.addEventListener("webglcontextrestored", () => {
      lost = false;
      document.body.classList.remove("no-3d");
      resize();
    });
    resize();
  }

  return {
    canvas,
    set(next) {
      Object.assign(target, next);
      if (target.mode === "compare" && !started) {
        started = true;
        // Without WebGL the panel stays plain and the numbers still tell the story.
        start().catch((err) => {
          console.warn("3D brains unavailable:", err);
          document.body.classList.add("no-3d");
        });
      }
      kick();
    },
  };
}

export const stage = createStage();
