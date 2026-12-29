// Service Worker mínimo para habilitar instalação PWA sem cachear assets/APIs nem travar o app após deploys

self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      if (typeof caches !== 'undefined' && caches?.keys) {
        try {
          const keys = await caches.keys();
          await Promise.all(keys.map((key) => caches.delete(key)));
        } catch {
          // ignora falha ao limpar caches legados
        }
      }
      await self.clients.claim();
    })()
  );
});

// Não intercepta requests com event.respondWith para que o navegador gerencie nativamente
// navegações, assets com hash, mídias (Range/CDN), APIs e WebSockets sem risco de ERR_FAILED ou tela branca
self.addEventListener('fetch', () => {});
