(function () {
  'use strict';
  window.ChessReviewRunner = class {
    constructor(options) { this.options = options; this.running = false; this.paused = false; }
    pause() { this.paused = true; }
    async run(config) {
      if (this.running) return;
      this.running = true;
      this.paused = false;
      let engine, rejectSearch, resolveSearch;
      try {
        engine = this.options.engineFactory({
          depth: config.depth, movetime: config.movetime,
          onComplete: info => { if (resolveSearch) resolveSearch(info); },
          onState: state => { if (state === 'error' && rejectSearch) rejectSearch(new Error('Stockfish non disponibile. Riprova la revisione.')); },
        });
        for (const ply of config.indices) {
          if (this.paused) break;
          const previous = this.options.analyses.get(ply);
          if (previous && (previous.engine === 'Posizione conclusa' ||
              ((!config.engineName || previous.engine === config.engineName) &&
               (previous.depth >= config.depth || previous.movetime >= config.movetime)))) continue;
          const fen = this.options.frames[ply].fen;
          const board = new Chess(fen);
          let info;
          if (board.in_checkmate() || board.in_stalemate() || board.insufficient_material()) {
            info = { fen, cp: board.in_checkmate() ? null : 0, mate: board.in_checkmate() ? 0 : null, pv: [], depth: 0, engine: 'Posizione conclusa' };
          } else {
            info = await new Promise((resolve, reject) => {
              resolveSearch = resolve; rejectSearch = reject;
              if (engine.closed) return reject(new Error('Motore non disponibile. Riprova.'));
              engine.analyse(fen);
            });
            resolveSearch = rejectSearch = null;
            if (!info || info.fen !== fen || !info.pv) throw new Error('Stockfish non ha prodotto una variante. Riprova.');
          }
          const payload = Object.assign({}, info, { ply, movetime: config.movetime, pv: Array.isArray(info.pv) ? info.pv : info.pv.trim().split(/\s+/).slice(0, 16) });
          const saved = await this.options.save(payload);
          this.options.analyses.set(ply, saved.analysis);
          this.options.onSaved(saved);
        }
      } finally {
        if (engine) engine.dispose();
        this.running = false;
      }
      return { paused: this.paused };
    }
  };
})();
