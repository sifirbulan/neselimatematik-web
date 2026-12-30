# Neş'eli Matematik — Kurumsal (B2B) Strateji, Fiyatlandırma ve Teknik Yol Haritası

Bu belge, Neş'eli Matematik'in mevcut güçlü altyapısını (3.108 TYMM/ÖSYM sorusu, 6 dil, otomatik A4 PDF karne, 4 dönem yazılı haftası, AI Danışman, ekran bildirimi) **kurumsal müşterilere (okullar, kurslar, şirket İK'ları)** yüksek kâr marjıyla satmak için piyasa standartlarına uygun en verimli planı sunar.

---

## 1. Dürüst Piyasa ve Hukuk Gerçeği (Önce Bunu Netleştirelim)

- **Fatura Gerçeği:** Kurumsal firmalar, özel okullar ve kurs merkezleri **e-Fatura / e-Arşiv ve sözleşme olmadan ödeme yapmaz**. GVK 20/B yalnızca bireysel mobil uygulama gelirleri içindir.
- **Sıfır Riskli Akıllı Yöntem:** Şirketi **şimdi değil**, kurumsal demo/pilot sayfasıyla **ilk 1–2 kurumsal müşteriden yazılı onay / sipariş aldığın hafta** açmak (şahıs şirketi 1 günde açılır, boş yere aylık muhasebe/vergi yükü oluşmaz).

---

## 2. En Kazançlı 3 Kurumsal Hedef Segment (Türkiye 2026)

### Segment A — Özel Okullar, Kolejler ve Kurs/Etüt Merkezleri *(En Yüksek Gelir)*
- **Ne İsterler?**
  - Kendi okul/kurs logosuyla **White-Label A4 PDF Sınav Karnesi**
  - Toplu seviye belirleme + 4 dönem **MEB Ortak Yazılı Provası**
  - **Öğretmen / Yönetici Paneli:** Sınıf bazlı başarı ortalaması, kolay/orta/zor zayıf alan haritası, tek tıkla Excel (CSV) rapor
  - **6 Dil Desteği (`tr/en/de/ku/ar/zh`):** Uluslararası okullar ve dil ağırlıklı kolejler için Türkiye'de benzersiz fark!
- **Piyasa Fiyatı:** Öğrenci başı yıllık **150 – 350 TL**
  - 100 öğrencilik kurs merkezi -> **20.000 – 35.000 TL / yıl**
  - 500 öğrencilik özel okul -> **75.000 – 150.000 TL / yıl**

### Segment B — Şirketlerin İK / Çalışan Yan Hak Programları *(En Hızlı Satış — Ek Yazılım Gerektirmez)*
- **Teklif:** *"Çalışanlarınızın 1–12. sınıf ve LGS/YKS çağındaki çocuklarına 1 yıllık Neş'eli Pro matematik değerlendirme & yazılı hazırlık paketi hediye edin."*
- **Avantajı:** Mevcut toplu erişim kodu (`promo_codes`) sistemimizle **hemen satılabilir**; kurum başına 50–500 lisans (kişi başı **490 – 690 TL / yıl**) -> tek sözleşmede **30.000 – 250.000 TL**!

### Segment C — Butik Özel Ders Ofisleri & Bağımsız Öğretmenler
- Kendi öğrencilerine markalı seviye sınavı + otomatik PDF veli karnesi sunmak isteyen öğretmenlere aylık **1.490 – 2.990 TL** kurumsal abonelik.

---

## 3. Önerilen 2 Fazlı Teknik Uygulama Planı

### Faz 1 — Hemen Kurulabilir: Kurumsal Vitrin + Kurum Kodu + Teklif/Pilot Akışı (1 Gün)
1. **Kurumsal Satış ve Pilot Sayfası (`frontend/kurumsal.html`):**
   - Okullar, kurslar ve şirket İK'ları için net değer önerisi, 3 kurumsal paket kartı (Butik Kurs / Özel Okul / Şirket İK Yan Hak), "14 Gün Ücretsiz Pilot / Kurumsal Teklif Al" formu ve ana sayfadan `Kurumsal` linki.
2. **Kurum Bazlı Yapı (`organizations` tablosu + Kurum Kodu):**
   - Her kuruma özel kod (ör. `BILGEKOLEJ2026`), kurum adı ve özel PDF başlığı tanımlanır.
   - O kodla sınava giren öğrencilerin sonuçları otomatik o kurumun havuzunda toplanır ve PDF karnesinde kurum adı yer alır.

### Faz 2 — İlk Pilot Müşteri Geldiğinde (2–3 Gün)
3. **Kurum Yönetici / Öğretmen Paneli (`kurum-paneli.html`):**
   - Kuruma özel giriş, öğrenci listesi, sınıf/seviye bazlı başarı ortalamaları, zayıf zorluk analizi, tek tıkla **Excel (CSV)** ve **White-Label PDF** dışa aktarımı.
4. **Kalıcı Cloud Veritabanı (Firestore):**
   - İlk kurumsal ödeme/sözleşme öncesi veriler kalıcı Firestore'a taşınır.

---

## 4. Profesyonel Tavsiye (İlk Hamle)

En hızlı nakit ve en düşük risk için **Faz 1** ile başlayalım:
1. Sitede profesyonel **Kurumsal (`kurumsal.html`)** sayfasını + kurumsal teklif/pilot formunu + kurum kodlu White-Label PDF altyapısını hemen canlıya alalım.
2. İlk olarak **butik kurs merkezleri + şirket İK yan hak** paketleriyle 10–15 kuruma canlı demo linki gönderip ilk 1–2 siparişi bağla; sözleşme kesinleştiği gün şahıs şirketini açıp faturanı kes!
