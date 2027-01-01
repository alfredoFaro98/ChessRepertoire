(function () {
  'use strict';
  // Sullo stesso browser possono entrare persone diverse: i salvataggi in attesa restano di chi li ha fatti.
  const storageKey = 'chessTrainingPendingEvents' + (window.chessStorageSuffix || '');
  window.TrainingSave = class {
    constructor(options) {
      this.options = options;
      this.status = document.getElementById('trainingSaveStatus');
      this.button = document.getElementById('retryTrainingBtn');
      if (this.button) this.button.addEventListener('click', () => this.retry());
      window.addEventListener('online', () => this.retry());
      this.retry();
    }
    read() {
      try { const data = JSON.parse(localStorage.getItem(storageKey) || '[]'); return Array.isArray(data) ? data : []; }
      catch (_) { return []; }
    }
    write(queue) {
      try { localStorage.setItem(storageKey, JSON.stringify(queue)); }
      catch (_) { if (this.status) this.status.textContent = 'Non riesco a conservare i salvataggi: lascia aperta questa pagina.'; }
    }
    async send(payload) {
      const event = { url: this.options.url, payload: Object.assign({}, payload, { event_key: crypto.randomUUID().replace(/-/g, '') }) };
      this.write(this.read().concat(event));
      return this.deliver(event);
    }
    async deliver(event) {
      try {
        if (this.status) this.status.textContent = 'Salvataggio…';
        const response = await fetch(event.url, {
          method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': this.options.csrfToken },
          body: JSON.stringify(event.payload),
        });
        const result = await response.json();
        if (!response.ok || !result.ok) throw new Error(result.error || 'Salvataggio non riuscito');
        this.write(this.read().filter(e => e.payload.event_key !== event.payload.event_key));
        if (event.url === this.options.url && result.completamenti !== undefined) {
          const count = document.getElementById('comp-count-inline');
          const accuracy = document.getElementById('lineAccuracy');
          const mistakes = document.getElementById('lineMistakes');
          if (count) count.textContent = result.completamenti;
          if (accuracy) accuracy.textContent = Number(result.accuracy).toFixed(1) + '%';
          if (mistakes) mistakes.textContent = result.mistakes;
        }
        const remaining = this.read().length;
        if (this.status) this.status.textContent = remaining ? `${remaining} salvataggi da inviare.` : 'Progressi salvati.';
        if (this.button) this.button.hidden = !remaining;
        return result;
      } catch (_) {
        if (this.status) this.status.textContent = 'Salvataggio in attesa. Riprova: il tentativo è conservato.';
        if (this.button) this.button.hidden = false;
        return null;
      }
    }
    async retry() {
      for (const event of this.read()) {
        if (!/^\/(?:opening|finali)\/\d+\/line\/\d+\/train\/event\/$/.test(event.url)) continue;
        if (!await this.deliver(event)) break;
      }
    }
  };
})();
