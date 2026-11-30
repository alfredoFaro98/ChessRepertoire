const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../static/repertoire/js/training-save.js'), 'utf8');

function harness() {
  const storage = new Map(), calls = [], controls = new Map();
  let offline = false;
  const context = {
    window: { addEventListener() {} },
    document: { getElementById(id) { if (!controls.has(id)) controls.set(id, { textContent: '', hidden: true, addEventListener() {} }); return controls.get(id); } },
    localStorage: { getItem: key => storage.get(key), setItem: (key,value) => storage.set(key,value) },
    crypto: { randomUUID: () => '12345678-1234-1234-1234-123456789012' },
    fetch: async (url,options) => {
      calls.push({ url, body: JSON.parse(options.body) });
      if (offline) throw new Error('offline');
      return { ok: true, json: async () => ({ ok: true, completamenti: 1, accuracy: 100, mistakes: 0 }) };
    },
  };
  vm.runInNewContext(source, context);
  const saver = new context.window.TrainingSave({ url: '/opening/1/line/1/train/event/', csrfToken: 'csrf' });
  return { saver, storage, calls, controls, setOffline(value) { offline = value; } };
}

test('an offline training event survives and retries with the same idempotency key', async () => {
  const h = harness(); h.setOffline(true);
  assert.equal(await h.saver.send({ event: 'completed', correct_moves: 1, total_moves: 1 }), null);
  assert.equal(JSON.parse(h.storage.get('chessTrainingPendingEvents')).length, 1);
  assert.equal(h.controls.get('retryTrainingBtn').hidden, false);
  h.setOffline(false); await h.saver.retry();
  assert.equal(h.calls[0].body.event_key, h.calls[1].body.event_key);
  assert.equal(JSON.parse(h.storage.get('chessTrainingPendingEvents')).length, 0);
  assert.equal(h.controls.get('comp-count-inline').textContent, 1);
});

test('a successful event is removed and the user sees confirmation', async () => {
  const h = harness();
  const result = await h.saver.send({ event: 'completed', correct_moves: 1, total_moves: 1 });
  assert.equal(result.ok, true);
  assert.equal(h.controls.get('trainingSaveStatus').textContent, 'Progressi salvati.');
  assert.equal(h.controls.get('retryTrainingBtn').hidden, true);
});
