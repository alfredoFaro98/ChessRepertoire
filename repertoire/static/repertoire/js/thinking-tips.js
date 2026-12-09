(function () {
  'use strict';
  const panel=document.getElementById('thinkingTips');
  if(!panel) return;
  const $=id=>document.getElementById(id);
  const form=$('thinkingTipForm'),input=$('thinkingTipText'),list=$('thinkingTipsList');
  const add=$('thinkingTipAdd'),status=$('thinkingTipsStatus'),retry=$('thinkingTipsRetry');
  const csrf=form.querySelector('[name=csrfmiddlewaretoken]').value;
  let tips=[],editing=null,busy=false,loading=false;

  function message(text,error=false) {
    status.textContent=text;
    status.classList.toggle('is-error',error);
  }
  function controls() {
    panel.querySelectorAll('button').forEach(button=>{button.disabled=busy||loading;});
    input.disabled=busy;
  }
  async function request(url,method,body) {
    let response;
    try {
      response=await fetch(url,{method,credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},
        ...(body ? {body:JSON.stringify(body)} : {})});
    } catch (_) { throw new Error('Connessione non disponibile. Riprova.'); }
    const data=await response.json().catch(()=>null);
    if(!response.ok || !data || !data.ok) throw new Error(data?.error || 'Operazione non riuscita. Riprova.');
    return data;
  }
  function count() {
    $('thinkingTipCount').textContent=input.value.length+'/1000';
    input.setCustomValidity('');
  }
  function edit(tip=null) {
    if(busy||loading) return;
    editing=tip;
    input.value=tip ? tip.text : '';
    $('thinkingTipLabel').textContent=tip ? 'Modifica tip' : 'Nuovo tip';
    form.hidden=false;
    add.hidden=true;
    message('');count();input.focus();
  }
  function closeEditor() {
    editing=null;
    form.hidden=true;add.hidden=false;
    input.value='';count();
  }
  function render() {
    const checked=new Set(Array.from(list.querySelectorAll('[data-thinking-check]')).filter(check=>check.checked).map(check=>check.value));
    list.replaceChildren();
    tips.forEach(tip=>{
      const row=document.createElement('li');row.className='thinking-tip-row';
      const label=document.createElement('label');label.className='thinking-check';
      const check=document.createElement('input');check.type='checkbox';check.value=String(tip.id);check.setAttribute('data-thinking-check','');
      check.checked=checked.has(check.value);
      check.addEventListener('change',()=>{if(window.ThinkingChecklist) window.ThinkingChecklist.update();});
      const content=document.createElement('span');
      const text=document.createElement('strong');text.className='thinking-tip-text';text.textContent=tip.text;
      content.append(text);label.append(check,content);
      const actions=document.createElement('div');actions.className='thinking-tip-actions';
      const change=document.createElement('button');change.type='button';change.className='thinking-tip-link';change.textContent='Modifica';
      change.addEventListener('click',()=>edit(tip));
      const remove=document.createElement('button');remove.type='button';remove.className='thinking-tip-link';remove.textContent='Elimina';
      remove.addEventListener('click',()=>removeTip(tip));
      actions.append(change,remove);row.append(label,actions);list.append(row);
    });
    controls();
    if(window.ThinkingChecklist) window.ThinkingChecklist.update();
  }
  async function refresh() {
    if(busy||loading||!form.hidden) return;
    loading=true;controls();retry.hidden=true;message('Caricamento tips…');
    try {
      const data=await request(panel.dataset.url,'GET');
      if(!Array.isArray(data.tips)) throw new Error('Impossibile caricare i tips. Riprova.');
      tips=data.tips;render();message('');
    } catch(error) {message(error.message,true);retry.hidden=false;}
    finally {loading=false;controls();}
  }
  async function removeTip(tip) {
    if(busy||loading) return;
    let removed=false;
    busy=true;controls();message('Eliminazione…');
    try {
      await request(tip.url,'DELETE');
      tips=tips.filter(item=>item.id!==tip.id);
      if(editing?.id===tip.id) closeEditor();
      render();message('Tip eliminato.');removed=true;
    } catch(error) {message(error.message,true);}
    finally {busy=false;controls();if(removed&&!editing) add.focus({preventScroll:true});}
  }
  form.addEventListener('submit',async event=>{
    event.preventDefault();
    if(busy||loading) return;
    const text=input.value.trim();
    if(!text) {input.setCustomValidity('Scrivi un tip prima di salvarlo.');input.reportValidity();return;}
    busy=true;controls();message('Salvataggio…');
    try {
      const data=await request(editing ? editing.url : panel.dataset.url,'POST',{text});
      if(editing) tips=tips.map(tip=>tip.id===editing.id ? data.tip : tip);
      else tips.unshift(data.tip);
      closeEditor();render();message('Tip salvato.');
    } catch(error) {message(error.message,true);}
    finally {busy=false;controls();if(form.hidden) add.focus({preventScroll:true});}
  });
  add.addEventListener('click',()=>edit());
  $('thinkingTipCancel').addEventListener('click',()=>{if(busy)return;closeEditor();message('');add.focus({preventScroll:true});});
  input.addEventListener('input',count);
  retry.addEventListener('click',refresh);
  window.ThinkingTips={refresh};
})();
