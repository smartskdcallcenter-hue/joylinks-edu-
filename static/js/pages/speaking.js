import { api } from "../api.js";
import { loadCatalog, invalidateProgress, loadProgress, hasAccess, store } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, icons, bandPill, toast, confirmDialog,
  openModal, speak, stopSpeak, ttsSupported, createAudioBox, hydrateIcons,
  setShellStats, setCleanup, renderLocked,
} from "../ui.js";

const SR = typeof window !== "undefined" && (window.SpeechRecognition || window.webkitSpeechRecognition);

function criteriaRows(criteria) {
  const labels = {
    fluency: "Fluency & Coherence",
    lexical: "Lexical Resource",
    grammar: "Grammatical Range",
    pronunciation: "Pronunciation",
  };
  return `<div class="grid four" style="margin:14px 0">
    ${Object.entries(criteria || {}).map(([key, val]) => `<div class="rstat">
      <div class="v">${val == null ? "—" : Number(val).toFixed(1)}</div>
      <div class="l">${esc(labels[key] || key)}</div>
    </div>`).join("")}
  </div>`;
}

export async function Speaking() {
  const catalog = await loadCatalog();
  const speaking = catalog.speaking || { parts: [], topics: [] };
  const parts = speaking.parts || [];
  const topics = speaking.topics || [];

  setActiveNav("speaking");
  setPage("Speaking AI", "IELTS imtihon formati · ovozli suhbat");

  const app = document.getElementById("app");
  if (!(await hasAccess())) {
    renderLocked(app, "Speaking AI bo'limi obuna talab qiladi.");
    return;
  }
  let part = 1;
  let topic = topics.find((t) => t.part === 1) || topics[0] || null;
  let history = [];
  let messages = [];
  let latest = null;
  let busy = false;
  let startedAt = 0;
  let recognition = null;
  let recording = false;
  let draft = "";
  let prepTimer = null;
  let autoSpeak = ttsSupported();

  const cleanup = () => {
    if (recognition) {
      try { recognition.stop(); } catch { /* ignore */ }
      recognition = null;
    }
    if (prepTimer) clearInterval(prepTimer);
    prepTimer = null;
    stopSpeak();
  };
  setCleanup(cleanup);

  const topicsFor = (n) => topics.filter((t) => t.part === n);

  app.innerHTML = `
    <div class="grid two" style="margin-bottom:16px">
      <div>
        <span class="eyebrow">IELTS Speaking</span>
        <h1>Suhbatdosh bilan mashq</h1>
        <p class="muted">Mikrofon bilan gapiring yoki javobni yozing. AI examiner savol beradi, xatolarni ko'rsatadi va yakunda band baho beradi.</p>
      </div>
      <div class="card flat">
        <div class="row" style="gap:8px;flex-wrap:wrap">
          <span class="pill ${store.hasAiKey ? "good" : "warn"}">${store.hasAiKey ? "AI ulangan" : "Zaxira rejim"}</span>
          <span class="pill">${SR ? "Mikrofon tayyor" : "Mikrofon yo'q"}</span>
          <span class="pill">${ttsSupported() ? "Ovozli javob" : "Ovoz yo'q"}</span>
          <span class="pill">${topics.length} mavzu</span>
        </div>
        <p class="tiny muted" style="margin-top:10px">${!window.isSecureContext
          ? "Mikrofon faqat HTTPS yoki shu kompyuterda (localhost) ishlaydi. Telefondan ochganda javobni yozish orqali davom eting."
          : SR
            ? "Mikrofon tugmasini bosing va ingliz tilida gapiring. Brauzer nutqni matnga aylantiradi."
            : "Brauzeringiz mikrofonni qo'llab-quvvatlamaydi. Chrome yoki Edge'da oching yoki javobni yozing."}</p>
      </div>
    </div>

    ${store.hasAiKey ? "" : `<div class="ai-banner">
      <span class="ico">${icons.lightbulb}</span>
      <div class="grow">
        <b>AI ulanmagan — javoblar lokal tekshiriladi</b>
        <div class="tiny muted">Grammatika va bog'lovchilar tekshiriladi, lekin talaffuz va yakuniy band taxminiy bo'ladi. Bepul Gemini kaliti bilan haqiqiy examiner tahlilini oling.</div>
      </div>
      <a class="btn sm primary" href="#/settings">Kalitni ulash</a>
    </div>`}

    <div class="chat-wrap">
      <aside class="card">
        <div class="tabs" id="partTabs" style="margin-bottom:12px">
          ${(parts.length ? parts : [1, 2, 3].map((n) => ({ n, title: `Part ${n}` }))).map((p) => `
            <button class="tab ${p.n === 1 ? "active" : ""}" data-part="${p.n}">Part ${p.n}</button>`).join("")}
        </div>
        <div class="tiny muted" style="margin-bottom:8px" id="partDesc">${esc(parts.find((p) => p.n === 1)?.desc || "")}</div>
        <div class="topic-list" id="topicList"></div>
      </aside>

      <section class="chat" id="chatCard">
        <div class="chat-head">
          <span class="chat-live"></span>
          <div class="grow">
            <b>IELTS Examiner</b>
            <div class="tiny muted" id="chatSub">Mavzu tanlang va suhbatni boshlang</div>
          </div>
          <button class="btn sm ghost" id="finishBtn">Yakunlash</button>
        </div>

        <div class="chat-body" id="chatBody">
          <div class="msg examiner">
            <span class="who">Examiner</span>
            Salom! Men IELTS Speaking examiner'ingizman. Chapdan mavzuni tanlab, "Suhbatni boshlash" tugmasini bosing.
          </div>
        </div>

        <div id="cueSlot"></div>

        <div id="latestFeedback"></div>

        <div class="chat-input">
          <textarea id="answerInput" placeholder="Javobingizni yozing yoki mikrofon bilan gapiring..." rows="2"></textarea>
          <div class="chat-actions">
            <button class="mic-btn" id="micBtn" title="Mikrofon orqali gapirish" ${SR ? "" : "disabled style=opacity:.4"}>${icons.mic}</button>
            <button class="btn primary sm" id="sendBtn">${icons.send}<span>Yuborish</span></button>
            <label class="row tiny muted" style="gap:6px;cursor:pointer">
              <input type="checkbox" id="autoSpeak" ${autoSpeak ? "checked" : ""} ${ttsSupported() ? "" : "disabled"}> AI ovoz bilan o'qisin
            </label>
            <span class="tiny muted grow" id="micStatus"></span>
          </div>
        </div>
      </section>
    </div>`;

  const chatBody = document.getElementById("chatBody");
  const chatSub = document.getElementById("chatSub");
  const topicList = document.getElementById("topicList");
  const cueSlot = document.getElementById("cueSlot");
  const latestFeedback = document.getElementById("latestFeedback");
  const answerInput = document.getElementById("answerInput");
  const micBtn = document.getElementById("micBtn");
  const sendBtn = document.getElementById("sendBtn");
  const micStatus = document.getElementById("micStatus");

  const renderTopics = () => {
    topicList.innerHTML = topicsFor(part).map((t) => `
      <button class="topic-item ${t.id === topic?.id ? "active" : ""}" data-topic="${esc(t.id)}">
        <div style="font-weight:600;color:inherit">${esc(t.title)}</div>
        <div class="tiny muted">${t.part === 2 ? "Cue card" : (t.questions?.length || 0) + " savol"}</div>
      </button>`).join("");
    topicList.querySelectorAll("[data-topic]").forEach((btn) => {
      btn.addEventListener("click", () => selectTopic(btn.dataset.topic));
    });
  };

  const renderChat = () => {
    chatBody.innerHTML = messages.map((m, i) => `<div class="msg ${m.role}">
      <span class="who">${m.role === "examiner" ? "Examiner" : "Siz"}</span>${esc(m.text)}
      ${m.role === "examiner" && ttsSupported() ? `<button class="link-btn tiny" data-say="${i}" style="margin-top:6px">Tinglash</button>` : ""}
    </div>`).join("");
    chatBody.querySelectorAll("[data-say]").forEach((btn) => {
      btn.addEventListener("click", () => speak(messages[Number(btn.dataset.say)].text));
    });
    chatBody.scrollTop = chatBody.scrollHeight;
  };

  const renderCue = () => {
    if (part !== 2 || !topic?.cueCard) {
      cueSlot.innerHTML = "";
      return;
    }
    cueSlot.innerHTML = `<div class="cue" style="margin:14px 16px 0">
      <div class="spread">
        <div class="cue-title">Part 2 cue card</div>
        <span class="timer-pill" id="prepTime">1:00</span>
      </div>
      <div class="cue-text">${esc(topic.cueCard)}</div>
      <div class="row" style="margin-top:10px">
        <button class="btn sm ghost" id="prepBtn">1 daqiqa tayyorgarlik</button>
        <span class="tiny muted">Tayyor bo'lgach, javobingizni yozing yoki gapiring.</span>
      </div>
    </div>`;
    document.getElementById("prepBtn").addEventListener("click", () => {
      if (prepTimer) clearInterval(prepTimer);
      let left = 60;
      const el = document.getElementById("prepTime");
      el.textContent = "1:00";
      prepTimer = setInterval(() => {
        left -= 1;
        el.textContent = `0:${String(Math.max(0, left)).padStart(2, "0")}`;
        if (left <= 0) {
          clearInterval(prepTimer);
          prepTimer = null;
          toast("Tayyorgarlik vaqti tugadi — gapirishni boshlang.", "good");
        }
      }, 1000);
    });
  };

  const showFeedback = (res) => {
    latest = res;
    if (!res) {
      latestFeedback.innerHTML = "";
      return;
    }
    const corrections = (res.corrections || []).map((c) => `<div class="correction">
      <div><span class="orig">${esc(c.original)}</span> → <span class="better">${esc(c.better)}</span></div>
      ${c.note ? `<div class="note">${esc(c.note)}</div>` : ""}
    </div>`).join("");
    latestFeedback.innerHTML = `<div style="padding:10px 16px 0">
      <div class="feedback-note ${res.band && res.band >= 6 ? "good" : res.corrections?.length ? "bad" : ""}">
        <div class="row" style="gap:8px;flex-wrap:wrap;margin-bottom:6px">
          <span class="pill ${res.mode === "ai" ? "accent" : ""}">${res.mode === "ai" ? "AI tahlili" : "Lokal tahlil"}</span>
          ${res.band != null ? bandPill(res.band) : `<span class="pill">baho uchun javob kam</span>`}
          ${res.corrections?.length ? `<span class="pill bad">${res.corrections.length} xato</span>` : ""}
        </div>
        <div>${esc(res.feedback || "")}</div>
        ${corrections ? `<div style="margin-top:10px">${corrections}</div>` : ""}
      </div>
    </div>`;
  };

  async function turn(message = "") {
    if (busy) return;
    if (!topic) {
      toast("Avval mavzuni tanlang.", "bad");
      return;
    }
    busy = true;
    sendBtn.disabled = true;
    sendBtn.innerHTML = '<span class="loader"></span> Yuborilmoqda';
    const startedTurn = Date.now();
    try {
      const res = await api.post("/api/speaking/turn", {
        student_id: store.student.id,
        part,
        topicId: topic.id,
        history,
        message,
        duration: message ? Math.round((Date.now() - startedTurn) / 1000) : 0,
        ai: store.ai,
      });
      if (message) {
        history.push({ role: "student", text: message, duration: Math.round((Date.now() - startedTurn) / 1000) });
        messages.push({ role: "student", text: message });
      }
      history.push({ role: "examiner", text: res.reply });
      messages.push({ role: "examiner", text: res.reply });
      renderChat();
      if (autoSpeak && ttsSupported()) speak(res.reply);
      showFeedback(res);
      if (res.warning) toast(res.warning, "bad");
      micStatus.textContent = res.mode === "ai" ? "" : "Zaxira rejim: savollar ketma-ket beriladi";
    } catch (err) {
      toast(err.message || "AI bilan aloqa uzildi.", "bad");
    } finally {
      busy = false;
      sendBtn.disabled = false;
      sendBtn.innerHTML = `${icons.send}<span>Yuborish</span>`;
    }
  }

  const startSession = () => {
    stopSpeak();
    history = [];
    messages = [];
    latest = null;
    showFeedback(null);
    renderChat();
    startedAt = Date.now();
    chatSub.textContent = `Part ${part} · ${topic?.title || ""}`;
    renderCue();
    turn("");
    answerInput.focus();
  };

  function selectTopic(id) {
    const t = topics.find((x) => x.id === id);
    if (!t || t.id === topic?.id) return;
    if (history.some((h) => h.role === "student")) {
      confirmDialog("Yangi mavzu tanlansinmi? Joriy suhbat yakunlanadi.", { ok: "Almashtirish" }).then((yes) => {
        if (!yes) return;
        topic = t;
        renderTopics();
        startSession();
      });
      return;
    }
    topic = t;
    renderTopics();
    startSession();
  }

  renderTopics();
  startSession();

  document.querySelectorAll("[data-part]").forEach((tab) => {
    tab.addEventListener("click", () => {
      const n = Number(tab.dataset.part);
      if (n === part) return;
      const first = topicsFor(n)[0];
      if (!first) return;
      const apply = () => {
        part = n;
        topic = first;
        document.querySelectorAll("[data-part]").forEach((t) => t.classList.toggle("active", Number(t.dataset.part) === n));
        document.getElementById("partDesc").textContent = parts.find((p) => p.n === n)?.desc || "";
        renderTopics();
        startSession();
      };
      if (history.some((h) => h.role === "student")) {
        confirmDialog("Boshqa partga o'tilsinmi? Joriy suhbat yakunlanadi.", { ok: "O'tish" }).then((yes) => {
          if (yes) apply();
        });
      } else {
        apply();
      }
    });
  });

  document.getElementById("autoSpeak").addEventListener("change", (e) => {
    autoSpeak = e.target.checked;
    if (!autoSpeak) stopSpeak();
  });

  const sendCurrent = () => {
    if (busy) return;
    const text = answerInput.value.trim();
    if (!text) {
      toast("Avval javobingizni yozing yoki mikrofon bilan gapiring.", "bad");
      return;
    }
    if (recording && recognition) {
      try { recognition.stop(); } catch { /* ignore */ }
    }
    answerInput.value = "";
    draft = "";
    turn(text);
  };

  sendBtn.addEventListener("click", sendCurrent);
  answerInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendCurrent();
    }
  });

  const toggleMic = () => {
    if (!SR) return;
    if (recording) {
      try { recognition?.stop(); } catch { /* ignore */ }
      return;
    }
    stopSpeak();
    draft = answerInput.value.trim();
    recognition = new SR();
    recognition.lang = "en-US";
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    recognition.onstart = () => {
      recording = true;
      micBtn.classList.add("rec");
      micStatus.textContent = "Tinglanmoqda... gapiring";
    };
    recognition.onresult = (event) => {
      let interim = "";
      let final = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) final += chunk;
        else interim += chunk;
      }
      if (final) draft = (draft + " " + final).trim();
      answerInput.value = (draft + " " + interim).trim();
    };
    recognition.onerror = (event) => {
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        toast("Mikrofon ruxsati berilmadi. Brauzer sozlamalaridan ruxsat bering.", "bad");
      } else if (event.error !== "no-speech" && event.error !== "aborted") {
        toast("Nutqni tanib bo'lmadi. Qayta urinib ko'ring yoki yozing.", "bad");
      }
    };
    recognition.onend = () => {
      recording = false;
      micBtn.classList.remove("rec");
      micStatus.textContent = answerInput.value.trim() ? "Matn tayyor — Yuborish tugmasini bosing" : "";
    };
    try {
      recognition.start();
    } catch {
      toast("Mikrofonni ishga tushirib bo'lmadi.", "bad");
    }
  };
  micBtn.addEventListener("click", toggleMic);

  document.getElementById("finishBtn").addEventListener("click", async () => {
    const answers = messages.filter((m) => m.role === "student");
    if (!answers.length) {
      toast("Kamida bitta javob bering — shundan keyin baholaymiz.", "bad");
      return;
    }
    const btn = document.getElementById("finishBtn");
    btn.disabled = true;
    btn.innerHTML = '<span class="loader"></span> Baholanmoqda';
    try {
      const report = await api.post("/api/speaking/finish", {
        student_id: store.student.id,
        part,
        topicId: topic?.id,
        history,
        duration: Math.round((Date.now() - startedAt) / 1000),
        ai: store.ai,
      });
      invalidateProgress();
      loadProgress(true).then(setShellStats).catch(() => {});
      const { close } = openModal(`
        <div class="spread"><h2>Speaking hisoboti</h2><button class="modal-close" data-x>&times;</button></div>
        <div class="result-hero" style="padding:10px 0 0">
          <div class="tiny muted">YAKUNIY BAHO</div>
          <div class="big">Band ${Number(report.band).toFixed(1)}</div>
          <div class="row" style="justify-content:center;margin-top:8px">
            <span class="pill ${report.mode === "ai" ? "accent" : ""}">${report.mode === "ai" ? "AI baholash" : "Lokal baholash"}</span>
            <span class="pill">${esc(topic?.title || "")}</span>
            <span class="pill">Part ${part}</span>
          </div>
        </div>
        ${criteriaRows(report.criteria)}
        <p>${esc(report.feedback || "")}</p>
        ${(report.strengths || []).length ? `<h3 style="margin:14px 0 6px">Kuchli tomonlar</h3><ul class="block-list">${report.strengths.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
        ${(report.improvements || []).length ? `<h3 style="margin:14px 0 6px">Yaxshilash uchun</h3><ul class="block-list">${report.improvements.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
        ${(report.corrections || []).length ? `<h3 style="margin:14px 0 6px">Aniq xatolar</h3>
          ${report.corrections.map((c) => `<div class="correction"><div><span class="orig">${esc(c.original)}</span> → <span class="better">${esc(c.better)}</span></div>${c.note ? `<div class="note">${esc(c.note)}</div>` : ""}</div>`).join("")}` : ""}
        ${report.stats ? `<div class="row tiny muted" style="margin-top:12px;flex-wrap:wrap">
          <span class="pill">${report.stats.words} so'z</span>
          <span class="pill">${report.stats.answers} javob</span>
          <span class="pill">${report.stats.linkers} bog'lovchi</span>
          <span class="pill">${report.stats.fillers} to'ldiruvchi</span>
        </div>` : ""}
        ${report.mode === "local" ? `<div class="note warn" style="margin-top:12px"><b>Lokal baho.</b> Talaffuz, ravonlik va mazmun faqat AI bilan aniq baholanadi. Gemini kaliti bepul — Sozlamalardan ulang.</div>` : ""}
        ${report.warning ? `<div class="note warn" style="margin-top:12px">${esc(report.warning)}</div>` : ""}
        <div class="row" style="justify-content:flex-end;margin-top:20px">
          <button class="btn ghost" data-x>Yopish</button>
          <button class="btn primary" data-progress>Progressni ko'rish</button>
        </div>`, { wide: true });
      const modal = document.querySelector(".modal-back:last-child .modal");
      modal.querySelectorAll("[data-x]").forEach((el) => el.addEventListener("click", close));
      modal.querySelector("[data-progress]").addEventListener("click", () => {
        close();
        go("/progress");
      });
    } catch (err) {
      toast(err.message || "Baholashda xatolik.", "bad");
    } finally {
      btn.disabled = false;
      btn.textContent = "Yakunlash";
    }
  });
}
