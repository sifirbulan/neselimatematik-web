---
name: yazili-haftasi-hazirlik
description: >-
  15 Ekim, 15 Aralık, 15 Mart ve 15 Nisan yazılı haftaları öncesinde MEB ortak
  yazılı senaryolarına göre yazılı soru havuzunu güncellemek, dönem takvimini
  doğrulamak ve öğrenci bildirimlerini hazırlamak için kullanılır.
---

# Yazılı Haftası Hazırlık Akışı

## Adımlar

1. **Dönem ve Takvim Kontrolü:**
   - `backend/main.py` içindeki 4 yazılı penceresinin (15 Ekim, 15 Aralık, 15 Mart, 15 Nisan — 21 günlük aktif aralık, UTC+3) doğru dönem adını döndürdüğünü `/written-exams/status` ile kontrol et.
2. **MEB Yazılı Senaryoları Taraması:**
   - Ortaokul 5–7 için MEBİ *"Yazılıya Hazırlanıyorum"*, Lise 9–11 için OGM Materyal örnek yazılı senaryolarını incele.
   - Yeni kazanım veya kapsam farkı varsa `meb-soru-uretimi` skill'i ile güncel özgün sorular ekle.
3. **Doğrulama ve Çok Dilli Kontrol:**
   - `/written-exams/questions/ortaokul_7?lang=en` uç noktasıyla yazılı sorularının hem Türkçe hem yabancı dillerde düzgün döndüğünü doğrula.
4. **Öğrenci Bildirimleri:**
   - SMTP ortam değişkenleri (`backend/.env.example` referansı) tanımlıysa `/written-exams/notify-all` akışını test et; site içi bildirim bandının (`/notifications/my`) aktif dönemde göründüğünü teyit et.
