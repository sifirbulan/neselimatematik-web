# Canlı Yayın Son Kontrol ve Sertleştirme Raporu

Canlı yayın öncesi tespit edilen kritik altyapı riskleri doğrudan çözülmüş ve canlı Cloud Run servisine uygulanmıştır.

---

## 1. Kalıcı Veritabanı (Firestore Enterprise) — ✅ TAMAMLANDI
- **Yapılan:** `sinuous-micron-r7jcg` projesinde (`europe-west2`, ücretsiz Starter Tier) **`neselimatematik-db`** Firestore Enterprise veritabanı kuruldu.
- **Mimari (`backend/firestore_sync.py`):**
  - Cloud Run soğuk başlangıçta (cold-start) Firestore'daki SHA-256 doğrulamalı SQLite anlık görüntüsünü atomik olarak `/tmp/neseli_users.db` içine geri yükler.
  - Veritabanını değiştiren her istek sonrasında güvenli çevrimiçi yedek (`conn.backup`) alır, sıkıştırır ve önce parçaları (`sqlite_chunk_*`), ardından meta belgeyi (`sqlite_meta`) yazar.
  - Böylece üyeler, Pro abonelikler, kurumsal pilot kodları, push abonelikleri ve AI danışman lead'leri artık konteyner yeniden başlasa bile **silinmez**.
- **Güvenlik Kuralları (`firestore.rules`):** Yalnızca sunucu erişimine açık, tüm istemci okuma/yazmalarını reddeden kurallar bağımsız denetimden **5/5** puan alarak canlıya yayınlandı.

---

## 2. Üretim Secret'larının Sabitlenmesi — ✅ TAMAMLANDI
Cloud Run ortamında kriptografik rastgele değerlerle sabitlenen değişkenler (VAPID anahtarları korunarak):
- `REPORT_TOKEN_SECRET` — `s1.*.pdf` bağlantıları yeniden başlatmalarda geçerliliğini korur.
- `SESSION_SECRET` — Üye oturum güvenliği sabitlendi.
- `ADMIN_NOTIFY_KEY` — Kurumsal/admin uç noktaları güçlü anahtarla korumalı (değeri Google Cloud Console > Cloud Run > `neselimatematik` > Variables bölümünden görüntülenebilir).
- `FIRESTORE_PROJECT_ID`, `FIRESTORE_DATABASE_ID`, `FIRESTORE_SYNC_ENABLED=true`, `PAYWALL_ENFORCED=true`.

---

## 3. Kullanıcı Tarafından Opsiyonel Eklenebilecekler (Hazır Altyapı)
Sistem bunlar olmadan da %100 çalışır; eklemek istediğinizde Cloud Run ortam değişkenlerine girmeniz yeterlidir:
1. **Ücretsiz Marka Adresi (`.cloud.run`):** Onayınızla `https://neselimatematik.cloud.run` veya `https://neseli-mat.cloud.run` ücretsiz olarak bağlanabilir (mevcut `.run.app` adresi de çalışmaya devam eder).
2. **Otomatik PDF E-posta Gönderimi:** `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` eklendiğinde kayıt sonrası PDF raporu e-posta ile de gider.
3. **Canlı Gemini AI Sohbeti:** `GEMINI_API_KEY` eklendiğinde AI Eğitim Danışmanı kural tabanlı moddan canlı Gemini LLM moduna geçer.
4. **Google Play TWA Yayını:** `android-twa/twa-manifest.json` Play Store'da yayınlandığında `ANDROID_SHA256_CERT_FINGERPRINT` ve `GOOGLE_PLAY_URL` girilir.
