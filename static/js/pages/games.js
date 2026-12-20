import { api } from "../api.js";
import { invalidateProgress, loadProgress } from "../store.js";
import { esc, setPage, setActiveNav, toast, setShellStats } from "../ui.js";

export async function Games() {
  setActiveNav("games");
  setPage("O'yinlar", "Gap tuzish va lug'atni mustahkamlash");
  const app = document.getElementById("app");

  let mode = "sentence";
  let items = [];
  const answers = {};

  const load = async () => {
    const data = await api.get(`/api/games/${mode}?count=6`);
    items = data.items || [];
    Object.keys(answers).forEach((k) => delete answers[k]);
  };

  const splitRef = (value) => {
    const cut = value.lastIndexOf(":");
    return [value.slice(0, cut), Number(value.slice(cut + 1))];
  };

  const sentenceText = (id) => (answers[id] || []).map((i) => items.find((it) => it.id === id).tokens[i]).join(" ");

  const render = () => {
    const body = mode === "sentence"
      ? items.map((it, n) => {
        const chosen = answers[it.id] || [];
        return `<article class="card game-card">
          <div class="spread">
            <b>${n + 1}. ${esc(it.word)}</b>
            <span class="tiny muted">so'zlarni tartib bilan bosing</span>
          </div>
          <div class="game-answer">${chosen.length
            ? chosen.map((idx) => `<button class="token on" data-back="${esc(it.id)}:${idx}">${esc(it.tokens[idx])}</button>`).join("")
            : '<span class="tiny muted">Javob shu yerda yig\'iladi</span>'}</div>
          <div class="game-pool">${it.tokens.map((tok, idx) => `<button class="token" data-pick="${esc(it.id)}:${idx}" ${chosen.includes(idx) ? "disabled" : ""}>${esc(tok)}</button>`).join("")}</div>
        </article>`;
      }).join("")
      : items.map((it, n) => `<article class="card game-card">
          <div class="spread"><b>${n + 1}. ${esc(it.word)}</b><span class="tiny muted">to'g'ri ma'noni tanlang</span></div>
          <div class="opts">
            ${it.options.map((opt) => `<label class="opt">
              <input type="radio" name="g-${esc(it.id)}" value="${esc(opt)}" ${answers[it.id] === opt ? "checked" : ""}>
              <span class="dot"></span><span>${esc(opt)}</span>
            </label>`).join("")}
          </div>
        </article>`).join("");

    app.innerHTML = `
      <div class="page-head">
        <div>
          <span class="eyebrow">O'yinlar</span>
          <h1>Mavzuni mustahkamlash</h1>
          <p class="muted" style="max-width:65ch">Darsni tugatgach shu o'yinlar orqali so'z va gaplarni eslab qoling. Har to'g'ri javob XP beradi.</p>
        </div>
        <div class="tabs" id="gameTabs">
          <button class="tab ${mode === "sentence" ? "active" : ""}" data-mode="sentence">Gap tuzish</button>
          <button class="tab ${mode === "vocab" ? "active" : ""}" data-mode="vocab">Lug'at</button>
        </div>
      </div>
      <div id="gameArea">${body}</div>
      <div class="exam-actions">
        <button class="btn primary lg" id="checkBtn">Tekshirish</button>
        <button class="btn ghost" id="newBtn">Boshqa savollar</button>
      </div>
      <div id="gameResult"></div>`;

    app.querySelectorAll("[data-mode]").forEach((tab) => {
      tab.addEventListener("click", async () => {
        if (tab.dataset.mode === mode) return;
        mode = tab.dataset.mode;
        await load();
        render();
      });
    });

    app.querySelectorAll("[data-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [id, idx] = splitRef(btn.dataset.pick);
        answers[id] = [...(answers[id] || []), idx];
        render();
      });
    });
    app.querySelectorAll("[data-back]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [id, idx] = splitRef(btn.dataset.back);
        answers[id] = (answers[id] || []).filter((i) => i !== idx);
        render();
      });
    });
    app.querySelectorAll("input[type=radio]").forEach((input) => {
      input.addEventListener("change", () => {
        answers[input.name.replace(/^g-/, "")] = input.value;
      });
    });

    app.querySelector("#newBtn").addEventListener("click", async () => {
      await load();
      render();
    });

    app.querySelector("#checkBtn").addEventListener("click", submit);
  };

  const submit = async () => {
    const payload = {};
    if (mode === "sentence") {
      items.forEach((it) => {
        const text = sentenceText(it.id);
        if (text) payload[it.id] = text;
      });
    } else {
      items.forEach((it) => {
        if (answers[it.id]) payload[it.id] = answers[it.id];
      });
    }
    if (!Object.keys(payload).length) {
      toast("Avval javoblarni to'ldiring.", "bad");
      return;
    }
    const btn = app.querySelector("#checkBtn");
    btn.disabled = true;
    btn.innerHTML = '<span class="loader"></span> Tekshirilmoqda';
    try {
      const res = await api.post("/api/games/submit", { game: mode, answers: payload });
      invalidateProgress();
      loadProgress(true).then(setShellStats).catch(() => {});
      app.querySelector("#gameResult").innerHTML = `
        <div class="card result-hero">
          <div class="tiny muted">NATIJA</div>
          <div class="big">${res.pct}%</div>
          <div class="row" style="justify-content:center;margin-top:8px">
            <span class="pill">${res.correct}/${res.total} to'g'ri</span>
            <span class="pill accent">+${res.xp} XP</span>
          </div>
        </div>
        <div class="stack" style="margin-top:14px">
          ${res.review.map((r) => `<div class="correction">
            <div><span class="pill ${r.correct ? "good" : "bad"}">${r.correct ? "To'g'ri" : "Xato"}</span> <b>${esc(r.word)}</b></div>
            <div class="note">${esc(r.answer)}</div>
          </div>`).join("")}
        </div>`;
      app.querySelector("#gameArea").querySelectorAll("button, input").forEach((el) => { el.disabled = true; });
      toast(`+${res.xp} XP qo'shildi.`, "good");
      window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
    } catch (err) {
      toast(err.message || "Tekshirishda xatolik.", "bad");
      btn.disabled = false;
      btn.textContent = "Tekshirish";
    }
  };

  try {
    await load();
    render();
  } catch (err) {
    app.innerHTML = `<div class="card empty"><p class="muted">${esc(err.message || "O'yinni yuklab bo'lmadi.")}</p></div>`;
  }
}
