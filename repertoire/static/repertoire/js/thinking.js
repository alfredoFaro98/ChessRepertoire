(function () {
  'use strict';
  const checks=Array.from(document.querySelectorAll('[data-thinking-check]'));
  const status=document.getElementById('thinkingStatus');
  const progress=document.getElementById('thinkingProgress');
  const update=()=>{
    const completed=checks.filter(check=>check.checked).length;
    progress.value=completed;
    status.textContent=completed===checks.length ? 'Giro di controllo completato.' : `${completed}/${checks.length} controlli completati`;
  };
  // Avoid restoring a completed routine from browser form-state restoration.
  const reset=()=>{checks.forEach(check=>{check.checked=false;});update();};
  checks.forEach(check=>check.addEventListener('change',update));
  document.getElementById('thinkingReset').addEventListener('click',reset);
  window.addEventListener('pageshow',reset);
  reset();

  const search=document.getElementById('thinkingSearch');
  const groups=Array.from(document.querySelectorAll('[data-thinking-group]'));
  const filters=Array.from(document.querySelectorAll('[data-thinking-filter]'));
  const normalize=text=>text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  let selected='all';
  function filter(){
    const query=normalize(search.value.trim());
    let visible=0;
    for(const group of groups){
      let matches=0;
      for(const question of group.querySelectorAll('[data-thinking-question]')){
        const show=(selected==='all' || selected===group.dataset.thinkingGroup) && normalize(question.textContent).includes(query);
        question.hidden=!show;
        if(show)matches++;
      }
      group.hidden=matches===0;
      visible+=matches;
    }
    document.getElementById('thinkingSearchStatus').textContent=visible===1 ? '1 domanda trovata' : `${visible} domande trovate`;
    document.getElementById('thinkingSearchEmpty').hidden=visible>0;
  }
  search.addEventListener('input',filter);
  filters.forEach(button=>button.addEventListener('click',()=>{
    selected=button.dataset.thinkingFilter;
    filters.forEach(item=>{const active=item===button;item.classList.toggle('primary',active);item.setAttribute('aria-pressed',String(active));});
    filter();
  }));
  filter();
})();
