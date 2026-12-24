const DEFAULT_BASE_URL = "http://127.0.0.1:8000";
const TOKEN_KEY = "pawtrack_access_token";

// Si VITE_API_BASE_URL está definida (incluso como cadena vacía) se respeta:
// "" hace que las peticiones sean relativas al MISMO origen, que es el modo en
// el que el backend sirve el frontend (un solo host, sin CORS). Solo cuando la
// variable NO está definida usamos el default de desarrollo (frontend en :5173
// y backend en :8000 como orígenes separados).
const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL;
export const API_BASE_URL = (configuredBaseUrl ?? DEFAULT_BASE_URL).replace(/\/$/, "");
export const AUTH_TOKEN_CLEARED_EVENT = "pawtrack:auth-token-cleared";

export class ApiError extends Error {
  constructor(message, status = 0, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

export function getToken() {
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  window.localStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new CustomEvent(AUTH_TOKEN_CLEARED_EVENT));
}

/** True for a session token more than a day old, or from before tokens carried their date. */
export function tokenNeedsRenewal(token, now = Date.now()) {
  try {
    const part = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return now / 1000 - (JSON.parse(window.atob(part)).iat ?? 0) > 86400;
  } catch { return false; }
}

export function hasToken() {
  return Boolean(getToken());
}

function extractMessage(payload, fallback) {
  if (typeof payload?.detail === "string") {
    return payload.detail;
  }

  if (Array.isArray(payload?.detail)) {
    return payload.detail.map((item) => item.msg).filter(Boolean).join(" ") || fallback;
  }

  if (typeof payload?.message === "string") {
    return payload.message;
  }

  return fallback;
}

async function request(path, options = {}) {
  const { auth = false, body, headers: customHeaders, ...fetchOptions } = options;
  const headers = new Headers(customHeaders || {});
  const token = getToken();

  if (auth && token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  if (body && !(body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...fetchOptions,
      body,
      headers,
    });
  } catch {
    throw new ApiError("No se pudo conectar con PawTrack. Revisa tu conexión e intenta otra vez.");
  }

  const contentType = response.headers.get("content-type") || "";
  const payload = response.status === 204
    ? null
    : contentType.includes("application/json")
      ? await response.json()
      : await response.text();

  if (!response.ok) {
    if (response.status === 401 && auth && token === getToken()) {
      clearToken();
    }

    throw new ApiError(
      extractMessage(payload, `La solicitud falló (${response.status}).`),
      response.status,
      payload,
    );
  }

  return payload;
}

export const api = {
  health: () => request("/health"),
  register: (data) => request("/usuarios/", { method: "POST", body: JSON.stringify(data) }),
  login: (email, password) => {
    const form = new URLSearchParams();
    form.append("username", email);
    form.append("password", password);
    return request("/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: form,
    });
  },
  renewSession: () => request("/sesion/renovar", { method: "POST", auth: true }),
  getMe: () => request("/usuarios/me", { auth: true }),
  listAchievements: () => request("/usuarios/me/logros", { auth: true }),
  renewRecoveryCode: (password) => request("/usuarios/me/codigo-recuperacion", {
    method: "POST",
    auth: true,
    body: JSON.stringify({ password }),
  }),
  deleteAccount: (password) => request("/usuarios/me", { method: "DELETE", auth: true, body: JSON.stringify({ password }) }),
  getShop: () => request("/tienda", { auth: true }),
  buyItem: (id) => request(`/tienda/${id}/comprar`, { method: "POST", auth: true }),
  equipItem: (type, id) => request("/usuarios/me/apariencia", { method: "PUT", auth: true, body: JSON.stringify({ tipo: type, articulo: id }) }),
  report: (data) => request("/reportes", { method: "POST", auth: true, body: JSON.stringify(data) }),
  listReports: () => request("/moderacion/reportes", { auth: true }),
  settleReport: (type, id, action) => request(`/moderacion/${type}/${id}`, { method: "POST", auth: true, body: JSON.stringify({ accion: action }) }),
  listBlocked: () => request("/moderacion/bloqueados", { auth: true }),
  unblockUser: (id) => request(`/moderacion/bloqueados/${id}`, { method: "DELETE", auth: true }),
  recoverAccount: (data) => request("/cuenta/recuperar", { method: "POST", body: JSON.stringify(data) }),
  uploadImage: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/upload", { method: "POST", auth: true, body: form });
  },
  // The place is rounded to about 1 km: enough to find what is near, without
  // leaving the player's exact position in the server's logs.
  listAnimals: (place) => request(place ? `/animales/?latitud=${Number(place.latitude).toFixed(2)}&longitud=${Number(place.longitude).toFixed(2)}` : "/animales/", { auth: true }),
  getMyAnimals: () => request("/usuarios/me/animales", { auth: true }),
  getAnimal: (id) => request(`/animales/${id}`, { auth: true }),
  getCatchRules: () => request("/capturas/reglas", { auth: true }),
  catchAnimal: (data) => request("/capturas", {
    method: "POST",
    auth: true,
    body: JSON.stringify(data),
  }),
  updateAnimal: (id, data) => request(`/animales/${id}`, {
    method: "PUT",
    auth: true,
    body: JSON.stringify(data),
  }),
  getAnimalHistory: (animalId) => request(`/animales/${animalId}/historial`, { auth: true }),
  getActivity: () => request("/usuarios/me/actividad", { auth: true }),
  getMySightings: () => request("/usuarios/me/avistamientos", { auth: true }),
  deleteSighting: (sightingId) => request(`/avistamientos/${sightingId}`, {
    method: "DELETE",
    auth: true,
  }),
  confirmSighting: (sightingId, place) => request(`/avistamientos/${sightingId}/confirmar`, {
    method: "POST",
    auth: true,
    body: JSON.stringify(place),
  }),
  unconfirmSighting: (sightingId) => request(`/avistamientos/${sightingId}/confirmar`, {
    method: "DELETE",
    auth: true,
  }),
  getSightingConfirmations: (sightingId) => request(`/avistamientos/${sightingId}/confirmaciones`, { auth: true }),
};

export function assetUrl(path) {
  if (!path) return null;
  if (/^(https?:|blob:|data:)/.test(path)) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}
