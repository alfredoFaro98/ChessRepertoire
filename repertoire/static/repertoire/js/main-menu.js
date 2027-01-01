(function () {
  'use strict';
  const page = document.getElementById('menuPage');
  const grids = Array.from(document.querySelectorAll('[data-menu-grid]'));
  if (!page || !grids.length) return;
  const customize = document.getElementById('menuCustomize'), help = document.getElementById('menuCustomizeHelp');
  const goalForm = document.querySelector('.menu-goal-form');
  let editing = false;
  const key = 'chessTrainerMenuOrder', status = document.querySelector('.menu-reorder-status');
  const cards = grid => Array.from(grid.children);
  const defaults = grids.flatMap(cards);
  defaults.forEach(card => { card.draggable = false; });
  let press = null, ghost = null, suppressClick = false;
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (Array.isArray(saved)) {
      // One list for the whole menu: each section picks its own cards from it.
      grids.forEach(grid => {
        const byKey = new Map(cards(grid).map(card => [card.dataset.function, card]));
        saved.forEach(id => { if (byKey.has(id)) { grid.appendChild(byKey.get(id)); byKey.delete(id); } });
        byKey.forEach(card => grid.appendChild(card));
      });
    }
  } catch (_) {}
  function setEditing(value) {
    editing = value;
    page.classList.toggle('is-customizing', value);
    customize.setAttribute('aria-pressed', String(value));
    customize.querySelector('span').textContent = value ? 'Fine' : 'Personalizza';
    help.hidden = !value; goalForm.hidden = !value;
    if (!value) status.textContent = '';
  }
  customize.addEventListener('click', () => { end(false); setEditing(!editing); });
  function save(card) {
    const grid = card.parentElement;
    let message = 'Ordine salvato.';
    try { localStorage.setItem(key, JSON.stringify(grids.flatMap(cards).map(item => item.dataset.function))); }
    catch (_) { message = 'Ordine aggiornato per questa pagina; il browser non consente di salvarlo.'; }
    status.textContent = `${card.querySelector('h3').textContent}: posizione ${cards(grid).indexOf(card) + 1} di ${cards(grid).length}. ${message}`;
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
    press.grid.setPointerCapture(press.id);
    suppressClick = true;
    position(press.x, press.y);
  }
  function position(x, y) {
    ghost.style.left = (x - press.offsetX) + 'px';
    ghost.style.top = (y - press.offsetY) + 'px';
    const grid = press.grid;
    const target = document.elementFromPoint(x, y)?.closest('.main-menu-card');
    if (target && target !== press.card && target.parentElement === grid) {
      const list = cards(grid);
      grid.insertBefore(press.card, list.indexOf(press.card) < list.indexOf(target) ? target.nextSibling : target);
    }
    if (y < 70) window.scrollBy(0, -18);
    else if (y > window.innerHeight - 70) window.scrollBy(0, 18);
  }
  function end(commit) {
    if (!press) return;
    const current = press, grid = press.grid;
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
  grids.forEach(grid => {
  grid.addEventListener('dragstart', event => event.preventDefault());
  grid.addEventListener('contextmenu', event => { if (press) event.preventDefault(); });
  grid.addEventListener('click', event => { if (editing || suppressClick) { event.preventDefault(); event.stopPropagation(); } }, true);
  grid.addEventListener('pointerdown', event => {
    if (!editing || press || event.isPrimary === false || event.button !== 0) return;
    const card = event.target.closest('.main-menu-card');
    if (!card || card.parentElement !== grid) return;
    event.preventDefault();
    card.focus({preventScroll:true});
    suppressClick = false;
    press = {card, grid, id:event.pointerId, x:event.clientX, y:event.clientY, order:cards(grid)};
  });
  grid.addEventListener('lostpointercapture', () => end(false));
  });
  document.addEventListener('pointermove', event => {
    if (!press || press.id !== event.pointerId) return;
    if (!ghost && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 8) {
      begin();
    }
    if (ghost) { event.preventDefault(); position(event.clientX, event.clientY); }
  }, {passive:false});
  document.addEventListener('touchmove', event => { if (ghost) event.preventDefault(); }, {passive:false});
  document.addEventListener('pointerup', event => {
    if (!press || press.id !== event.pointerId) return;
    const target = ghost && document.elementFromPoint(event.clientX, event.clientY);
    end(!!target && press.grid.contains(target));
  });
  document.addEventListener('pointercancel', () => end(false));
  window.addEventListener('blur', () => end(false));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && ghost) { event.preventDefault(); end(false); return; }
    if (!editing || press || !event.altKey || !['ArrowLeft','ArrowUp','ArrowRight','ArrowDown'].includes(event.key)) return;
    const card = event.target.closest('.main-menu-card');
    const grid = card && card.parentElement;
    if (!grids.includes(grid)) return;
    event.preventDefault();
    const list = cards(grid), index = list.indexOf(card);
    const previous = event.key === 'ArrowLeft' || event.key === 'ArrowUp';
    const target = list[index + (previous ? -1 : 1)];
    if (!target) return;
    grid.insertBefore(card, previous ? target : target.nextSibling);
    card.focus({preventScroll:true}); save(card);
  });
})();
