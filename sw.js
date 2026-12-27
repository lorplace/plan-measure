/* Plan Measure offline service worker.
   Precaches every runtime asset. HTML and mutable app scripts use network-first
   so a later deploy arrives when online, while the last good copy still boots
   with no signal. Libraries, fonts and icons stay cache-first. */
const VERSION = '2026-12-27-1';
const CACHE = 'plan-measure-' + VERSION;
const PRECACHE = [
  './',
  './index.html',
  './style.css',
  './app.js',
  './units.js',
  './cad.js',
  './cadworker.js',
  './sw.js',
  './manifest.webmanifest',
  './icon.svg',
  './icon-180.png',
  './icon-192.png',
  './icon-512.png',
  './fonts/barlow-semi-condensed-latin-400-normal.woff2',
  './fonts/barlow-semi-condensed-latin-500-normal.woff2',
  './fonts/barlow-semi-condensed-latin-600-normal.woff2',
  './fonts/barlow-semi-condensed-latin-700-normal.woff2',
  './lib/pdf.min.js',
  './lib/pdf-lib.min.js',
  './lib/pdf.worker.min.js',
  './lib/dxf-parser.js',
  './lib/dwg/dist/libredwg-web.js',
  './lib/dwg/wasm/libredwg-web.js',
  './lib/dwg/wasm/libredwg-web.wasm',
  './lib/dwg/NOTICE.txt'
];

function isMutable(url) {
  const path = url.pathname;
  return path.endsWith('/') || /\/(?:index\.html|style\.css|app\.js|units\.js|cad\.js|cadworker\.js|manifest\.webmanifest|sw\.js)$/.test(path);
}

function isStatic(url) {
  const path = url.pathname;
  return path.includes('/lib/') || path.includes('/fonts/') || /\/icon(?:-\d+)?\.(?:png|svg)$/.test(path);
}

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await cache.addAll(PRECACHE);
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k.startsWith('plan-measure-') && k !== CACHE).map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

async function networkFirst(req) {
  const cache = await caches.open(CACHE);
  try {
    const res = await fetch(req);
    if (res && res.ok) cache.put(req, res.clone());
    return res;
  } catch (err) {
    const hit = await cache.match(req, { ignoreSearch: true });
    if (hit) return hit;
    if (req.mode === 'navigate') {
      return (await cache.match('./index.html')) || (await cache.match('./')) || Response.error();
    }
    throw err;
  }
}

async function cacheFirst(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req, { ignoreSearch: true });
  if (hit) return hit;
  const res = await fetch(req);
  if (res && res.ok) cache.put(req, res.clone());
  return res;
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.mode === 'navigate' || isMutable(url)) {
    event.respondWith(networkFirst(req));
    return;
  }
  if (isStatic(url)) {
    event.respondWith(cacheFirst(req));
    return;
  }
  event.respondWith(networkFirst(req));
});
