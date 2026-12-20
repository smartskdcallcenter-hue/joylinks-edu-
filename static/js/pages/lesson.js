import { api } from "../api.js";
import { loadCatalog, invalidateProgress, loadProgress, store, nextLessonAfter } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, ring, icons, toast, confirmDialog, createAudioBox,
  hydrateIcons, setShellStats, formatDate, renderLocked,
} from "../ui.js";

function explainBlock(block) {
  switch (block.type) {
    case "h":
      return `<div class="block-h">${esc(block.text)}</div>`;
    case "formula":
      return `<div class="formula mono">${esc(block.text)}</div>`;
    case "list":
      return `<ul class="block-list">${(block.items || []).map((it) => `<li>${esc(it)}</li>`).join("")}</ul>`;
    case "example":
      return `<div class="example">
        <div class="ex-title">${esc(block.title || "Misol")}</div>
        ${(block.lines || []).map((line) => `<div class="line">${esc(line)}</div>`).join("")}
      </div>`;
    case "tip":
      return `<div class="tip"><div>${esc(block.text)}</div></div>`;
    case "wrong":
      return `<div class="wrong">${esc(block.text || "")}</div>`;
    case "quote":
      return `<blockquote class="block-quote">${esc(block.text || "")}</blockquote>`;
    default:
      return `<p class="block-p">${esc(block.text || "")}</p>`;
  }
}

function videoCard(video, course) {
  if (!video) return "";
  const query = encodeURIComponent(video.query || video.title || "");
  const href = video.id
    ? `https://www.youtube.com/watch?v=${encodeURIComponent(video.id)}`
    : `https://www.youtube.com/results?search_query=${query}`;
  const brand = course === "ielts" ? "IELTS" : "SAT";
  return `<a class="video-card" href="${href}" target="_blank" rel="noopener noreferrer">
    <div class="video-thumb">
      <span class="play-dot">${icons.play}</span>
      <span class="video-len">${video.id ? "video" : "qidiruv"}</span>
    </div>
    <div class="video-body">
      <span class="video-kicker">Video dars · ${brand}</span>
      <h3>${esc(video.title || "Mavzu bo'yicha video")}</h3>
      <p>Mavzuni boshqa tilda, boshqa misollar bilan ko'rib chiqing. Havola YouTube'da yangi oynada ochiladi.</p>
      <div class="row"><span class="btn sm ghost">${icons.video}<span>Videoni ochish</span></span></div>
    </div>
  </a>`;
}

function stepPlayer(visual) {
  const steps = visual?.steps || [];
  if (steps.length < 2) return "";
  return `<section class="vsteps" data-vsteps>
    <div class="vsteps-head">
      <strong>${esc(visual.title || "Qadam-baqadam takrorlash")}</strong>
      <span class="pill" data-vcount>1/${steps.length}</span>
    </div>
    <div class="vsteps-track"><i style="width:${100 / steps.length}%"></i></div>
    ${steps.map((s, i) => `<div class="vstep ${i === 0 ? "active" : ""}" data-step="${i}">
      <div class="vstep-kicker">${esc(s.label || `${i + 1}-qadam`)}</div>
      <div class="vstep-body">${esc(s.text || "")}</div>
    </div>`).join("")}
    <div class="vsteps-foot">
      <button class="btn sm ghost" data-vprev>${icons.chevronLeft}<span>Oldingi</span></button>
      <div class="vstep-dots">${steps.map((_, i) => `<i class="${i === 0 ? "on" : ""}" data-vdot="${i}"></i>`).join("")}</div>
      <button class="btn sm primary" data-vnext>${icons.chevronRight}<span>Keyingi</span></button>
    </div>
  </section>`;
}

function bindSteps(root) {
  const box = root.querySelector("[data-vsteps]");
  if (!box) return;
  const panes = Array.from(box.querySelectorAll("[data-step]"));
  const dots = Array.from(box.querySelectorAll("[data-vdot]"));
  const bar = box.querySelector(".vsteps-track > i");
  const count = box.querySelector("[data-vcount]");
  const next = box.querySelector("[data-vnext]");
  const prev = box.querySelector("[data-vprev]");
  let at = 0;
  const paint = () => {
    panes.forEach((pane, n) => pane.classList.toggle("active", n === at));
    dots.forEach((dot, n) => dot.classList.toggle("on", n === at));
    bar.style.width = `${((at + 1) / panes.length) * 100}%`;
    count.textContent = `${at + 1}/${panes.length}`;
    prev.disabled = at === 0;
    next.disabled = at === panes.length - 1;
    next.innerHTML = next.disabled
      ? `${icons.check}<span>Takrorlash tugadi</span>`
      : `${icons.chevronRight}<span>Keyingi</span>`;
  };
  prev.addEventListener("click", () => { if (at > 0) { at -= 1; paint(); } });
  next.addEventListener("click", () => { if (at < panes.length - 1) { at += 1; paint(); } });
  dots.forEach((dot, n) => dot.addEventListener("click", () => { at = n; paint(); }));
  paint();
}

function renderQuestion(q, index) {
  const n = index + 1;
  if (q.type === "gap") {
    return `<div class="q-card" data-q="${esc(q.id)}">
      <div class="q-head"><span class="q-num">${n}</span><div class="q-text">${esc(q.prompt)}</div></div>
      <input class="gap-input" data-gap="${esc(q.id)}" placeholder="Javobni yozing..." autocomplete="off">
    </div>`;
  }
  const letters = ["A", "B", "C", "D", "E"];
  return `<div class="q-card" data-q="${esc(q.id)}">
    <div class="q-head"><span class="q-num">${n}</span><div class="q-text">${esc(q.prompt)}</div></div>
    <div class="opts">
      ${(q.options || []).map((opt, i) => `<label class="opt">
        <input type="radio" name="${esc(q.id)}" value="${i}">
        <span class="dot"></span>
        <span class="opt-letter">${letters[i] || i + 1}</span>
        <span>${esc(opt)}</span>
      </label>`).join("")}
    </div>
  </div>`;
}

function reviewCard(item, index) {
  const letters = ["A", "B", "C", "D", "E"];
  let answerHtml = "";
  if ((item.type === "mcq" || item.type === "tfng") && item.options?.length) {
    answerHtml = `<div class="opts" style="margin-top:8px">
      ${item.options.map((opt, i) => {
        const isAnswer = opt === item.answer;
        const isUser = opt === item.user && !isAnswer;
        return `<div class="opt ${isAnswer ? "correct" : isUser ? "wrong" : ""}" style="cursor:default">
          <span class="opt-letter">${letters[i] || i + 1}</span><span>${esc(opt)}</span>
          ${isAnswer ? `<span style="margin-left:auto;color:var(--good)">${icons.check}</span>` : ""}
        </div>`;
      }).join("")}
    </div>`;
  } else {
    answerHtml = `<div class="review-ans">
      <span>Sizning javob: <b>${esc(item.user || "—")}</b></span>
      <span>To'g'ri javob: <b>${esc(item.answer)}</b></span>
    </div>`;
  }
  return `<div class="review-item ${item.correct ? "good" : "bad"}">
    <div class="review-top">
      <span class="q-num">${index + 1}</span>
      <span class="pill ${item.correct ? "good" : "bad"}">${item.correct ? "To'g'ri" : "Xato"}</span>
    </div>
    <div class="review-q">${esc(item.prompt)}</div>
    ${answerHtml}
    ${item.explain ? `<div class="review-exp"><b>Tushuntirish:</b> ${esc(item.explain)}</div>` : ""}
  </div>`;
}

export async function Lesson({ id }) {
  const catalog = await loadCatalog();
  const app = document.getElementById("app");
  let lesson;
  try {
    lesson = await api.get("/api/lesson/" + encodeURIComponent(id));
  } catch (err) {
    if (err.status === 403) {
      setPage("Obuna talab qiladi", "");
      renderLocked(app, err.message);
      return;
    }
    throw err;
  }
  const course = catalog.courses.find((c) => c.id === lesson.course);
  const next = nextLessonAfter(catalog, lesson.id);
  const isIelts = lesson.course === "ielts";

  setActiveNav(isIelts ? "ielts" : "sat");
  setPage(lesson.title, `${lesson.skillName} · ${lesson.questions.length} savol`);

  const started = Date.now();
  let submitted = false;

  app.innerHTML = `
    <div class="row" style="margin-bottom:14px">
      <button class="btn ghost sm" data-go="/course/${esc(lesson.course)}">
        <span style="transform:rotate(180deg);display:inline-flex">${icons.arrow}</span> Orqaga
      </button>
      <span class="pill">${esc(course?.name || lesson.course.toUpperCase())}</span>
      <span class="pill">${esc(lesson.skillName)}</span>
      <span class="pill">${lesson.minutes} daqiqa</span>
      <span class="pill ${isIelts ? "accent" : ""}">Bosqich ${lesson.stage}</span>
    </div>

    <div class="lesson-split">
      <div class="lesson-study">
        <header class="lesson-hero">
          <span class="eyebrow">${esc((lesson.section || "").toUpperCase())} · Dars</span>
          <h1>${esc(lesson.title)}</h1>
          <p class="muted" style="max-width:70ch">${esc(lesson.subtitle || "")}</p>
        </header>

        ${videoCard(lesson.video, lesson.course)}
        <div id="audioSlot"></div>
        ${lesson.passage ? `<article class="card section-gap">
          <div class="card-title"><h3>Passage</h3><span class="pill">O'qing</span></div>
          <div class="passage">${esc(lesson.passage)}</div>
        </article>` : ""}

        <article class="card section-gap">
          <div class="card-title"><h3>Tushuntirish</h3><span class="pill accent">0 dan</span></div>
          <div class="stack" id="explainArea">
            ${(lesson.explain || []).map(explainBlock).join("")}
          </div>
        </article>

        ${lesson.visual ? `<div class="section-gap">${stepPlayer(lesson.visual)}</div>` : ""}
      </div>

      <div class="lesson-quiz">
        <div class="spread" style="margin-bottom:12px">
          <h2>Mashq savollari</h2>
          <span class="pill" id="answeredPill">0/${lesson.questions.length}</span>
        </div>
        <div id="quizArea">
          ${lesson.questions.map(renderQuestion).join("")}
          <div class="exam-actions quiz-actions">
            <button class="btn ${isIelts ? "teal" : "primary"} lg" id="submitBtn">Javoblarni tekshirish</button>
            <button class="btn ghost" data-go="/course/${esc(lesson.course)}">Keyinroq davom etaman</button>
          </div>
        </div>
      </div>
    </div>`;

  app.querySelectorAll("[data-go]").forEach((el) => {
    el.addEventListener("click", () => go(el.dataset.go));
  });
  bindSteps(app);
  hydrateIcons(app);

  let audioBox = null;
  if (lesson.audioScript) {
    const slot = document.getElementById("audioSlot");
    audioBox = createAudioBox(lesson.audioScript, {
      maxPlays: 2,
      note: "Brauzer ovozi bilan o'qiladi (2 martagacha)",
    });
    slot.appendChild(audioBox.el);
    const transcript = document.createElement("div");
    transcript.id = "audioTranscript";
    transcript.className = "passage hidden";
    transcript.style.marginTop = "10px";
    transcript.textContent = lesson.audioScript;
    slot.appendChild(transcript);
  }

  const answeredPill = document.getElementById("answeredPill");
  const updateAnswered = () => {
    let n = 0;
    lesson.questions.forEach((q) => {
      if (q.type === "gap") {
        if (app.querySelector(`[data-gap="${CSS.escape(q.id)}"]`)?.value.trim()) n += 1;
      } else if (app.querySelector(`input[name="${CSS.escape(q.id)}"]:checked`)) n += 1;
    });
    answeredPill.textContent = `${n}/${lesson.questions.length}`;
    return n;
  };
  app.addEventListener("change", updateAnswered);
  app.addEventListener("input", (e) => {
    if (e.target.matches(".gap-input")) updateAnswered();
  });

  document.getElementById("submitBtn").addEventListener("click", async () => {
    if (submitted) return;
    const answers = {};
    lesson.questions.forEach((q) => {
      if (q.type === "gap") {
        const value = app.querySelector(`[data-gap="${CSS.escape(q.id)}"]`)?.value.trim();
        if (value) answers[q.id] = value;
      } else {
        const picked = app.querySelector(`input[name="${CSS.escape(q.id)}"]:checked`);
        if (picked) answers[q.id] = Number(picked.value);
      }
    });
    const answered = Object.keys(answers).length;
    if (answered < lesson.questions.length) {
      const yes = await confirmDialog(
        `${lesson.questions.length - answered} ta savol javobsiz qoldi. Shunga qaramay tekshirasizmi?`,
        { ok: "Tekshirish" }
      );
      if (!yes) return;
    }

    const btn = document.getElementById("submitBtn");
    btn.disabled = true;
    btn.innerHTML = '<span class="loader"></span> Tekshirilmoqda';
    try {
      const result = await api.post(`/api/lesson/${encodeURIComponent(lesson.id)}/submit`, {
        student_id: store.student.id,
        answers,
        duration: Math.round((Date.now() - started) / 1000),
      });
      submitted = true;
      audioBox?.revealText(lesson.audioScript);
      invalidateProgress();
      loadProgress(true).then(setShellStats).catch(() => {});

      document.getElementById("quizArea").innerHTML = `
        <div class="card result-hero">
          <div class="tiny muted">NATIJA</div>
          <div class="big">${result.pct}%</div>
          <div class="row" style="justify-content:center;margin-top:10px">
            <span class="pill ${result.passed ? "good" : "warn"}">${result.passed ? "O'tildi" : "Davom eting"}</span>
            <span class="pill">${result.correct}/${result.total} to'g'ri</span>
            <span class="pill accent">+${result.xp} XP</span>
          </div>
          <p class="muted" style="margin-top:12px">${result.passed
            ? "Zo'r! Keyingi darsga o'tishingiz mumkin."
            : "70% dan oshishi uchun tushuntirishni qayta o'qib, xatolarni ko'rib chiqing."}</p>
        </div>
        <div class="tabs" style="margin-top:18px">
          <button class="tab active" data-tab="all">Barcha savollar</button>
          <button class="tab" data-tab="wrong">Xatolar (${result.review.filter((r) => !r.correct).length})</button>
        </div>
        <div id="reviewList"></div>
        <div class="exam-actions">
          ${next ? `<button class="btn ${isIelts ? "teal" : "primary"}" data-go="/lesson/${esc(next.id)}">Keyingi dars ${icons.arrow}</button>` : ""}
          <button class="btn ghost" data-go="/games">O'yin orqali mustahkamlash</button>
          <button class="btn ghost" data-retry>Qayta ishlash</button>
          <button class="btn ghost" data-go="/course/${esc(lesson.course)}">Kursga qaytish</button>
        </div>`;

      const list = document.getElementById("reviewList");
      const paint = (onlyWrong) => {
        const items = result.review
          .map((item, i) => ({ item, i }))
          .filter(({ item }) => !onlyWrong || !item.correct);
        list.innerHTML = items.map(({ item, i }) => reviewCard(item, i)).join("") ||
          '<div class="card empty"><p class="muted">Xatolar yo\'q — barcha savollar to\'g\'ri!</p></div>';
        hydrateIcons(list);
      };
      paint(false);
      document.querySelectorAll("[data-tab]").forEach((tab) => {
        tab.addEventListener("click", () => {
          document.querySelectorAll("[data-tab]").forEach((t) => t.classList.toggle("active", t === tab));
          paint(tab.dataset.tab === "wrong");
        });
      });
      app.querySelector("[data-retry]").onclick = () => go("/lesson/" + lesson.id);
      app.querySelectorAll("[data-go]").forEach((el) => {
        el.onclick = () => go(el.dataset.go);
      });
      window.scrollTo({ top: 0, behavior: "smooth" });
      toast(result.passed ? "Dars muvaffaqiyatli yakunlandi!" : "Natija saqlandi. Xatolarni ko'rib chiqing.", result.passed ? "good" : "");
    } catch (err) {
      btn.disabled = false;
      btn.textContent = "Javoblarni tekshirish";
      toast(err.message || "Natijani saqlashda xatolik.", "bad");
    }
  });
}
