(function () {
  'use strict';
  const input=document.getElementById('mateSearch');
  const cards=Array.from(document.querySelectorAll('[data-mate-card]'));
  const normalize=value=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  input.addEventListener('input',()=>{
    const query=normalize(input.value.trim());
    let visible=0;
    for(const card of cards) {
      card.hidden=!normalize(card.dataset.search).includes(query);
      if(!card.hidden) visible++;
    }
    for(const group of document.querySelectorAll('[data-mate-group]')) group.hidden=!Array.from(group.querySelectorAll('[data-mate-card]')).some(card=>!card.hidden);
    document.getElementById('mateSearchStatus').textContent=query ? (visible===1 ? '1 argomento trovato' : `${visible} argomenti trovati`) : '';
    document.getElementById('mateSearchEmpty').hidden=visible>0;
  });
})();
