---
name: meb-soru-uretimi
description: >-
  MEBİ, MEB (TYMM & ÖDSGM), OGM Materyal ve ÖSYM kaynaklarını inceleyerek
  güncel müfredata uygun, telif güvenli ve özgün matematik soruları üretip
  backend/questions.json dosyasına eklemek gerektiğinde kullanılır.
---

# MEB / MEBİ / OGM Uyumlu Güncel Soru Üretimi

## Adımlar

1. **Resmî Kaynak Taraması (`mufredat-arastirmaci`):**
   - Hedef sınıf/sınav için ilgili resmî kaynağı incele:
     - İlkokul 1–4 ve Ortaokul 5–8: `tymm.meb.gov.tr`, `odsgm.meb.gov.tr`, `mebi.eba.gov.tr`
     - Lise 9–12: `ogmmateryal.eba.gov.tr`, `mebi.eba.gov.tr`, `tymm.meb.gov.tr`
     - TYT / AYT / KPSS / DGS / ALES: `osym.gov.tr`, `mebi.eba.gov.tr`
   - Konu-soru dağılım tablosu ve öğrenme çıktılarını listele.
2. **Özgün Soru Yazımı (`soru-yazari`):**
   - Resmî soruları asla birebir kopyalama; aynı kazanımı ölçen yeni bağlam ve sayılarla %100 özgün sorular yaz.
   - Zorluk dengesini koru (`kolay`, `orta`, `zor`).
   - 6 dilde çeviriye uygun, kısa ve deyimsiz Türkçe kullan.
   - Şık sayısını seviyeye göre ayarla: İlkokul `3`, Ortaokul `4`, Lise ve Merkezi Sınavlar `5`.
3. **Matematiksel Denetim (`matematik-denetci`):**
   - Her soruyu bağımsız çözerek tek doğru cevabı doğrula.
   - Çeldiricileri gerçek öğrenci hata kalıplarına göre kur.
4. **Soru Bankasına Ekleme ve Doğrulama:**
   - Soruları `backend/questions.json` içindeki ilgili seviye anahtarına ekle.
   - Ardından `soru-dogrulama` skill'ini çalıştır.
