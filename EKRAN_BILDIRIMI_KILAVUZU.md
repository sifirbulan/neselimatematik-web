# Neş'eli Matematik — Üyelere Ekran Bildirimi (Web Push + Bildirim Merkezi) Kılavuzu

Bu belge, üyelere telefon ve bilgisayar ekran bildirimi (Web Push — RFC 8291/8292 VAPID) ve uygulama içi canlı bildirim (toast + bildirim kutusu) altyapısının nasıl çalıştığını ve nasıl kullanıldığını özetler.

---

## 1. Üyeler Ekran Bildirimini Nasıl Açar?

1. Üye giriş yapar (`Giriş Yap`).
2. Üst bardaki **🔔 Zil ikonuna** veya sol üst hesap menüsündeki **🔔 Ekran Bildirimleri** seçeneğine tıklar.
3. **🔔 Ekran Bildirimlerini Aç** butonuna dokunup tarayıcı iznini onaylar.
4. İsterse **⚡ Test Bildirimi Gönder** butonuyla ekranına anında test bildirimi gönderebilir.

> **iPhone / iPad (iOS 16.4+) Notu:** Safari tarayıcısında ekran bildirimi alabilmek için önce `Paylaş -> Ana Ekrana Ekle` ile PWA kurulmalı ve uygulama ana ekrandan açılmalıdır. Uygulama iOS kullanıcılarına bu yönlendirmeyi otomatik gösterir.

---

## 2. Mimari ve Uç Noktalar

| Uç Nokta | Yetki | Görev |
|---|---|---|
| `GET /notifications/push/vapid-public-key` | Herkese Açık | Tarayıcının abone olması için VAPID public key döner |
| `GET /notifications/push/status` | Üye (`Bearer`) | Cihaz abonelik durumu + okunmamış bildirim listesi |
| `POST /notifications/push/subscribe` | Üye (`Bearer`) | Cihazın Web Push (`endpoint`, `p256dh`, `auth`) aboneliğini kaydeder |
| `POST /notifications/push/unsubscribe` | Üye (`Bearer`) | Cihaz aboneliğini iptal eder |
| `POST /notifications/push/test` | Üye (`Bearer`) | Üyenin kendi cihazlarına anında test ekran bildirimi gönderir |
| `POST /notifications/push/send` | Yönetici (`X-Admin-Key`) | Tüm üyelere, tek bir üyeye (`user_id`) veya belirli bir seviyeye (`level`) toplu ekran bildirimi + uygulama içi bildirim gönderir |
| `POST /written-exams/notify-all` | Yönetici (`X-Admin-Key`) | Yazılı haftasında hem e-posta hem Web Push ekran bildirimi gönderir |

---

## 3. Yönetici Toplu Ekran Bildirimi Gönderimi

```bash
curl -X POST "https://neselimatematik-510643818590.europe-west2.run.app/notifications/push/send" \
  -H "Content-Type: application/json" \
  -H "X-Admin-Key: <ADMIN_NOTIFY_KEY>" \
  -d '{
    "title": "Yazılı Haftası Başladı! 🎯",
    "message": "Yeni dönem ortak yazılı denemeleri açıldı. Hemen çözüp PDF raporunu al!",
    "url": "./index.html"
  }'
```

### KVKK ve Saat Kuralı
- Toplu ekran bildirimleri varsayılan olarak yalnızca **Türkiye saatiyle `09:00–20:00`** arasında gönderilir.
- Acil bildirimler için istek gövdesine `"bypass_quiet_hours": true` eklenebilir.
- Süresi dolmuş veya kullanıcı tarafından tarayıcıda iptal edilmiş abonelikler (`HTTP 404/410`) otomatik temizlenir.
- `VAPID_PRIVATE_KEY` hiçbir zaman GitHub'a commit edilmez; yalnızca Cloud Run ortam değişkenlerinde tutulur.
