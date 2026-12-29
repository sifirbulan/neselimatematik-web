# Sosyal Medya Giriş Kurulum Rehberi

## 1. Google Girişi — Aktif (Firebase Auth)
- **Durum:** Canlıda aktif (`sinuous-micron-r7jcg` Firebase Auth).
- **Test:** `https://neselimatematik-510643818590.europe-west2.run.app` → `Giriş Yap` → `Google`.

---

## 2. Apple ile Giriş (Sign in with Apple) Kurulumu

> **Uzman Tavsiyesi (Piyasa Pratiği):** Apple ile Giriş için aktif **Apple Developer Program** üyeliği (yıllık \$99) şarttır. Web/PWA uygulamalarında zorunlu değildir (yalnızca iOS App Store'a yerli uygulama yüklenirse zorunludur); iPhone/iPad Safari kullanıcıları mevcut **Google + E-posta** girişini ek maliyet olmadan kullanabilir. Yine de Apple ile Giriş açmak isterseniz:

### Adım 1: Apple Developer Portal Ayarları
1. `https://developer.apple.com/account/resources/identifiers/list/serviceId` adresinden yeni bir **Services ID** oluşturun (ör. `com.neselimatematik.web`) — bu değer `APPLE_CLIENT_ID` olur.
2. **Sign in with Apple** kutucuğunu işaretleyip **Configure** tıklayın:
   - **Domains and Subdomains:** `neselimatematik-510643818590.europe-west2.run.app`
   - **Return URL:**
     ```text
     https://neselimatematik-510643818590.europe-west2.run.app/auth/callback/apple
     ```
3. **Keys** bölümünden **Sign in with Apple** anahtarı (`.p8`) oluşturup ES256 imzalı `APPLE_CLIENT_SECRET` JWT belirtecini üretin.
4. Güvenlik için bu değerleri sohbete düz metin yazmadan güvenli kimlik kartları üzerinden girin.

### Adım 2: Canlıya Alma (Otomatik Hazır)
- `backend/main.py` Cloud Run alan adını ve `/auth/callback/apple` `form_post` dönüşünü otomatik karşılayacak şekilde hazırdır.
- `APPLE_CLIENT_ID` ve `APPLE_CLIENT_SECRET` girildiğinde Cloud Run ortam değişkenlerine işlenip canlıda aktif edilir.
