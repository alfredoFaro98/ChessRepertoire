const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const chessModule = require('../static/vendor/chessjs/chess.min.js');
const Chess = chessModule.Chess || chessModule;
const source = fs.readFileSync(path.join(__dirname, '../static/repertoire/js/engine.js'), 'utf8');

function harness() {
  let worker;
  class Worker {
    constructor() { worker = this; this.commands = []; }
    postMessage(command) { this.commands.push(command); }
    terminate() { this.terminated = true; }
    reply(message) { this.onmessage({ data: message }); }
  }
  const context = { Chess, Worker, window: { addEventListener() {} }, setTimeout: () => 1, clearTimeout() {} };
  vm.runInNewContext(source, context);
  const updates = [], states = [], completed = [];
  const engine = new context.window.ChessEngine({ workerUrl: 'stockfish.js', onEvaluation: e => updates.push(e), onState: s => states.push(s), onComplete: e => completed.push(e) });
  const ready = () => { worker.reply('uciok'); worker.reply('readyok'); };
  return { engine, worker, updates, states, completed, ready, API: context.window.ChessEngine };
}

test('analysis waits for the complete UCI handshake', () => {
  const h = harness();
  h.engine.analyse(new Chess().fen());
  assert.deepEqual(h.worker.commands, ['uci']);
  h.ready();
  assert.equal(h.worker.commands.filter(c => c.startsWith('position fen')).length, 1);
});

test('rapid changes drain the old search and analyse only the latest position', () => {
  const h = harness(), board = new Chess();
  h.ready(); h.engine.analyse(board.fen());
  board.move('e4'); h.engine.analyse(board.fen());
  board.move('e5'); const latest = board.fen(); h.engine.analyse(latest);
  h.worker.reply('info depth 12 score cp 90 pv e2e4');
  assert.equal(h.updates.length, 0);
  assert.equal(h.worker.commands.filter(c => c === 'stop').length, 1);
  h.worker.reply('bestmove e2e4');
  assert.equal(h.worker.commands.filter(c => c.startsWith('position fen')).at(-1), 'position fen ' + latest);
  h.worker.reply('info depth 14 score cp 30 pv g1f3');
  assert.equal(h.updates[0].fen, latest);
});

test('the score is normalized using the searched position side to move', () => {
  const h = harness(), board = new Chess(); board.move('e4');
  h.ready(); h.engine.analyse(board.fen());
  h.worker.reply('info depth 12 score cp -32 pv e7e5');
  assert.equal(h.updates[0].cp, 32);
  assert.equal(h.API.label(h.updates[0]), '+0.3');
});

test('invalid or incomplete positions never reach the engine', () => {
  const h = harness(); h.ready();
  h.engine.analyse('8/8/8/8/P7/8/7k/8 w - - 0 1');
  h.engine.analyse('8/8/8/8/8/8/4k3/4K3 w - - 0 1');
  assert.equal(h.worker.commands.filter(c => c.startsWith('position fen')).length, 0);
  assert.equal(h.states.at(-1), 'invalid');
});

test('bounded scores are not presented as exact evaluations', () => {
  const h = harness(); h.ready(); h.engine.analyse(new Chess().fen());
  h.worker.reply('info depth 10 score cp 40 lowerbound pv e2e4');
  assert.equal(h.updates.length, 0);
});

test('mate zero and legal principal variations are displayed correctly', () => {
  const h = harness();
  assert.equal(h.API.label({ mate: 0 }), 'Matto');
  assert.equal(h.API.line({ fen: new Chess().fen(), pv: 'e2e4 e7e5' }), 'e4 e5');
});

test('worker failures are visible and disposed workers cannot produce late results', () => {
  const h = harness(); h.ready(); h.engine.analyse(new Chess().fen());
  h.worker.onerror();
  h.worker.reply('info depth 12 score cp 80 pv e2e4');
  assert.equal(h.states.at(-1), 'error');
  assert.equal(h.worker.terminated, true);
  assert.equal(h.updates.length, 0);
});

test('batch completion includes the engine identity and only the current position', () => {
  const h=harness(), board=new Chess();h.worker.reply('id name Stockfish Test');h.ready();h.engine.analyse(board.fen());
  board.move('e4');h.engine.analyse(board.fen());h.worker.reply('bestmove e2e4');assert.equal(h.completed.length,0);
  h.worker.reply('info depth 12 score cp 20 pv e7e5');h.worker.reply('bestmove e7e5');
  assert.equal(h.completed.length,1);assert.equal(h.completed[0].fen,board.fen());assert.equal(h.completed[0].engine,'Stockfish Test');
});
