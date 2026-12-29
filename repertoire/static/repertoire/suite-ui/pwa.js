/* Optional online PWA support. The same document remains a regular web page. */
(() => {
  'use strict';
  if (!window.isSecureContext || !('serviceWorker' in navigator)) return;
  const manifest = document.querySelector('link[rel="manifest"]');
  if (!manifest || manifest.dataset.pwaRegistered) return;
  manifest.dataset.pwaRegistered = 'pending';
  const manifestUrl = new URL(manifest.href, document.baseURI);
  if (manifestUrl.origin !== location.origin) return;
  const worker = new URL('service-worker.js', manifestUrl);
  const scope = new URL('./', manifestUrl).pathname;
  function register() {
    navigator.serviceWorker.register(worker.href, {scope, updateViaCache:'none'})
      .then(() => navigator.serviceWorker.ready)
      .then(() => { manifest.dataset.pwaRegistered = 'true'; })
      .catch(() => { manifest.dataset.pwaRegistered = 'unavailable'; });
  }
  if (document.readyState === 'loading') window.addEventListener('DOMContentLoaded', register, {once:true});
  else register();
})();
