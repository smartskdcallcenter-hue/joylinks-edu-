# Joylinks Edu — SAT va IELTS tayyorlov platformasi

SAT va IELTS ni **noldan boshlab** o'rganish uchun to'liq mahalliy platforma:
darslar, mock imtihonlar, tahlil, IELTS Speaking AI suhbatdosh, Writing tekshiruvi
va progress/daraja tizimi.

Tushuntirishlar **o'zbek tilida**, savollar va imtihon materiallari **ingliz tilida**.

## Tez ishga tushirish (Windows)

1. `run.bat` faylini ikki marta bosing.
2. Birinchi ishga tushirishda virtual muhit va kutubxonalar avtomatik o'rnatiladi.
3. Brauzerda `http://127.0.0.1:8000` ochiladi.

To'xtatish: konsol oynasida `Ctrl+C`.

## Qo'lda ishga tushirish

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Windows
# .venv/bin/pip install -r requirements.txt       # macOS/Linux

python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Keyin brauzerda: <http://127.0.0.1:8000>

## Nimalar bor

### SAT
- 12 dars, 4 bosqichli yo'l xaritasi, 70 mashq savoli (har birida izoh).
- 2 ta to'liq mock: Reading & Writing + Math (30 savol, 38 daqiqa).
- Rasmiy shkala: 200–1600 ball, bo'limlar 200–800.
- Natijada bo'limlar, skillar va har bir savol tahlili.

### IELTS
- 7 dars: Listening (Part 1 va Part 4), Reading (TFNG, matching headings), Writing Task 1/2, Speaking strategiyalari.
- 2 ta mock (95 daqiqa): Listening audio + Reading passage + Writing topshiriqlari.
- Listening/Reading uchun 40 ballik shkaladan band hisoblanadi; Writing bandi baholangach umumiy bandga qo'shiladi.
- 2 ta mustaqil Writing topshirig'i (model javob bilan).
- 17 ta Speaking mavzusi: Part 1 (8), Part 2 cue card (6), Part 3 (3).

### Speaking AI
- Brauzer mikrofoni (Web Speech API) + examiner ovozi (TTS).
- AI examiner savol beradi, javobni tahlil qiladi, xatolarni ko'rsatadi.
- API kaliti bo'lmasa ham ishlaydi: savollar ketma-ketligi va lokal tahlil (fluency, lug'at, grammatika, filler/linker).
- Yakunda 4 mezon bo'yicha band hisoboti.

### Writing
- Task 1 va Task 2 uchun tahrirlagich, so'z sanagichi, qoralama avtosaqlash.
- AI yoki lokal tekshiruv: mezonlar, checklist, xatolar, yaxshilash bo'yicha maslahat.
- Model javob bilan solishtirish.

### Progress
- XP, 7 daraja (Boshlovchi → Chempion), kunlik seriya.
- Haftalik faollik grafigi, bosqichlar progressi.
- Skill mastery — eng kuchsiz ko'nikmalar yuqorida va maslahat bilan.
- Natijalar tarixi va mock natijalari.

## AI kalitni ulash (ixtiyoriy)

**Sozlamalar → AI ulanishi** bo'limida:

- OpenAI yoki OpenAI-compatible: kalit `sk-...`, model masalan `gpt-4o-mini`, base URL ixtiyoriy.
- Google Gemini: kalit `AIza...`, model masalan `gemini-2.0-flash`.

Muhim: kalit faqat brauzeringizda (`localStorage`) saqlanadi va har bir so'rovda
serverga yuboriladi; serverda saqlanmaydi. "Ulanishni tekshirish" tugmasi bilan
tekshirib ko'ring. Kalit bo'lmasa hamma narsa lokal rejimda ishlaydi.

## Ovoz uchun talablar

- Chrome yoki Edge tavsiya etiladi.
- Mikrofon uchun brauzer ruxsatini bering.
- Listening audio brauzer TTS orqali o'qiladi (max 2 marta tinglash).
- `http://127.0.0.1` manzilida ishlatilsa mikrofon ruxsati osonroq beriladi
  (HTTPS faqat tashqi serverga chiqarilganda kerak bo'ladi).

## Loyiha tuzilishi

```
backend/
  main.py       FastAPI marshrutlari
  db.py         SQLite (data/edu.db)
  content.py    kontent yuklash, javoblarni yashirish
  scoring.py    tekshirish, SAT/IELTS baholash, progress
  coach.py      lokal speaking/writing tahlili (kalitsiz rejim)
  ai.py         OpenAI-compatible va Gemini integratsiyasi
content/        SAT/IELTS darslari, mocklar, speaking mavzulari (JSON)
static/         index.html, CSS va JS (build talab qilmaydi)
run.bat/run.sh  ishga tushirish skriptlari
data/edu.db     o'quvchilar va natijalar bazasi (avtomatik yaratiladi)
```

## Ma'lumotlar va maxfiylik

- O'quvchi profili va natijalar `data/edu.db` faylida saqlanadi.
- Xuddi shu ism bilan qayta kirilsa, progress tiklanadi.
- Butun bazani tozalash uchun serverni to'xtatib, `data/edu.db` faylini o'chirish kifoya
  (keyingi ishga tushirishda yangi baza yaratiladi).
- Javoblar topshirilgunga qadar API orqali yashiriladi (`answer`, `accepted`, `explain`,
  writing `model` maydonlari berilmaydi).

## Vercel'da ishga tushirish (bulut)

Serverless muhitda disk vaqtinchalik, uzoq ishlovchi jarayon esa umuman bo'lmaydi.
Shuning uchun bulut rejimida:

- ma'lumotlar Postgres'da (Neon) saqlanadi — `DATABASE_URL` o'rnatilsa Postgres,
  o'rnatilmasa lokal SQLite ishlaydi;
- bot webhook orqali ishlaydi (`POST /api/telegram/webhook`), polling bot kerak emas;
- sayt kirish kodi bilan yopiladi (`ACCESS_CODE`), xato urinishlar 5 tadan keyin
  10 daqiqaga bloklanadi.

Tartib:

1. Reponi Vercel'ga import qiling (Framework Preset: FastAPI).
2. Environment Variables qo'shing: `DATABASE_URL`, `ACCESS_CODE`, `ADMIN_SETUP_SECRET`,
   `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `WEBAPP_URL`.
3. Deploy qiling, so'ng `WEBAPP_URL` ga Vercel manzilini yozib qayta deploy qiling.
4. Lokal ma'lumotlarni ko'chiring: `python tools/migrate_to_postgres.py`
   (skript SQLite fayllarini faqat o'qiydi va takror ishga tushirish xavfsiz).
5. Polling botni to'xtatib, webhook o'rnating:
   `WEBAPP_URL=https://... python tools/set_webhook.py`.

Admin paroli bazada saqlangan. Agar u yo'qolsa, birinchi sozlashni faqat shu sarlavha bilan
yuborish mumkin: `x-admin-setup-secret: <ADMIN_SETUP_SECRET>`.

