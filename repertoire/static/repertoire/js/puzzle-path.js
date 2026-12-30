(function (root) {
  'use strict';

  // Squares the token walks over when the page opens after some progress.
  function steps(from, to, total) {
    const last = Math.min(to + 1, total);
    const first = Math.min(from + 1, last);
    return Array.from({ length: last - first + 1 }, (_, i) => first + i);
  }

  function start(document, storage) {
    const board = document.querySelector('.path-board');
    if (!board) return;
    const token = board.querySelector('.path-token');
    const total = board.querySelectorAll('[data-square]').length;
    const position = Number(board.dataset.position);
    const key = 'chessPath:' + board.dataset.level;
    let seen = position;
    try {
      const saved = storage.getItem(key);
      if (saved !== null && Number(saved) >= 0 && Number(saved) < position) seen = Number(saved);
      storage.setItem(key, String(position));
    } catch (_) { /* Without storage the token simply starts in place. */ }

    let square = 0;
    function place(number) {
      square = number;
      const tile = board.querySelector('[data-square="' + number + '"] .path-tile');
      const outer = board.getBoundingClientRect(), box = tile.getBoundingClientRect();
      token.style.left = box.left - outer.left - board.clientLeft + box.width / 2 + 'px';
      token.style.top = box.top - outer.top - board.clientTop + box.height / 2 + 'px';
    }
    const walk = root.matchMedia('(prefers-reduced-motion: reduce)').matches ? [] : steps(seen, position, total);
    place(walk.length ? walk[0] : Math.min(position + 1, total));
    token.classList.add('is-placed');
    walk.slice(1).forEach((number, i) => setTimeout(() => {
      token.classList.add('is-moving');
      place(number);
    }, 450 + i * 380));
    root.addEventListener('resize', () => { token.classList.remove('is-moving'); place(square); });
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = { steps };
  else start(root.document, root.localStorage);
})(typeof window !== 'undefined' ? window : globalThis);
