# Neş'eli Matematik — Yapay Zeka Ön-Görüşme Asistanı ve İnsan Devri (Handoff) Mimarisi

Bu belge, sınav sonucunda öğrenci/veli kayıtlarının doğrudan kişisel WhatsApp hattına düşmesi yerine **Yapay Zeka Eğitim Danışmanı** tarafından ön elemeye tabi tutulması ve yalnızca **ders almaya hazır (sıcak)** adayların gerçek uzmanlara devredilmesi için en verimli, yasal (KVKK/İYS uyumlu) ve yüksek dönüşümlü piyasa mimarisini tanımlar.

---

## 1. Dürüst Piyasa Değerlendirmesi (Artılar ve Riskler)

### Neden Çok Doğru Bir Hamle?
- **Zaman Tasarrufu (%70–%85):** Sınav çözenlerin çoğu meraklıdır; ücret, program, seviye analizi ve temel soruları yapay zeka 7/24 yanıtladığında gerçek eğitmenler yalnızca kayıt aşamasına gelen velilere odaklanır.
- **Kişisel Hat Koruması:** Kişisel WhatsApp hattı spam ve düşük niyetli mesajlarla dolmaz; yalnızca nitelikli aday özeti + PDF sınav raporu iletilir.

### Dikkat Edilmesi Gereken Kritik Riskler
1. **Otomatik Sesli AI Arama (Outbound Voice) Riski:**
   - Türkiye eğitim sektöründe veliler, izin vermedikleri otomatik yapay zeka aramalarını yüksek oranda kapatmakta ve güven kaybı yaşamaktadır.
   - Ayrıca 18 yaş altı öğrencilerde **veli açık rızası + İYS izni** olmadan arama yapılması KVKK açısından yüksek cezai risk taşır.
2. **Geçici SQLite Veritabanı Sınırı:**
   - Mevcut Cloud Run Starter Tier ortamında `/tmp/neseli_users.db` konteyner yeniden başladığında sıfırlanır. Konuşma geçmişi, aday durumu (`lead_stage`) ve insan devri takibi için kalıcı veritabanı (**Firestore** — ücretsiz katman) şarttır.

---

## 2. Önerilen 3 Aşamalı Uygulama Planı (En Yüksek Verim / En Düşük Maliyet)

### Aşama 1 — Hemen Kurulabilir: Site İçi Yapay Zeka Eğitim Danışmanı + Nitelikli İnsan Devri
- **Akış:**
  1. Öğrenci/veli sınav sonunda bilgilerini girer (ve KVKK/iletişim onayını işaretler).
  2. Doğrudan kişisel WhatsApp açılmaz; ekranda **Neş'eli AI Eğitim Danışmanı** sohbet penceresi açılır.
  3. Asistan, öğrencinin **PDF sınav analizini**, zayıf zorluk seviyesini (`kolay/orta/zor`) ve grubunu (`Şirin/Neş'eli/Tatlı/Zirve`) bilir.
  4. Velinin/öğrencinin hedefini (LGS/YKS/Okul destek), haftalık uygun günlerini ve özel ders/grup tercihini sorar.
  5. Kullanıcı **"Ders / Deneme Dersi İstiyorum"** aşamasına geçtiğinde aday `HOT_READY` olarak işaretlenir ve **gerçek uzmana yalnızca özet kart + PDF linki + konuşma özeti** iletilir (WhatsApp / E-posta / Uzman Paneli).
- **Gereksinimler:**
  - Kalıcı veritabanı (Firestore ücretsiz katman)
  - Gemini API anahtarı (çok düşük maliyetli/ücretsiz kota başlangıcı)
- **Avantaj:** Ek telefon hattı veya Meta onayı beklemeden **1–2 günde canlıya alınabilir**.

### Aşama 2 — Kurumsal WhatsApp Business Cloud API Entegrasyonu
- Kişisel numaranız yerine ayrı bir **WhatsApp Business API** hattı bağlanır.
- Yapay zeka asistanı WhatsApp üzerinden 7/24 veli sorularını yanıtlar ve PDF raporunu mesaj içinde paylaşır.
- Aday ders aşamasına geçtiğinde konuşma tek tuşla gerçek danışmana (`human_handoff`) aktarılır ve yapay zeka o sohbet için susar.
- **Gereksinimler:** Meta Business doğrulaması + ayrı bir hat/sanal numara + Webhook uç noktası.

### Aşama 3 — İzinli Sesli Yapay Zeka Arama (Yalnızca Talep Edenlere)
- Rastgele soğuk arama yerine, yalnızca formda veya sohbette **"Beni şimdi sesli arayın"** diyen ve açık rıza veren veliler TR `09:00–20:00` aralığında aranır.
- Sesli AI asistan (ör. Twilio/Netgsm SIP Trunk + Realtime Voice AI) 1–2 dakikalık ön görüşmeyle uygun deneme dersi saatini alır ve gerçek öğretmenin takvimine (Google Calendar) randevu açar.
- **Maliyet Notu:** Sesli AI aramalar dakika başı ücretlidir (~0,08–0,20 USD/dk); bu nedenle önce Aşama 1 + 2 ile yazılı dönüşümü oturtmak piyasa standardıdır.

---

## 3. Aday Yaşam Döngüsü (Lead Pipeline)

| Aşama (`stage`) | Sorumlu | Açıklama |
|---|---|---|
| `NEW_EXAM` | AI Asistan | Sınav bitti, PDF üretildi, ilk karşılama yapıldı |
| `QUALIFYING` | AI Asistan | Hedef, sınıf, eksik konular ve bütçe/program soruluyor |
| `NURTURING` | AI Asistan | Henüz ders istemiyor; yazılı haftası hatırlatmasına alınır |
| `LESSON_READY` | **Gerçek Uzman** | Ders/deneme dersi istiyor -> Uzmana özet + PDF bildirimi gider |
| `ENROLLED` | **Gerçek Uzman** | Kayıt tamamlandı |

---

## 4. Önerilen İlk Adım

En hızlı ve risksiz kazanç için **Aşama 1** ile başlayalım:
1. Sınav sonunda kişisel WhatsApp yerine **AI Eğitim Danışmanı** sohbeti açılsın.
2. Konuşmalar ve aday durumları kalıcı olarak saklansın.
3. Yalnızca ders aşamasına geçen adaylar için gerçek uzmana **PDF + konuşma özeti** aktarılsın.
