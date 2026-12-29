/* Shared application identity: the app name leads browser and PWA titles. */
(() => {
  'use strict';
  const identity = document.querySelector('meta[name="application-name"]');
  const name = identity?.content.trim();
  if (!name || !document.head) return;
  const key = value => value.replace(/\s/g, '').toLocaleLowerCase('it');
  const names = new Set([name, ...(identity.dataset.suiteAppAliases || '').split(';')].filter(Boolean).map(key));
  function updateTitle() {
    const titles = Array.from(document.head.querySelectorAll('title'));
    const pageTitle = titles.filter(title => !title.hasAttribute('data-suite-default-title')).at(-1);
    let page = pageTitle?.textContent.trim() || '';
    if (/^https?:\/\//i.test(page) || page === location.host || page === location.hostname) page = '';
    const parts = page.split(/\s+[·|—–-]\s+/).map(part => part.trim()).filter(part => part && !names.has(key(part)));
    const value = [name, ...parts].join(' · ');
    if (!titles.length) {
      const fallback = document.createElement('title');
      fallback.setAttribute('data-suite-default-title', '');
      fallback.textContent = value;
      document.head.appendChild(fallback);
    } else {
      // Blazor can briefly render a default title and a PageTitle together.
      // Keep both consistent while HeadOutlet takes ownership of the page title.
      titles.forEach(title => { if (title.textContent !== value) title.textContent = value; });
    }
  }
  new MutationObserver(updateTitle).observe(document.head, {subtree:true, childList:true, characterData:true});
  document.addEventListener('enhancedload', updateTitle);
  updateTitle();
})();
