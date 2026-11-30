(function () {
  'use strict';
  window.ChessPromotion = {
    choose() {
      return new Promise(resolve => {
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
          resolve(['q', 'r', 'b', 'n'].includes(selected) ? selected : null);
        }, { once: true });
        document.body.appendChild(dialog);
        dialog.showModal();
      });
    },
  };
})();
