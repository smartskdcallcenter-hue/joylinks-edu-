export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[c]));
}

export const qs = (sel, root = document) => root.querySelector(sel);
export const qsa = (sel, root = document) => Array.from(root.querySelectorAll(sel));

export const icons = {
  home: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M9.5 21v-6h5v6"/></svg>',
  sat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v18H6.5A2.5 2.5 0 0 0 4 23V5.5Z"/><path d="M4 18.5h16"/><path d="M8 7h8M8 11h5"/></svg>',
  ielts: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21C9.5 18.4 8.2 15.3 8.2 12S9.5 5.6 12 3Z"/></svg>',
  mic: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8"/></svg>',
  pen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m4 20 4-1 10-10a2.1 2.1 0 0 0-3-3L5 16l-1 4Z"/><path d="m13.5 6.5 3 3"/></svg>',
  chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 20h16"/><path d="M7 20v-6M12 20V7M17 20v-9"/></svg>',
  gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09A1.7 1.7 0 0 0 9 19.4a1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.55V3a2 2 0 1 1 4 0v.09A1.7 1.7 0 0 0 15 4.6a1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9c.1.35.3.66.58.9"/></svg>',
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7-11-7Z"/></svg>',
  stop: '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
  send: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12 21 4l-7 17-3-7-7-2Z"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 4.5 4.5L19 7"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  arrow: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  spark: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l1.9 6.1L20 10l-6.1 1.9L12 18l-1.9-6.1L4 10l6.1-1.9L12 2Z"/></svg>',
  moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A8.5 8.5 0 1 1 11.2 3a6.6 6.6 0 0 0 9.8 9.8Z"/></svg>',
  sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  video: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="5" width="13" height="14" rx="3"/><path d="m15.5 10 6-3.5v11l-6-3.5"/></svg>',
  lightbulb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2v.1h5v-.1c0-.8.4-1.5 1-2A6 6 0 0 0 12 3Z"/></svg>',
  chevronLeft: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m14 6-6 6 6 6"/></svg>',
  chevronRight: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m10 6 6 6-6 6"/></svg>',
  bolt: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M13 2 4.5 13.5H11l-1 8.5L19.5 10H13l0-8Z"/></svg>',
};

export function hydrateIcons(root = document) {
  qsa("[data-icon]", root).forEach((el) => {
    const name = el.getAttribute("data-icon");
    if (icons[name]) el.innerHTML = icons[name];
  });
}

export function initTheme() {
  const root = document.documentElement;
  const btn = document.getElementById("themeBtn");
  const paint = () => {
    if (!btn) return;
    const dark = root.getAttribute("data-theme") === "dark";
    btn.innerHTML = dark ? icons.sun : icons.moon;
    btn.title = dark ? "Yorug' mavzu" : "Tungi mavzu";
  };
  if (btn) {
    btn.onclick = () => {
      const dark = root.getAttribute("data-theme") === "dark";
      if (dark) root.removeAttribute("data-theme");
      else root.setAttribute("data-theme", "dark");
      try {
        localStorage.setItem("eduprep-theme", dark ? "light" : "dark");
      } catch {
        /* ignore */
      }
      paint();
    };
  }
  paint();
}

/* ---------------- toast ---------------- */
export function toast(message, type = "") {
  const root = document.getElementById("toasts");
  if (!root) return;
  const el = document.createElement("div");
  el.className = "toast " + type;
  el.textContent = message;
  root.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity .25s";
    setTimeout(() => el.remove(), 260);
  }, 3400);
}

/* ---------------- shell ---------------- */
export function setPage(title, sub = "") {
  const t = document.querySelector(".js-page-title");
  const s = document.querySelector(".js-page-sub");
  if (t) t.textContent = title;
  if (s) s.textContent = sub;
  document.title = title + " — EduPrep";
}

export function setActiveNav(key) {
  qsa("#nav a, #tabbar a").forEach((a) => {
    a.classList.toggle("active", a.dataset.nav === key);
  });
}

export function setShellStats(progress) {
  if (!progress) return;
  const lvl = progress.level || {};
  const num = document.querySelector(".js-level-num");
  const title = document.querySelector(".js-level-title");
  const xp = document.querySelector(".js-level-xp");
  const streak = document.querySelector(".js-streak");
  const avatar = document.querySelector(".js-avatar");
  if (num) num.textContent = lvl.level ?? 1;
  if (title) title.textContent = lvl.title ?? "Boshlovchi";
  if (xp) xp.textContent = `${progress.xp ?? 0} XP`;
  if (streak) streak.textContent = progress.streak ?? 0;
  if (avatar) avatar.textContent = initials(progress.student?.name || "");
}

export function setAiPill(hasKey) {
  const pill = document.querySelector(".js-mode-pill");
  if (!pill) return;
  pill.textContent = hasKey ? "AI: ulangan" : "AI: zaxira rejim";
  pill.classList.toggle("good", hasKey);
  pill.classList.toggle("warn", !hasKey);
}

export function initials(name) {
  const s = String(name || "").trim();
  if (!s) return "?";
  return s.split(/\s+/).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
}

/* ---------------- visual helpers ---------------- */
export function ring(pct, { size = 92, cls = "", label } = {}) {
  const p = Math.max(0, Math.min(100, Math.round(pct || 0)));
  return `<div class="ring ${cls}" style="--p:${p};--size:${size}px"><span>${label ?? p + "%"}</span></div>`;
}

export function bar(pct, cls = "") {
  const p = Math.max(0, Math.min(100, Math.round(pct || 0)));
  return `<div class="bar ${cls}"><i style="width:${p}%"></i></div>`;
}

export function barRow(label, value, pct, cls = "") {
  return `<div class="bar-row"><div class="lbl"><span>${esc(label)}</span><b>${esc(value)}</b></div>${bar(pct, cls)}</div>`;
}

export function bandPill(band) {
  if (band == null || Number.isNaN(band)) return `<span class="pill">—</span>`;
  const b = Number(band);
  const cls = b >= 7 ? "good" : b >= 6 ? "accent" : b >= 5 ? "warn" : "bad";
  return `<span class="pill ${cls}">Band ${b.toFixed(1)}</span>`;
}

export function pctPill(pct) {
  const p = Number(pct || 0);
  const cls = p >= 80 ? "good" : p >= 60 ? "accent" : p >= 40 ? "warn" : "bad";
  return `<span class="pill ${cls}">${Math.round(p)}%</span>`;
}

const MONTHS = ["yan", "fev", "mar", "apr", "may", "iyun", "iyul", "avg", "sen", "okt", "noy", "dek"];
export function formatDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 10);
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
}

export function wordCount(text) {
  return (String(text || "").trim().match(/\S+/g) || []).length;
}

export function compact(n) {
  return new Intl.NumberFormat("en-US").format(n || 0);
}

/* ---------------- modal ---------------- */
let modalClose = null;

export function openModal(innerHtml, { wide = false, onClose } = {}) {
  closeModal();
  const back = document.createElement("div");
  back.className = "modal-back";
  back.innerHTML = `<div class="modal" ${wide ? 'style="max-width:820px"' : ""}>${innerHtml}</div>`;
  document.getElementById("modalRoot").appendChild(back);
  const close = () => {
    back.remove();
    modalClose = null;
    document.removeEventListener("keydown", onKey);
    onClose?.();
  };
  const onKey = (e) => {
    if (e.key === "Escape") close();
  };
  back.addEventListener("click", (e) => {
    if (e.target === back) close();
  });
  document.addEventListener("keydown", onKey);
  modalClose = close;
  return { close, root: back.querySelector(".modal") };
}

export function closeModal() {
  if (modalClose) modalClose();
}

export function confirmDialog(message, { danger = false, ok = "Tasdiqlash", title = "Tasdiqlash" } = {}) {
  return new Promise((resolve) => {
    let settled = false;
    const { close, root } = openModal(
      `<div class="spread"><h2>${esc(title)}</h2><button class="modal-close" data-x>&times;</button></div>
       <p class="muted">${esc(message)}</p>
       <div class="row" style="justify-content:flex-end;margin-top:20px">
         <button class="btn ghost" data-cancel>Bekor qilish</button>
         <button class="btn ${danger ? "danger" : "primary"}" data-ok>${esc(ok)}</button>
       </div>`,
      {
        onClose: () => {
          if (!settled) {
            settled = true;
            resolve(false);
          }
        },
      }
    );
    root.querySelector("[data-x]").onclick = close;
    root.querySelector("[data-cancel]").onclick = close;
    root.querySelector("[data-ok]").onclick = () => {
      settled = true;
      close();
      resolve(true);
    };
  });
}

/* ---------------- text to speech ---------------- */
export function ttsSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

let currentUtterance = null;

export function speak(text, { rate = 0.95, onstart, onend } = {}) {
  if (!ttsSupported() || !text) {
    onend?.();
    return;
  }
  stopSpeak();
  const u = new SpeechSynthesisUtterance(String(text));
  u.lang = "en-GB";
  u.rate = rate;
  const voices = window.speechSynthesis.getVoices();
  const preferred =
    voices.find((v) => /en-GB/i.test(v.lang) && /female|kate|serena|sonia/i.test(v.name)) ||
    voices.find((v) => /en-GB/i.test(v.lang)) ||
    voices.find((v) => /^en/i.test(v.lang));
  if (preferred) u.voice = preferred;
  u.onstart = () => onstart?.();
  const finished = () => {
    if (currentUtterance === u) currentUtterance = null;
    onend?.();
  };
  u.onend = finished;
  u.onerror = finished;
  currentUtterance = u;
  try {
    window.speechSynthesis.speak(u);
  } catch {
    finished();
  }
}

export function stopSpeak() {
  if (!ttsSupported()) return;
  currentUtterance = null;
  try {
    window.speechSynthesis.cancel();
  } catch {
    /* ignore */
  }
}

export function isSpeaking() {
  return Boolean(currentUtterance);
}

export function createAudioBox(script, { maxPlays = Infinity, note = "Brauzer ovozi bilan o'qiladi" } = {}) {
  const wrap = document.createElement("div");
  wrap.className = "audio-box";
  wrap.innerHTML = `
    <button class="btn sm primary js-play">${icons.play}<span>Tinglash</span></button>
    <div class="wave"><i></i><i></i><i></i><i></i><i></i><i></i></div>
    <span class="tiny muted js-note">${esc(note)}</span>
    <button class="btn sm ghost js-text hidden">Matnni ko'rish</button>`;
  const btn = wrap.querySelector(".js-play");
  const noteEl = wrap.querySelector(".js-note");
  const textBtn = wrap.querySelector(".js-text");
  let plays = 0;
  const setPlaying = (on) => {
    wrap.classList.toggle("playing", on);
    btn.innerHTML = on ? `${icons.stop}<span>To'xtatish</span>` : `${icons.play}<span>Tinglash</span>`;
  };
  btn.onclick = () => {
    if (isSpeaking()) {
      stopSpeak();
      setPlaying(false);
      return;
    }
    if (plays >= maxPlays) {
      toast("Tinglash limiti tugadi.", "bad");
      return;
    }
    if (!ttsSupported()) {
      toast("Brauzeringiz ovozni qo'llab-quvvatlamaydi. Chrome yoki Edge ishlatib ko'ring.", "bad");
      return;
    }
    plays += 1;
    noteEl.textContent = maxPlays === Infinity ? note : `Tinglash: ${plays}/${maxPlays}`;
    setPlaying(true);
    speak(script, {
      rate: 0.92,
      onend: () => setPlaying(false),
    });
  };
  if (maxPlays !== Infinity) noteEl.textContent = `Tinglash: 0/${maxPlays}`;
  return { el: wrap, textBtn, revealText: (text) => {
    textBtn.classList.remove("hidden");
    textBtn.onclick = () => {
      const box = document.getElementById("audioTranscript");
      if (box) {
        box.textContent = text;
        box.classList.toggle("hidden");
      }
    };
  } };
}

/* ---------------- cleanup ---------------- */
let cleanupFn = null;

export function setCleanup(fn) {
  cleanupFn = fn;
}

export function runCleanup() {
  try {
    cleanupFn?.();
  } catch {
    /* ignore */
  }
  cleanupFn = null;
  stopSpeak();
}

export function renderError(container, message, retry) {
  container.innerHTML = `<div class="card empty">
    <h2>Xatolik</h2>
    <p class="muted">${esc(message)}</p>
    ${retry ? '<button class="btn primary" data-retry>Qayta urinish</button>' : ""}
  </div>`;
  const btn = container.querySelector("[data-retry]");
  if (btn) btn.onclick = retry;
}

export function renderLocked(container, message = "Bu material obuna talab qiladi.") {
  container.innerHTML = `<div class="card empty">
    <h2>Obuna talab qiladi</h2>
    <p class="muted">${esc(message)}</p>
    <a class="btn primary" href="#/subscription">Obuna paneliga o'tish</a>
  </div>`;
}
