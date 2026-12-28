/* Small shared controls. Existing application settings and theme storage remain authoritative. */
(() => {
  'use strict';
  const root = document.documentElement;
  const dark = () => root.dataset.theme === 'dark' || root.classList.contains('dark');
  let appearance, opener;
  function update() {
    document.querySelectorAll('[data-suite-theme-control]').forEach(button => {
      const label = dark() ? 'Attiva tema chiaro' : 'Attiva tema scuro';
      button.setAttribute('aria-label', label); button.title = label;
    });
    appearance?.querySelectorAll('[data-suite-theme]').forEach(button => button.setAttribute('aria-pressed', String((button.dataset.suiteTheme === 'dark') === dark())));
  }
  function openAppearance(trigger) {
    opener = trigger;
    if (!appearance) {
      appearance = document.createElement('dialog');
      appearance.className = 'suite-appearance'; appearance.setAttribute('aria-labelledby', 'suite-appearance-title');
      appearance.innerHTML = '<div class="suite-appearance-head"><h2 id="suite-appearance-title">Impostazioni</h2><button type="button" class="suite-appearance-close" aria-label="Chiudi impostazioni">×</button></div><fieldset><legend>Tema</legend><div class="suite-appearance-options"><button type="button" data-suite-theme="light">Chiaro</button><button type="button" data-suite-theme="dark">Scuro</button></div></fieldset>';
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
  new MutationObserver(update).observe(root, {attributes:true,attributeFilter:['data-theme','class']});
  document.addEventListener('DOMContentLoaded', update);
  document.addEventListener('enhancedload', update);
  update();
})();
