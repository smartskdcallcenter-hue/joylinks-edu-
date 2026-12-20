const BASE = "";
const K_ACCESS = "eduprep.access";
const K_TOKEN = "eduprep.token";

export function getAccessCode() {
  try {
    return localStorage.getItem(K_ACCESS) || "";
  } catch {
    return "";
  }
}

export function setAccessCode(code) {
  try {
    if (code) localStorage.setItem(K_ACCESS, code);
    else localStorage.removeItem(K_ACCESS);
  } catch {
    /* storage may be unavailable */
  }
}

export function getToken() {
  try {
    return localStorage.getItem(K_TOKEN) || "";
  } catch {
    return "";
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem(K_TOKEN, token);
    else localStorage.removeItem(K_TOKEN);
  } catch {
    /* storage may be unavailable */
  }
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, { method = "GET", body, headers = {} } = {}) {
  const access = getAccessCode();
  const token = getToken();
  let res;
  try {
    res = await fetch(BASE + path, {
      method,
      credentials: "same-origin",
      headers: {
        ...(access ? { "X-Access-Code": access } : {}),
        ...(token ? { "X-Student-Token": token } : {}),
        ...(body ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Server bilan aloqa yo'q. Serverni ishga tushiring.", 0);
  }
  let data = {};
  try {
    data = await res.json();
  } catch {
    /* empty */
  }
  if (!res.ok) {
    let msg = data.detail || data.message || "Xatolik yuz berdi.";
    if (Array.isArray(msg)) {
      msg = msg.map((m) => m.msg || JSON.stringify(m)).join("; ");
    }
    throw new ApiError(msg, res.status);
  }
  return data;
}

export const api = {
  get: (path, headers) => request(path, { headers }),
  post: (path, body, headers) => request(path, { method: "POST", body: body || {}, headers }),
  put: (path, body, headers) => request(path, { method: "PUT", body, headers }),
};
