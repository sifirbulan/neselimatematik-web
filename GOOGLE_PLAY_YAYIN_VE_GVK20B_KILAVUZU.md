# Neş'eli Matematik — Şirketsiz & En Kolay Gelir Kılavuzu (Google Play + GVK 20/B)

Bu kılavuz, **şirket kurmadan %100 yasal** gelir elde etmen ve kullanıcıların **kart bilgisi girmeden 1 dokunuşla** (Google Pay / kayıtlı kart / operatör faturası) ödeme yapabilmesi için hazır hale getirilen **Google Play TWA + Google Play Billing + GVK Mükerrer 20/B** akışının kurulum adımlarını içerir.

---

## Sistemde Hazır Edilenler (Tamamlandı ✅)

1. **Google Play Zorunlu Gizlilik & Hesap Silme Sayfası:** `https://neselimatematik-510643818590.europe-west2.run.app/gizlilik.html` (ana sayfa footer'ından doğrudan bağlantılı).
2. **Digital Asset Links Uç Noktası:** `/.well-known/assetlinks.json` (Android TWA uygulamasının adres çubuğu olmadan tam ekran açılması için hazır).
3. **Bubblewrap Android Paket Yapılandırması:** `android-twa/twa-manifest.json` (`playBilling: enabled`).
4. **Neş'eli Pro Paketleri & Google Play Digital Goods API Köprüsü (İlk Yıla Özel Lansman):**
   - `neseli_pro_yearly` — **990 TL / ilk yıl** (~~1.990 TL~~ • %50 indirim, aylık 82,5 TL)
   - `neseli_pro_monthly` — **129 TL / ay** (~~249 TL~~ • ilk yıl lansman fiyatı)
   - `neseli_single_pdf` — **49 TL** (~~99 TL~~ • tek seferlik deneme paketi)
   - Kullanıcı Android uygulamasından tıkladığında doğrudan **Google Play 1-dokunuş ödeme penceresi** açılır; ödeme sonrası `/billing/google-play/verify` ile Pro otomatik aktifleşir.
5. **Erişim Kodu (Kupon) Sistemi:** Özel ders öğrencilerine veya erken üyelere `/billing/admin/create-code` ile tek kullanımlık Pro kodu üretebilirsin.

---

## Senin Yapacağın 3 Adım (Toplam ~1 Saat)

### Adım 1 — GVK Mükerrer 20/B İstisna Belgesi (Şirketsiz %15 Otomatik Stopaj)
1. **Dijital Vergi Dairesi (dijital.gib.gov.tr)** -> *"Sosyal İçerik Üreticiliği ile Mobil Cihazlar İçin Uygulama Geliştiriciliği İstisna Belgesi Talebi"* dilekçesini online ver.
2. Onaylanan belgeyle Türkiye'deki herhangi bir bankada **20/B İstisna Hesabı** aç.
3. Bu IBAN'ı vergi dairesine dijitalden bildir. Artık Google Play'den bu hesaba yatan paradan banka otomatik **%15 stopaj** keser; şirket, e-fatura, KDV ve muhasebeci gerekmez. *(Not: Bağ-Kur durumunu kendi çalışma statüne göre teyit et; 4A/SSK çalışanıysan ek Bağ-Kur çıkmaz.)*

### Adım 2 — Google Play Console'da Uygulama ve 3 Paketi Yayınla
1. **play.google.com/console** üzerinden geliştirici hesabı aç ($25 tek seferlik) ve 20/B banka hesabını ödeme profili olarak ekle.
2. Bilgisayarında `android-twa/` klasöründe `.aab` paketini oluştur:
   ```bash
   npx @bubblewrap/cli init --manifest="https://neselimatematik-510643818590.europe-west2.run.app/manifest.webmanifest"
   npx @bubblewrap/cli build
   ```
3. Play Console'da şu 3 ürünü tanımla (Yıllık abonelikte Google Play **"Tanıtım Teklifi / Introductory Offer"** ile ilk yıl 990 TL, yenilemede 1.990 TL ayarlanır):
   - Abonelik: `neseli_pro_yearly` (İlk yıl **990 TL**, sonraki yıl 1.990 TL)
   - Abonelik: `neseli_pro_monthly` (İlk yıl **129 TL/ay**, sonraki yıl 249 TL/ay)
   - Tek seferlik ürün: `neseli_single_pdf` (**49 TL**)
4. Gizlilik Politikası URL'sine `https://neselimatematik-510643818590.europe-west2.run.app/gizlilik.html` yaz ve `.aab` dosyasını yükle.

### Adım 3 — 3 Ortam Değişkenini Cloud Run'a Gir ve Tahsilatı Aç
Play Console -> **Uygulama İmzalaması (App Signing)** sayfasındaki `SHA-256` parmak izini ve Play Store linkini Cloud Run'a tanımla:

```bash
gcloud run services update neselimatematik \
  --project=sinuous-micron-r7jcg --billing-project=sinuous-micron-r7jcg \
  --region=europe-west2 \
  --update-env-vars "ANDROID_SHA256_CERT_FINGERPRINT=<SHA256>,GOOGLE_PLAY_URL=https://play.google.com/store/apps/details?id=com.neselimatematik.app,PAYWALL_ENFORCED=true"
```

> **Önemli Kalıcılık Notu:** Gerçek ücretli abonelikler başlamadan hemen önce mevcut `/tmp` SQLite katmanını kalıcı **Firestore (ücretsiz katman)** veritabanına geçirip Google Play Developer API sunucu doğrulamasını aktif etmemiz gerekir; Play onayı geldiğinde "Firestore'a geç" demen yeterli.
