/* 技術與商業摘要 — Service Worker
 * 策略：
 *   導覽請求 → network-first（每天的新摘要即時看到），失敗才回快取
 *   靜態資源 → stale-while-revalidate，讀過的文章之後離線也讀得到
 *   只快取「成功且正確」的回應，避免把 404 / 錯誤頁寫進快取
 */
const VERSION = 'davin-v3';
const SHELL = [
  './',
  './index.html',
  './read.html',
  './manifest.webmanifest',
  './archive.json',
  './assets/icons/apple-touch-icon.png',
  './assets/brief.js',
  './assets/icons/icon-192.png',
  './assets/icons/icon-512.png'
];

self.addEventListener('install', (e) => {
  e.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    await Promise.allSettled(
      SHELL.map(async (url) => {
        try {
          const res = await fetch(new Request(url, { cache: 'reload' }));
          if (res.ok) await cache.put(url, res);
        } catch (_) { /* 單一資源失敗不影響安裝 */ }
      })
    );
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (e) => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

function cacheable(res) {
  return res && res.ok && (res.type === 'basic' || res.type === 'default');
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;

  let url;
  try { url = new URL(req.url); } catch (_) { return; }
  if (url.origin !== self.location.origin) return;
  if (url.pathname.endsWith('/sw.js')) return;

  if (req.mode === 'navigate') {
    e.respondWith((async () => {
      try {
        const res = await fetch(req);
        if (cacheable(res)) {
          const cache = await caches.open(VERSION);
          cache.put(req, res.clone());
        }
        return res;
      } catch (_) {
        return (await caches.match(req, { ignoreSearch: true }))
            || (await caches.match('./index.html'))
            || Response.error();
      }
    })());
    return;
  }

  e.respondWith((async () => {
    const hit = await caches.match(req, { ignoreSearch: true });
    const update = fetch(req)
      .then(async (res) => {
        if (cacheable(res)) {
          const cache = await caches.open(VERSION);
          cache.put(req, res.clone());
        }
        return res;
      })
      .catch(() => hit);
    return hit || update;
  })());
});
