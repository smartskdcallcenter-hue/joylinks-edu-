import { store, loadCatalog, loadProgress, invalidateSubscription } from "./store.js";
import { addRoute, start, go } from "./router.js";
import { api, getAccessCode, setAccessCode } from "./api.js";
import { hydrateIcons, setShellStats, setAiPill, initials, toast, runCleanup, confirmDialog, initTheme } from "./ui.js";
import { Home } from "./pages/home.js";
import { Course } from "./pages/course.js";
import { Lesson } from "./pages/lesson.js";
import { Mock } from "./pages/mock.js";
import { Result } from "./pages/result.js";
import { Speaking } from "./pages/speaking.js";
import { Writing } from "./pages/writing.js";
import { Progress } from "./pages/progress.js";
import { Settings } from "./pages/settings.js";
import { Vocabulary } from "./pages/vocabulary.js";
import { Questions } from "./pages/questions.js";
import { Games } from "./pages/games.js";
import { Subscription } from "./pages/subscription.js";
import { Admin } from "./pages/admin.js";
import { initMobile } from "./mobile.js";
import { initI18n } from "./i18n.js";
import { initTelegram } from "./telegram.js";

const loginEl = document.getElementById("login");
const shellEl = document.getElementById("shell");
const loginForm = document.getElementById("loginForm");
const loginName = document.getElementById("loginName");
const loginNameField = document.getElementById("loginNameField");
const loginPhone = document.getElementById("loginPhone");
const loginPassword = document.getElementById("loginPassword");
const loginCode = document.getElementById("loginCode");
const loginCodeField = document.getElementById("loginCodeField");
const loginError = document.getElementById("loginError");
const loginSubmit = document.getElementById("loginSubmit");
let accessRequired = false;
let authMode = "login";

function setAuthMode(mode) {
  authMode = mode === "register" ? "register" : "login";
  document.querySelectorAll("[data-auth]").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.auth === authMode);
  });
  loginNameField.classList.toggle("hidden", authMode !== "register");
  loginName.required = authMode === "register";
  loginSubmit.textContent = authMode === "register" ? "Ro'yxatdan o'tish" : "Kirish";
  loginPassword.autocomplete = authMode === "register" ? "new-password" : "current-password";
  loginError.classList.add("hidden");
}

function showLogin(message = "") {
  loginEl.classList.remove("hidden");
  shellEl.classList.add("hidden");
  loginCodeField.classList.toggle("hidden", !accessRequired);
  loginCode.required = accessRequired;
  if (message) {
    loginError.textContent = message;
    loginError.classList.remove("hidden");
  }
  setTimeout(() => (accessRequired && !getAccessCode() ? loginCode : loginPhone).focus(), 50);
}

async function openApp() {
  loginEl.classList.add("hidden");
  shellEl.classList.remove("hidden");
  hydrateIcons();
  setAiPill(store.hasAiKey);
  document.querySelector(".js-avatar").textContent = initials(store.student?.name);
  try {
    await loadCatalog();
    const progress = await loadProgress(true);
    setShellStats(progress);
  } catch (err) {
    if (err.status === 401 || err.status === 404) {
      store.clearStudent();
      setAccessCode("");
      showLogin(err.status === 401 ? "Sessiya tugadi. Qaytadan kiring." : "Profil topilmadi. Qaytadan kiring.");
      return;
    }
    toast(err.message || "Server bilan aloqa yo'q", "bad");
  }
  start();
  if (!location.hash || location.hash === "#") location.hash = "#/home";
}

function showLoginError(message) {
  loginError.textContent = message;
  loginError.classList.remove("hidden");
}

document.querySelectorAll("[data-auth]").forEach((tab) => {
  tab.addEventListener("click", () => setAuthMode(tab.dataset.auth));
});

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = loginName.value.trim();
  const phone = loginPhone.value.trim();
  const password = loginPassword.value;
  const code = loginCode.value.trim();
  loginError.classList.add("hidden");
  if (accessRequired && !code) {
    showLoginError("Kirish kodini kiriting.");
    return;
  }
  if (authMode === "register" && name.length < 2) {
    showLoginError("Ism kamida 2 ta harf bo'lishi kerak.");
    return;
  }
  if (password.length < 6) {
    showLoginError("Parol kamida 6 ta belgidan iborat bo'lsin.");
    return;
  }
  loginSubmit.disabled = true;
  loginSubmit.innerHTML = '<span class="loader"></span> Kirish';
  try {
    if (accessRequired) {
      await api.post("/api/access", { code });
      setAccessCode(code);
    }
    const data = authMode === "register"
      ? await api.post("/api/students/register", { name, phone, password })
      : await api.post("/api/students/login", { phone, password });
    store.setSession(data.student, data.token);
    invalidateSubscription();
    loginPassword.value = "";
    await openApp();
  } catch (err) {
    showLoginError(err.message || "Kirishda xatolik.");
  } finally {
    loginSubmit.disabled = false;
    loginSubmit.textContent = authMode === "register" ? "Ro'yxatdan o'tish" : "Kirish";
  }
});

initMobile();
document.getElementById("switchProfile").addEventListener("click", async () => {
  const yes = await confirmDialog("Hisobdan chiqasizmi? Progress saqlanib qoladi.", { ok: "Chiqish" });
  if (!yes) return;
  try {
    await api.post("/api/students/logout");
  } catch {
    /* sessiya allaqachon yo'q bo'lishi mumkin */
  }
  store.clearStudent();
  invalidateSubscription();
  location.hash = "";
  location.reload();
});
document.querySelector(".js-mode-pill").addEventListener("click", () => go("/settings"));

window.addEventListener("hashchange", runCleanup);
window.addEventListener("beforeunload", runCleanup);
initTheme();

addRoute("/home", Home);
addRoute("/course/:id", Course);
addRoute("/lesson/:id", Lesson);
addRoute("/mock/:id", Mock);
addRoute("/result/:id", Result);
addRoute("/speaking", Speaking);
addRoute("/writing", Writing);
addRoute("/progress", Progress);
addRoute("/settings", Settings);
addRoute("/vocabulary", Vocabulary);
addRoute("/games", Games);
addRoute("/questions", Questions);
addRoute("/subscription", Subscription);
addRoute("/admin", Admin);

async function bootstrap() {
  initTelegram();
  await initI18n();
  try {
    const access = await api.get("/api/access");
    accessRequired = Boolean(access.required);
  } catch {
    /* server unreachable: the login screen still works offline */
  }
  setAuthMode("login");
  if (store.student && store.token) {
    await openApp();
  } else {
    store.clearStudent();
    showLogin();
  }
}

bootstrap();
