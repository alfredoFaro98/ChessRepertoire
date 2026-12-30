const test = require('node:test');
const assert = require('node:assert/strict');
const { steps } = require('../static/repertoire/js/puzzle-path.js');

test('the token walks from the last seen square to the current one', () => {
  assert.deepEqual(steps(0, 2, 12), [1, 2, 3]);
  assert.deepEqual(steps(4, 4, 12), [5]);
});
test('the token stops on the finish line', () => {
  assert.deepEqual(steps(10, 12, 12), [11, 12]);
  assert.deepEqual(steps(12, 12, 12), [12]);
});
