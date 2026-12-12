(function (root) {
  'use strict';
  let pendingChoice = null;
  const promotion = {
    requiresPromotion(game, from, to) {
      return game.moves({square:from, verbose:true}).some(move =>
        move.from === from && move.to === to && Boolean(move.promotion));
    },
    choose() {
      if (pendingChoice) return Promise.resolve(null);
      pendingChoice = new Promise(resolve => {
        const dialog = document.createElement('dialog');
        dialog.className = 'promotion-dialog';
        dialog.setAttribute('aria-label', 'Scegli il pezzo per la promozione');
        const heading = document.createElement('h3');
        heading.textContent = 'Promuovi il pedone';
        const form = document.createElement('form');
        form.method = 'dialog';
        for (const [value, name] of [['q', 'Donna'], ['r', 'Torre'], ['b', 'Alfiere'], ['n', 'Cavallo']]) {
          const button = document.createElement('button');
          button.type = 'submit'; button.value = value; button.textContent = name;
          form.appendChild(button);
        }
        dialog.append(heading, form);
        dialog.addEventListener('close', () => {
          const selected = dialog.returnValue;
          dialog.remove();
          pendingChoice = null;
          resolve(['q', 'r', 'b', 'n'].includes(selected) ? selected : null);
        }, { once: true });
        document.body.appendChild(dialog);
        dialog.showModal();
      });
      return pendingChoice;
    },
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = promotion;
  else root.ChessPromotion = promotion;
})(typeof window !== 'undefined' ? window : globalThis);
