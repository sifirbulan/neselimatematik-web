# Neş'eli Matematik — Ücretlendirme, Gelir Modeli ve Ödeme Altyapısı Stratejisi

Bu belge, Neş'eli Matematik platformunda **en yüksek dönüşüm**, **yasal uyum (TR mevzuatı)** ve **teknik güvenlik** ile ücret tahsil etmek için piyasa standartlarındaki en kazançlı modeli ve uygulama adımlarını tanımlar.

---

## 1. Dürüst Piyasa Değerlendirmesi (Neyi Ücretli Yapmalı?)

### ❌ Kaçınılması Gereken Hata: Her Şeyi Baştan Ücretli Yapmak
- Türkiye eğitim pazarında velilerin ve öğrencilerin **%85–%95'i** kaliteyi görmeden ilk adımda kart bilgisi girmez.
- Seviye belirleme sınavını baştan kilitlemek trafiği ve uzman ders taleplerini ciddi şekilde düşürür.

### ✅ Piyasa En İyi Pratiği: Freemium + 3 Katmanlı Değer Merdiveni

| Katman | Fiyat Bandı (Öneri) | Ne Sunar? | Gelir Rolü |
|---|---|---|---|
| **1. Ücretsiz (Giriş Mıknatısı)** | 0 TL | 1 seviye belirleme sınavı, temel puan/grup sonucu, AI Danışman ilk değerlendirmesi | Trafik, güven ve veri toplama |
| **2. Neş'eli Pro (Dijital Abonelik / Tek Seferlik)** | 99–149 TL (tek sınav detaylı paket) veya 249–349 TL/ay | Detaylı soru-bazlı PDF analiz raporu, tüm 4 dönem **Yazılı Haftası** provaları, sınırsız tekrar denemesi, haftalık ekran bildirimi takip planı | Ölçeklenebilir pasif gelir |
| **3. Canlı Ders / Grup Paketleri (Ana Kâr)** | 2.500–8.000+ TL/ay | AI Danışman tarafından ön elemeli velilere sunulan birebir özel ders veya küçük grup paketleri | En yüksek nakit akışı ve kâr marjı |

---

## 2. Türkiye İçin Ödeme Altyapısı (Sanal POS) Seçenekleri

> **Önemli:** Stripe Türkiye'de doğrudan yerel şirket açılışı desteklemez; Türkiye'de tahsilat için yerel BDDK lisanslı ödeme kuruluşları kullanılmalıdır.

1. **iyzico (Önerilen — En İyi API ve Abonelik Desteği)**
   - Tek seferlik ödeme, **aylık otomatik abonelik (Subscription API)** ve **iyziLink** destekler.
   - 3D Secure, tüm Türk bankalarına taksit ve temiz Webhook (ödeme onayı) altyapısı vardır.
   - Ortalama komisyon: ~%2,5 – %3,5 (işlem hacmine göre).
2. **PayTR (Alternatif — Güçlü Taksit & Düşük Komisyon)**
   - Türkiye'de eğitim sitelerinde yaygın, iFrame ödeme ekranı ile hızlı entegrasyon.
3. **Hızlı Test Başlangıcı (iyziLink / Shopier)**
   - Sanal POS entegrasyonu onaylanana kadar **1 günde** ödeme linkiyle paket satışı başlatılabilir; düzenli satışta mutlaka vergi mükellefiyeti ve fatura kesimi gerekir.

---

## 3. Teknik ve Yasal Zorunluluklar (Ödeme Almadan Önce Şart!)

### A. Teknik Zorunluluk: Kalıcı Veritabanı (Firestore)
- Mevcut Cloud Run Starter Tier yapısında SQLite `/tmp/neseli_users.db` üzerinde geçici çalışır (sunucu yeniden başladığında sıfırlanır).
- **Ödeme yapan bir üyenin `Pro` yetkisi ve ödeme kaydı ASLA geçici `/tmp` diskinde tutulamaz!**
- Ödeme sistemini canlıya almadan önce üye hesapları, abonelikler ve ödeme logları kalıcı **Cloud Firestore** (ücretsiz katmanla başlanabilir) üzerine taşınmalıdır.

### B. Yasal ve POS Onayı Zorunlulukları (Türkiye)
iyzico veya PayTR başvurusu onaylanmadan önce sitede şu sayfaların görünür olması zorunludur:
1. **Mesafeli Satış Sözleşmesi** ve **Ön Bilgilendirme Formu**
2. **İptal ve İade Koşulları** (dijital içerik anında ifa istisnası + ders paketi cayma şartları)
3. **KVKK Aydınlatma Metni** ve **Gizlilik Politikası**
4. **Açık İletişim / Firma Bilgileri** (Unvan, adres, telefon, e-posta) + footer'da Visa/Mastercard/Troy logoları
5. **Vergi & Fatura:** Düzenli gelir için şahıs veya limited şirket + e-Arşiv fatura kesimi.

---

## 4. Uygulama Seçenekleri (Nasıl Başlayalım?)

- **Seçenek A — Hızlı Başlangıç (Paket Ekranı + Ödeme Linki + Yasal Sayfalar):**
  Sitede fiyat/paket kartlarını, Pro kilit akışını (ücretsiz özet / ücretli detaylı PDF + yazılı provaları) ve yasal sözleşme sayfalarını hazırlar; senin vereceğin **iyziLink / Shopier** ödeme linkine bağlarız.
- **Seçenek B — Tam Otomatik Sistem (Firestore + iyzico/PayTR API):**
  Önce kalıcı **Firestore** veritabanını bağlar, ardından **iyzico veya PayTR** API + Webhook entegrasyonuyla ödeme anında üyenin `Pro` erişimini otomatik açarız.

---

## 5. Şirket Kurmadan Ücret Almanın Yolları (Türkiye — Dürüst Yasal Değerlendirme)

> **Dürüst Uyarı:** Türkiye'de iyzico/PayTR gibi sanal POS'lar vergi levhası olmadan açılmaz. Şirketsiz düzenli IBAN/link tahsilatı ise GİB/banka denetiminde geriye dönük vergi ve ceza riski doğurur.

### 1. En Temiz ve %100 Yasal Şirketsiz Yol: Mobil Uygulama + GVK Mükerrer 20/B (%15 Otomatik Stopaj)
- Mevcut PWA sitemiz **Google Play (TWA)** ve **App Store**'a paketlenip abonelik / paket satışı mağaza içi satın alma (In-App Purchase) ile yapılır.
- Vergi dairesinden **GVK Mükerrer 20/B (Mobil Uygulama Geliştirme İstisnası)** belgesi alınır ve özel bir banka hesabı açılır.
- **Avantajı:** Şirket kurma, e-fatura, KDV beyannamesi ve muhasebeci gerekmez; hesaba gelen gelirden banka otomatik **%15 stopaj** keser. (Mevcut bir işte 4A/SGK'lı çalışıyorsanız ek Bağ-Kur da çıkmaz; güncel detaylar için bir mali müşavire teyit ettirmeniz önerilir.)

### 2. Kısa Süreli Pazar Testi (Pilot Satış): Shopier Bireysel Link
- Vergi levhası olmadan bireysel kimlik ve IBAN ile aynı gün ödeme linki açılabilir (~%5 komisyon).
- **Sınır:** Shopier fatura kesmez ve verginizi ödemez. Yalnızca "insanlar gerçekten para ödüyor mu?" testini küçük hacimde yapmak için geçici kullanılabilir; düzenli satış başlarsa şirket veya 20/B yoluna geçilmelidir.

### 3. Şirketi Olan Kurum/Öğretmenle Gelir Paylaşımı (Lead Yönlendirme)
- Site tamamen ücretsiz kalarak **PDF Analiz + AI Danışman** ile ders almaya hazır velileri toplar.
- Faturalı çalışan öğretmenlere veya eğitim kurumlarına nitelikli öğrenci yönlendirilir.

### 4. Teknik Olarak Şimdi Ne Yapabiliriz?
- **Hızlı Test:** Sitede `Pro` paket ekranı + **Shopier** ödeme linki + tek kullanımlık erişim kodu akışı kurulabilir (1 gün).
- **Kalıcı ve Yasal Şirketsiz Yol:** Mevcut PWA'yı **Google Play Android Uygulaması (TWA + Google Play Billing)** paketine hazırlayıp GVK 20/B ile tamamen yasal şirket-siz abonelik gelirine geçilebilir.

