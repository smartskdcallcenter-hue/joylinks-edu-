import { loadCatalog, loadProgress, store, findLessonMeta, findMockMeta, initials } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, setShellStats, ring, bar, barRow, pctPill, bandPill,
  formatDate, icons, compact,
} from "../ui.js";

const WEEKDAYS = ["Ya", "Du", "Se", "Cho", "Pa", "Ju", "Sh"];

function greeting() {
  const h = new Date().getHours();
  if (h < 6) return "Xayrli tun";
  if (h < 12) return "Xayrli tong";
  if (h < 18) return "Xayrli kun";
  return "Xayrli kech";
}

function courseCard(course, progressCourse, catalog) {
  const next = progressCourse?.nextLesson;
  const done = progressCourse?.completedLessons || 0;
  const total = progressCourse?.totalLessons || course.lessons.length;
  const pct = progressCourse?.pct || 0;
  const color = course.color || "var(--accent)";
  return `
    <article class="card course-card" style="--c:${esc(color)}">
      <div class="top">
        <div>
          <div class="course-name">${esc(course.name)}</div>
          <div class="course-tag">${esc(course.tagline)}</div>
        </div>
        ${ring(pct, { size: 78, cls: course.id === "ielts" ? "ielts" : "" })}
      </div>
      <div class="course-stats">
        <div><b>${done}/${total}</b>darslar</div>
        <div><b>${progressCourse?.mocksDone || 0}/${progressCourse?.mocksTotal || course.mocks.length}</b>mocklar</div>
        <div><b>${course.sections.length}</b>bo'lim</div>
      </div>
      ${bar(pct, course.id === "ielts" ? "teal" : "")}
      <div class="course-foot">
        <span class="tiny muted">${next ? "Keyingi: " + esc(next.title) : "Barcha darslar yakunlangan"}</span>
        <button class="btn sm ${course.id === "ielts" ? "teal" : "primary"}" data-course="${esc(course.id)}">
          ${next ? "Davom ettirish" : "Kursni ko'rish"}
        </button>
      </div>
    </article>`;
}

function recentTitle(r, catalog) {
  if (r.kind === "lesson") {
    const found = findLessonMeta(catalog, r.item);
    return found ? found.lesson.title : r.item;
  }
  if (r.kind === "mock") {
    const found = findMockMeta(catalog, r.item);
    return found ? found.mock.title : r.item;
  }
  if (r.kind === "writing") {
    const p = (catalog.writingPrompts || []).find((x) => x.id === r.item);
    if (p) return "Writing: " + p.title;
    if (r.item.includes("::")) return "Mock insho baholandi";
    return "Writing mashqi";
  }
  if (r.kind === "speaking") return "Speaking sessiyasi";
  if (r.kind === "game") return r.item === "game:vocab" ? "Lug'at o'yini" : "Gap tuzish o'yini";
  return r.item;
}

const KIND_LABEL = { lesson: "Dars", mock: "Mock", writing: "Yozuv", speaking: "Nutq", game: "O'yin" };

export async function Home() {
  setActiveNav("home");
  setPage("Bosh sahifa", "Bugungi reja va umumiy progress");
  const app = document.getElementById("app");
  app.innerHTML = `<div class="card"><div class="skeleton" style="width:40%;margin-bottom:12px"></div><div class="skeleton" style="width:75%"></div></div>`;

  const [catalog, progress] = await Promise.all([loadCatalog(), loadProgress()]);
  setShellStats(progress);

  const sat = progress.courses.find((c) => c.id === "sat");
  const ielts = progress.courses.find((c) => c.id === "ielts");
  const satCourse = catalog.courses.find((c) => c.id === "sat");
  const ieltsCourse = catalog.courses.find((c) => c.id === "ielts");
  const nextSat = sat?.nextLesson;
  const nextIelts = ielts?.nextLesson;
  const todayXp = progress.week?.[progress.week.length - 1]?.xp || 0;
  const maxWeek = Math.max(60, ...(progress.week || []).map((d) => d.xp));
  const weak = (progress.mastery || []).filter((m) => m.total >= 2).slice(0, 3);
  const recent = (progress.recent || []).slice(0, 5);

  const continueHref = nextSat ? `/lesson/${nextSat.id}` : nextIelts ? `/lesson/${nextIelts.id}` : satCourse?.mocks?.[0] ? `/mock/${satCourse.mocks[0].id}` : "/course/sat";
  const continueLabel = nextSat || nextIelts ? "O'qishni davom ettirish" : "Mock topshirish";

  app.innerHTML = `
    <section class="hero">
      <div class="hero-main">
        <span class="eyebrow">Bugungi reja</span>
        <h1>${esc(greeting())}, ${esc(store.student?.name?.split(" ")[0] || "o'quvchi")}</h1>
        <p>SAT va IELTS yo'lingiz bitta joyda: noldan boshlab, har bir dars, mock va tahlil bilan yuqori natijaga. Kuniga 20–30 daqiqa yetarli.</p>
        <div class="hero-actions">
          <button class="btn primary lg" data-go="${esc(continueHref)}">${icons.arrow}<span>${continueLabel}</span></button>
          <button class="btn ghost lg" data-go="/speaking">${icons.mic}<span>Speaking mashqi</span></button>
        </div>
      </div>
      <div class="hero-side">
        <div class="stat-tile">
          <div class="ico">${icons.spark}</div>
          <div><div class="val">${progress.level?.level ?? 1}-daraja</div><div class="lbl">${esc(progress.level?.title || "Boshlovchi")} · ${compact(progress.xp)} XP</div></div>
        </div>
        <div class="stat-tile">
          <div class="ico">${icons.chart}</div>
          <div><div class="val">${todayXp} XP</div><div class="lbl">bugun · maqsad 100 XP</div></div>
        </div>
        <div class="stat-tile">
          <div class="ico">${icons.sat}</div>
          <div><div class="val">${progress.streak} kun</div><div class="lbl">uzluksiz mashq seriyasi</div></div>
        </div>
      </div>
    </section>

    <div class="grid two">
      ${satCourse ? courseCard(satCourse, sat, catalog) : ""}
      ${ieltsCourse ? courseCard(ieltsCourse, ielts, catalog) : ""}
    </div>

    <article class="card spread section-gap">
      <div><h2>Lug'at va sinonimlar</h2><p class="muted">SAT va IELTS mashqlari uchun 10 000+ so'z: inglizcha ta'riflar, ma'noga mos sinonimlar va talaffuz.</p></div>
      <button class="btn primary" data-go="/vocabulary">Lug'atni ochish</button>
    </article>

    <article class="card spread section-gap">
      <div><h2>O'yinlar</h2><p class="muted">Darsni tugatgach gap tuzish va lug'at o'yinlari orqali mavzuni mustahkamlang — har to'g'ri javob XP beradi.</p></div>
      <button class="btn primary" data-go="/games">O'yinni boshlash</button>
    </article>

    <div class="grid two section-gap">
      <article class="card">
        <div class="card-title">
          <h2>IELTS Speaking AI</h2>
          <span class="pill accent">${store.hasAiKey ? "AI examiner" : "zaxira rejim"}</span>
        </div>
        <p class="muted">Part 1, 2 va 3 bo'yicha haqiqiy imtihon kabi suhbat. Mikrofon bilan gapiring — AI savol beradi, xatolarni tuzatadi va band baho beradi.</p>
        <div class="row" style="margin-top:14px">
          <button class="btn teal" data-go="/speaking">${icons.mic}<span>Suhbatni boshlash</span></button>
          <span class="tiny muted">${catalog.speaking?.topics?.length || 0} mavzu</span>
        </div>
      </article>
      <article class="card">
        <div class="card-title">
          <h2>Writing tekshiruvi</h2>
          <span class="pill">${catalog.writingPrompts?.length || 0} topshiriq</span>
        </div>
        <p class="muted">Task 1 va Task 2 yozing. So'z soni, tuzilma, bog'lovchilar tekshiriladi; AI kaliti ulangan bo'lsa to'liq band tahlili olasiz.</p>
        <div class="row" style="margin-top:14px">
          <button class="btn ghost" data-go="/writing">${icons.pen}<span>Yozishni mashq qilish</span></button>
        </div>
      </article>
    </div>

    <div class="grid two section-gap">
      <article class="card">
        <div class="card-title"><h2>Haftalik faollik</h2><span class="pill">${compact(progress.xp)} XP</span></div>
        <div class="bars">
          ${(progress.week || []).map((d) => {
            const dt = new Date(d.date + "T00:00:00");
            const h = Math.max(4, Math.round((d.xp / maxWeek) * 100));
            return `<div class="bar-col" title="${d.xp} XP"><div class="b" style="height:${h}%"></div><div class="d">${WEEKDAYS[dt.getDay()]}</div></div>`;
          }).join("")}
        </div>
      </article>
      <article class="card">
        <div class="card-title"><h2>Kuchaytirish kerak</h2><span class="pill warn">ustuvor</span></div>
        ${weak.length ? weak.map((m) => `
          <div class="bar-row">
            <div class="lbl"><span>${esc(m.name)}</span><b>${m.pct}%</b></div>
            ${bar(m.pct, m.pct < 50 ? "bad" : m.pct < 70 ? "" : "good")}
            <div class="advice">${esc(m.advice || "")}</div>
          </div>`).join("") : `<p class="muted">Birinchi darsni tugatganingizdan so'ng shu yerda kuchli va kuchsiz mavzular ko'rinadi.</p>`}
      </article>
    </div>

    <article class="card section-gap">
      <div class="card-title"><h2>So'nggi natijalar</h2><button class="link-btn" data-go="/progress">Barchasi</button></div>
      ${recent.length ? recent.map((r) => {
        const link = r.kind === "mock" ? `/result/${r.id}` : r.kind === "lesson" ? `/lesson/${r.item}` : r.kind === "writing" ? "/writing" : r.kind === "game" ? "/games" : "/speaking";
        const badge = r.kind === "writing" || r.kind === "speaking" ? bandPill(parseFloat(String(r.headline).replace(/[^0-9.]/g, "")) || null) : pctPill(r.pct);
        return `<div class="recent-row" data-go="${link}" style="cursor:pointer">
          <span class="recent-kind">${esc(KIND_LABEL[r.kind] || r.kind)}</span>
          <div class="grow"><div>${esc(recentTitle(r, catalog))}</div><div class="tiny muted">${esc(r.course?.toUpperCase() || "")} · ${formatDate(r.date)}</div></div>
          ${badge}
        </div>`;
      }).join("") : `<p class="muted">Hali natija yo'q. Birinchi darsdan boshlang.</p>`}
    </article>`;

  app.querySelectorAll("[data-go]").forEach((el) => {
    el.addEventListener("click", () => go(el.dataset.go));
  });
  app.querySelectorAll("[data-course]").forEach((btn) => {
    btn.addEventListener("click", () => go("/course/" + btn.dataset.course));
  });
}
