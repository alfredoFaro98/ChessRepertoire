(function () {
  'use strict';
  window.createTrainingEngine = function (workerUrl) {
    const score = document.getElementById('evalScore');
    const fill = document.getElementById('evalFill');
    const bar = document.getElementById('evalBar');
    const status = document.getElementById('engineStatus');
    const line = document.getElementById('engineLine');
    const labels = { loading: 'Caricamento di Stockfish 19 completo…', ready: 'Stockfish 19 pronto', analysing: 'Calcolo in corso…', done: 'Analisi completata', invalid: 'Posizione non valida: analisi sospesa', unavailable: 'Valutazione non disponibile', error: 'Motore non disponibile. Puoi continuare l’allenamento.' };
    let lastDepth = null;
    let currentFen = null, terminal = null;
    function show(value, pct, description) {
      if (score) { score.textContent = value; score.title = description; score.style.fontSize = value === '#' || value === '½' ? '14px' : '10px'; }
      if (fill) fill.style.height = pct + '%';
      if (bar) { bar.title = description; bar.setAttribute('aria-label', description); }
    }
    const engine = new ChessEngine({
      workerUrl,
      onState(state) {
        if (terminal) return;
        if (state === 'analysing' || state === 'invalid' || state === 'error' || state === 'unavailable') {
          show(state === 'analysing' ? '…' : '—', 50, labels[state]);
          if (line) line.textContent = '';
          lastDepth = null;
        }
        if (status) status.textContent = labels[state] + (state === 'done' && lastDepth ? ' · profondità ' + lastDepth : '');
      },
      onEvaluation(data) {
        if (terminal || data.fen !== currentFen) return;
        lastDepth = data.depth;
        let pct, value = ChessEngine.label(data), description = 'Valutazione per il Bianco: ' + value;
        if (data.mate === 0) {
          const whiteWins = new Chess(data.fen).turn() === 'b';
          value = '#'; pct = whiteWins ? 100 : 0;
          description = 'Scacco matto · vince il ' + (whiteWins ? 'Bianco' : 'Nero');
        } else if (data.mate !== null) {
          pct = data.mate > 0 ? 100 : 0;
          description = 'Matto in ' + Math.abs(data.mate) + ' · a favore del ' + (data.mate > 0 ? 'Bianco' : 'Nero');
        } else pct = 50 + Math.atan(data.cp / 400) * 100 / Math.PI;
        show(value, pct, description);
        if (status) status.textContent = 'Stockfish 19 · profondità ' + data.depth;
        if (line) line.textContent = ChessEngine.line(data);
      },
    });
    const analyse = engine.analyse.bind(engine);
    engine.analyse = function(fen) {
      currentFen = fen; terminal = null;
      try {
        const position = new Chess(fen);
        if (ChessEngine.valid(fen) && position.in_checkmate()) {
          const whiteWins = position.turn() === 'b';
          terminal = {value:'#', pct:whiteWins ? 100 : 0, description:'Scacco matto · vince il ' + (whiteWins ? 'Bianco' : 'Nero')};
        } else if (ChessEngine.valid(fen) && position.in_draw()) {
          const reason = position.in_stalemate() ? 'Stallo' : position.insufficient_material() ? 'Patta per materiale insufficiente' : 'Patta per la regola delle 50 mosse';
          terminal = {value:'½', pct:50, description:reason};
        }
      } catch (_) {}
      if (terminal) {
        engine.cancel();
        show(terminal.value, terminal.pct, terminal.description);
        if (status) status.textContent = terminal.description;
        if (line) line.textContent = '';
        return;
      }
      analyse(fen);
    };
    engine.setOrientation = function(orientation) {
      if (bar) bar.style.justifyContent = orientation === 'black' ? 'flex-start' : 'flex-end';
    };
    window.addEventListener('pagehide', () => engine.dispose(), { once: true });
    return engine;
  };
})();
