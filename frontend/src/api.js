// Small fetch wrapper for the SiteLog API. The token is kept in localStorage.
const BASE = import.meta.env.VITE_API_BASE || "/api";
const TOKEN_KEY = "sitelog_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY));

export class ApiError extends Error {
  constructor(status, data) {
    super(typeof data === "object" && data?.detail ? data.detail : `Request failed (${status})`);
    this.status = status;
    this.data = data;
  }
}

export async function api(path, { method = "GET", body, params } = {}) {
  const url = new URL(BASE + path, window.location.origin);
  Object.entries(params || {}).forEach(([k, v]) => v !== undefined && v !== "" && url.searchParams.set(k, v));
  const headers = { Accept: "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Token ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const res = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (res.status === 401) {
    setToken(null);
    window.dispatchEvent(new Event("sitelog:logout"));
  }
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

// DRF list endpoints are paginated; this follows `next` links to get everything (small datasets only).
export async function apiAll(path, params) {
  let page = await api(path, { params });
  if (!page || !("results" in page)) return page;
  const out = [...page.results];
  while (page.next) {
    const next = new URL(page.next);
    page = await api(next.pathname.replace(/^\/api/, "") + next.search);
    out.push(...page.results);
  }
  return out;
}

export async function login(username, password) {
  const data = await api("/auth/token/", { method: "POST", body: { username, password } });
  setToken(data.token);
  return data.token;
}

export async function signup(fields) {
  const data = await api("/auth/signup/", { method: "POST", body: fields });
  setToken(data.token);
  return data.token;
}
