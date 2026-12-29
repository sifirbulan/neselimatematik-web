---
name: cok-dilli-ceviri-kontrol
description: >-
  Türkçe dışındaki 5 dilde (en, de, ar, zh, ku) soru ve metin tabanlı şık
  çevirilerinin hem yerelde hem canlı Cloud Run servisinde eksiksiz çalıştığını
  doğrulamak için kullanılır.
---

# Çok Dilli Çeviri Kontrolü

## Adımlar

1. **Yerel Duman Testi:**
   ```bash
   python3 .agents/hooks/ceviri_duman_testi.py --run
   ```
2. **Canlı Uç Nokta Doğrulaması:**
   - `GET /get-questions/ortaokul_7?lang={en,de,ar,zh,ku}` tüm soruların `question != question_tr` döndürdüğünü kontrol et.
   - `POST /translate-questions/` uç noktasında `"Mod"`, `"Eşkenar üçgen"`, `"7 veya -3"` gibi kısa ve çok kelimeli şıkların tamamının çevrildiğini ve `answer in options` şartının sağlandığını doğrula.
3. **Tarayıcı Yedeği Kontrolü:**
   - `frontend/script.js` içindeki `ensureTranslatedQuestions` ve `translateBatchInBrowser` fonksiyonlarının sözdizimini `node --check frontend/script.js` ile teyit et.
