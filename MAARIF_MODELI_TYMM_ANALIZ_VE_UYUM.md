# Türkiye Yüzyılı Maarif Modeli (TYMM) İçerik İnceleme ve Uyum Raporu

Bu belge, `neselimatematik-web` soru havuzunun (`backend/questions.json`) MEB **Türkiye Yüzyılı Maarif Modeli (TYMM)** matematik çerçevesine göre denetim bulgularını ve hem öğrencilerin hem kurumların TYMM etkisini birebir hissetmesi için devreye alınan ürün iyileştirmelerini özetler.

---

## 1. İçerik Denetim Özeti (`backend/questions.json`)

| Ölçüt | Sonuç |
| --- | --- |
| Toplam Seviye | 17 (İlkokul 1–4, Ortaokul 5–8, Lise 9–12, TYT, AYT, KPSS, DGS, ALES) |
| Toplam Özgün Soru | **3.108** |
| Şema / Cevap / Şık Sayısı Hatası | **0** (İlkokul 3, Ortaokul 4, Lise/Sınav 5 şık %100 uyumlu) |
| Günlük Yaşam / Bağlam Temelli Soru Oranı | **%68** (2.104 / 3.108 soru) |
| 2026–2027 MEB Kademeli Geçiş Uyumu | Doğrudan TYMM sınıfları (**1–3, 5–7, 9–11**) ve TYMM beceri uyumlu geçiş/sınav sınıfları (**4, 8/LGS, 12/YKS, KPSS, DGS, ALES**) ayrımı tanımlandı |

### Tespit Edilen Kök Boşluk
Soru havuzu içerik olarak güncel müfredata uyumlu olsa da, soru kayıtlarında MEB TYMM alan becerisi etiketi (`MAB1`–`MAB5`) bulunmadığından öğrenciler sınav sırasında hangi beceriyi geliştirdiğini göremiyor; okullar ve veliler ise PDF karnelerde yalnızca doğru/yanlış/zorluk özetini görebiliyordu.

---

## 2. Resmi MEB TYMM Matematik Alan Becerileri (`MAB1`–`MAB5`) Dağılımı

Yeni `backend/tymm_engine.py` motoru, 3.108 sorunun tamamını MEB'in 5 resmi Matematik Alan Becerisine sınıflandırır:

| Kod | Resmi Alan Becerisi | Soru Sayısı | Oran |
| --- | --- | ---: | ---: |
| **MAB1** | Matematiksel Muhakeme | 661 | %21,3 |
| **MAB2** | Matematiksel Problem Çözme | 401 | %12,9 |
| **MAB3** | Matematiksel Temsil | 1.165 | %37,5 |
| **MAB4** | Veri ile Çalışma ve Karar Verme | 549 | %17,7 |
| **MAB5** | Algoritma ve Stratejik İşlem | 332 | %10,7 |
| **Toplam** | **5 Alan Becerisi Dengeli Kapsam** | **3.108** | **%100,0** |

---

## 3. Öğrenci ve Kurum Deneyimine Eklenen TYMM Katmanları

### A. Öğrenci Deneyimi (`frontend/index.html`, `frontend/script.js`, `frontend/style.css`)
1. **Ana Sayfa TYMM Rozeti:** Öğrenci ve veliler giriş ekranında 2026–2027 MEB TYMM • MAB1–MAB5 Beceri Ölçümü çerçevesini anında görür.
2. **Sınav Anında Canlı Beceri Rozeti:** Her sorunun üstünde ilgili TYMM beceri kodu ve adı (ör. `MAB2 • Matematiksel Problem Çözme`) renkli rozet olarak gösterilir.
3. **Sınav Sonu TYMM Alan Becerileri Karnesi (`#tymmCompetencyBox`):**
   - Sınıf düzeyine göre **2026–2027 TYMM Doğrudan Uygulama** veya **TYMM Beceri Uyumlu Ölçme Modeli** rozeti.
   - `MAB1`–`MAB5` becerilerinin her biri için yüzde çubuğu ve doğru/toplam oranı.
   - MEB TYMM **Eğilimler & Sosyal-Duygusal Öğrenme** notları: *Güçlü Alan Becerisi*, *Öncelikli Gelişim Becerisi*, *Öz Düzenleme / Azim Eğilimi* ve *Değer & Sorumluluk Notu*.
4. **Soru Bazlı Analiz Tablosu & Tarayıcı Yazdırma Raporu:** Her sorunun yanında renkli `MABx` etiketi yer alır; yazdırma/PDF çıktısına tam TYMM karnesi gömülür.

### B. Kurumsal & A4 PDF Rapor Deneyimi (`backend/pdf_report.py`, `backend/main.py`, `frontend/kurumsal.html`)
1. **A4 PDF Bölüm 5B — TYMM Alan Becerileri Karnesi:** Hem öğrenci kayıt PDF'lerinde hem kurumların white-label PDF raporlarında (`s1.*` stateless soğuk başlangıç dâhil) renkli `MAB1`–`MAB5` başarı çubukları ve bütüncül eğilim notları otomatik üretilir.
2. **A4 PDF Soru Analiz Tablosu:** `Zorluk/TYMM` sütununda her sorunun zorluk seviyesi ve `MABx` kodu birlikte raporlanır.
3. **Kurumsal Örnek PDF (`/corporate/sample-pdf`):** 7. Sınıf 2026–2027 TYMM şablonunda 5 becerinin tamamını (`MAB1`–`MAB5`) gösteren gerçek white-label A4 PDF önizlemesi sunar.
4. **Kurumsal Sayfa (`frontend/kurumsal.html`):** Okul müdürleri ve zümre başkanları için özel **Türkiye Yüzyılı Maarif Modeli (TYMM) Okul & Kurum Avantajı** bölümü ve 5 alan becerisi kartları eklendi.

---

## 4. Kalıcı Sistem Güncellemeleri
- `.agents/hooks/yayin_oncesi_kontrol.py` içerisine `backend/tymm_engine.py` derleme kontrolü eklendi.
- `frontend/sw.js` PWA önbellek sürümü `neseli-matematik-v23` olarak yükseltildi.
