const CACHE = 'dh-shell-v17';
const SHELL = ['/ui/', '/ui/index.html', '/ui/css/style.css', '/ui/js/db.js', '/ui/js/api.js', '/ui/js/ui.js', '/ui/js/app.js', '/ui/manifest.webmanifest'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).catch(()=>{})); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k))))); self.clients.claim(); });
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  if (e.request.method !== 'GET') return;
  if (!url.pathname.startsWith('/ui/')) return;
  if (url.pathname === '/ui/sw.js') return;
  e.respondWith(
    fetch(e.request).then(res => {
      if (res.ok) {
        const clone = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, clone));
      }
      return res;
    }).catch(() => caches.match(e.request).then(r => r || caches.match('/ui/index.html')))
  );
});
