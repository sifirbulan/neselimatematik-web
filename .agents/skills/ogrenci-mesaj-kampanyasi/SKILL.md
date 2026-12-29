---
name: ogrenci-mesaj-kampanyasi
description: >-
  Kayıtlı öğrencilere ve velilere WhatsApp Business API, SMS veya E-posta
  üzerinden seviye özeti, yazılı haftası hatırlatması veya takviye bilgilendirme
  mesajı hazırlayıp göndermek gerektiğinde kullanılır.
---

# Kayıtlı Öğrenci Mesajlaşma Akışı

## Ön Koşullar

- Kayıtlı öğrenci, iletişim izni ve gönderim geçmişi için kalıcı veritabanı (Firestore vb.) aktif olmalıdır.
- WhatsApp Business Cloud API, SMS veya SMTP kimlik bilgileri yalnızca güvenli ortam değişkenlerinden okunur; koda veya loglara yazılmaz.

## Adımlar

1. **Segmentasyon (`ogrenci-iletisim-uzmani`):**
   - Hedef kitleyi filtrele: sınıf seviyesi, grup (`Şirin`, `Neş'eli`, `Tatlı`, `Zirve`), yazılı haftası veya `support = Evet` (takviye talebi).
2. **İzin ve Saat Doğrulaması:**
   - Yalnızca açık iletişim izni (18 yaş altı için veli onayı) olan ve RET/iptal listesinde bulunmayan kayıtları seç.
   - Gönderimi Türkiye saatiyle `09:00–20:00` aralığında planla; aynı kişiye tekrar gönderim limitini koru.
3. **Şablon Hazırlama ve Gönderim:**
   - Öğrencinin tercih ettiği dilde kısa, net ve opt-out ("İptal için RET yazın") bilgisi içeren mesaj hazırla.
   - Onaylı sağlayıcı API'si üzerinden gönder ve teslimat durumunu (kişisel verileri maskeleyerek) kaydet.
