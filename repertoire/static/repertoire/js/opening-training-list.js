(function () {
  'use strict';
  const element = document.getElementById('openingTraining');
  if (!element) return;
  const lines = JSON.parse(document.getElementById('opening-training-lines').textContent);
  if (!lines.length) return;
  const store = new OpeningTrainingProgress(element.dataset.root);
  const resume = document.getElementById('openingResume');
  const status = document.getElementById('openingRoundStatus');
  function refresh() {
    const book = store.read();
    const states = new Map(lines.map(line => {
      const state = store.get(line.id, line.signature);
      return [String(line.id), state && (!element.dataset.side || state.side === element.dataset.side) ? state : null];
    }));
    document.querySelectorAll('[data-training-line]').forEach(card => {
      const state = states.get(card.dataset.trainingLine);
      const play = card.querySelector('[data-line-play]');
      const main = card.querySelector('.linea-main');
      const url = play.dataset.url + (state && state.completed ? '?restart=1' : '');
      play.href = main.href = url;
      const label = state ? (state.completed ? 'Ripeti' : 'Riprendi') : 'Play';
      play.querySelector('span').textContent = label;
      play.setAttribute('aria-label', label + ' · ' + lines.find(line => String(line.id) === card.dataset.trainingLine).title);
      card.querySelector('[data-line-status]').textContent = state ?
        (state.completed ? 'Completata nel giro' : state.correct + (state.correct === 1 ? ' mossa' : ' mosse') + ' · in corso') : '';
    });
    const unfinished = line => !states.get(String(line.id))?.completed;
    const last = lines.find(line => String(line.id) === book.lastLineId);
    const target = last && unfinished(last) ? last : lines.find(unfinished);
    resume.hidden = !target;
    if (target) {
      resume.href = target.url;
      resume.textContent = states.get(String(target.id)) ? '▶ Riprendi' : (last ? '▶ Prossima linea' : '▶ Inizia giro');
      resume.title = target.title;
    }
    const completed = lines.filter(line => states.get(String(line.id))?.completed).length;
    status.textContent = `Giro ${book.round} · ${completed}/${lines.length} linee completate`;
  }
  document.getElementById('openingNewRound').addEventListener('click', () => {
    if (store.newRound()) window.location.assign(lines[0].url);
    else status.textContent = 'Impossibile salvare il giro: abilita la memoria del browser e riprova.';
  });
  window.addEventListener('pageshow', refresh);
  window.addEventListener('storage', refresh);
  refresh();
})();
