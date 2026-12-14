(function(root) {
  'use strict';
  class LineStudy {
    constructor(length,onChange,{setTimer=setTimeout,clearTimer=clearTimeout}={}) {
      this.last=Math.max(0,length-1);this.index=0;this.onChange=onChange;
      this.setTimer=setTimer;this.clearTimer=clearTimer;this.timer=null;this.playing=false;
    }
    go(index,manual=true) {
      if(manual)this.stop(false);
      this.index=Math.max(0,Math.min(this.last,Math.trunc(Number(index)||0)));
      this.onChange(this.index,this.playing);
    }
    step(delta) {this.go(this.index+delta);}
    stop(render=true) {
      if(this.timer!==null)this.clearTimer(this.timer);
      this.timer=null;this.playing=false;if(render)this.onChange(this.index,false);
    }
    play(speed=900,repeat=false) {
      this.stop(false);if(!this.last)return;
      this.playing=true;
      if(this.index===this.last)this.go(0,false);
      this.onChange(this.index,true);
      const tick=()=>{
        this.timer=null;if(!this.playing)return;
        if(this.index===this.last) {
          if(!repeat){this.stop();return;}
          this.go(0,false);
        } else this.go(this.index+1,false);
        if(this.index===this.last&&!repeat){this.stop();return;}
        this.timer=this.setTimer(tick,speed);
      };
      this.timer=this.setTimer(tick,speed);
    }
  }
  if(typeof module!=='undefined'&&module.exports){module.exports=LineStudy;return;}
  root.LineStudy=LineStudy;
  const el=id=>document.getElementById(id);
  const frames=JSON.parse(el('study-frames').textContent);
  const annotations=JSON.parse(el('opening-annotations').textContent);
  const stage=el('studyBoardStage'),shell=el('studyBoardShell'),boardElement=el('studyBoard');
  const orientation=el('studyConfig').dataset.side;
  const board=Chessboard('studyBoard',{position:frames[0].fen,orientation,draggable:false,
    pieceTheme:piece=>ChessAppearance.pieceUrl(piece)});
  const comments=new OpeningComments({element:el('openingComments'),positions:annotations,onJump:ply=>study.go(ply)});
  const buttons=new Map(),table=el('studyMoves').querySelector('tbody');
  for(let i=1;i<frames.length;i+=2) {
    const row=document.createElement('tr'),number=document.createElement('td');
    number.className='study-number';number.textContent=String(Math.ceil(i/2));row.append(number);
    for(let ply=i;ply<=i+1;ply++) {
      const cell=document.createElement('td');
      if(frames[ply]) {
        const button=document.createElement('button');button.type='button';button.textContent=frames[ply].san;
        button.setAttribute('aria-label',frames[ply].label);button.setAttribute('aria-current','false');
        if(annotations.some(p=>p.ply===ply&&(p.comment||p.symbols.length)))button.classList.add('has-note');
        button.addEventListener('click',()=>study.go(ply));buttons.set(ply,button);cell.append(button);
      }
      row.append(cell);
    }
    table.append(row);
  }
  el('studySeek').max=String(frames.length-1);
  let arrows=[],marked=new Set(),arrowStart=null;
  const overlay=el('studyArrows').querySelector('[data-arrows]');
  function point(square) {
    const f=square.charCodeAt(0)-97,r=Number(square[1])-1,black=board.orientation()==='black';
    return [black?7.5-f:f+.5,black?r+.5:7.5-r];
  }
  function paintMarks() {
    overlay.replaceChildren();
    for(const [from,to] of arrows) {
      const a=point(from),b=point(to),path=document.createElementNS('http://www.w3.org/2000/svg','path');
      path.setAttribute('d',`M${a.join(' ')} L${b.join(' ')}`);path.setAttribute('stroke','currentColor');
      path.setAttribute('stroke-width','.13');path.setAttribute('marker-end','url(#studyArrowHead)');overlay.append(path);
    }
    boardElement.querySelectorAll('.study-marked').forEach(n=>n.classList.remove('study-marked'));
    for(const square of marked)boardElement.querySelector('.square-'+square)?.classList.add('study-marked');
  }
  function clearMarks(){arrows=[];marked.clear();paintMarks();}
  const study=new LineStudy(frames.length,(index,playing)=>{
    const frame=frames[index];board.position(frame.fen,false);clearMarks();
    boardElement.querySelectorAll('.study-last-move').forEach(n=>n.classList.remove('study-last-move'));
    for(const square of [frame.from,frame.to])if(square)boardElement.querySelector('.square-'+square)?.classList.add('study-last-move');
    el('studyPosition').textContent=frame.label+' · '+index+'/'+(frames.length-1);
    el('studySeek').value=String(index);el('studySeek').setAttribute('aria-valuetext',frame.label);
    el('studyFirst').disabled=el('studyPrev').disabled=index===0;
    el('studyNext').disabled=el('studyLast').disabled=index===frames.length-1;
    el('studyPlay').textContent=playing?'Pausa':'Riproduci';el('studyPlay').setAttribute('aria-pressed',String(playing));
    for(const [ply,button] of buttons)button.setAttribute('aria-current',String(ply===index));
    const active=buttons.get(index),scroll=document.querySelector('.study-moves-scroll');
    if(active) {
      const box=active.getBoundingClientRect(),area=scroll.getBoundingClientRect();
      if(box.top<area.top)scroll.scrollTop-=area.top-box.top+8;
      else if(box.bottom>area.bottom)scroll.scrollTop+=box.bottom-area.bottom+8;
    }
    comments.show(index);
    comments.element.hidden=!annotations.some(p=>p.ply===index&&(p.comment||p.symbols.length));
  });
  el('studyFirst').onclick=()=>study.go(0);el('studyPrev').onclick=()=>study.step(-1);
  el('studyNext').onclick=()=>study.step(1);el('studyLast').onclick=()=>study.go(frames.length-1);
  el('studySeek').oninput=e=>study.go(e.target.value);
  el('studyPlay').onclick=()=>study.playing?study.stop():study.play(Number(el('studySpeed').value),el('studyRepeat').checked);
  for(const id of ['studySpeed','studyRepeat'])el(id).onchange=()=>{if(study.playing)study.play(Number(el('studySpeed').value),el('studyRepeat').checked);};
  function flip(){board.flip();paintMarks();}
  el('studyFlip').onclick=flip;
  document.addEventListener('keydown',e=>{
    if(e.defaultPrevented||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||e.target.closest('input,textarea,select,[contenteditable=true],dialog[open]')||document.querySelector('dialog[open]'))return;
    const actions={ArrowLeft:()=>study.step(-1),ArrowRight:()=>study.step(1),Home:()=>study.go(0),End:()=>study.go(frames.length-1),f:flip,c:clearMarks};
    const action=actions[e.key];if(action){e.preventDefault();action();}
  });
  boardElement.addEventListener('contextmenu',e=>e.preventDefault());
  boardElement.addEventListener('pointerdown',e=>{if(e.button===2)arrowStart=e.target.closest('[data-square]')?.dataset.square;else clearMarks();});
  boardElement.addEventListener('pointerup',e=>{
    const to=e.target.closest('[data-square]')?.dataset.square;
    if(e.button!==2||!arrowStart||!to)return;
    if(to===arrowStart){if(marked.has(to))marked.delete(to);else marked.add(to);}
    else {const at=arrows.findIndex(a=>a[0]===arrowStart&&a[1]===to);if(at>=0)arrows.splice(at,1);else arrows.push([arrowStart,to]);}
    arrowStart=null;paintMarks();
  });
  function resize() {
    const rect=stage.getBoundingClientRect(),size=Math.floor(Math.min(rect.width-8,window.innerWidth>980?rect.height-8:560));
    if(size<80)return;
    if(shell.style.width!==size+'px'){shell.style.width=size+'px';shell.style.height=size+'px';board.resize();paintMarks();}
  }
  new ResizeObserver(()=>requestAnimationFrame(resize)).observe(stage);
  window.addEventListener('resize',resize);window.addEventListener('pagehide',()=>study.stop(false),{once:true});
  study.go(0);resize();
})(typeof window!=='undefined'?window:globalThis);
