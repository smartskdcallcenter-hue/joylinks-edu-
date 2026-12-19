import { store, loadCatalog, loadProgress } from "./store.js";
import { addRoute, start, go } from "./router.js";
import { api } from "./api.js";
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
import { Admin } from "./pages/admin.js";
import { initMobile } from "./mobile.js";
import { initMusic } from "./music.js?v=2";
import { initI18n } from "./i18n.js";
import { initTelegram } from "./telegram.js";

const loginEl = document.getElementById("login");
const shellEl = document.getElementById("shell");
const loginForm = document.getElementById("loginForm");
const loginName = document.getElementById("loginName");
const loginError = document.getElementById("loginError");

function showLogin(message = "") {
  loginEl.classList.remove("hidden");
  shellEl.classList.add("hidden");
  if (message) {
    loginError.textContent = message;
    loginError.classList.remove("hidden");
  }
  setTimeout(() => loginName.focus(), 50);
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
    if (err.status === 404) {
      store.clearStudent();
      showLogin("Profil topilmadi. Qaytadan kiring.");
      return;
    }
    toast(err.message || "Server bilan aloqa yo'q", "bad");
  }
  start();
  if (!location.hash || location.hash === "#") location.hash = "#/home";
}

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = loginName.value.trim();
  loginError.classList.add("hidden");
  if (name.length < 2) {
    loginError.textContent = "Ism kamida 2 ta harf bo'lishi kerak.";
    loginError.classList.remove("hidden");
    return;
  }
  const btn = loginForm.querySelector("button[type=submit]");
  btn.disabled = true;
  btn.innerHTML = '<span class="loader"></span> Kirish';
  try {
    let student;
    try {
      student = await api.post("/api/students/login", { name });
    } catch (err) {
      if (err.status === 404) student = await api.post("/api/students", { name });
      else throw err;
    }
    store.setStudent(student);
    await openApp();
  } catch (err) {
    loginError.textContent = err.message || "Kirishda xatolik.";
    loginError.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = "Boshlash";
  }
});

initMobile();
initMusic();
document.getElementById("switchProfile").addEventListener("click", async () => {
  const yes = await confirmDialog("Profilni almashtirasizmi? Progress saqlanib qoladi, keyin shu ism bilan qayta kirishingiz mumkin.", {
    ok: "Almashtirish",
  });
  if (!yes) return;
  store.clearStudent();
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
addRoute("/questions", Questions);
addRoute("/admin", Admin);

async function bootstrap() {
  initTelegram();
  await initI18n();
  if (store.student) {
    await openApp();
  } else {
    showLogin();
  }
}

bootstrap();
