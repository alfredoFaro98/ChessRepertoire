(function () {
  'use strict';
  const list=document.getElementById('lineList'), controls=document.getElementById('sortControls');
  if(!list || list.dataset.grouped!=='true' || !controls) return;
  const groups=Array.from(list.querySelectorAll('[data-study-lines]'));
  const sortButtons=Array.from(controls.querySelectorAll('[data-sort]'));
  const ascending=document.getElementById('dirAsc'), descending=document.getElementById('dirDesc');
  let sort='study', direction='asc';
  function number(row,key) {
    const value=Number(row.dataset[key]);
    return Number.isFinite(value)?value:0;
  }
  function applySort() {
    for(const group of groups) {
      const rows=Array.from(group.querySelectorAll('.linea-card'));
      rows.sort((a,b)=>{
        const original=number(a,'originalIndex')-number(b,'originalIndex');
        if(sort==='study') return original;
        const difference=number(a,sort)-number(b,sort);
        return difference*(direction==='asc'?1:-1) || original;
      });
      rows.forEach(row=>group.appendChild(row));
    }
    sortButtons.forEach(button=>{
      const selected=button.dataset.sort===sort;
      button.classList.toggle('active',selected);button.setAttribute('aria-pressed',String(selected));
    });
    for(const [button,value] of [[ascending,'asc'],[descending,'desc']]) {
      button.disabled=sort==='study';
      button.classList.toggle('active',direction===value);button.setAttribute('aria-pressed',String(direction===value));
    }
  }
  sortButtons.forEach(button=>button.addEventListener('click',()=>{
    if(!['study','numero','mosse','completamenti'].includes(button.dataset.sort)) return;
    sort=button.dataset.sort;
    if(sort==='study') direction='asc';
    applySort();
  }));
  for(const [button,value] of [[ascending,'asc'],[descending,'desc']]) button.addEventListener('click',()=>{
    if(sort==='study') return;
    direction=value;applySort();
  });
  applySort();
})();
