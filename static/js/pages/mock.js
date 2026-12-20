import { api } from "../api.js";
import { loadCatalog, invalidateProgress, store } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, icons, toast, confirmDialog, createAudioBox,
  hydrateIcons, setCleanup, stopSpeak, formatDate, renderLocked,
} from "../ui.js";

function mmss(total) {
  const s = Math.max(0, total);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

function lettersFor(i) {
  return "ABCDEFGH"[i] || String(i + 1);
}

function questionCard(q, index) {
  if (q.type === "gap") {
    return `<div class="q-card" id="q-${esc(q.id)}">
      <div class="q-head"><span class="q-num">${index + 1}</span><div class="q-text">${esc(q.prompt)}</div></div>
      <input class="gap-input" data-gap="${esc(q.id)}" placeholder="Javobni yozing..." autocomplete="off">
    </div>`;
  }
  return `<div class="q-card" id="q-${esc(q.id)}">
    <div class="q-head"><span class="q-num">${index + 1}</span><div class="q-text">${esc(q.prompt)}</div></div>
    <div class="opts">
      ${(q.options || []).map((opt, i) => `<label class="opt">
        <input type="radio" name="${esc(q.id)}" value="${i}">
        <span class="dot"></span>
        <span class="opt-letter">${lettersFor(i)}</span>
        <span>${esc(opt)}</span>
      </label>`).join("")}
    </div>
  </div>`;
}

export async function Mock({ id }) {
  const catalog = await loadCatalog();
  const app = document.getElementById("app");
  let mock;
  try {
    mock = await api.get("/api/mock/" + encodeURIComponent(id));
  } catch (err) {
    if (err.status === 403) {
      setPage("Obuna talab qiladi", "");
      renderLocked(app, err.message);
      return;
    }
    throw err;
  }
  const course = catalog.courses.find((c) => c.id === mock.course);
  const isIelts = mock.course === "ielts";
  const sections = mock.sections || [];
  const writing = mock.writing || [];
  const totalQuestions = sections.reduce((n, s) => n + s.questions.length, 0);

  setActiveNav(isIelts ? "ielts" : "sat");
  setPage(mock.title, mock.subtitle || "");

  let timerId = null;
  let deadline = 0;
  let startedAt = 0;
  let submitting = false;

  const cleanup = () => {
    if (timerId) clearInterval(timerId);
    timerId = null;
    stopSpeak();
  };
  setCleanup(cleanup);

  app.innerHTML = `
    <div class="row" style="margin-bottom:14px">
      <button class="btn ghost sm" data-go="/course/${esc(mock.course)}">
        <span style="transform:rotate(180deg);display:inline-flex">${icons.arrow}</span> Kursga
      </button>
      <span class="pill">${esc(course?.name || mock.course.toUpperCase())}</span>
      <span class="pill">${totalQuestions} savol</span>
      ${writing.length ? `<span class="pill accent">Writing ${writing.length}</span>` : ""}
      <span class="pill">${mock.minutes} daqiqa</span>
      <span class="pill">Bosqich ${mock.stage || 1}</span>
    </div>

    <header class="page-head">
      <div>
        <span class="eyebrow">${isIelts ? "IELTS Academic" : "Digital SAT"} · Mock imtihon</span>
        <h1>${esc(mock.title)}</h1>
        <p class="muted" style="max-width:70ch">${esc(mock.subtitle || "")}</p>
      </div>
      <div class="mock-sections">
        ${sections.map((s) => `<span class="pill">${esc(s.title)} · ${s.questions.length}</span>`).join("")}
      </div>
    </header>

    <article class="card" style="margin-top:18px">
      <div class="card-title"><h3>Imtihon qoidalari</h3><span class="pill warn">Timer bor</span></div>
      <ul class="block-list">
        <li>Umumiy vaqt: <b>${mock.minutes} daqiqa</b>. Vaqt tugaganda javoblar avtomatik yuboriladi.</li>
        <li>Savollar orasida erkin o'tishingiz mumkin — javoblar saqlanib turadi.</li>
        ${sections.some((s) => s.audioScript) ? "<li>Listening audio'sini ko'pi bilan <b>2 marta</b> tinglash mumkin.</li>" : ""}
        ${writing.length ? "<li>Writing topshiriqlarini ham bajarish tavsiya etiladi — natijada band hisoblanadi.</li>" : ""}
        <li>Imtihon yakunida batafsil tahlil, skill bo'yicha ko'rsatkichlar va tushuntirishlar ochiladi.</li>
      </ul>
      <div class="exam-actions">
        <button class="btn ${isIelts ? "teal" : "primary"} lg" id="startBtn">Imtihonni boshlash</button>
      </div>
    </article>

    <div id="runner" class="hidden section-gap">
      <div class="exam-head card flat">
        <div class="grow">
          <div class="tiny muted">Qolgan vaqt</div>
          <div class="timer" id="timer">${mmss(mock.minutes * 60)}</div>
        </div>
        <div class="tiny muted" id="progressText">0/${totalQuestions} javob</div>
        <button class="btn ${isIelts ? "teal" : "primary"}" id="submitBtn">Yakunlash</button>
      </div>

      <div class="exam-tabs" id="sectionTabs">
        ${sections.map((s, i) => `<button class="exam-tab ${i === 0 ? "active" : ""}" data-sec="${esc(s.id)}">${esc(s.title)}</button>`).join("")}
        ${writing.length ? `<button class="exam-tab" data-sec="writing">Writing</button>` : ""}
      </div>

      <div id="sectionArea">
        ${sections.map((s, i) => `<section class="section-pane ${i === 0 ? "" : "hidden"}" data-pane="${esc(s.id)}">
          <div class="spread">
            <h2>${esc(s.title)}</h2>
            <span class="pill">${s.questions.length} savol</span>
          </div>
          <div class="pane-split">
            <div class="pane-study">
              <p class="muted">${esc(s.instructions || "")}</p>
              <div id="audioSlot-${esc(s.id)}"></div>
              ${s.passage ? `<article class="card section-gap">
                <div class="card-title"><h3>Passage</h3><span class="pill">O'qing</span></div>
                <div class="passage">${esc(s.passage)}</div>
              </article>` : ""}
            </div>
            <div class="pane-quiz">
              <div class="qnav" data-qnav="${esc(s.id)}">
                ${s.questions.map((q, qi) => `<button data-jump="${esc(q.id)}" data-qindex="${qi}">${qi + 1}</button>`).join("")}
              </div>
              <div>
                ${s.questions.map(questionCard).join("")}
              </div>
            </div>
          </div>
        </section>`).join("")}

        ${writing.length ? `<section class="section-pane hidden" data-pane="writing">
          <h2>Writing</h2>
          <p class="muted">Javoblaringiz natijada AI yoki lokal tahlil bilan baholanadi. Har bir topshiriq uchun tavsiya etilgan so'z soniga rioya qiling.</p>
          ${writing.map((task, ti) => `<article class="writing-task">
            <div class="spread">
              <h3>Task ${task.task || 1}</h3>
              <span class="pill">Kamida ${task.minWords || 150} so'z</span>
            </div>
            <div class="prompt-text">${esc(task.prompt)}</div>
            <textarea class="editor" data-write="${esc(task.id)}" placeholder="Javobingizni shu yerda yozing..."></textarea>
            <div class="editor-meta">
              <span data-wc="${esc(task.id)}">0 so'z</span>
              <span>Task ${task.task || 1} · ${task.minWords || 150}+ so'z</span>
            </div>
          </article>`).join("")}
        </section>` : ""}
      </div>
    </div>`;

  app.querySelectorAll("[data-go]").forEach((el) => {
    el.addEventListener("click", () => go(el.dataset.go));
  });
  hydrateIcons(app);

  const runner = document.getElementById("runner");
  const timerEl = document.getElementById("timer");
  const progressText = document.getElementById("progressText");

  const collectAnswers = () => {
    const answers = {};
    sections.forEach((s) => s.questions.forEach((q) => {
      if (q.type === "gap") {
        const value = app.querySelector(`[data-gap="${CSS.escape(q.id)}"]`)?.value.trim();
        if (value) answers[q.id] = value;
      } else {
        const picked = app.querySelector(`input[name="${CSS.escape(q.id)}"]:checked`);
        if (picked) answers[q.id] = Number(picked.value);
      }
    }));
    return answers;
  };

  const collectWriting = () => {
    const out = {};
    writing.forEach((task) => {
      const value = app.querySelector(`[data-write="${CSS.escape(task.id)}"]`)?.value.trim();
      if (value) out[task.id] = value;
    });
    return out;
  };

  const refreshProgress = () => {
    const n = Object.keys(collectAnswers()).length;
    progressText.textContent = `${n}/${totalQuestions} javob`;
    sections.forEach((s) => {
      const pane = app.querySelector(`[data-pane="${CSS.escape(s.id)}"]`);
      const nav = app.querySelector(`[data-qnav="${CSS.escape(s.id)}"]`);
      if (!pane || !nav) return;
      s.questions.forEach((q, qi) => {
        let done = false;
        if (q.type === "gap") {
          done = Boolean(app.querySelector(`[data-gap="${CSS.escape(q.id)}"]`)?.value.trim());
        } else {
          done = Boolean(app.querySelector(`input[name="${CSS.escape(q.id)}"]:checked`));
        }
        const jump = nav.querySelector(`[data-qindex="${qi}"]`);
        if (jump) jump.classList.toggle("answered", done);
      });
    });
  };

  app.addEventListener("change", refreshProgress);
  app.addEventListener("input", (e) => {
    if (e.target.matches(".gap-input")) {
      refreshProgress();
    } else if (e.target.matches("[data-write]")) {
      const wc = app.querySelector(`[data-wc="${CSS.escape(e.target.dataset.write)}"]`);
      if (wc) {
        const n = (e.target.value.trim().match(/\S+/g) || []).length;
        wc.textContent = `${n} so'z`;
      }
    }
  });

  const activateSection = (sid) => {
    app.querySelectorAll("[data-sec]").forEach((tab) => tab.classList.toggle("active", tab.dataset.sec === sid));
    app.querySelectorAll("[data-pane]").forEach((pane) => pane.classList.toggle("hidden", pane.dataset.pane !== sid));
  };

  app.querySelectorAll("[data-sec]").forEach((tab) => {
    tab.addEventListener("click", () => activateSection(tab.dataset.sec));
  });

  app.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById("q-" + btn.dataset.jump);
      target?.scrollIntoView({ behavior: "smooth", block: "center" });
      target?.querySelector("input")?.focus({ preventScroll: true });
    });
  });

  sections.forEach((s) => {
    if (!s.audioScript) return;
    const slot = document.getElementById(`audioSlot-${s.id}`);
    const audio = createAudioBox(s.audioScript, {
      maxPlays: 2,
      note: "Brauzer ovozi bilan o'qiladi (2 martagacha)",
    });
    slot.appendChild(audio.el);
    const toggle = document.createElement("button");
    toggle.className = "btn sm ghost";
    toggle.textContent = "Transkriptni ko'rish";
    toggle.style.marginLeft = "8px";
    toggle.onclick = () => {
      let box = document.getElementById("audioTranscript-" + s.id);
      if (!box) {
        box = document.createElement("div");
        box.id = "audioTranscript-" + s.id;
        box.className = "passage";
        box.style.marginTop = "10px";
        box.textContent = s.audioScript;
        slot.appendChild(box);
        toggle.textContent = "Transkriptni yashirish";
      } else {
        box.classList.toggle("hidden");
        toggle.textContent = box.classList.contains("hidden") ? "Transkriptni ko'rish" : "Transkriptni yashirish";
      }
    };
    audio.el.querySelector(".js-note").after(toggle);
  });

  const doSubmit = async (auto = false) => {
    if (submitting) return;
    submitting = true;
    const btn = document.getElementById("submitBtn");
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = '<span class="loader"></span> Yuborilmoqda';
    }
    if (timerId) clearInterval(timerId);
    timerId = null;
    try {
      const result = await api.post(`/api/mock/${encodeURIComponent(mock.id)}/submit`, {
        student_id: store.student.id,
        answers: collectAnswers(),
        writing: collectWriting(),
        duration: Math.round((Date.now() - startedAt) / 1000),
      });
      invalidateProgress();
      go("/result/" + result.resultId);
    } catch (err) {
      submitting = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = "Yakunlash";
      }
      toast(err.message || "Natijani saqlashda xatolik.", "bad");
      if (auto) {
        toast("Vaqt tugadi, lekin yuborishda xatolik yuz berdi. Qayta urinib ko'ring.", "bad");
      }
    }
  };

  document.getElementById("startBtn").addEventListener("click", () => {
    startedAt = Date.now();
    deadline = startedAt + mock.minutes * 60 * 1000;
    document.querySelector("#runner").classList.remove("hidden");
    document.getElementById("startBtn").closest(".card")?.remove();
    refreshProgress();
    timerId = setInterval(() => {
      const left = Math.round((deadline - Date.now()) / 1000);
      timerEl.textContent = mmss(left);
      timerEl.style.color = left <= 300 ? "var(--bad)" : "";
      if (left <= 0) {
        clearInterval(timerId);
        timerId = null;
        toast("Vaqt tugadi — javoblar yuborilmoqda.", "bad");
        doSubmit(true);
      }
    }, 1000);
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  document.getElementById("submitBtn").addEventListener("click", async () => {
    const answers = collectAnswers();
    const unanswered = totalQuestions - Object.keys(answers).length;
    const writes = collectWriting();
    const missingWriting = writing.filter((t) => !writes[t.id]).length;
    const parts = [];
    if (unanswered > 0) parts.push(`${unanswered} ta savol javobsiz`);
    if (missingWriting > 0) parts.push(`${missingWriting} ta writing topshirig'i bo'sh`);
    if (parts.length) {
      const yes = await confirmDialog(
        `${parts.join(", ")}. Baribir imtihonni yakunlaysizmi?`,
        { ok: "Yakunlash", danger: true }
      );
      if (!yes) return;
    }
    doSubmit(false);
  });

  refreshProgress();
}
