(function(root) {
  'use strict';
  const files='abcdefgh', validSquare=/^[a-h][1-8]$/;
  const squares=Array.from({length:64},(_,i)=>files[i%8]+(Math.floor(i/8)+1));
  const diagonal=[[1,1],[1,-1],[-1,1],[-1,-1]], straight=[[1,0],[-1,0],[0,1],[0,-1]];
  const directions=[...diagonal,...straight];
  const knights=[[1,2],[2,1],[-1,2],[-2,1],[1,-2],[2,-1],[-1,-2],[-2,-1]];
  const names={P:'Pedone',N:'Cavallo',B:'Alfiere',R:'Torre',Q:'Donna',K:'Re'};
  const preference='chessTrainerOpeningControlMap';
  function at(file,rank) {return file>=0&&file<8&&rank>=0&&rank<8?files[file]+(rank+1):null;}
  function positionOf(value) {
    const position={};
    if(typeof value==='string') {
      const ranks=value.split(' ')[0].split('/');
      if(ranks.length!==8)throw Error('Posizione non valida');
      ranks.forEach((row,index)=>{
        let file=0;
        for(const piece of row) {
          if(/^[1-8]$/.test(piece))file+=Number(piece);
          else {
            if(!/^[kqrbnpKQRBNP]$/.test(piece)||file>=8)throw Error('Posizione non valida');
            position[at(file++,7-index)]=(piece===piece.toUpperCase()?'w':'b')+piece.toUpperCase();
          }
        }
        if(file!==8)throw Error('Posizione non valida');
      });
    } else for(const [square,piece] of Object.entries(value||{})) {
      if(!validSquare.test(square)||!/^([wb])[KQRBNP]$/.test(piece))throw Error('Posizione non valida');
      position[square]=piece;
    }
    return position;
  }
  function pinnedPieces(position,side) {
    const pinned=new Set(), king=Object.keys(position).find(square=>position[square]===side+'K');
    if(!king)return pinned;
    const file=files.indexOf(king[0]),rank=Number(king[1])-1;
    for(const [dx,dy] of directions) {
      let candidate=null;
      for(let step=1;step<8;step++) {
        const square=at(file+dx*step,rank+dy*step);
        if(!square)break;
        const piece=position[square];if(!piece)continue;
        if(piece[0]===side) {if(candidate)break;candidate=square;continue;}
        if(candidate&&(piece[1]==='Q'||piece[1]===(dx&&dy?'B':'R')))pinned.add(candidate);
        break;
      }
    }
    return pinned;
  }
  // Geometric attacks, including friendly occupied squares and absolute pins,
  // matching python-chess Board.attackers(). No move generation or engine search.
  function calculate(value,side) {
    if(!['w','b'].includes(side))throw Error('Colore non valido');
    const position=positionOf(value), pinned=pinnedPieces(position,side);
    const cells=Object.fromEntries(squares.map(square=>[square,[]]));
    for(const [from,piece] of Object.entries(position)) {
      if(piece[0]!==side)continue;
      const type=piece[1],file=files.indexOf(from[0]),rank=Number(from[1])-1;
      const source={square:from,type,pinned:pinned.has(from)};
      if(['P','N','K'].includes(type)) {
        const offsets=type==='P'?[[-1,side==='w'?1:-1],[1,side==='w'?1:-1]]:type==='N'?knights:directions;
        for(const [dx,dy] of offsets) {const target=at(file+dx,rank+dy);if(target)cells[target].push(source);}
      } else {
        for(const [dx,dy] of type==='B'?diagonal:type==='R'?straight:directions) {
          for(let step=1;step<8;step++) {
            const target=at(file+dx*step,rank+dy*step);if(!target)break;
            cells[target].push(source);if(position[target])break;
          }
        }
      }
    }
    return {side,position,cells};
  }
  class Controller {
    constructor({boardElement,toggle,inspector,sideSelect=null,side,position,document=boardElement.ownerDocument}) {
      this.board=boardElement;this.toggle=toggle;this.inspector=inspector;this.side=side;
      this.sideSelect=sideSelect;
      if(sideSelect) {
        sideSelect.value=side;
        this.onSideChange=()=>this.setSide(sideSelect.value);
      }
      this.document=document;this.window=document.defaultView;this.position=positionOf(position);
      this.map=null;this.inspected=null;this.dragging=false;this.pending=false;this.listeners=[];
      this.tooltip=document.createElement('div');this.tooltip.id='controlMapTooltip';
      this.tooltip.className='control-map-tooltip';this.tooltip.hidden=true;
      this.tooltip.setAttribute('role','tooltip');document.body.append(this.tooltip);
      for(const square of squares) {
        const option=document.createElement('option');option.value=square;option.textContent=square;inspector.append(option);
      }
      let enabled=false;try {enabled=this.window.localStorage.getItem(preference)==='1';}catch(_){}
      this.listen(toggle,'change',()=>{
        try {this.window.localStorage.setItem(preference,toggle.checked?'1':'0');}catch(_){}
        this.setEnabled(toggle.checked);
      });
      this.listen(inspector,'change',()=>this.inspect(inspector.value,inspector));
      if(sideSelect)this.listen(sideSelect,'change',this.onSideChange);
      this.listen(boardElement,'pointerover',event=>{
        if(event.pointerType==='touch'||event.buttons||this.dragging||inspector.value)return;
        const cell=event.target.closest('[data-square]');if(cell)this.inspect(cell.dataset.square,cell);
      });
      this.listen(boardElement,'pointerleave',()=>{if(!inspector.value)this.clearInspection();});
      this.listen(boardElement,'pointerdown',()=>{this.dragging=true;inspector.value='';this.clearInspection();});
      this.listen(document,'pointerup',()=>{this.dragging=false;});
      this.listen(document,'pointercancel',()=>{this.dragging=false;});
      this.listen(document,'keydown',event=>{
        if(event.key==='Escape'&&!this.tooltip.hidden&&!document.querySelector('dialog[open]')) {
          inspector.value='';this.clearInspection();
        }
      });
      this.listen(this.window,'resize',()=>this.clearInspection());
      this.listen(this.window,'scroll',()=>this.clearInspection(),true);
      this.listen(this.window,'pagehide',()=>this.clearInspection());
      this.listen(this.window,'storage',event=>{
        if(event.key===preference||event.key===null) {
          let enabled=false;try {enabled=this.window.localStorage.getItem(preference)==='1';}catch(_){}
          this.setEnabled(enabled);
        }
      });
      // chessboard.js rebuilds squares on flip/resize; ignore our own overlays.
      this.observer=new this.window.MutationObserver(records=>{
        if(!records.some(record=>Array.from(record.addedNodes).some(node=>node.nodeType===1&&
          (node.matches('.square-55d63')||node.querySelector('.square-55d63')))))return;
        if(this.pending)return;this.pending=true;
        this.window.queueMicrotask(()=>{this.pending=false;this.render();});
      });
      this.observer.observe(boardElement,{childList:true,subtree:true});
      this.setEnabled(enabled);
    }
    listen(node,event,handler,options) {node.addEventListener(event,handler,options);this.listeners.push(()=>node.removeEventListener(event,handler,options));}
    setEnabled(enabled) {
      this.enabled=Boolean(enabled);this.toggle.checked=this.enabled;this.inspector.disabled=!this.enabled;
      if(this.sideSelect)this.sideSelect.disabled=!this.enabled;
      this.inspector.value='';this.map=null;this.clearInspection();this.render();
    }
    update(value) {
      const position=positionOf(value),keys=Object.keys(position);
      if(keys.length===Object.keys(this.position).length&&keys.every(square=>position[square]===this.position[square]))return;
      this.position=position;this.map=null;this.inspector.value='';this.clearInspection();this.render();
    }
    setSide(side) {
      if(!['w','b'].includes(side))return;
      this.side=side;if(this.sideSelect)this.sideSelect.value=side;
      this.map=null;this.inspector.value='';this.clearInspection();this.render();
    }
    render() {
      this.board.classList.toggle('control-map-enabled',this.enabled);
      if(this.enabled&&!this.map)this.map=calculate(this.position,this.side);
      for(const cell of this.board.querySelectorAll('[data-square]')) {
        cell.querySelectorAll('[data-control-map]').forEach(node=>node.remove());
        if(!this.enabled)continue;
        const sources=this.map.cells[cell.dataset.square]||[],count=sources.length;
        if(!count)continue;
        const tint=this.document.createElement('span');tint.className='control-map-tint';
        tint.dataset.controlMap='tint';tint.setAttribute('aria-hidden','true');
        tint.style.setProperty('--control-opacity',String(.10+Math.min(count,5)*.065));
        const badge=this.document.createElement('span');badge.className='control-map-count';
        badge.dataset.controlMap='count';badge.setAttribute('aria-hidden','true');
        badge.textContent=String(count)+(sources.some(source=>source.pinned)?'*':'');
        cell.append(tint,badge);
      }
      this.clearInspection();
      if(this.enabled&&this.inspector.value)this.inspect(this.inspector.value,this.inspector);
    }
    clearInspection() {
      this.inspected=null;this.tooltip.hidden=true;
      this.inspector.setAttribute('aria-describedby','controlMapHelp');
      this.board.querySelectorAll('[data-control-map="source"], [data-control-map="target"]').forEach(node=>node.remove());
    }
    inspect(square,anchor) {
      if(!this.enabled||!validSquare.test(square)){this.clearInspection();return;}
      if(this.inspected===square&&!this.tooltip.hidden)return;
      this.clearInspection();this.inspected=square;
      const sources=this.map.cells[square], fragment=this.document.createDocumentFragment();
      const heading=this.document.createElement('strong');
      heading.textContent=square+' · '+sources.length+(sources.length===1?' tuo pezzo':' tuoi pezzi');fragment.append(heading);
      for(const source of sources) {
        const row=this.document.createElement('span');
        row.textContent=names[source.type]+' '+source.square+(source.pinned?' * inchiodato al re':'');fragment.append(row);
        this.mark(source.square,'source',source.pinned);
      }
      const note=this.document.createElement('small');
      note.textContent=sources.some(source=>source.pinned)?'* Il conteggio include pezzi inchiodati: alcune mosse possono essere illegali.':
        sources.length?'Attacchi e difese: il numero non garantisce che la casa sia sicura.':'Nessuno dei tuoi pezzi controlla questa casa.';
      fragment.append(note);this.mark(square,'target');this.tooltip.replaceChildren(fragment);
      this.tooltip.hidden=false;this.inspector.setAttribute('aria-describedby','controlMapHelp '+this.tooltip.id);
      const rect=anchor.getBoundingClientRect(),width=this.tooltip.offsetWidth,height=this.tooltip.offsetHeight;
      const left=Math.max(8,Math.min(rect.right+10,this.window.innerWidth-width-8));
      const top=Math.max(8,Math.min(rect.bottom+8,this.window.innerHeight-height-8));
      this.tooltip.style.left=left+'px';this.tooltip.style.top=top+'px';
    }
    mark(square,kind,pinned=false) {
      const cell=this.board.querySelector('[data-square="'+square+'"]');if(!cell)return;
      const mark=this.document.createElement('span');mark.dataset.controlMap=kind;
      mark.className='control-map-'+kind+(pinned?' control-map-pinned':'');mark.setAttribute('aria-hidden','true');cell.append(mark);
    }
    destroy() {
      this.observer.disconnect();this.listeners.forEach(remove=>remove());this.setEnabled(false);this.tooltip.remove();
    }
  }
  const api={calculate,Controller};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.ChessControlMap=api;
})(typeof window!=='undefined'?window:globalThis);
