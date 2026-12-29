# Neş'eli Matematik — Proje Amacı, Hedefleri ve Stratejisi

Bu belge, **Neş'eli Matematik** (`neselimatematik-web`) projesinin varoluş amacını, ölçülebilir hedeflerini, ürün/büyüme stratejisini ve **MEBİ, MEB (TYMM & ÖDSGM), OGM Materyal, ÖSYM** gibi resmî kaynakları izleyerek güncel ve özgün soru üretme ilkelerini tanımlar.

---

## 1. Projenin Amacı (Misyon)

İlkokul 1'den Lise 12'ye kadar tüm sınıf düzeyleri ile merkezi sınavlara (**TYT, AYT, KPSS, DGS, ALES**) hazırlanan öğrencilerin **gerçek matematik seviyelerini hızlı, güvenilir ve kaygısız bir ortamda ölçmek**; sonuçları somut analizlere (net, zorluk kırılımı, cevap anahtarı, A4 PDF rapor) dönüştürerek her öğrenciyi kendi seviyesine uygun çalışma grubuna (**Şirin, Neş'eli, Tatlı, Zirve**) ve doğru eğitim rehberliğine yönlendirmektir.

---

## 2. Projenin Hedefleri

- **Pedagojik Hedef:** 17 farklı sınıf ve sınav düzeyinde (İlkokul 1–4, Ortaokul 5–8, Lise 9–12, TYT, AYT, KPSS, DGS, ALES) öğrencinin güçlü ve eksik yönlerini objektif biçimde ortaya çıkarmak; gerçek sınav kurallarına (İlkokulda cezasız, Ortaokulda 3 yanlış 1 doğru, Lise ve merkezi sınavlarda 4 yanlış 1 doğru) alışmasını sağlamak.
- **Müfredat Güncelliği Hedefi:** MEB'in **Türkiye Yüzyılı Maarif Modeli (TYMM)** öğrenme çıktıları, ortak yazılı senaryoları ve ÖSYM sınav eğilimleriyle uyumlu, sürekli güncellenen özgün bir soru bankası sürdürmek.
- **Erişilebilirlik Hedefi:** Yalnızca Türkçe değil; **Kürtçe, İngilizce, Almanca, Arapça (RTL) ve Çince** dillerinde de sorunsuz çalışan, telefon, tablet ve bilgisayara uygulama gibi kurulabilen (**PWA**) kapsayıcı bir öğrenme platformu sunmak.
- **Süreklilik Hedefi:** Yıl içindeki **4 Yazılı Haftası** döneminde (**15 Ekim, 15 Aralık, 15 Mart, 15 Nisan**) öğrencileri platforma geri çekerek tek seferlik bir seviye testinden yıl boyu kullanılan bir sınav hazırlık alışkanlığına dönüşmek.
- **Dönüşüm ve Rehberlik Hedefi:** Sınav sonunda anında Seviye/Grup sonucu ve indirilebilir PDF analiz sunarak öğrenci ve velide güven oluşturmak; desteğe ihtiyaç duyan öğrencileri kayıt formu ve WhatsApp üzerinden uzman eğitim rehberliğine yönlendirmek.

---

## 3. Proje Stratejisi

### A. Ürün ve Kullanıcı Deneyimi Stratejisi ("Önce Değer, Sıfır Engel")
- **Üyeliksiz Hızlı Başlangıç:** Öğrenci hesap açmakla uğraşmadan doğrudan sınıfını seçip sınava girebilir. Kayıt/giriş zorunluluğu yerine sınav sonunda *"sonucunu kaydet ve kişiselleştirilmiş PDF al"* yaklaşımıyla gönüllü üyelik teşvik edilir.
- **Odaklı ve Motive Edici Akış:** Sade üst bar, sınav öncesi *"Sınava hazırlıklı mısın?"* bilgilendirme ekranı + `3-2-1` geri sayım, kabartmalı soru-cevap kartı ve altta kareli çizim tahtasıyla sınav deneyimi hem ciddiyetini korur hem de keyifli kalır.
- **Önce Seviye ve Grup, Sonra Detay:** Sınav biter bitmez ilk ekranda **Seviye ve Grup** sonucu öne çıkarılır; detay isteyen öğrenci/veli için doğru-yanlış-boş-net kartları, 3 grafikli analiz, cevap anahtarı, soru bazlı tablo ve A4 PDF raporu hemen altında sunulur.

### B. Tekrar Kullanım ve Tutundurma Stratejisi
- **Cihazda Kalıcılık (PWA):** Üst bildirim bandı ile kullanıcıların sayfayı Android, iOS ve PC ana ekranına uygulama gibi kurması kolaylaştırılır; her seferinde link arama sürtünmesi ortadan kalkar.
- **Dönemsel Tetikleyiciler (Yazılı Haftası):** Yalnızca gerçek okul yazılı haftalarında aktifleşen yüzer yazılı ikonu, site içi bildirim kutusu ve e-posta bildirimleri ile yıl içinde 4 kez yüksek organik geri dönüş sağlanır.
- **Tek Giriş Güvenilirliği:** Giriş yapan öğrencilerde her sınav için tek deneme kilidi uygulanarak seviye ölçümünün gerçekçiliği ve sınav geçmişinin tutarlılığı korunur.

### C. Erişim ve Büyüme Stratejisi
- **Çok Dilli Farklılaşma:** 6 dilde otomatik soru ve şık çevirisi sayesinde yurt dışındaki çift dilli öğrenciler ve farklı ana dillere sahip kullanıcılar için yerel test sitelerinden ayrışılır.
- **Veli Paylaşım Döngüsü:** İndirilebilir A4 PDF Sınav Analiz Raporu, velilerin ve öğretmenlerin sonuçları kolayca paylaşabileceği organik bir tavsiye aracı işlevi görür.
- **Uzman Yönlendirme Hunisi:** `Test Çözümü → Seviye/Grup Keşfi → PDF Rapor → Grup Sayfası & Uzmanla İletişim (WhatsApp / Kayıt Formu)` akışı ile ücretsiz ölçme aracı doğrudan eğitim/takviye hizmetine bağlanır.

### D. Teknik Strateji
- **Tek Kaynaktan Hafif Mimari:** FastAPI backend ve statik önyüzün Cloud Run üzerinde tek serviste çalışmasıyla düşük maliyet, hızlı açılış ve kolay bakım sağlanır.
- **Dayanıklı Çeviri ve Önbellekleme:** Bellek içi önbellek + SQLite önbelleği + tarayıcı tarafı yedek çeviri katmanı ile çok dilli soru/şık çevirilerinin kesintisiz çalışması güvence altına alınır.

---

## 4. Resmî Kaynak Takibi ve Güncel Soru Hazırlama Stratejisi

### 4.1. Resmî Referans Kaynakları Haritası

| Kademe / Sınav | Takip Edilecek Resmî Kaynaklar | İnceleme Odakları |
| :--- | :--- | :--- |
| **İlkokul (1–4) & Ortaokul (5–8)** | **TYMM** (`tymm.meb.gov.tr`), **ÖDSGM** (`odsgm.meb.gov.tr`), **MEBİ** (`mebi.eba.gov.tr`) | Türkiye Yüzyılı Maarif Modeli öğrenme çıktıları, 5–7. sınıf *"Yazılıya Hazırlanıyorum"* senaryoları, 8. sınıf LGS örnek soruları |
| **Lise (9–12)** | **OGM Materyal** (`ogmmateryal.eba.gov.tr`), **MEBİ**, **TYMM** | 9–11. sınıf yazılı örnek senaryoları, kazanım kavrama testleri, güncel ders kitapları ve destekleme etkinlikleri |
| **Merkezi Sınavlar (TYT, AYT, KPSS, DGS, ALES)** | **ÖSYM** (`osym.gov.tr`), **MEBİ YKS Denemeleri** | Son yılların çıkmış soru dağılımları, yeni nesil problem dili, zorluk eşiği ve konu ağırlıkları |

### 4.2. Özgün ve Telif Güvenli Soru Üretim Süreci (5 Adım)

1. **Kopyalama Değil, Kazanım ve Senaryo Eşleme:**
   Resmî kaynaklardaki sorular birebir kopyalanmaz. Bunun yerine **MEB konu-soru dağılım tabloları**, **öğrenme çıktıları** ve **yazılı senaryoları** incelenerek aynı bilişsel beceriyi ölçen **%100 özgün** sorular yazılır.
2. **Türkiye Yüzyılı Maarif Modeli'ne Uyum:**
   Sadece işlem hızı değil; **günlük yaşam bağlamı, tablo/grafik okuma, akıl yürütme ve kavramsal beceri** ölçen sorular sınıf düzeyine uygun oranda havuza dahil edilir.
3. **Standart Kalibrasyon ve Etiketleme:**
   Her soru `kolay / orta / zor` zorluk dağılımına göre dengelenir; ünite ve kazanım eşlemesi gözetilerek öğrencinin eksik konularını net biçimde ortaya çıkarır.
4. **Matematiksel Doğrulama ve Çeldirici Kalitesi:**
   Her sorunun tek ve kesin cevabı bağımsız çözüm kontrolünden geçirilir. Yanlış şıklar rastgele sayılar yerine öğrencilerin sık yaptığı kavram yanılgılarına (işaret hatası, işlem önceliği, birim dönüşümü vb.) göre hazırlanır.
5. **Çok Dilli Çeviriye Uygun Sade Dil Standardı:**
   Sorular 6 dilde sunulduğu için devrik cümle ve yerel deyimlerden kaçınılır; kısa, açık ve evrensel matematik dili kullanılarak çevirilerde anlam kaybı önlenir.

### 4.3. Dönemsel Güncelleme Takvimi

- **4 Yazılı Haftası Öncesi (Ekim, Aralık, Mart, Nisan başı):** MEB'in o dönem için yayımladığı ortak yazılı konu-soru dağılım tabloları incelenir ve Yazılı Haftası soru havuzu güncel müfredat kapsamına göre yenilenir.
- **Dönem Sonları (Ocak ve Haziran):** Türkiye Yüzyılı Maarif Modeli'ne yeni geçen veya müfredat değişikliği yaşayan sınıfların seviye belirleme havuzları gözden geçirilir.
- **Merkezi Sınavlar Sonrası (Yaz Dönemi):** Yılın LGS, TYT, AYT, KPSS, DGS ve ALES soru eğilimleri analiz edilerek `backend/questions.json` soru bankası tazelenir.

### 4.4. Stratejik Konumlandırma (MEBİ / OGM Materyal ile Farkımız)

MEBİ ve OGM Materyal kapsamlı devlet eğitim platformlarıdır. **Neş'eli Matematik** bu kaynaklarla rekabet etmek yerine onları tamamlayan 4 güçlü özellikle ayrışır:

1. **Üyeliksiz, 10–15 dakikada hızlı seviye tespiti** (EBA girişi olmadan anında başlangıç)
2. **Anında Seviye Grubu + indirilebilir A4 PDF Analiz** (veli ve öğretmenle kolayca paylaşılabilir rapor)
3. **6 dilde kesintisiz erişim** (yurt dışındaki ve farklı ana dilli öğrenciler için kapsayıcılık)
4. **Güncel MEB/OGM/MEBİ çizgisindeki sorularla uzman rehberliğine doğrudan köprü** (eksik tespiti → grup/takviye yönlendirmesi)

---

## 5. Otomasyon Mimarisi (5 Agent · 7 Skill · 5 Hook · 5 Bot)

### 5.1. Agent'lar (5 Adet — `AGENTS.md`)
1. `mufredat-arastirmaci`: MEBİ, MEB (TYMM & ÖDSGM), OGM Materyal ve ÖSYM kaynaklarını tarayarak güncel kazanım, konu-soru dağılımı ve yazılı senaryolarını çıkarır.
2. `soru-yazari`: Telif güvenli, %100 özgün, TYMM uyumlu, kolay/orta/zor dengeli ve 6 dile çeviriye uygun sade Türkçe sorular üretir.
3. `matematik-denetci`: Matematiksel doğruluğu, tek doğru cevap garantisini, çeldirici kalitesini ve 6 dil çeviri tutarlılığını denetler.
4. `yayin-ve-arayuz-uzmani`: Önyüz/arkayüz geliştirmelerini yapar, `frontend/sw.js` sürümünü günceller, Cloud Run'a yayınlar ve canlı uç noktaları doğrular.
5. `ogrenci-iletisim-uzmani`: Kayıtlı öğrencileri sınıf, puan, seviye grubu ve takviye talebine göre segmentler; onaylı mesaj şablonları ve veli/öğrenci arama akışları hazırlar.

### 5.2. Skill'ler (7 Adet — `.agents/skills/*/SKILL.md`)
1. `meb-soru-uretimi`
2. `soru-dogrulama`
3. `yazili-haftasi-hazirlik`
4. `cok-dilli-ceviri-kontrol`
5. `cloudrun-yayin`
6. `ogrenci-mesaj-kampanyasi`
7. `ogrenci-arama-akisi`

### 5.3. Hook'lar (5 Adet — `.agents/hooks.json`)
1. `soru-bankasi-koruma`
2. `yayin-oncesi-kontrol`
3. `ceviri-duman-testi`
4. `iletisim-izin-ve-saat-kapisi`
5. `kvkk-veri-koruma`

### 5.4. Bot'lar (5 Adet — `.agents/bots.json`)
1. `meb-takip-botu` (Haftalık MEBİ/TYMM/ÖDSGM/OGM taraması)
2. `yazili-bildirim-botu` (4 yazılı haftası başlangıcı bildirim akışı)
3. `canli-saglik-botu` (Günlük Cloud Run + 5 dil çeviri sağlık kontrolü)
4. `ogrenci-mesaj-botu` (Sınav sonu / yazılı haftası / takip WhatsApp-SMS-E-posta akışı)
5. `ogrenci-arama-botu` (Mesai saatlerinde `support = Evet` kayıtları için günlük arama sırası ve geri arama akışı)

### 5.5. Öğrenci Mesajlaşma ve Arama İçin 2 Ön Koşul
- **Kalıcı Veritabanı:** Cloud Run üzerinde geçici `/tmp/neseli_users.db` yerine kayıtlı öğrenci, iletişim izni ve arama geçmişi için kalıcı veritabanı (Firestore vb.) kullanılmalıdır.
- **KVKK / İYS ve Sağlayıcı Entegrasyonu:** Kayıt formunda açık iletişim/veli rızası alınmalı; WhatsApp Business Cloud API ve/veya yerel SMS + Sesli Arama sağlayıcısı (Netgsm, Bulutfon, İleti Merkezi veya Twilio) bağlanmalıdır.

