# Neş'eli Matematik — 2026–2027 Müfredat Denetim ve Düzeltme Raporu

**Tarih:** 29 Aralık 2026  
**Kapsam:** `backend/questions.json` (17 seviye, `3.108` soru)  
**Referans Resmî Kaynaklar:** MEB Güncel Öğretim Programları, MEBİ (`mebi.eba.gov.tr`), OGM Materyal (`ogmmateryal.eba.gov.tr`), ÖDSGM (`odsgm.meb.gov.tr`), ÖSYM (`osym.gov.tr`)

---

## 1. 2026–2027 Müfredat Referans Özeti

- **Kademeli Güncel Program Uygulaması (2026–2027):** İlkokul `1–3`, Ortaokul `5–7` ve Lise `9–11` sınıfları güncel MEB öğretim programı kapsamındadır. `4`, `8` (2027 LGS) ve `12` (2027 YKS / TYT-AYT) sınıfları geçiş takvimi gereği önceki programla devam etmektedir (integral 2027 AYT/12. sınıfta hâlâ dahildir).
- **Lise 9 (Güncel Program):** Bağımsız **Kümeler** ünitesi kaldırıldı; **EBOB-EKOK / Bölünebilme** ve **Dik Üçgende Trigonometri** 10. sınıfa taşındı; **Algoritma ve Bilişim** ile **Geometrik Dönüşümler** (12'den 9'a) eklendi.
- **Lise 10 (Güncel Program):** **Polinomlar** ve **Katı Cisimler** 12. sınıfa, **Dörtgenler/Çokgenler** 11. sınıfa taşındı; **Dik Üçgende Trigonometri / Sinüs-Kosinüs Teoremleri**, **EBOB-EKOK & Bölünebilme** ve **Karesel Fonksiyon (Parabol)** eklendi.
- **Lise 11 (Güncel Program):** **Katı Cisimler** 12. sınıfa taşındı; **Üstel ve Logaritmik Fonksiyonlar**, **Diziler** ve **Dörtgenler & Özel Dörtgenler** 11. sınıfa alındı.
- **ÖSYM Merkezi Sınavlar:** **TYT, KPSS, DGS ve ALES** sınavlarında Limit, Türev, İntegral, Logaritma, Trigonometrik Limit, Karmaşık Sayılar ve AYT Dizi/Polinom konuları yer almaz.

---

## 2. Tespit Edilen Hatalar ve Yapılan Düzeltmeler

| Kategori | Adet | Tespit & Uygulanan Düzeltme |
| :--- | :---: | :--- |
| **Matematiksel Hata / İmkânsız Sonuç** | **7** | `lise_9.zor[5]` (`2³ × 4² = 256` → **`128`**), `ortaokul_7.kolay[31,36,47]` (küsuratlı yüzde yuvarlama hataları → tam sayılı özgün sorular), `ayt.zor[10]` (`x²+3=10x → 5` hatası → `x²+25=10x → 5`), `ilkokul_2.orta[13]` (`-2` kalem sonucu → pozitif sonuçlu soru), `ales.zor[49]` (`2πr` sorusuna `π = 3 alınız` eklendi). *(Ayrıca `dgs.zor[35]` `log₂8−log₂4=0.5` ve `ales.zor[35]` `log₃(x²−4)=2 → ±5` müfredat dışı olduğu için tamamen değiştirildi.)* |
| **Lise 9 Müfredat Uyumu** | **11** | 10 bağımsız Kümeler sorusu + 1 kopya `√49` sorusu kaldırıldı; yerine özgün **Algoritma/Akış Şeması**, **Geometrik Dönüşümler** (öteleme, yansıma, dönme) ve köklü ifade soruları eklendi. |
| **Lise 10 Müfredat Uyumu** | **28** | 10 Polinom, 13 Katı Cisim, 4 Dörtgen ve 1 müfredat dışı Logaritma sorusu yerine özgün **Dik Üçgende Trigonometri**, **Sinüs/Kosinüs Teoremleri**, **EBOB-EKOK & Bölünebilme**, **Parabol** ve **Sayma/Olasılık** soruları eklendi. |
| **Lise 11 Müfredat Uyumu** | **9** | 12. sınıfa taşınan 9 Katı Cisim sorusu yerine 11. sınıfa yeni gelen **Üstel/Logaritmik Fonksiyonlar**, **Diziler** ve **Dörtgenler/Özel Dörtgenler** özgün soruları eklendi. |
| **TYT ÖSYM Uyumu** | **14** | AYT-özel Limit, Türev, İntegral, Logaritma, Dizi ve Polinom soruları yerine özgün **TYT** problemleri, mutlak değer, fonksiyon, üslü sayı, olasılık ve geometri soruları eklendi. |
| **KPSS ÖSYM Uyumu** | **17** | Müfredat dışı Limit, Türev, İntegral, Logaritma ve Dizi soruları yerine özgün **KPSS** problem, denklem, üslü sayı, küme ve olasılık soruları eklendi. |
| **DGS ÖSYM Uyumu** | **37** | Müfredat dışı Limit, Türev, İntegral, Logaritma, Polinom, Karmaşık Sayı ve Dizi soruları (ve kopya soru) yerine özgün **DGS** sayısal mantık, işlem tanımlama, örüntü, problem ve geometri soruları eklendi. |
| **ALES ÖSYM Uyumu** | **37** | Müfredat dışı Limit, Türev, İntegral, Logaritma ve Dizi soruları yerine özgün **ALES** sayısal mantık, kural tanımlama, olasılık, problem ve geometri soruları eklendi. |
| **AYT Seviye Kalibrasyonu** | **8** | İlkokul/temel düzeyde kalan (basamak değeri, temel işçi/EBOB) 8 soru gerçek **AYT** (logaritma, polinom, parabol, trigonometri, ikinci derece denklem, dizi, türev) sorularıyla yükseltildi. |
| **İlkokul 1–4 Negatif Çeldiriciler** | **29** | Negatif tam sayı bilmeyen İlkokul 1–4 sorularındaki tüm negatif şıklar (`-48`, `-125`, `-640` vb.) gerçekçi pozitif çeldiricilerle değiştirildi. |
| **Alakasız Formül Çeldiricileri** | **84** | Metin/kavram cevaplı sorulardaki bozuk otomatik çeldiriciler (`3x² + C`, `y = x + 4`, `x ≤ 0`, `ln|x| + C`, `x² + y² = 16`) konuya uygun pedagojik Türkçe çeldiricilerle yenilendi. |
| **Biçim ve Türkçe Düzeltmeleri** | **123** | `+ (-5)x`, `x² - (0)x + (-9)`, `(x - (3))` biçimleri temizlendi; `(Sadece sayı/katsayıyı yazınız)` kalıntıları silindi; `tipi kaçtır?` / `ifade kaçtır?` / `7'un` ek hataları ve çift boşluklar düzeltildi. |

---

## 3. Kalıcı Kalite Kapısı Güncellemesi

- [soru_bankasi_koruma.py](file:///home/antigravity/sifirbulan/neselimatematik-web/.agents/hooks/soru_bankasi_koruma.py) hook'u güncellendi:
  - İç-içe `{level: {kolay/orta/zor: [...]}}` yapısını tam tarama hatası giderildi.
  - İlkokul 1–4'te negatif şık, metin cevaplı soruda alakasız formül çeldiricisi, aynı seviyede kopya soru ve `answer_key` uyuşmazlığı otomatik engellenir hâle getirildi.
- **Doğrulama Sonucu:** `python3 .agents/hooks/soru_bankasi_koruma.py --check-all` → **`SORU_BANKASI_OK` (`3.108` soru, `0` hata)**.
