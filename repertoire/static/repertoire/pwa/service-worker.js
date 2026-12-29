/* Online-only worker. Application pages, API responses and documents are never stored here. */
'use strict';
const appName = "ChessTrainer";
const escapeHtml = value => String(value).replace(/[&<>"']/g, character => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[character]));
self.addEventListener('install', event => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', event => {
  const request = event.request, url = new URL(request.url);
  if (request.method !== 'GET' || request.mode !== 'navigate' || url.origin !== self.location.origin) return;
  // Downloads, APIs, administration and sign-in keep their ordinary browser behaviour.
  if (/^\/(?:api|admin|accounts|identity|_framework|static|pwa)(?:\/|$)/i.test(url.pathname)) return;
  event.respondWith(fetch(request, {cache:'no-store'}).catch(() => new Response(`<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escapeHtml(appName)} · Collegamento assente</title>
<style>html{color-scheme:dark;font:16px/1.6 system-ui,sans-serif;background:#131a16;color:#e8eee9}body{margin:0;min-height:100dvh;display:grid;place-items:center}main{max-width:30rem;margin:24px;padding:28px;border:1px solid #526459;border-radius:12px;background:#1b241e}h1{font-size:1.5rem;line-height:1.3}p{color:#c5d1c8}a{display:inline-block;margin-top:12px;padding:10px 18px;border-radius:6px;background:#7bd99b;color:#14271c;text-decoration:none;font-weight:600}a:focus-visible{outline:3px solid #96e4b0;outline-offset:4px}</style></head>
<body><main><p>${escapeHtml(appName)}</p><h1>Collegamento al server assente</h1><p>Per usare l’app il server deve essere acceso e raggiungibile. Controlla la connessione e riprova.</p><a href="">Riprova</a></main></body></html>`, {
    status:503,
    headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}
  })));
});
