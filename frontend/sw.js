const CACHE_NAME = "upi-scam-shield-v2";

const STATIC_ASSETS = [
  "/css/styles.css",
  "/js/supabase-auth.js",
  "/js/voice.js",
  "/js/scanner.js",
  "/js/dashboard.js",
  "/manifest.json",
  "/assets/icon-192.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);

  // Never intercept non-GET requests, third-party domains, or live /api/ endpoints
  if (req.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) {
    return;
  }

  // Network-first for HTML navigation with a clean offline fallback
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req).catch(
        () =>
          new Response(
            `<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Offline — UPI Scam Shield</title></head><body style="margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#09090b;color:#f4f4f5;font-family:system-ui,sans-serif;text-align:center;padding:24px"><div><h1 style="color:#10b981;margin-bottom:8px">You are offline</h1><p style="color:#a1a1aa;max-width:340px">Reconnect to mobile data or Wi-Fi to run live UPI fraud checks. Remember: never scan a QR code or enter your UPI PIN to receive money.</p><button onclick="location.reload()" style="margin-top:16px;padding:10px 20px;border-radius:12px;border:none;background:#059669;color:#fff;font-weight:700;cursor:pointer">Retry</button></div></body></html>`,
            { headers: { "Content-Type": "text/html; charset=utf-8" } }
          )
      )
    );
    return;
  }

  // Network-first for local CSS/JS/assets so UI updates appear immediately
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.ok) {
          const clone = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone));
        }
        return res;
      })
      .catch(() => caches.match(req))
  );
});
