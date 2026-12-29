# Sosyal Medya Giriş Yapılandırması

## Aktif Giriş Yöntemleri (Canlı — Ek Maliyetsiz)
1. **Google ile Devam Et (Firebase Auth):** `sinuous-micron-r7jcg` üzerinde aktif; Android, iPhone/iPad Safari ve PC'de tek dokunuşla çalışır.
2. **E-posta & Şifre:** Doğrudan kayıt ve giriş aktif.

## Neden Facebook ve Apple Arayüzden Kaldırıldı?
- Çalışmayan veya yapılandırılmamış giriş butonları kullanıcı güvenini düşürür.
- **Facebook:** Öğrenci kitlesinde kullanımı düşük ve Meta canlı onay/işletme doğrulaması gerektirir.
- **Apple:** Yıllık \$99 Apple Developer Program üyeliği gerektirir; web/PWA sürümünde zorunlu değildir.
- İleride iOS App Store yerli uygulaması çıkarılırsa `backend/main.py` içindeki `/auth/oauth/apple` ve `/auth/callback/apple` uç noktaları hazır beklemektedir.
