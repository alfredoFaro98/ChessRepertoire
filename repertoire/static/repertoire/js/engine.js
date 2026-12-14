/* One UCI search at a time; scores belong to the FEN that was searched. */
(function () {
  'use strict';
  class ChessEngine {
    constructor(options) {
      this.options = options;
      this.pending = null;
      this.active = null;
      this.ready = false;
      this.stopping = false;
      this.closed = false;
      this.name = 'Stockfish';
      this.state('loading');
      try {
        this.worker = new Worker(options.workerUrl);
        this.worker.onmessage = event => this.message(String(event.data));
        this.worker.onerror = () => this.fail();
        this.worker.onmessageerror = () => this.fail();
        this.worker.postMessage('uci');
        // The full NNUE network is about 99 MB; allow time to load and compile it.
        this.bootTimer = setTimeout(() => { if (!this.ready) this.fail(); }, 60000);
      } catch (_) { this.fail(); }
    }
    state(state) { if (this.options.onState) this.options.onState(state); }
    fail() {
      if (this.closed) return;
      this.dispose();
      this.state('error');
    }
    static valid(fen) {
      try {
        const board = new Chess(fen);
        const kings = { w: [], b: [] };
        const rows = board.board();
        for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) {
          const piece = rows[r][c];
          if (!piece) continue;
          if (piece.type === 'k') kings[piece.color].push([r, c]);
          if (piece.type === 'p' && (r === 0 || r === 7)) return false;
        }
        if (kings.w.length !== 1 || kings.b.length !== 1) return false;
        return Math.max(Math.abs(kings.w[0][0] - kings.b[0][0]), Math.abs(kings.w[0][1] - kings.b[0][1])) > 1;
      } catch (_) { return false; }
    }
    analyse(fen) {
      if (this.closed) return;
      if (!ChessEngine.valid(fen)) {
        this.pending = null;
        if (this.active && !this.stopping) { this.stopping = true; this.worker.postMessage('stop'); }
        this.state('invalid');
        return;
      }
      if (this.active && this.active.fen === fen && !this.pending && !this.stopping) return;
      this.pending = { fen, turn: fen.split(' ')[1] };
      this.state(this.ready ? 'analysing' : 'loading');
      if (this.active && !this.stopping) {
        this.stopping = true;
        this.worker.postMessage('stop');
      } else if (!this.active) this.start();
    }
    start() {
      if (!this.ready || !this.pending || this.active || this.closed) return;
      this.active = this.pending;
      this.pending = null;
      this.state('analysing');
      this.worker.postMessage('position fen ' + this.active.fen);
      const movetime = Math.max(100, Math.min(10000, this.options.movetime || 1500));
      this.worker.postMessage('go depth ' + (this.options.depth || 14) + ' movetime ' + movetime);
      this.searchTimer = setTimeout(() => this.fail(), movetime + 20000);
    }
    cancel() {
      this.pending = null;
      if (this.active && !this.stopping && !this.closed) {
        this.stopping = true;
        this.worker.postMessage('stop');
      }
    }
    message(message) {
      if (this.closed) return;
      if (message.startsWith('id name ')) {
        this.name = message.slice(8).trim();
      } else if (message === 'uciok') {
        this.worker.postMessage('setoption name Hash value 64');
        this.worker.postMessage('isready');
      } else if (message === 'readyok') {
        clearTimeout(this.bootTimer);
        this.ready = true;
        this.state('ready');
        this.start();
      } else if (message.startsWith('info ') && this.active && !this.stopping && !this.pending) {
        if (/\b(?:lowerbound|upperbound)\b/.test(message)) return;
        const score = message.match(/\bscore (cp|mate) (-?\d+)/);
        const depth = message.match(/\bdepth (\d+)/);
        if (!score || !depth) return;
        const sign = this.active.turn === 'w' ? 1 : -1;
        const data = {
          fen: this.active.fen, depth: Number(depth[1]),
          cp: score[1] === 'cp' ? Number(score[2]) * sign : null,
          mate: score[1] === 'mate' ? Number(score[2]) * sign : null,
          pv: (message.match(/\bpv (.*)$/) || [null, ''])[1],
        };
        this.active.info = data;
        if (this.options.onEvaluation) this.options.onEvaluation(data);
      } else if (message.startsWith('bestmove')) {
        clearTimeout(this.searchTimer);
        const completed = this.active;
        const latest = completed && !this.stopping && !this.pending;
        this.active = null;
        this.stopping = false;
        if (latest) {
          this.state(completed.info ? 'done' : 'unavailable');
          if (this.options.onComplete) this.options.onComplete(completed.info ? Object.assign({}, completed.info, { engine: this.name }) : null);
        }
        this.start();
      }
    }
    dispose() {
      this.closed = true;
      clearTimeout(this.bootTimer);
      clearTimeout(this.searchTimer);
      if (this.worker) this.worker.terminate();
      this.active = this.pending = null;
    }
    static line(data) {
      try {
        const board = new Chess(data.fen);
        const moves = [];
        for (const uci of data.pv.split(' ').slice(0, 8)) {
          const move = board.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] });
          if (!move) break;
          moves.push(move.san);
        }
        return moves.join(' ');
      } catch (_) { return ''; }
    }
    static label(data) {
      if (data.mate !== null) return data.mate === 0 ? 'Matto' : (data.mate > 0 ? 'M' : '−M') + Math.abs(data.mate);
      const value = data.cp / 100;
      return (value > 0 ? '+' : '') + value.toFixed(1);
    }
  }
  window.ChessEngine = ChessEngine;
  // Workers are disposed on pagehide; restore a fresh controller after bfcache.
  window.addEventListener('pageshow', event => { if (event.persisted) window.location.reload(); });
})();
