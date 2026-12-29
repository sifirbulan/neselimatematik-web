---
name: ogrenci-arama-akisi
description: >-
  Kayıtlı öğrenciler veya veliler için uzman geri arama sırası oluşturmak,
  izinli sesli bilgilendirme araması (VoIP/IVR) planlamak ve görüşme sonuçlarını
  takip etmek gerektiğinde kullanılır.
---

# Kayıtlı Öğrenci / Veli Arama Akışı

## Ön Koşullar

- Kalıcı veritabanı (öğrenci kayıtları, iletişim rızası, arama geçmişi) ve yetkili VoIP/arama sağlayıcısı (Netgsm, Bulutfon, Twilio vb.) veya uzman arama paneli yapılandırılmış olmalıdır.

## Adımlar

1. **Önceliklendirme (`ogrenci-iletisim-uzmani`):**
   - `support = Evet` ("Uzmanla görüşmek istiyorum") seçen yeni kayıtları ilk sıraya al.
   - Her kayıt için özet bilgi kartı oluştur: sınıf, net/puan, seviye grubu ve güçlü/zayıf zorluk alanı.
2. **Yasal ve Saat Kontrolü:**
   - Arama izni ve veli onayı bulunmayan ya da RET listesinde yer alan numaraları çıkar.
   - Aramaları yalnızca Türkiye saatiyle `09:00–20:00` aralığında gerçekleştir.
3. **Arama ve Takip:**
   - Konuşma akışını uygula (kısa selamlama → seviye grubu özeti → takviye/çalışma planı önerisi).
   - Görüşme sonucunu (`ulaşıldı`, `tekrar aranacak`, `ilgilenmiyor`) kaydet; ulaşılamayanları en fazla 1 kez ertesi iş gününe planla.
