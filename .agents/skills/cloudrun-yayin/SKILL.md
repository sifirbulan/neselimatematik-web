---
name: cloudrun-yayin
description: >-
  Değişiklikleri doğrulayıp frontend/sw.js önbellek sürümünü güncelleyerek
  Google Cloud Run (Starter Tier) canlı ortamına yayınlamak ve GitHub main
  dalına göndermek için kullanılır.
---

# Cloud Run Canlı Yayın Akışı

## Adımlar

1. **Sözdizimi Kontrolü:**
   ```bash
   python3 -m py_compile backend/main.py && node --check frontend/script.js && node --check frontend/sw.js
   ```
2. **PWA Önbellek Sürümü ve Etkileşimli UI Kontrolü:**
   - `frontend/` dosyalarında değişiklik varsa `frontend/sw.js` içindeki `CACHE_NAME` sürümünü bir artır.
   - Yeni veya değiştirilen açılır menü/buton varsa üst kapsayıcıların (`header`, `.top-mini-bar`) `z-index` değerinin kardeş `<section>` elemanlarından yüksek olduğunu (`z-index: 1030`, `overflow: visible`) ve dış tıklama kontrollerinde `.contains(e.target)` kullanıldığını doğrula.
3. **Cloud Run Starter Tier Dağıtımı:**
   ```bash
   CLOUDSDK_CORE_INTERACTIVE_UX_STYLE=OFF gcloud alpha run deploy neselimatematik \
     --project=sinuous-micron-r7jcg --billing-project=sinuous-micron-r7jcg \
     --source . --no-build --base-image=python313 --run-upload \
     --region=europe-west2 --allow-unauthenticated \
     --update-env-vars PYTHONPATH=./vendor:. \
     --max=1 --no-cpu-boost --labels=managed-by=antigravity --quiet
   ```
4. **Canlı Doğrulama:**
   - `gcloud run services describe neselimatematik --project=sinuous-micron-r7jcg --billing-project=sinuous-micron-r7jcg --region=europe-west2 --format="yaml(status.conditions)" --quiet` çıktısında `Ready: True` olduğunu teyit et.
   - `https://neselimatematik-510643818590.europe-west2.run.app` üzerinde ilgili sayfa/uç noktayı test et.
5. **GitHub Push:**
   - `.firebaserc` ve `vendor/` hariç yalnızca değiştirilen dosyaları `git add`, `git commit`, `git push origin main` ile gönder.
