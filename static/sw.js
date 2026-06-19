// Service Worker — FastFood POS
const CACHE = "fastfood-pos-v1";
const OFFLINE_URL = "/offline";

// Fichiers à mettre en cache
const ASSETS = ["/login", "/static/manifest.json", "/static/icon-192.png"];

self.addEventListener("install", e => {
  e.waitUntil(
    caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", e => {
  // Pour les requêtes navigation, toujours essayer le réseau
  if (e.request.mode === "navigate") {
    e.respondWith(
      fetch(e.request).catch(() =>
        caches.match("/login").then(r => r || new Response(
          `<html><body style="font-family:sans-serif;text-align:center;padding:40px;background:#1A237E;color:white">
          <h2>🍕 FastFood POS</h2>
          <p style="color:#90CAF9">Serveur non disponible</p>
          <p>Assurez-vous que l'ordinateur est allumé et l'application lancée</p>
          <button onclick="location.reload()" style="background:#FF8C00;color:white;border:none;padding:12px 24px;border-radius:8px;font-size:16px;margin-top:20px;cursor:pointer">🔄 Réessayer</button>
          </body></html>`,
          {headers:{"Content-Type":"text/html"}}
        ))
      )
    );
    return;
  }
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
