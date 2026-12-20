import { api } from "../api.js";
import { loadSubscription, invalidateSubscription } from "../store.js";
import { esc, setPage, setActiveNav, toast, formatDate, icons } from "../ui.js";

function money(value) {
  const n = Number(value || 0);
  if (!n) return "Narxni admin belgilaydi";
  return `${new Intl.NumberFormat("ru-RU").format(n)} so'm`;
}

function telegramLink(handle) {
  const clean = String(handle || "").replace(/^@/, "").trim();
  return clean ? `https://t.me/${encodeURIComponent(clean)}` : "";
}

export async function Subscription() {
  setActiveNav("subscription");
  setPage("Obuna", "To'lov, tariflar va kirish holati");
  const app = document.getElementById("app");

  const paint = async () => {
    const sub = await loadSubscription(true);
    const plans = sub.plans || [];
    const pay = sub.payment || {};
    const tg = telegramLink(pay.telegram);

    app.innerHTML = `
      <div class="page-head">
        <div>
          <span class="eyebrow">Obuna</span>
          <h1>To'liq kirish</h1>
          <p class="muted" style="max-width:65ch">Birinchi dars va birinchi mock bepul. Qolgan darslar, mocklar, Speaking va Writing obuna orqali ochiladi.</p>
        </div>
        <span class="pill ${sub.access ? "good" : "warn"}">${sub.access ? "Obuna faol" : "Bepul rejim"}</span>
      </div>

      ${sub.access ? `<div class="note good" style="margin-bottom:18px">
        <b>Kirish ochilgan.</b>${sub.plan ? ` Tarif: ${esc(sub.plan)}.` : ""}${sub.expiresAt ? ` Amal qilish muddati: ${esc(formatDate(sub.expiresAt))}.` : " Muddat cheklanmagan."}
      </div>` : `<div class="ai-banner" style="margin-bottom:18px">
        <span class="ico">${icons.lightbulb}</span>
        <div class="grow">
          <b>Hozir bepul rejimdasiz</b>
          <div class="tiny muted">Faqat birinchi dars va birinchi mock ochiq. To'lovdan keyin barcha darslar, mocklar, Speaking va Writing ochiladi.</div>
        </div>
      </div>`}

      <div class="grid three">
        ${plans.map((p) => `<article class="card">
          <div class="card-title"><h3>${esc(p.title)}</h3><span class="pill accent">${p.days} kun</span></div>
          <div style="font-size:24px;font-weight:700;margin:6px 0 12px">${esc(money(p.price))}</div>
          <button class="btn primary sm" data-claim="${esc(p.id)}" ${sub.access ? "disabled" : ""}>To'lov qildim</button>
        </article>`).join("")}
      </div>

      <article class="card section-gap">
        <div class="card-title"><h3>To'lov tartibi</h3><span class="pill">Karta orqali</span></div>
        <ol class="block-list">
          <li>Quyidagi kartaga to'lov qiling: <b class="mono">${esc(pay.card || "")}</b> — ${esc(pay.holder || "")}</li>
          <li>Chek (skrinshot) ni Telegram orqali ${tg ? `<a href="${tg}" target="_blank" rel="noopener noreferrer">${esc(pay.telegram || "")}</a>` : esc(pay.telegram || "")} ga yuboring</li>
          <li>Yuqoridagi tarifdan "To'lov qildim" tugmasini bosing — admin tasdiqlagach kirish ochiladi</li>
        </ol>
        <div class="row" style="margin-top:12px;flex-wrap:wrap">
          <button class="btn ghost sm" id="copyCard">${icons.check}<span>Kartani nusxalash</span></button>
          ${tg ? `<a class="btn ghost sm" href="${tg}" target="_blank" rel="noopener noreferrer">Telegramni ochish</a>` : ""}
        </div>
        <p class="tiny muted" style="margin-top:12px">To'lov tasdiqlangach sizga shu telefon raqam va parol orqali kirish davom etadi.</p>
      </article>`;

    app.querySelector("#copyCard")?.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(String(pay.card || "").replace(/\s+/g, ""));
        toast("Karta raqami nusxalandi.", "good");
      } catch {
        toast("Nusxalab bo'lmadi — raqamni qo'lda yozing.", "bad");
      }
    });

    app.querySelectorAll("[data-claim]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        btn.disabled = true;
        btn.innerHTML = '<span class="loader"></span> Yuborilmoqda';
        try {
          await api.post("/api/subscription/claim", { plan: btn.dataset.claim, note: "Chek Telegram orqali yuborildi" });
          invalidateSubscription();
          toast("So'rov yuborildi. Admin tasdiqlagach obuna ochiladi.", "good");
          await paint();
        } catch (err) {
          toast(err.message || "Yuborishda xatolik.", "bad");
          btn.disabled = false;
          btn.textContent = "To'lov qildim";
        }
      });
    });
  };

  await paint();
}
