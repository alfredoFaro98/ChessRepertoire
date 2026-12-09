(function () {
  'use strict';
  const trigger=document.getElementById('thinkingOpen');
  const dialog=document.getElementById('thinkingDialog');
  if(!trigger || !dialog) return;

  const openers=Array.from(document.querySelectorAll('[data-thinking-open]'));
  const checks=()=>Array.from(dialog.querySelectorAll('[data-thinking-check]'));
  const status=document.getElementById('thinkingStatus');
  let openedBy=trigger;

  function updateCount() {
    const items=checks();
    status.textContent=items.filter(check=>check.checked).length+'/'+items.length;
  }
  function reset() {
    checks().forEach(check=>{check.checked=false;});
    updateCount();
  }
  function open(opener) {
    if(dialog.open) return;
    openedBy=opener;
    dialog.showModal();
    document.documentElement.classList.add('thinking-modal-open');
    openers.forEach(button=>button.setAttribute('aria-expanded','true'));
    if(window.ThinkingTips) window.ThinkingTips.refresh();
  }
  openers.forEach(button=>button.addEventListener('click',()=>open(button)));
  document.getElementById('thinkingClose').addEventListener('click',()=>dialog.close());
  document.getElementById('thinkingReset').addEventListener('click',reset);
  checks().forEach(check=>check.addEventListener('change',updateCount));
  window.ThinkingChecklist={update:updateCount};

  dialog.addEventListener('close',()=>{
    document.documentElement.classList.remove('thinking-modal-open');
    openers.forEach(button=>button.setAttribute('aria-expanded','false'));
    (openedBy.isConnected===false ? trigger : openedBy).focus({preventScroll:true});
  });
  dialog.addEventListener('click',event=>{
    if(event.target!==dialog) return;
    const box=dialog.getBoundingClientRect();
    if(event.clientX<box.left || event.clientX>box.right || event.clientY<box.top || event.clientY>box.bottom) dialog.close();
  });
  // Keep chessboard/minigame shortcuts behind the native modal inactive.
  // Do not prevent default: Escape and native keyboard focus still work.
  dialog.addEventListener('keydown',event=>event.stopPropagation());
  window.addEventListener('pageshow',reset);
  reset();
})();
