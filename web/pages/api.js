// Stand-in for /api.js in the hosted copy (GitHub Pages), which has no server.
// It serves one recorded session of the scripted sample student. Built by scripts/build_pages.py.
const KEY = "stillknows.token";
const SAMPLE = "stillknows.sample";
let memoryToken = null;

export function getToken() {
  try { return localStorage.getItem(KEY) || memoryToken; } catch { return memoryToken; }
}
export function setToken(token) {
  memoryToken = token;
  try { localStorage.setItem(KEY, token); } catch { /* keep in memory only */ }
}
export function isSample() {
  try { return localStorage.getItem(SAMPLE) === "1"; } catch { return false; }
}
export function markSample() {
  try { localStorage.setItem(SAMPLE, "1"); } catch { /* banner is lost on reload */ }
}
export function clearToken() {
  memoryToken = null;
  try { localStorage.removeItem(SAMPLE); } catch { /* nothing stored */ }
  try { localStorage.removeItem(KEY); } catch { /* nothing stored */ }
}

export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
export function setUnauthorizedHandler() {}

async function recorded(name) {
  try {
    const response = await fetch(`./recorded/${name}.json`);
    if (!response.ok) throw new Error();
    return await response.json();
  } catch {
    throw new ApiError(0, "Could not load the recorded sample. Check your connection and try again.");
  }
}
const local = () => Promise.reject(new ApiError(501,
  "This hosted copy shows a recorded sample only. To use this part, run the app on your own computer: see the README on GitHub."));

export const api = {
  config: async () => ({ demo: true, hosted: true }),
  createStudent: async () => ({ token: "hosted-sample" }),
  deleteMe: async () => ({ deleted: true }),
  dashboard: () => recorded("dashboard"),
  simulation: () => recorded("maya_dev"),
  next: local,
  attempt: local,
  hint: local,
  whatif: local,
  advance: local,
};
