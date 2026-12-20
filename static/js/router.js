import { runCleanup } from "./ui.js";

const routes = [];
let started = false;
let resolving = false;
let queued = false;

export function addRoute(pattern, handler) {
  routes.push({
    pattern,
    parts: pattern.split("/").filter(Boolean),
    handler,
  });
}

export function go(path) {
  const target = "#" + path;
  if (location.hash === target) {
    resolve();
  } else {
    location.hash = target;
  }
}

function parseHash() {
  return location.hash.replace(/^#/, "").split("?")[0] || "/home";
}

export async function resolve() {
  queued = true;
  if (resolving) return;
  resolving = true;
  try {
    while (queued) {
      queued = false;
      runCleanup();
      await renderRoute();
    }
  } finally {
    resolving = false;
  }
}

async function renderRoute() {
  const path = parseHash();
  const segs = path.split("/").filter(Boolean);
  for (const route of routes) {
    if (route.parts.length !== segs.length) continue;
    const params = {};
    let ok = true;
    for (let i = 0; i < route.parts.length; i++) {
      const part = route.parts[i];
      if (part.startsWith(":")) params[part.slice(1)] = decodeURIComponent(segs[i]);
      else if (part !== segs[i]) {
        ok = false;
        break;
      }
    }
    if (!ok) continue;
    try {
      await route.handler(params);
      if (path === parseHash()) window.scrollTo({ top: 0, behavior: "instant" });
    } catch (err) {
      if (path !== parseHash()) return;
      if (err?.status === 401) {
        const { store } = await import("./store.js");
        store.clearStudent();
        location.hash = "";
        location.reload();
        return;
      }
      console.error(err);
      const app = document.getElementById("app");
      if (app) {
        const { renderError, toast } = await import("./ui.js");
        renderError(app, err?.message || "Sahifani yuklab bo'lmadi.", () => resolve());
        toast(err?.message || "Xatolik", "bad");
      }
    }
    return;
  }
  go("/home");
}

export function start() {
  if (started) return;
  started = true;
  window.addEventListener("hashchange", resolve);
  resolve();
}
