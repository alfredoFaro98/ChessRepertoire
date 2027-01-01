(function () {
  'use strict';
  const appearance=window.ChessAppearance;
  const dialog=document.getElementById('settingsDialog'), trigger=document.getElementById('suiteSettingsOpen');
  if(!appearance || !dialog || !trigger) return;
  const byId=id=>document.getElementById(id);
  const tabs=Array.from(dialog.querySelectorAll('[data-settings-tab]'));
  const panels=Array.from(dialog.querySelectorAll('[data-settings-panel]'));
  const preview=byId('settingsPreview'), previewBoard=byId('settingsPreviewBoard');
  const status=byId('settingsStatus'), selections=[];
  let draft=appearance.get();
  let selectedTab='board';
  let openedBy=trigger;

  function element(tag,className,text) {
    const node=document.createElement(tag);
    if(className) node.className=className;
    if(text) node.textContent=text;
    return node;
  }
  function checkmark() {
    const check=element('span','settings-check');
    check.setAttribute('aria-hidden','true');
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 20 20');
    const path=document.createElementNS('http://www.w3.org/2000/svg','path');
    path.setAttribute('d','m5 10 3 3 7-7');svg.appendChild(path);check.appendChild(svg);
    return check;
  }
  function boardSwatch(board) {
    const swatch=element('span','settings-board-swatch');swatch.setAttribute('aria-hidden','true');
    for(let i=0;i<16;i++) {
      const square=element('span');const light=(Math.floor(i/4)+i%4)%2===0;
      square.style.backgroundColor=light?board.light:board.dark;
      const image=light?board.lightImage:board.darkImage;
      if(image && image!=='none') square.style.backgroundImage=image.startsWith('url(')?image:`url("${image}")`;
      swatch.appendChild(square);
    }
    return swatch;
  }
  function makeChoice(container, item, field, visual) {
    const button=element('button','settings-choice');button.type='button';button.setAttribute('aria-label',item.name);
    button.append(visual,element('span','settings-choice-name',item.name),checkmark());
    button.addEventListener('click',()=>select({[field]:item.id}));
    selections.push({button,field,id:item.id,visual});container.appendChild(button);
    return button;
  }
  function activateTab(id,focus=false) {
    selectedTab=id;
    tabs.forEach(tab=>{
      const selected=tab.dataset.settingsTab===id;
      tab.setAttribute('aria-selected',String(selected));tab.tabIndex=selected?0:-1;
      if(selected && focus) tab.focus();
    });
    panels.forEach(panel=>{panel.hidden=panel.dataset.settingsPanel!==id;});
  }
  function render() {
    draft=appearance.normalize(draft);
    appearance.applyToPreview(preview,draft);
    previewBoard.querySelectorAll('img[data-piece]').forEach(image=>{image.src=appearance.pieceUrl(image.dataset.piece,draft.pieces);});
    selections.forEach(({button,field,id,visual})=>{
      // Le tinte valgono solo nel tema chiaro.
      button.setAttribute('aria-pressed',String(draft[field]===id && (field!=='palette' || draft.theme==='light')));
      if(field==='background') {
        const background=appearance.catalog.backgrounds.find(item=>item.id===id);
        visual.style.backgroundColor=draft.theme==='light'?background.lightColor:background.color;
      }
    });
    dialog.querySelectorAll('[data-settings-preset]').forEach(button=>{
      const preset=appearance.catalog.presets.find(item=>item.id===button.dataset.settingsPreset);
      button.setAttribute('aria-pressed',String(['board','pieces','background','theme'].every(key=>draft[key]===preset[key])));
    });
    const board=appearance.catalog.boards.find(item=>item.id===draft.board);
    const pieces=appearance.catalog.pieces.find(item=>item.id===draft.pieces);
    byId('settingsPreviewCaption').textContent=board.name+' · '+pieces.name;
  }
  function select(changes) { draft=Object.assign({},draft,changes);status.textContent='';render(); }

  const arrangement=['bR','bN','bB','bQ','bK','bB','bN','bR', ...Array(8).fill('bP'),
    ...Array(32).fill(''), ...Array(8).fill('wP'),'wR','wN','wB','wQ','wK','wB','wN','wR'];
  arrangement.forEach((piece,i)=>{
    const square=element('span','settings-preview-square '+((Math.floor(i/8)+i%8)%2===0?'light':'dark'));
    if(piece){const image=element('img');image.dataset.piece=piece;image.alt='';image.draggable=false;square.appendChild(image);}
    previewBoard.appendChild(square);
  });
  appearance.catalog.boards.forEach(item=>makeChoice(byId('settingsBoards'),item,'board',boardSwatch(item)));
  appearance.catalog.pieces.forEach(item=>{
    const image=element('img','settings-piece-swatch');image.src=appearance.pieceUrl('wN',item.id);image.alt='';image.loading='lazy';
    makeChoice(byId('settingsPieces'),item,'pieces',image);
  });
  appearance.catalog.backgrounds.forEach(item=>{
    const swatch=element('span','settings-background-swatch');swatch.style.backgroundColor=item.color;swatch.setAttribute('aria-hidden','true');
    makeChoice(byId('settingsBackgrounds'),item,'background',swatch);
  });
  [{id:'dark',name:'Scuro'},{id:'light',name:'Chiaro'}].forEach(item=>{
    const button=element('button','settings-theme',item.name);button.type='button';button.addEventListener('click',()=>select({theme:item.id}));
    selections.push({button,field:'theme',id:item.id});byId('settingsThemes').appendChild(button);
  });
  appearance.catalog.palettes.forEach(item=>{
    const button=element('button','settings-theme settings-palette');button.type='button';
    const swatch=element('span','settings-palette-swatch');swatch.setAttribute('aria-hidden','true');
    swatch.style.background=`linear-gradient(90deg,${item.colors[0]} 50%,${item.colors[1]} 50%)`;
    button.append(swatch,element('span','',item.name));
    button.addEventListener('click',()=>select({palette:item.id,theme:'light',background:'default'}));
    selections.push({button,field:'palette',id:item.id});byId('settingsPalettes').appendChild(button);
  });
  appearance.catalog.presets.forEach(item=>{
    const button=element('button','settings-preset');button.type='button';button.dataset.settingsPreset=item.id;
    const board=appearance.catalog.boards.find(board=>board.id===item.board);
    const copy=element('span','settings-preset-copy');copy.append(element('strong','',item.name),element('small','',item.description));
    button.append(boardSwatch(board),copy,checkmark());button.addEventListener('click',()=>select(item));byId('settingsPresets').appendChild(button);
  });
  tabs.forEach(tab=>{
    tab.addEventListener('click',()=>activateTab(tab.dataset.settingsTab));
    tab.addEventListener('keydown',event=>{
      const current=tabs.indexOf(tab);let next;
      if(event.key==='ArrowRight')next=(current+1)%tabs.length;
      else if(event.key==='ArrowLeft')next=(current+tabs.length-1)%tabs.length;
      else if(event.key==='Home')next=0;
      else if(event.key==='End')next=tabs.length-1;
      else return;
      event.preventDefault();activateTab(tabs[next].dataset.settingsTab,true);
    });
  });
  trigger.addEventListener('click',()=>{
    if(dialog.open)return;
    openedBy=trigger;draft=appearance.get();status.textContent='';render();activateTab(selectedTab);
    dialog.showModal();document.documentElement.classList.add('settings-modal-open');trigger.setAttribute('aria-expanded','true');
  });
  byId('settingsClose').addEventListener('click',()=>dialog.close());
  byId('settingsReset').addEventListener('click',()=>select(appearance.defaults));
  byId('settingsSave').addEventListener('click',()=>{
    try {
      if(!appearance.save(draft))throw new Error('storage');
      dialog.close();
    } catch(_) { status.textContent='Impossibile salvare le impostazioni. Riprova.'; }
  });
  dialog.addEventListener('close',()=>{
    document.documentElement.classList.remove('settings-modal-open');trigger.setAttribute('aria-expanded','false');
    draft=appearance.get();
    const visible=openedBy.isConnected!==false && openedBy.getClientRects().length>0 && !byId('suiteSidebar')?.inert;
    (visible?openedBy:(byId('suiteNavToggle') || trigger)).focus({preventScroll:true});
  });
  dialog.addEventListener('click',event=>{
    if(event.target!==dialog)return;
    const box=dialog.getBoundingClientRect();
    if(event.clientX<box.left || event.clientX>box.right || event.clientY<box.top || event.clientY>box.bottom)dialog.close();
  });
  // Native Escape and focus trapping still work; page chess shortcuts stay inactive.
  dialog.addEventListener('keydown',event=>event.stopPropagation());
})();
