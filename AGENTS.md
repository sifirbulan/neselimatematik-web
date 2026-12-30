# Neş'eli Matematik — Çalışma Kuralları ve Agent Rolleri

Bu dosya, `neselimatematik-web` deposunda çalışan tüm ajanlar ve beceriler için kalıcı proje kurallarını tanımlar.

## Temel Proje Kuralları

1. **Telif ve Müfredat Kuralı:** MEBİ, MEB (ÖDSGM), OGM Materyal ve ÖSYM kaynaklarındaki sorular asla birebir kopyalanmaz. Yalnızca öğrenme çıktıları, konu-soru dağılım tabloları ve sınav senaryoları referans alınarak **%100 özgün** sorular yazılır.
2. **Soru Bankası Şeması (`backend/questions.json`):**
   - Her soruda `question`, `options`, `answer`, `difficulty` (`kolay` | `orta` | `zor`) alanları eksiksiz olmalı ve `answer` birebir `options` içinde yer almalıdır.
   - İlkokul (`1–4`): 3 şık; Ortaokul (`5–8`): 4 şık; Lise (`9–12`) ve merkezi sınavlar (`tyt`, `ayt`, `kpss`, `dgs`, `ales`): 5 şık kuralı korunur.
3. **Çok Dilli Uyum (`tr`, `ku`, `en`, `de`, `ar`, `zh`):** Soru ve şıklarda sade, deyimsiz ve evrensel matematik dili kullanılır. Çeviri hattında değişiklik yapıldığında 5 yabancı dilde duman testi doğrulanır.
4. **PWA Önbellek Kuralı:** `frontend/` altında kullanıcıya yansıyan her değişiklikte `frontend/sw.js` içindeki `CACHE_NAME` sürümü bir artırılır.
5. **Cloud Run Starter Tier Kuralı:** Canlı yayın için proje `sinuous-micron-r7jcg`, bölge `europe-west2`, servis `neselimatematik` kullanılır; `--no-build --base-image=python313 --run-upload --max=1 --no-cpu-boost --labels=managed-by=antigravity` bayrakları korunur. `.firebaserc` ve `vendor/` GitHub'a commit edilmez.
6. **KVKK ve Öğrenci İletişim Kuralı:** Kayıtlı öğrenci/veli telefon ve e-posta verileri loglara, hata çıktılarına veya git geçmişine yazılmaz. Mesaj ve arama işlemleri yalnızca açık rıza (18 yaş altı için veli onayı) olan kayıtlara ve Türkiye saatiyle `09:00–20:00` aralığında yapılır.
7. **Etkileşimli Arayüz ve Stacking Context Kuralı:** Açılır menü (dropdown/popover) içeren `<header>` / `.top-mini-bar` kapsayıcıları, kardeş `<section>` elemanlarının (`z-index: 10`) üstünde ve Bootstrap modallarının (`1055`) altında bir `z-index` (`1030`) ile `overflow: visible` taşımalıdır. Dış tıklama kontrollerinde `e.target !== el` yerine `!el.contains(e.target)` kullanılır ve her yeni tıklanabilir menü yayın öncesi DOM/görünürlük testinden geçirilir.

## 5 Uzman Agent Rolü

- **`mufredat-arastirmaci`**: MEBİ, ÖDSGM, OGM Materyal ve ÖSYM kaynaklarını tarar; sınıf/dönem bazlı kazanım listesi ve yazılı senaryosu çıkarır.
- **`soru-yazari`**: Çıkarılan kazanımlara göre %100 özgün, güncel MEB müfredatına uyumlu, kolay/orta/zor dengeli sorular üretir.
- **`matematik-denetci`**: Çözüm doğruluğunu, tek doğru cevap garantisini, çeldirici kalitesini ve 6 dildeki çeviri tutarlılığını doğrular.
- **`yayin-ve-arayuz-uzmani`**: Önyüz/arkayüz güncellemelerini uygular, `sw.js` sürümünü artırır, Cloud Run'a yayınlar ve canlı uç noktaları test eder.
- **`ogrenci-iletisim-uzmani`**: Kayıtlı öğrencileri sınıf, puan, grup ve takviye talebine göre segmentler; KVKK/İYS uyumlu mesaj şablonları ve arama akışları yönetir.

## İlgili Yapılandırmalar

- Strateji belgesi: `PROJE_STRATEJISI.md`
- Skill'ler (7 adet): `.agents/skills/*/SKILL.md`
- Hook'lar (5 adet): `.agents/hooks.json` ve `.agents/hooks/`
- Bot tanımları (5 adet): `.agents/bots.json`
