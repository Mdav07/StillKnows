// HTTP client for the contract in docs/CONTRACTS.md.
const KEY = "stillknows.token";
const SAMPLE = "stillknows.sample"; // set while this browser shows the scripted demo student
let memoryToken = null; // used when localStorage is blocked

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

let onUnauthorized = () => {};
export function setUnauthorizedHandler(fn) { onUnauthorized = fn; }

async function call(method, path, body) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check your connection and try again.");
  }
  let data = null;
  try { data = await response.json(); } catch { /* not JSON */ }
  if (!response.ok) {
    if (response.status === 401 && token) { clearToken(); onUnauthorized(); }
    const detail = typeof data?.detail === "string" ? data.detail : `Request failed (${response.status}).`;
    throw new ApiError(response.status, detail);
  }
  if (data === null) throw new ApiError(response.status, "The server sent an unreadable reply.");
  return data;
}

export const api = {
  createStudent: () => call("POST", "/api/students", { age_13_or_over: true }),
  deleteMe: () => call("DELETE", "/api/students/me"),
  next: () => call("GET", "/api/next"),
  attempt: (body) => call("POST", "/api/attempts", body),
  hint: (question_id) => call("POST", "/api/hint", { question_id }),
  dashboard: () => call("GET", "/api/dashboard"),
  config: () => call("GET", "/api/config"),
  simulation: () => call("GET", "/api/simulation/maya_dev"),
  whatif: (days, perDay) => call("GET", `/api/simulation/whatif?days=${days.join(",")}&per_day=${perDay}`),
  advance: (days) => call("POST", "/api/demo/advance", { days }),
};
