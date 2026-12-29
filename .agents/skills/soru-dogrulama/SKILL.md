---
name: soru-dogrulama
description: >-
  backend/questions.json dosyasında şema bütünlüğü, şık sayısı (3/4/5),
  doğru cevabın şıklarda bulunması, kopya soru tespiti ve zorluk dağılımını
  doğrulamak gerektiğinde kullanılır.
---

# Soru Bankası Doğrulama

## Adımlar

1. `backend/questions.json` dosyasını doğrula:
   ```bash
   python3 .agents/hooks/soru_bankasi_koruma.py --check-all
   ```
2. Aşağıdaki kontrollerin tamamının geçtiğini teyit et:
   - Geçerli UTF-8 JSON yapısı
   - Her soruda boş olmayan `question`, `options`, `answer`, `difficulty` alanları
   - `answer` değerinin `options` listesinde birebir bulunması
   - Aynı soru içinde tekrar eden şık olmaması
   - İlkokul `3`, Ortaokul `4`, Lise/Sınavlar `5` şık kuralına uyum
   - Aynı seviye içinde birebir tekrar eden soru metni bulunmaması
3. Hata çıkarsa soruları düzelt ve doğrulamayı sıfır hata ile tekrar çalıştır.
