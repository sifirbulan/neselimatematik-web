# Neş'eli Matematik

İlkokul 1'den Lise 12'ye kadar her sınıf için ayrı seviye belirleme testleri ile TYT, AYT, KPSS, DGS ve ALES sınav testleri sunan çok dilli web uygulaması.

## Özellikler

- **Fantastik Giriş Animasyonu:** NEŞ logosundaki mavi kuşun ve kırmızı **NEŞ** ikonunun ekrana inip `tak tak` sesiyle dokunuş animasyonu
- **Düzgün Altıgen Seviye Seçici:** `İlkokul`, `Ortaokul`, `Lise` ve `Sınavlar` ana altıgenleri ile altlarında açılan sınıf/sınav altıgenleri
- **17 Seviye:** İlkokul 1–4, Ortaokul 5–8, Lise 9–12 (her biri `20` soru), TYT, AYT, KPSS, DGS, ALES (her biri `40` soru)
- **Toplam `3108` Soru:** Kolay, orta ve zor dağılımlı, matematiksel olarak doğrulanmış soru bankası (`backend/questions.json`)
- **Çoktan Seçmeli ve Net Hesabı:**
  - İlkokul (`1–4`): `3` şıklı (`A–C`), yanlış doğruyu götürmez
  - Ortaokul (`5–8`): `4` şıklı (`A–D`), `3` yanlış `1` doğruyu götürür
  - Lise (`9–12`) ve Sınavlar (`TYT, AYT, KPSS, DGS, ALES`): `5` şıklı (`A–E`), `4` yanlış `1` doğruyu götürür
  - `Boş Bırak / Geç`, klavye kısayolları (`A–E` / `1–5` / `Sağ Ok`), `Doğru / Yanlış / Boş / Net` kartları ve renkli **Cevap Anahtarı**
  - Sınav sırasında yanlış veya boş geçilen sorularda doğru cevap gizlenir
  - Sınav sonunda **3 grafikli analiz** (dağılım halkası, zorluk bazlı başarı çubukları, kümülatif doğruluk trendi), **kişiselleştirilmiş tavsiyeler** ve **PDF Sınav Analiz Raporu** (`window.print()` ile vektörel A4 çıktı)
  - Soruların altında **kareli çizim tahtası** (renkler, silgi, geri al, temizle) ve **matematik sembollü işlem notu alanı**; yapılan çizim ve notlar sonuç tablosu ve PDF analizinde gösterilir
- **Otomatik Çok Dilli Çeviri:** Türkçe, Kürtçe, İngilizce, Almanca, Arapça (RTL) ve Çince; önbellekli soru ve cevap çevirisi
- **Grup Sayfaları:** Şirin, Neş'eli, Tatlı ve Zirve grupları için yüksek kontrastlı öneri sayfaları
- **Kayıt ve Çeviri Önbelleği API'si:** `POST /register/` ve `POST /translate-questions/` (`backend/users.db`)
- **Öğrenci Girişi ve Tek Giriş Kilidi:**
  - E-posta & şifre ile kayıt/giriş (`PBKDF2-SHA256` hash + oturum belirteci), `📊 Sınav Geçmişim` modalı
  - Sosyal medya giriş butonları (`Google`, `Facebook`, `Apple`): `backend/.env.example` dosyasını `backend/.env` olarak kopyalayıp ilgili `CLIENT_ID` / `CLIENT_SECRET` anahtarlarını girerek aktif edebilirsiniz (`/auth/providers`, `/auth/oauth/{provider}`, `/auth/callback/{provider}`)
  - Her sınava **yalnızca bir kez** girilebilir (`exam_attempts` tablosunda `UNIQUE(user_id, level)` ve backend `HTTP 403`/`409` kilidi)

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
