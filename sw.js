// Uses the newest version when online and the last one seen when offline.
const CACHE = 'morning-routine-v1';
const FILES = ['./', 'browser.js', 'fonts.css', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.registration.scope)) return;
  e.respondWith(
    fetch(e.request).then(answer => {
      if (answer.ok) {
        const copy = answer.clone();
        e.waitUntil(caches.open(CACHE).then(c => c.put(e.request, copy)));
      }
      return answer;
    }).catch(() => caches.open(CACHE).then(c => c.match(e.request, { ignoreSearch: true }))
      .then(kept => kept || Response.error())),
  );
});
