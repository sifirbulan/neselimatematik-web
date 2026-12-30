# `www.neselimatematik.com` Alan Adı Bağlama Rehberi

`neselimatematik` servisi şu an ücretsiz **Google Cloud Starter Tier** paketinde çalışıyor. Starter Tier üzerinde yalnızca ücretsiz `.cloud.run` alt alan adları desteklenir; **`www.neselimatematik.com` gibi özel (3. parti) alan adlarını doğrudan bağlamak için projenin Standart GCP hesabına yükseltilmesi gerekir.**

*(Not: Yükseltme sonrasında da Cloud Run'ın aylık ücretsiz kullanım kotası — 2 milyon istek — geçerliliğini korur; mevcut servisiniz ve `neselimatematik-db` veritabanınız aynen korunur.)*

---

## Adım 1: Projeyi Yükseltin (1 Dakika)
Aşağıdaki bağlantıya tıklayıp `sinuous-micron-r7jcg` projesini Standart projeye yükseltin (fatura hesabı ekleyin):

👉 [Google Cloud Yükseltme Sayfası](https://console.cloud.google.com/welcome?project=sinuous-micron-r7jcg&utm_source=antigravity&utm_campaign=cloud_express_add_billing)

Yükseltmeyi tamamladıktan sonra bana **"Yükselttim, domaini bağla"** yazmanız yeterlidir.

---

## Adım 2: Cloud Run Alan Adı Eşleme (Ben Otomatik Yapacağım)
Onayınızdan sonra şu adımları otomatik çalıştıracağım:
1. `www.neselimatematik.com` alan adını `neselimatematik` Cloud Run servisine eşleme (`europe-west2`, otomatik ücretsiz Google SSL sertifikası).
2. Domain sahipliği doğrulama kaydını (`TXT`) ve DNS yönlendirme kaydını (`CNAME`) üretip size verme.
3. Firebase Auth (Google ile Giriş) yetkili alan adlarına `www.neselimatematik.com` ve `neselimatematik.com` ekleme.
4. `FRONTEND_URL` ve `BACKEND_URL` değişkenlerini `https://www.neselimatematik.com` olarak güncelleme.

---

## Adım 3: Domain Panelinizde Yapacağınız DNS Ayarı (Natro / Turhost / GoDaddy / Cloudflare)
Eşleme oluşturulduğunda domain aldığınız firmanın DNS paneline sadece 2 kayıt gireceksiniz:

| Tür | Ad / Host | Değer / Hedef |
| --- | --- | --- |
| **TXT** | `@` | Google Search Console doğrulama kodu (Adım 2'de verilecek) |
| **CNAME** | `www` | `ghs.googlehosted.com.` |
| **Yönlendirme (301)** | `@` (kök) | `https://www.neselimatematik.com` |

*(SSL sertifikası DNS yayılımından 10–15 dakika sonra Google tarafından otomatik aktif olur.)*

---

## Kart Eklemeden Alternatif (Starter Tier Ücretsiz Seçenek)
Şimdilik yükseltme yapmak istemezseniz:
- Ücretsiz **`https://neselimatematik.cloud.run`** adresini anında bağlayabiliriz.
- Domain panelinizden `www.neselimatematik.com` adresini geçici olarak yönlendirme (301) ile açabilirsiniz (ancak adres çubuğunda `www.neselimatematik.com` kalması için yukarıdaki Adım 1 yükseltmesi en temiz ve profesyonel çözümdür).

---

## Tahmini Aylık Maliyet Tablosu (Standart GCP — Kullandığın Kadar Öde)

Google Cloud'a yükseltme yaptığınızda **sabit aylık abonelik ücreti yoktur (0 TL)**. Yalnızca aylık ücretsiz kotayı aşan kullanım ücretlendirilir:

| Bileşen | Aylık Ücretsiz Kota | Başlangıç / Orta Trafikte Tahmini Ücret |
| --- | --- | --- |
| **Cloud Run** (`min=0`, boştayken uyur) | 2 milyon istek, 180 bin vCPU-sn, 360 bin GiB-sn | **\$0 – \$1 / ay** |
| **Özel Domain + SSL** (`www.neselimatematik.com`) | Cloud Run doğrudan domain eşleme ücretsiz | **\$0 / ay** *(Load Balancer gerekmez)* |
| **Firestore** (`neselimatematik-db`) | 1 GB alan, günde 50 bin okuma / 20 bin yazma | **\$0 / ay** *(mevcut yedek 4 KB)* |
| **Secret Manager** (gizli anahtarlar) | İlk 6 aktif sürüm + 10 bin erişim/ay | **\$0 / ay** |
| **Ağ Çıkışı (Egress)** (`europe-west2`) | ~\$0,12 / GB | **\$0,20 – \$1 / ay** *(düşük/orta trafik)* |
| **TOPLAM TAHMİN (Aylık)** | — | **Yaklaşık \$0 – \$2 / ay (0 – 80 TL)** |

> **Bütçe Koruması:** Yükseltme sonrası Google Cloud Billing > **Budgets & Alerts** bölümünden **\$5/ay** bütçe uyarısı tanımlamanız önerilir; böylece sürpriz fatura riski sıfırlanır. Yüksek yoğunluklu okul sınav dönemlerinde (50.000+ öğrenci/ay) dahi maliyet genelde **\$5 – \$15 / ay** bandında kalır.

