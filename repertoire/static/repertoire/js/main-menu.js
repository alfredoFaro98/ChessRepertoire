(function () {
  'use strict';
  const grid = document.querySelector('.main-menu-grid');
  if (!grid) return;
  const key = 'chessTrainerMenuOrder', status = document.querySelector('.menu-reorder-status');
  const cards = () => Array.from(grid.children);
  const defaults = cards();
  defaults.forEach(card => { card.draggable = false; });
  let press = null, ghost = null, holdTimer = null, suppressClick = false;
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (Array.isArray(saved)) {
      const byKey = new Map(defaults.map(card => [card.dataset.function, card]));
      saved.forEach(id => { if (byKey.has(id)) { grid.appendChild(byKey.get(id)); byKey.delete(id); } });
      byKey.forEach(card => grid.appendChild(card));
    }
  } catch (_) {}
  function save(card) {
    let message = 'Ordine salvato.';
    try { localStorage.setItem(key, JSON.stringify(cards().map(item => item.dataset.function))); }
    catch (_) { message = 'Ordine aggiornato per questa pagina; il browser non consente di salvarlo.'; }
    status.textContent = `${card.querySelector('h2').textContent}: posizione ${cards().indexOf(card) + 1} di ${cards().length}. ${message}`;
  }
  function begin() {
    if (!press || ghost) return;
    const rect = press.card.getBoundingClientRect();
    ghost = press.card.cloneNode(true);
    ghost.removeAttribute('href');
    ghost.setAttribute('aria-hidden', 'true');
    ghost.classList.add('menu-drag-preview');
    ghost.style.width = rect.width + 'px';
    ghost.style.height = rect.height + 'px';
    document.body.appendChild(ghost);
    press.offsetX = press.x - rect.left; press.offsetY = press.y - rect.top;
    press.card.classList.add('is-dragging');
    document.body.classList.add('menu-reordering');
    grid.setPointerCapture(press.id);
    suppressClick = true;
    position(press.x, press.y);
  }
  function position(x, y) {
    ghost.style.left = (x - press.offsetX) + 'px';
    ghost.style.top = (y - press.offsetY) + 'px';
    const target = document.elementFromPoint(x, y)?.closest('.main-menu-card');
    if (target && target !== press.card && target.parentElement === grid) {
      const list = cards();
      grid.insertBefore(press.card, list.indexOf(press.card) < list.indexOf(target) ? target.nextSibling : target);
    }
    if (y < 70) window.scrollBy(0, -18);
    else if (y > window.innerHeight - 70) window.scrollBy(0, 18);
  }
  function end(commit) {
    clearTimeout(holdTimer);
    if (!press) return;
    const current = press;
    press = null;
    if (!ghost) return;
    ghost.remove(); ghost = null;
    current.card.classList.remove('is-dragging');
    document.body.classList.remove('menu-reordering');
    if (grid.hasPointerCapture(current.id)) grid.releasePointerCapture(current.id);
    if (commit) save(current.card);
    else current.order.forEach(card => grid.appendChild(card));
    current.card.focus({preventScroll:true});
    // The synthetic click follows pointerup in the same event-loop turn.
    setTimeout(() => { suppressClick = false; }, 0);
  }
  grid.addEventListener('dragstart', event => event.preventDefault());
  grid.addEventListener('contextmenu', event => { if (press) event.preventDefault(); });
  grid.addEventListener('click', event => { if (suppressClick) { event.preventDefault(); event.stopPropagation(); } }, true);
  grid.addEventListener('pointerdown', event => {
    if (press || event.isPrimary === false || event.button !== 0) return;
    const card = event.target.closest('.main-menu-card');
    if (!card || card.parentElement !== grid) return;
    if (event.pointerType !== 'touch') event.preventDefault();
    suppressClick = false;
    press = {card, id:event.pointerId, x:event.clientX, y:event.clientY, order:cards(), touch:event.pointerType === 'touch'};
    if (press.touch) holdTimer = setTimeout(begin, 280);
  });
  document.addEventListener('pointermove', event => {
    if (!press || press.id !== event.pointerId) return;
    if (!ghost && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 8) {
      if (press.touch) { end(false); return; }
      begin();
    }
    if (ghost) { event.preventDefault(); position(event.clientX, event.clientY); }
  }, {passive:false});
  document.addEventListener('touchmove', event => { if (ghost) event.preventDefault(); }, {passive:false});
  document.addEventListener('pointerup', event => {
    if (!press || press.id !== event.pointerId) return;
    const target = ghost && document.elementFromPoint(event.clientX, event.clientY);
    end(!!target && grid.contains(target));
  });
  document.addEventListener('pointercancel', () => end(false));
  grid.addEventListener('lostpointercapture', () => end(false));
  window.addEventListener('blur', () => end(false));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && ghost) { event.preventDefault(); end(false); return; }
    if (press || !event.altKey || !['ArrowLeft','ArrowUp','ArrowRight','ArrowDown'].includes(event.key)) return;
    const card = event.target.closest('.main-menu-card');
    if (!card || card.parentElement !== grid) return;
    event.preventDefault();
    const list = cards(), index = list.indexOf(card);
    const previous = event.key === 'ArrowLeft' || event.key === 'ArrowUp';
    const target = list[index + (previous ? -1 : 1)];
    if (!target) return;
    grid.insertBefore(card, previous ? target : target.nextSibling);
    card.focus({preventScroll:true}); save(card);
  });
})();
