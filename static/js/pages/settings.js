import { api } from "../api.js";
import { store, loadProgress, cachedProgress } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, initials, toast, confirmDialog, setAiPill,
  ttsSupported, speak, icons, formatDate,
} from "../ui.js";

const SR = typeof window !== "undefined" && (window.SpeechRecognition || window.webkitSpeechRecognition);

export async function Settings() {
  setActiveNav("settings");
  setPage("Sozlamalar", "Profil, AI ulanishi va ovoz imkoniyatlari");

  const app = document.getElementById("app");
  const student = store.student || {};
  const ai = store.ai || { provider: "", apiKey: "", model: "", baseUrl: "" };
  let progress = cachedProgress();
  if (!progress) {
    try {
      progress = await loadProgress();
    } catch {
      progress = null;
    }
  }

  app.innerHTML = `
    <div class="grid two">
      <article class="card">
        <div class="card-title"><h2>Profil</h2><span class="pill">${esc(student.name || "")}</span></div>
        <div class="row" style="gap:14px;margin-bottom:14px">
          <span class="avatar" style="width:52px;height:52px;font-size:18px">${esc(initials(student.name))}</span>
          <div>
            <div style="font-size:18px;font-weight:700">${esc(student.name || "")}</div>
            <div class="tiny muted">Telefon: <span class="mono">${esc(student.phone || "—")}</span></div>
            ${student.created_at ? `<div class="tiny muted">Boshlangan: ${formatDate(student.created_at)}</div>` : ""}
          </div>
        </div>
        <div class="grid two" style="gap:10px">
          <div class="rstat"><div class="v">${progress?.xp ?? 0} XP</div><div class="l">jami tajriba</div></div>
          <div class="rstat"><div class="v">${progress?.level?.level ?? 1}-daraja</div><div class="l">${esc(progress?.level?.title || "Boshlovchi")}</div></div>
        </div>
        <div class="row" style="margin-top:14px;flex-wrap:wrap">
          <button class="btn ghost sm" data-go="/progress">Progressni ko'rish</button>
          <button class="btn ghost sm" data-go="/subscription">Obuna</button>
          <button class="btn ghost sm" id="switchBtn">Chiqish</button>
        </div>
        <p class="tiny muted" style="margin-top:10px">Progress shu telefon raqam va parol bilan qayta kirilganda tiklanadi.</p>
      </article>

      <article class="card">
        <div class="card-title"><h2>Ovoz imkoniyatlari</h2><span class="pill ${SR && ttsSupported() ? "good" : "warn"}">${SR && ttsSupported() ? "tayyor" : "cheklangan"}</span></div>
        <div class="kv" style="display:grid;gap:8px">
          <div class="row" style="justify-content:space-between">
            <span>Mikrofon (nutqni matnga)</span>
            <span class="pill ${SR ? "good" : "bad"}">${SR ? "qo'llab-quvvatlanadi" : "yo'q"}</span>
          </div>
          <div class="row" style="justify-content:space-between">
            <span>Examiner ovozi (TTS)</span>
            <span class="pill ${ttsSupported() ? "good" : "bad"}">${ttsSupported() ? "qo'llab-quvvatlanadi" : "yo'q"}</span>
          </div>
        </div>
        <p class="tiny muted" style="margin-top:10px">Eng yaxshi natija uchun Chrome yoki Edge ishlatib, mikrofon ruxsatini bering. Listening audio ham brauzer ovozi bilan o'qiladi.</p>
        ${window.isSecureContext ? "" : `<p class="tiny" style="margin-top:8px">Mikrofon faqat HTTPS yoki shu kompyuterda (localhost) ishlaydi. Telefondan ochganda javobni yozish orqali davom eting.</p>`}
        <button class="btn ghost sm" id="voiceTest" ${ttsSupported() ? "" : "disabled"}>${icons.play}<span>Ovozni tekshirish</span></button>
      </article>
    </div>

    <article class="card section-gap">
      <div class="card-title">
        <h2>AI ulanishi</h2>
        <span class="pill ${store.hasAiKey ? "good" : "warn"}">${store.hasAiKey ? "kalit saqlangan" : "kalit yo'q"}</span>
      </div>
      <p class="muted">Speaking suhbatdosh, talaffuz tahlili va writing bahosi shu kalit orqali ishlaydi. Kalit faqat brauzeringizda saqlanadi va har bir so'rovda serverga yuboriladi — serverda saqlanmaydi. Kalit bo'lmasa mashqlar lokal tahlil bilan ishlaydi, lekin baho taxminiy bo'ladi.</p>
      <div class="ai-banner ${store.hasAiKey ? "ready" : ""}" style="margin-top:14px">
        <span class="ico">${store.hasAiKey ? icons.check : icons.lightbulb}</span>
        <div class="grow">
          <b>${store.hasAiKey ? "AI ulangan" : "AI hali ulanmagan"}</b>
          <div class="tiny muted">${store.hasAiKey
            ? "Speaking va writing haqiqiy AI baholaydi. Kalitni istalgan vaqtda o'chirishingiz mumkin."
            : "Bepul Gemini kaliti bilan boshlang — speaking va writing darhol haqiqiy tahlil qiladi."}</div>
        </div>
        <a class="btn sm soft" href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">Bepul kalit olish</a>
      </div>
      <div class="grid two" style="margin-top:14px">
        <label class="field">
          <span>Provayder</span>
          <select id="provider">
            <option value="gemini" ${!ai.provider || ai.provider === "gemini" ? "selected" : ""}>Google Gemini (bepul kalit — tavsiya)</option>
            <option value="openai" ${ai.provider === "openai" ? "selected" : ""}>OpenAI</option>
            <option value="openrouter" ${ai.provider === "openrouter" ? "selected" : ""}>OpenRouter</option>
            <option value="groq" ${ai.provider === "groq" ? "selected" : ""}>Groq</option>
            <option value="custom" ${ai.provider === "custom" ? "selected" : ""}>Boshqa (OpenAI-compatible)</option>
          </select>
        </label>
        <label class="field">
          <span>Model</span>
          <input id="model" value="${esc(ai.model || "")}" placeholder="gemini-2.5-flash" list="modelList">
          <datalist id="modelList"></datalist>
        </label>
        <label class="field" style="grid-column:1/-1">
          <span>API kalit</span>
          <div class="row" style="gap:8px">
            <input id="apiKey" type="password" value="${esc(ai.apiKey || "")}" placeholder="AIza... yoki sk-..." autocomplete="off" style="flex:1">
            <button class="btn ghost sm" id="showKey" type="button">Ko'rish</button>
          </div>
        </label>
        <label class="field" style="grid-column:1/-1">
          <span>Base URL (ixtiyoriy)</span>
          <input id="baseUrl" value="${esc(ai.baseUrl || "")}" placeholder="https://api.openai.com/v1">
          <span class="hint">Gemini uchun bo'sh qoldiring. OpenAI-compatible serverlar uchun manzilni yozing.</span>
        </label>
      </div>
      <div class="row" style="margin-top:14px;flex-wrap:wrap">
        <button class="btn primary" id="saveAi">Saqlash</button>
        <button class="btn ghost" id="testAi">Ulanishni tekshirish</button>
        <button class="btn ghost" id="clearAi">Kalitni o'chirish</button>
      </div>
      <div id="aiResult" class="analysis"></div>
      <div class="note" style="margin-top:12px">
        Umumiy kompyuterda ishlatgandan so'ng "Kalitni o'chirish" tugmasini bosing. Gemini kaliti odatda <span class="mono">AIza</span> bilan boshlanadi.
      </div>
    </article>

    <article class="card section-gap">
      <div class="card-title"><h2>Platforma haqida</h2><span class="pill">v2.0</span></div>
      <ul class="block-list">
        <li>Ikki kurs: SAT va IELTS — har birida 50+ mavzu, bosqichma-bosqich yo'l xaritasi va video darsliklar.</li>
        <li>100+ mock: SAT (RW va Math bo'limlari) va IELTS (Listening + Reading juftligi, Writing topshiriqlari) — javoblar topshirilgandan keyin tushuntirish bilan ochiladi.</li>
        <li>IELTS Speaking AI: real imtihon formatida suhbat, xatolarni jumla darajasida tuzatish va 4 mezon bo'yicha baho.</li>
        <li>Barcha tushuntirishlar o'zbek tilida, savollar va imtihon materiallari ingliz tilida.</li>
        <li>Natijalar, XP, daraja va skill mastery avtomatik hisoblanadi.</li>
      </ul>
    </article>`;

  app.querySelectorAll("[data-go]").forEach((el) => {
    el.addEventListener("click", () => go(el.dataset.go));
  });

  const readForm = () => ({
    provider: document.getElementById("provider").value,
    apiKey: document.getElementById("apiKey").value.trim(),
    model: document.getElementById("model").value.trim(),
    baseUrl: document.getElementById("baseUrl").value.trim(),
  });

  document.getElementById("showKey").addEventListener("click", (e) => {
    const input = document.getElementById("apiKey");
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    e.currentTarget.textContent = show ? "Yashirish" : "Ko'rish";
  });

  const PRESETS = {
    gemini: { baseUrl: "", model: "gemini-2.5-flash", models: ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"], hint: "AIza..." },
    openai: { baseUrl: "https://api.openai.com/v1", model: "gpt-4o-mini", models: ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"], hint: "sk-..." },
    openrouter: { baseUrl: "https://openrouter.ai/api/v1", model: "google/gemini-2.0-flash-001", models: ["google/gemini-2.0-flash-001", "openai/gpt-4o-mini", "anthropic/claude-3.5-sonnet"], hint: "sk-or-..." },
    groq: { baseUrl: "https://api.groq.com/openai/v1", model: "llama-3.3-70b-versatile", models: ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"], hint: "gsk_..." },
    custom: { baseUrl: "", model: "", models: [], hint: "provayder kaliti" },
  };
  const providerSel = document.getElementById("provider");
  const modelInput = document.getElementById("model");
  const baseInput = document.getElementById("baseUrl");
  const keyInput = document.getElementById("apiKey");
  const modelList = document.getElementById("modelList");
  const applyPreset = (force = false) => {
    const p = PRESETS[providerSel.value] || PRESETS.custom;
    modelList.innerHTML = p.models.map((m) => `<option value="${esc(m)}"></option>`).join("");
    if (force || !baseInput.value.trim()) baseInput.value = p.baseUrl;
    if (force || !modelInput.value.trim()) modelInput.value = p.model;
    modelInput.placeholder = p.model || "model nomi";
    keyInput.placeholder = p.hint;
  };
  providerSel.addEventListener("change", () => applyPreset(true));
  applyPreset(false);

  document.getElementById("saveAi").addEventListener("click", () => {
    const value = readForm();
    store.setAi(value);
    setAiPill(Boolean(value.apiKey));
    toast(value.apiKey ? "AI sozlamalari saqlandi." : "Kalit bo'sh — zaxira rejim ishlaydi.", value.apiKey ? "good" : "");
  });

  document.getElementById("clearAi").addEventListener("click", async () => {
    const yes = await confirmDialog("API kalit o'chirilsinmi? AI o'rniga lokal tahlil ishlaydi.", {
      ok: "O'chirish", danger: true,
    });
    if (!yes) return;
    store.setAi({ provider: "", apiKey: "", model: "", baseUrl: "" });
    document.getElementById("apiKey").value = "";
    setAiPill(false);
    document.getElementById("aiResult").innerHTML = "";
    toast("Kalit o'chirildi.", "good");
  });

  document.getElementById("testAi").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    const value = readForm();
    if (!value.apiKey) {
      toast("Avval API kalitni kiriting.", "bad");
      return;
    }
    store.setAi(value);
    btn.disabled = true;
    btn.innerHTML = '<span class="loader"></span> Tekshirilmoqda';
    const box = document.getElementById("aiResult");
    try {
      const res = await api.post("/api/ai/test", { ai: value });
      setAiPill(Boolean(res.ok));
      box.innerHTML = res.ok
        ? `<div class="feedback-note good"><b>Ulanish ishlaydi.</b> ${esc(value.provider)} · <span class="mono">${esc(value.model || "standart model")}</span> javob berdi. Speaking va writing endi AI bilan baholanadi.</div>`
        : `<div class="feedback-note bad"><b>Ulanishda xatolik.</b> ${esc(res.error || "Noma'lum xato")}<br><span class="tiny">Kalit to'g'riligini, model nomini va tarifingizda limit borligini tekshiring.</span></div>`;
    } catch (err) {
      setAiPill(false);
      box.innerHTML = `<div class="feedback-note bad"><b>Xatolik.</b> ${esc(err.message || "")}</div>`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Ulanishni tekshirish";
    }
  });

  document.getElementById("switchBtn").addEventListener("click", async () => {
    const yes = await confirmDialog("Hisobdan chiqasizmi? Progress saqlanib qoladi.", { ok: "Chiqish" });
    if (!yes) return;
    try {
      await api.post("/api/students/logout");
    } catch {
      /* sessiya allaqachon yo'q bo'lishi mumkin */
    }
    store.clearStudent();
    location.hash = "";
    location.reload();
  });

  document.getElementById("voiceTest").addEventListener("click", () => {
    speak("Hello. This is your IELTS speaking examiner. Let us begin the test.", {
      onstart: () => toast("Ovoz sinovdan o'tmoqda...", "good"),
    });
  });
}
