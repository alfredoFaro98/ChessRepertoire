(function (global) {
  'use strict';
  class OpeningTrainingProgress {
    constructor(rootId, storage) {
      this.key = 'chessOpeningTraining:' + rootId + (global.chessStorageSuffix || '');
      try { this.storage = storage === undefined ? global.localStorage : storage; } catch (_) {}
    }
    read() {
      try {
        const book = JSON.parse(this.storage.getItem(this.key));
        if (book && book.version === 1 && Number.isInteger(book.round) && book.round > 0 &&
            book.sessions && typeof book.sessions === 'object' && !Array.isArray(book.sessions)) return book;
      } catch (_) {}
      return {version: 1, round: 1, sessions: {}, lastLineId: null};
    }
    write(book) {
      try { this.storage.setItem(this.key, JSON.stringify(book)); return true; } catch (_) { return false; }
    }
    get(lineId, signature) {
      const state = this.read().sessions[lineId];
      return state && state.signature === signature ? state : null;
    }
    save(lineId, state) {
      const book = this.read();
      book.sessions[lineId] = {...state, updatedAt: Date.now()};
      book.lastLineId = String(lineId);
      return this.write(book);
    }
    clearLine(lineId) {
      const book = this.read();
      delete book.sessions[lineId];
      return this.write(book);
    }
    newRound() {
      const book = this.read();
      return this.write({version: 1, round: book.round + 1, sessions: {}, lastLineId: null});
    }
    // Validate by replaying the source, never by trusting a saved FEN or counter.
    validate(state, moves, Chess, requiredSide) {
      if (!state || !['w', 'b'].includes(state.side) || !Number.isInteger(state.idx) ||
          state.idx < 0 || state.idx > moves.length || !Number.isSafeInteger(state.wrong) || state.wrong < 0 ||
          typeof state.waiting !== 'boolean' || typeof state.completed !== 'boolean' ||
          state.completed !== (state.idx === moves.length) || state.completionSent !== state.completed) return null;
      if (requiredSide !== undefined && state.side !== requiredSide) return null;
      const game = new Chess();
      let correct = 0;
      try {
        for (let i = 0; i < state.idx; i++) {
          if (game.turn() === state.side) correct++;
          if (!game.move(moves[i])) return null;
        }
      } catch (_) { return null; }
      if (correct !== state.correct || (!state.completed && !state.waiting && game.turn() !== state.side)) return null;
      return state;
    }
  }
  global.OpeningTrainingProgress = OpeningTrainingProgress;
  if (typeof module !== 'undefined' && module.exports) module.exports = OpeningTrainingProgress;
})(typeof window !== 'undefined' ? window : globalThis);
