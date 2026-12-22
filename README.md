# 🎮 GOLD_SHOP — Standoff 2 Telegram Do‘kon Boti

**GOLD_SHOP** (`@gold_shop_uzz_bot`) — Standoff 2 o‘yinchilari uchun Gold sotib olish, buyurtmalarni kuzatish, to‘lov cheklarini yuborish hamda **Owner** va **Developer** panellari orqali to‘liq boshqariladigan professional Telegram bot.

## ✨ Imkoniyatlar

- **Mijozlar uchun:** Gold paketlarini tanlash, Standoff 2 ID kiritish, promokod qo‘llash, to‘lov rekvizitlarini olish va chek rasmini yuborish, buyurtma holatini kuzatish, fikr qoldirish, 3 ta til (`🇺🇿 O‘zbek`, `🇷🇺 Русский`, `🇬🇧 English`).
- **Owner Admin Paneli (10 ta bo‘lim):** Boshqaruv paneli, Buyurtmalar (8 ta holat), Mahsulotlar va narxlar, Mijozlar (Ban/Unban), To‘lov cheklarini tasdiqlash/rad etish va rekvizitlar, Promokodlar, Fikrlar moderatsiyasi, Statistika, Administratorlar, Bot sozlamalari.
- **Developer Texnik Paneli:** Tizim holati, Xatoliklar jurnali, Texnik diagnostika, Ma’lumotlar bazasini zaxiralash (`backups/`), Konfiguratsiya, Funksiyalar sinovi.
- **Xavfsizlik:** Barcha rollar faqat `Telegram ID` orqali tekshiriladi, parol so‘ralmaydi, to‘lovlar faqat Owner tomonidan qo‘lda tasdiqlanadi.

---

## 💻 Windows Kompyuterda Ishga Tushirish Bo‘yicha Qo‘llanma

### 1. Loyiha papkasiga kiring
```powershell
cd C:\Users\User\.gemini\antigravity\scratch\GOLD_SHOP
```

### 2. Virtual muhitni faollashtiring (allaqachon yaratilgan)
```powershell
.\.venv\Scripts\Activate.ps1
```
*(Agar PowerShell ruxsat bermasa, avval `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` buyrug‘ini bajaring yoki to‘g‘ridan-to‘g‘ri `.\.venv\Scripts\python.exe` dan foydalaning.)*

### 3. `.env` faylini sozlang
`.env.example` faylidan nusxa olib `.env` yarating:
```powershell
Copy-Item .env.example .env
```
So‘ng `.env` faylini ochib quyidagilarni kiriting:
- `BOT_TOKEN` — `@BotFather` dan olingan bot tokeni
- `OWNER_IDS` — Owner (do‘stingiz) Telegram ID raqami
- `DEVELOPER_IDS` — Developer (sizning) Telegram ID raqamingiz

*(Telegram ID ni bilish uchun Telegramda `@userinfobot` ga `/start` bosing.)*

### 4. Botni ishga tushiring
```powershell
.\.venv\Scripts\python.exe bot.py
```

### 5. Testlarni ishga tushirish
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 🗄 PostgreSQL ga o‘tish (kelajak uchun)
`.env` faylida `DATABASE_URL` ni o‘zgartirish kifoya:
```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/gold_shop
```
Va `pip install asyncpg` o‘rnatiladi.
