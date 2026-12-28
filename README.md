# Neş'eli Matematik

İlkokul 1'den Lise 12'ye kadar her sınıf için ayrı seviye belirleme testleri ile TYT, AYT, KPSS, DGS ve ALES sınav testleri sunan çok dilli web uygulaması.

## Özellikler

- **17 Seviye:** İlkokul 1–4, Ortaokul 5–8, Lise 9–12 (her biri `20` soru), TYT, AYT, KPSS, DGS, ALES (her biri `40` soru)
- **Toplam `1323` Soru:** Kolay, orta ve zor dağılımlı soru bankası (`backend/questions.json`)
- **Çok Dilli Arayüz:** Türkçe, Kürtçe, İngilizce, Almanca, Arapça (RTL) ve Çince
- **Grup Sayfaları:** Şirin, Neşeli, Tatlı ve Zirve grupları için ayrı motivasyon ve öneri sayfaları
- **Kayıt API'si:** `POST /register/` ile sonuçları yerel SQLite veritabanına (`backend/users.db`) kaydetme

## Kurulum ve Çalıştırma

### Backend (FastAPI)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend

`frontend/` klasörünü yerel bir HTTP sunucusuyla açın (örn. VS Code Live Server veya Python):

```powershell
cd frontend
python -m http.server 5501 --bind 127.0.0.1
```

Tarayıcıda `http://127.0.0.1:5501/index.html` adresine gidin.
