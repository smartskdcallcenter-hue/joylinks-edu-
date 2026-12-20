import { api } from "../api.js";
import { loadCatalog, invalidateProgress, loadProgress, hasAccess, store } from "../store.js";
import {
  esc, setPage, setActiveNav, icons, bandPill, wordCount, toast, confirmDialog,
  hydrateIcons, setShellStats, renderLocked,
} from "../ui.js";

const DRAFT_KEY = "eduprep.draft.";

function readDraft(id) {
  try {
    return localStorage.getItem(DRAFT_KEY + id) || "";
  } catch {
    return "";
  }
}

function saveDraft(id, text) {
  try {
    if (text.trim()) localStorage.setItem(DRAFT_KEY + id, text);
    else localStorage.removeItem(DRAFT_KEY + id);
  } catch {
    /* storage may be unavailable */
  }
}

function criteriaRows(criteria) {
  const labels = {
    task: "Task Achievement",
    coherence: "Coherence & Cohesion",
    lexical: "Lexical Resource",
    grammar: "Grammatical Range",
  };
  return `<div class="grid four" style="margin:12px 0">
    ${Object.entries(criteria || {}).map(([key, val]) => `<div class="rstat">
      <div class="v">${val == null ? "—" : Number(val).toFixed(1)}</div>
      <div class="l">${esc(labels[key] || key)}</div>
    </div>`).join("")}
  </div>`;
}

function feedbackPanel(res) {
  const checklist = (res.checklist || []).map((c) => `
    <div class="row" style="gap:8px;align-items:flex-start">
      <span style="color:${c.ok ? "var(--good)" : "var(--warn)"};display:inline-flex;margin-top:2px">${c.ok ? icons.check : icons.x}</span>
      <span>${esc(c.label)} <span class="tiny muted">— ${esc(c.detail || "")}</span></span>
    </div>`).join("");
  return `<div class="card flat analysis">
    <div class="row" style="gap:8px;flex-wrap:wrap">
      ${bandPill(res.band)}
      <span class="pill ${res.mode === "ai" ? "accent" : ""}">${res.mode === "ai" ? "AI tahlili" : "Lokal tahlil"}</span>
      ${res.warning ? `<span class="pill warn">${esc(res.warning)}</span>` : ""}
    </div>
    ${criteriaRows(res.criteria)}
    <p>${esc(res.feedback || "")}</p>
    ${checklist ? `<div class="stack" style="margin-top:12px">${checklist}</div>` : ""}
    ${(res.improvements || []).length ? `<h3 style="margin:16px 0 8px">Yaxshilash uchun</h3>
      <ul class="block-list">${res.improvements.map((it) => `<li>${esc(it)}</li>`).join("")}</ul>` : ""}
    ${(res.corrections || []).length ? `<h3 style="margin:16px 0 8px">Xatolar</h3>
      <ul class="block-list">${res.corrections.map((c) => `<li><b>${esc(c.original)}</b> → <b>${esc(c.better)}</b>${c.note ? `<span class="tiny muted"> — ${esc(c.note)}</span>` : ""}</li>`).join("")}</ul>` : ""}
    ${res.model ? `<details style="margin-top:14px">
      <summary style="cursor:pointer;font-weight:600">Model javobni ko'rish</summary>
      <div class="passage" style="margin-top:10px">${esc(res.model)}</div>
    </details>` : ""}
  </div>`;
}

export async function Writing() {
  const catalog = await loadCatalog();
  const prompts = catalog.writingPrompts || [];
  setActiveNav("writing");
  setPage("Writing", "IELTS Task 1 va Task 2 · tekshiruv va model javob");

  const app = document.getElementById("app");
  if (!(await hasAccess())) {
    renderLocked(app, "Writing bo'limi obuna talab qiladi.");
    return;
  }
  let activeId = prompts[0]?.id || null;
  let feedback = null;

  const active = () => prompts.find((p) => p.id === activeId);

  const renderList = () => `
    <div class="topic-list">
      ${prompts.map((p) => `<button class="topic-item ${p.id === activeId ? "active" : ""}" data-prompt="${esc(p.id)}">
        <div style="font-weight:600;color:inherit">${esc(p.title || "Task " + p.task)}</div>
        <div class="tiny muted">Task ${p.task} · kamida ${p.minWords} so'z</div>
      </button>`).join("")}
    </div>`;

  const renderEditor = () => {
    const p = active();
    if (!p) {
      return `<article class="card empty"><h2>Topshiriq yo'q</h2><p class="muted">Writing topshiriqlari topilmadi.</p></article>`;
    }
    const draft = readDraft(p.id);
    return `<article class="card">
      <div class="spread" style="margin-bottom:10px">
        <div>
          <span class="eyebrow">IELTS Writing Task ${p.task}</span>
          <h2 style="margin-top:4px">${esc(p.title || "Writing topshirig'i")}</h2>
        </div>
        <span class="pill">Kamida ${p.minWords} so'z</span>
      </div>
      <div class="writing-task">
        <div class="prompt-text">${esc(p.prompt)}</div>
        <textarea class="editor" id="essay" placeholder="Inshongizni shu yerda yozing. Kirish, asosiy fikrlar va xulosa bilan tuzilma yarating...">${esc(draft)}</textarea>
        <div class="editor-meta">
          <span id="wordInfo" class="${wordCount(draft) >= p.minWords ? "over" : ""}">${wordCount(draft)} / ${p.minWords} so'z</span>
          <div class="row" style="gap:8px">
            <button class="btn sm ghost" id="clearBtn">Tozalash</button>
            <button class="btn sm teal" id="checkBtn">${icons.spark}<span>Tekshirish</span></button>
          </div>
        </div>
      </div>
      <div id="writingFeedback"></div>
      <div class="note" style="margin-top:12px">
        Tekshiruv natijasi tarixga saqlanadi va XP beradi. AI kaliti ulangan bo'lsa mazmun bo'yicha to'liq tahlil olasiz; aks holda lokal tekshiruv (so'z soni, tuzilma, bog'lovchilar, grammatika naqshlari) ishlaydi.
      </div>
    </article>`;
  };

  app.innerHTML = `
    <div class="grid two" style="margin-bottom:16px">
      <div>
        <span class="eyebrow">IELTS Writing</span>
        <h1>Insho yozish va tekshirish</h1>
        <p class="muted">Topshiriqni tanlang, insho yozing va band bo'yicha tahlil oling. Model javob bilan solishtirish eng tez o'sish yo'li.</p>
      </div>
      <div class="card flat">
        <div class="row" style="gap:8px;flex-wrap:wrap">
          <span class="pill ${store.hasAiKey ? "good" : "warn"}">${store.hasAiKey ? "AI ulangan" : "Zaxira rejim"}</span>
          <span class="pill">${prompts.length} topshiriq</span>
          <span class="pill">Task 1: 150+</span>
          <span class="pill">Task 2: 250+</span>
        </div>
        <p class="tiny muted" style="margin-top:10px">Insho yozilganda avtomatik qoralama sifatida saqlanadi — sahifadan chiqib ketsangiz ham matn yo'qolmaydi.</p>
      </div>
    </div>

    <div class="chat-wrap">
      <aside class="card">
        <div class="card-title"><h3>Topshiriqlar</h3><span class="pill">${prompts.length}</span></div>
        <div id="promptList">${renderList()}</div>
      </aside>
      <div id="editorArea">${renderEditor()}</div>
    </div>`;

  hydrateIcons(app);

  const bindList = () => {
    app.querySelectorAll("[data-prompt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.dataset.prompt === activeId) return;
        activeId = btn.dataset.prompt;
        feedback = null;
        document.getElementById("promptList").innerHTML = renderList();
        document.getElementById("editorArea").innerHTML = renderEditor();
        bindEditor();
        bindList();
        hydrateIcons(app);
      });
    });
  };

  const bindEditor = () => {
    const p = active();
    if (!p) return;
    const essay = document.getElementById("essay");
    const wordInfo = document.getElementById("wordInfo");
    essay.addEventListener("input", () => {
      const n = wordCount(essay.value);
      wordInfo.textContent = `${n} / ${p.minWords} so'z`;
      wordInfo.classList.toggle("over", n >= p.minWords);
      saveDraft(p.id, essay.value);
    });
    document.getElementById("clearBtn").addEventListener("click", async () => {
      const yes = await confirmDialog("Matn tozalansinmi? Qoralama ham o'chiriladi.", { ok: "Tozalash", danger: true });
      if (!yes) return;
      essay.value = "";
      saveDraft(p.id, "");
      wordInfo.textContent = `0 / ${p.minWords} so'z`;
      wordInfo.classList.remove("over");
      document.getElementById("writingFeedback").innerHTML = "";
      feedback = null;
    });
    document.getElementById("checkBtn").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      const text = essay.value.trim();
      const n = wordCount(text);
      if (n < 20) {
        toast("Kamida 20 so'z yozing — shundan keyin tahlil qilamiz.", "bad");
        return;
      }
      if (n < p.minWords) {
        const yes = await confirmDialog(
          `Tavsiya etilgan hajm ${p.minWords} so'z, siz ${n} so'z yozdingiz. Baribir tekshirasizmi?`,
          { ok: "Tekshirish" }
        );
        if (!yes) return;
      }
      btn.disabled = true;
      btn.innerHTML = '<span class="loader"></span> Tekshirilmoqda';
      try {
        const res = await api.post("/api/writing/feedback", {
          student_id: store.student.id,
          itemId: p.id,
          task: p.task,
          prompt: p.prompt,
          minWords: p.minWords,
          text,
          ai: store.ai,
        });
        feedback = res;
        document.getElementById("writingFeedback").innerHTML = feedbackPanel(res);
        hydrateIcons(document.getElementById("writingFeedback"));
        invalidateProgress();
        loadProgress(true).then(setShellStats).catch(() => {});
        toast("Insho tekshirildi.", "good");
      } catch (err) {
        toast(err.message || "Tekshirishda xatolik.", "bad");
      } finally {
        btn.disabled = false;
        btn.innerHTML = `${icons.spark}<span>Qayta tekshirish</span>`;
      }
    });
  };

  bindList();
  bindEditor();
}
