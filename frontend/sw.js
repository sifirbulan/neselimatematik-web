const CACHE_NAME = "neseli-matematik-v23";
const PRECACHE_ASSETS = [
  "./",
  "./index.html",
  "./style.css",
  "./script.js",
  "./translations.js",
  "./manifest.webmanifest",
  "./logo-nav.png",
  "./nes-bird.png",
  "./nes-wordmark.png",
  "./whatsapp.png",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/apple-touch-icon.png",
  "./sirin.html",
  "./neseli.html",
  "./tatli.html",
  "./zirve.html",
  "./gruplar.html",
  "./gizlilik.html",
  "./kurumsal.html"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_ASSETS))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  // Sadece aynı kaynaklı statik dosyaları yönet; API çağrılarına müdahale etme
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.status === 200 && res.type === "basic") {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req).then((cached) => cached || caches.match("./index.html")))
  );
});

// === Üyelere Ekran Bildirimi (Web Push) Alımı ve Tıklama Yönetimi ===
self.addEventListener("push", (event) => {
  let payload = {
    title: "Neş'eli Matematik",
    body: "Yeni bir bildirimin var!",
    url: "./index.html",
    icon: "./icons/icon-192.png",
    badge: "./icons/icon-192.png",
    tag: "neseli-notification",
  };

  if (event.data) {
    try {
      const parsed = event.data.json();
      if (parsed && typeof parsed === "object") {
        payload = { ...payload, ...parsed };
      }
    } catch {
      const rawText = event.data.text();
      if (rawText) payload.body = rawText;
    }
  }

  event.waitUntil(
    self.registration.showNotification(payload.title || "Neş'eli Matematik", {
      body: payload.body || "",
      icon: payload.icon || "./icons/icon-192.png",
      badge: payload.badge || "./icons/icon-192.png",
      tag: payload.tag || "neseli-notification",
      renotify: true,
      vibrate: [160, 80, 160],
      data: { url: payload.url || "./index.html" },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const rawUrl = (event.notification && event.notification.data && event.notification.data.url) || "./index.html";
  const targetUrl = new URL(rawUrl, self.location.origin).href;

  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then((windowClients) => {
      for (const client of windowClients) {
        if (client.url.startsWith(self.location.origin) && "focus" in client) {
          client.focus();
          if ("navigate" in client && client.url !== targetUrl) {
            return client.navigate(targetUrl).catch(() => client);
          }
          return client;
        }
      }
      if (clients.openWindow) {
        return clients.openWindow(targetUrl);
      }
      return undefined;
    })
  );
});
