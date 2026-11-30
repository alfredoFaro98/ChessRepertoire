(function () {
  'use strict';
  window.createTrainingEngine = function (workerUrl) {
    const score = document.getElementById('evalScore');
    const fill = document.getElementById('evalFill');
    const status = document.getElementById('engineStatus');
    const line = document.getElementById('engineLine');
    const labels = { loading: 'Caricamento di Stockfish 19 completo…', ready: 'Stockfish 19 pronto', analysing: 'Calcolo in corso…', done: 'Analisi completata', invalid: 'Posizione non valida: analisi sospesa', unavailable: 'Valutazione non disponibile', error: 'Motore non disponibile. Puoi continuare l’allenamento.' };
    let lastDepth = null;
    const engine = new ChessEngine({
      workerUrl,
      onState(state) {
        if (state === 'analysing' || state === 'invalid' || state === 'error' || state === 'unavailable') {
          if (score) score.textContent = state === 'analysing' ? '…' : '—';
          if (fill) fill.style.height = '50%';
          if (line) line.textContent = '';
          lastDepth = null;
        }
        if (status) status.textContent = labels[state] + (state === 'done' && lastDepth ? ' · profondità ' + lastDepth : '');
      },
      onEvaluation(data) {
        lastDepth = data.depth;
        if (score) score.textContent = ChessEngine.label(data);
        const pct = data.mate !== null ? (data.mate > 0 ? 100 : data.mate < 0 ? 0 : 50) : 50 + Math.atan(data.cp / 400) * 100 / Math.PI;
        if (fill) fill.style.height = pct + '%';
        if (status) status.textContent = 'Stockfish 19 · profondità ' + data.depth;
        if (line) line.textContent = ChessEngine.line(data);
      },
    });
    window.addEventListener('pagehide', () => engine.dispose(), { once: true });
    return engine;
  };
})();
