// Offline support. Public pages and the auditor's own files are fetched from
// the network first and kept as a fallback; the Python runtime and fonts from
// the CDN are versioned URLs, so they are served from cache once fetched. After
// one online visit the whole auditor, Python included, works offline.
const CACHE = 'odoo-auditor-v2';
const SHELL = ['/', '/offline.html', '/site/landing.css', '/site/theme.js', '/site/landing.js', '/site/icon.svg'];
const CDN = ['https://cdn.jsdelivr.net/pyodide/', 'https://fonts.googleapis.com/', 'https://fonts.gstatic.com/'];

self.addEventListener('install', (e) => e.waitUntil(
  caches.open(CACHE)
    .then((c) => c.addAll(SHELL))
    .then(() => self.skipWaiting())));

self.addEventListener('activate', (e) => e.waitUntil(
  caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));

const put = (req, res) => {
  // A redirect means the visitor was sent to sign in: never cache that page
  // under the asset's URL.
  if ((res.ok && !res.redirected) || res.type === 'opaque') {
    const copy = res.clone();
    caches.open(CACHE).then((c) => c.put(req, copy));
  }
  return res;
};

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  if (CDN.some((p) => req.url.startsWith(p))) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => put(req, res))));
    return;
  }
  if (url.origin !== location.origin) return;
  if (url.pathname === '/login' || url.pathname === '/logout' || url.pathname === '/demo') return;

  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).then((res) => put(req, res))
      .catch(() => caches.match(req).then((hit) => hit || caches.match('/offline.html'))));
    return;
  }
  e.respondWith(fetch(req).then((res) => put(req, res)).catch(() => caches.match(req)));
});
