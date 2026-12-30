/* Small shared controls. Existing application settings and theme storage remain authoritative. */
(() => {
  'use strict';
  const root = document.documentElement;
  const dark = () => root.dataset.theme === 'dark' || root.classList.contains('dark');
  // Light palettes live in palettes.css. The choice stays in this app: every app has its own origin and storage.
  const palettes = [['bosco', 'Bosco'], ['ardesia', 'Ardesia'], ['sabbia', 'Sabbia'], ['prugna', 'Prugna']], paletteKey = 'suite-palette';
  const palette = () => root.dataset.palette || 'bosco';
  const themeColor = document.querySelector('meta[name="theme-color"]'), defaultThemeColor = themeColor?.content;
  function restorePalette() {
    let saved; try { saved = localStorage.getItem(paletteKey); } catch {}
    const known = palettes.some(([id]) => id === saved) && saved !== 'bosco';
    if (known && root.dataset.palette !== saved) root.dataset.palette = saved;
    else if (!known && root.dataset.palette) delete root.dataset.palette;
  }
  function choosePalette(id) {
    if (!palettes.some(([known]) => known === id)) return;
    try { if (id === 'bosco') localStorage.removeItem(paletteKey); else localStorage.setItem(paletteKey, id); } catch {}
    if (id === 'bosco') delete root.dataset.palette; else root.dataset.palette = id;
    // Palettes belong to the light theme: choosing one shows it.
    if (dark()) document.querySelector('[data-suite-theme-control]')?.click();
  }
  let appearance, opener;
  function update() {
    document.querySelectorAll('[data-suite-theme-control]').forEach(button => {
      const label = dark() ? 'Attiva tema chiaro' : 'Attiva tema scuro';
      button.setAttribute('aria-label', label); button.title = label;
    });
    document.querySelectorAll('[data-suite-palette]').forEach(button => button.setAttribute('aria-pressed', String(!dark() && button.dataset.suitePalette === palette())));
    if (themeColor) themeColor.content = !dark() && root.dataset.palette && getComputedStyle(root).getPropertyValue('--suite-sidebar').trim() || defaultThemeColor;
    appearance?.querySelectorAll('[data-suite-theme]').forEach(button => button.setAttribute('aria-pressed', String((button.dataset.suiteTheme === 'dark') === dark())));
  }
  function openAppearance(trigger) {
    opener = trigger;
    if (!appearance) {
      appearance = document.createElement('dialog');
      appearance.className = 'suite-appearance'; appearance.setAttribute('aria-labelledby', 'suite-appearance-title');
      appearance.innerHTML = '<div class="suite-appearance-head"><h2 id="suite-appearance-title">Impostazioni</h2><button type="button" class="suite-appearance-close" aria-label="Chiudi impostazioni">×</button></div><fieldset><legend>Tema</legend><div class="suite-appearance-options"><button type="button" data-suite-theme="light">Chiaro</button><button type="button" data-suite-theme="dark">Scuro</button></div></fieldset><fieldset><legend>Colore del tema chiaro</legend><div class="suite-appearance-options suite-palette-options">' + palettes.map(([id, label]) => `<button type="button" data-suite-palette="${id}"><i aria-hidden="true"></i>${label}</button>`).join('') + '</div></fieldset>';
      document.body.append(appearance);
      appearance.querySelector('.suite-appearance-close').addEventListener('click', () => appearance.close());
      appearance.addEventListener('close', () => opener?.isConnected && opener.focus());
      appearance.addEventListener('click', event => {
        const theme = event.target.closest('[data-suite-theme]')?.dataset.suiteTheme;
        if (theme && (theme === 'dark') !== dark()) document.querySelector('[data-suite-theme-control]')?.click();
      });
    }
    update(); appearance.showModal();
  }
  document.addEventListener('click', event => {
    const choice = event.target.closest('[data-suite-palette]');
    if (choice) { choosePalette(choice.dataset.suitePalette); return; }
    const settings = event.target.closest('[data-suite-appearance]');
    if (settings) { openAppearance(settings); return; }
    const toggle = event.target.closest('[data-suite-toggle]');
    if (!toggle) return;
    const theme = dark() ? 'light' : 'dark';
    if (toggle.dataset.suiteToggle === 'smarthome') {
      try { localStorage.setItem('smarthome.theme', theme); } catch {}
      root.dataset.theme = theme; window.smartHomeApplyTheme?.();
    } else if (toggle.dataset.suiteToggle === 'chess') {
      const api = window.ChessAppearance;
      if (api) api.save({...api.get(), theme});
    }
  });
  new MutationObserver(update).observe(root, {attributes:true,attributeFilter:['data-theme','data-palette','class']});
  // Same app open in another tab.
  addEventListener('storage', event => { if (event.key === paletteKey) restorePalette(); });
  // Settings dialogs that an app draws only when they open.
  if (document.body) new MutationObserver(() => { if (document.querySelector('[data-suite-palette]:not([aria-pressed])')) update(); }).observe(document.body, {childList:true,subtree:true});
  document.addEventListener('DOMContentLoaded', update);
  document.addEventListener('enhancedload', () => { restorePalette(); update(); });
  restorePalette();
  update();
})();
