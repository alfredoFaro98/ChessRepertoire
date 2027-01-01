(function () {
  'use strict';
  const key='chessTrainerAppearance', root=document.documentElement;
  const staticRoot='/static/repertoire/';
  const defaults={version:1,theme:'dark',board:'green',pieces:'classic',background:'default',palette:'bosco'};
  // La tinta del tema chiaro sta nella chiave comune della suite, letta anche da suite-ui/shell.js.
  const paletteKey='suite-palette';
  const catalog={
    palettes:[{id:'bosco',name:'Bosco',colors:['#1F352C','#3F6F5B']},{id:'ardesia',name:'Ardesia',colors:['#26313D','#2F5D8A']},
      {id:'sabbia',name:'Sabbia',colors:['#E0D8CA','#6B4C30']},{id:'prugna',name:'Prugna',colors:['#DCD5E0','#5C3F66']}],
    boards:[
      {id:'green',name:'Verde classico',light:'#eeeed2',dark:'#769656'},
      {id:'wood',name:'Legno',light:'#e8c99e',dark:'#986b41',lightImage:staticRoot+'img/boards/wood-light.svg',darkImage:staticRoot+'img/boards/wood-dark.svg'},
      {id:'ice',name:'Ghiaccio',light:'#dce8ed',dark:'#86a7ba',lightImage:staticRoot+'img/boards/ice-light.svg',darkImage:staticRoot+'img/boards/ice-dark.svg'},
      {id:'blue',name:'Azzurro',light:'#dee8ed',dark:'#7896ab'},
      {id:'slate',name:'Ardesia',light:'#cbd2d8',dark:'#586675'},
      {id:'gray',name:'Grigio',light:'#e2e2df',dark:'#8d9590'},
    ],
    pieces:[{id:'classic',name:'Classici'},{id:'merida',name:'Merida'},{id:'chessnut',name:'Chessnut'},
      {id:'endgame-heroes',name:'Endgame Heroes',format:'png'}],
    backgrounds:[
      {id:'default',name:'Originale',color:'#171e1a',lightColor:'#f5f6f3'},
      {id:'forest',name:'Foresta',color:'#14211b',lightColor:'#e8eee8'},
      {id:'slate',name:'Ardesia',color:'#1b2129',lightColor:'#e9edf1'},
      {id:'warm',name:'Caldo',color:'#251f1b',lightColor:'#f1ece5'},
    ],
    presets:[
      {id:'classic',name:'Classico',description:'Verde e pezzi tradizionali',board:'green',pieces:'classic',background:'default',theme:'dark'},
      {id:'club',name:'Circolo',description:'Legno caldo e pezzi Merida',board:'wood',pieces:'merida',background:'warm',theme:'dark'},
      {id:'ice',name:'Ghiaccio',description:'Toni azzurri e pezzi Chessnut',board:'ice',pieces:'chessnut',background:'slate',theme:'dark'},
      {id:'day',name:'Studio chiaro',description:'Tema chiaro e scacchiera essenziale',board:'gray',pieces:'classic',background:'default',theme:'light'},
    ],
  };
  function normalize(value) {
    const result={...defaults};
    if(!value || typeof value!=='object' || Array.isArray(value)) return result;
    if(value.theme==='dark' || value.theme==='light') result.theme=value.theme;
    for(const [field,items] of [['board',catalog.boards],['pieces',catalog.pieces],['background',catalog.backgrounds],['palette',catalog.palettes]]) {
      if(items.some(item=>item.id===value[field])) result[field]=value[field];
    }
    return result;
  }
  function read() {
    try {
      const saved=window.localStorage.getItem(key);
      const palette=window.localStorage.getItem(paletteKey) || 'bosco';
      if(saved) return normalize({...JSON.parse(saved),palette});
      return normalize({palette,theme:window.localStorage.getItem('darkMode')==='0'?'light':'dark'});
    } catch(_) { return {...defaults}; }
  }
  function pieceUrl(code,setId) {
    if(!/^[wb][KQRBNP]$/.test(code)) return '';
    const set=catalog.pieces.some(item=>item.id===setId)?setId:current.pieces;
    const format=catalog.pieces.find(item=>item.id===set)?.format || 'svg';
    return set==='classic'?'/static/vendor/chessboardjs/img/'+code+'.svg':staticRoot+'pieces/'+set+'/'+code+'.'+format;
  }
  function boardVariables(element,config) {
    const board=catalog.boards.find(item=>item.id===config.board);
    element.style.setProperty('--line-light',board.light);
    element.style.setProperty('--line-dark',board.dark);
    element.style.setProperty('--appearance-light-image',board.lightImage?'url("'+board.lightImage+'")':'none');
    element.style.setProperty('--appearance-dark-image',board.darkImage?'url("'+board.darkImage+'")':'none');
  }
  function applyToPreview(element,value) {
    const config=normalize(value), background=catalog.backgrounds.find(item=>item.id===config.background);
    boardVariables(element,config);
    element.classList.toggle('dark',config.theme==='dark');
    element.style.setProperty('--settings-preview-bg',config.theme==='dark'?background.color:background.lightColor);
    element.style.setProperty('--settings-preview-text',config.theme==='dark'?'#f2f5f3':'#20251f');
    element.style.setProperty('--settings-preview-muted',config.theme==='dark'?'#a9b5ad':'#626d64');
  }
  let current=read(), svgId=0;
  function applyRoot() {
    root.classList.toggle('dark',current.theme==='dark');
    root.setAttribute('data-board-theme',current.board);
    root.setAttribute('data-piece-theme',current.pieces);
    if(current.palette==='bosco') root.removeAttribute('data-palette');
    else root.setAttribute('data-palette',current.palette);
    root.setAttribute('data-app-background',current.background);
    boardVariables(root,current);
    const background=catalog.backgrounds.find(item=>item.id===current.background);
    if(current.background==='default') root.style.removeProperty('--bg');
    else root.style.setProperty('--bg',current.theme==='dark'?background.color:background.lightColor);
  }
  const ns='http://www.w3.org/2000/svg';
  function attr(node,name,value) { if(node.getAttribute(name)!==value) node.setAttribute(name,value); }
  function svgNode(name,attrs) {
    const node=document.createElementNS(ns,name);
    for(const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
    return node;
  }
  function updateImage(image) {
    if(image.closest('#settingsDialog') || image.classList.contains('player-color')) return;
    if(!image.matches('.piece-417db, [data-appearance-piece], .square-55d63 img, .board .cell img')) return;
    const match=(image.getAttribute('src') || '').match(/\/([wb][KQRBNP])\.(?:png|svg)(?:[?#].*)?$/);
    const code=image.getAttribute('data-appearance-piece') || (match && match[1]);
    if(code) attr(image,'src',pieceUrl(code));
  }
  function updateSvg(svg) {
    if(svg.closest('#settingsDialog') || !svg.querySelector('rect.square.light')) return;
    svg.classList.add('appearance-board-svg');
    const board=catalog.boards.find(item=>item.id===current.board);
    let defs=svg.querySelector('defs[data-appearance-patterns]');
    if(!defs) {
      defs=svgNode('defs',{'data-appearance-patterns':String(++svgId)});
      for(const side of ['light','dark']) {
        const pattern=svgNode('pattern',{id:'appearance-'+svgId+'-'+side,patternUnits:'userSpaceOnUse',width:'45',height:'45'});
        pattern.append(svgNode('rect',{width:'45',height:'45'}),svgNode('image',{width:'45',height:'45',preserveAspectRatio:'none'}));
        defs.appendChild(pattern);
      }
      svg.prepend(defs);
    }
    for(const side of ['light','dark']) {
      const pattern=defs.querySelector('pattern[id$="-'+side+'"]'), texture=board[side+'Image'];
      attr(pattern.querySelector('rect'),'fill',board[side]);
      if(texture) attr(pattern.querySelector('image'),'href',texture);
      svg.style.setProperty('--appearance-svg-'+side,texture?'url(#'+pattern.id+')':board[side]);
    }
    const names={king:'K',queen:'Q',rook:'R',bishop:'B',knight:'N',pawn:'P'};
    for(const use of svg.querySelectorAll('use')) {
      const href=use.getAttribute('href') || use.getAttributeNS('http://www.w3.org/1999/xlink','href') || '';
      const match=href.match(/^#(white|black)-(king|queen|rook|bishop|knight|pawn)$/);
      if(!match) continue;
      const code=(match[1]==='white'?'w':'b')+names[match[2]];
      const image=svgNode('image',{'data-appearance-piece':code,width:'45',height:'45',href:pieceUrl(code)});
      for(const name of ['x','y','transform','opacity']) if(use.hasAttribute(name)) image.setAttribute(name,use.getAttribute(name));
      use.replaceWith(image);
    }
    for(const image of svg.querySelectorAll('image[data-appearance-piece]')) attr(image,'href',pieceUrl(image.getAttribute('data-appearance-piece')));
  }
  function scan(node) {
    if(!node || node.nodeType!==1 || node.closest('#settingsDialog')) return;
    if(node.matches('img')) updateImage(node);
    for(const image of node.querySelectorAll('img')) updateImage(image);
    if(node.matches('svg')) updateSvg(node);
    else if(node.ownerSVGElement) updateSvg(node.ownerSVGElement);
    for(const svg of node.querySelectorAll('svg')) updateSvg(svg);
  }
  function apply() {
    applyRoot();
    if(document.body) scan(document.body);
  }
  function save(value) {
    const next=normalize(value);
    try {
      window.localStorage.setItem(key,JSON.stringify(next));
      if(next.palette==='bosco') window.localStorage.removeItem(paletteKey);
      else window.localStorage.setItem(paletteKey,next.palette);
    } catch(_) { return false; }
    current=next;
    try { window.localStorage.setItem('darkMode',current.theme==='dark'?'1':'0'); } catch(_) {}
    apply();
    window.dispatchEvent(new CustomEvent('chess:appearance-changed',{detail:{...current}}));
    return true;
  }
  window.ChessAppearance={catalog,defaults:{...defaults},get:()=>({...current}),normalize,pieceUrl,applyToPreview,save};
  applyRoot();
  function observe() {
    if(!document.body) return;
    scan(document.body);
    const pending=new Set();let scheduled=false;
    new MutationObserver(records=>{
      for(const record of records) {
        if(record.type==='attributes') pending.add(record.target);
        else for(const node of record.addedNodes) if(node.nodeType===1) pending.add(node);
      }
      if(scheduled || !pending.size) return;
      scheduled=true;
      queueMicrotask(()=>{
        scheduled=false;
        const nodes=Array.from(pending);pending.clear();
        for(const node of nodes) if(node.isConnected) scan(node);
      });
    }).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['src']});
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',observe,{once:true});
  else observe();
  window.addEventListener('storage',event=>{if(event.key===key || event.key===paletteKey || event.key===null) {current=read();apply();}});
  window.addEventListener('pageshow',()=>{current=read();apply();});
})();
