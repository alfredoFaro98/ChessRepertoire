(function () {
  'use strict';
  const data=JSON.parse(document.getElementById('mate-lesson-data').textContent);
  const $=id=>document.getElementById(id);
  let index=0, practice=false, finished=false, selected=null;
  let completionSaved=Boolean(data.completed), saving=false, pendingMove=null;
  const pendingKey='mateExamplePending:'+data.lessonKey+':'+data.exampleHash+(window.chessStorageSuffix||'');
  function remember(move) {
    pendingMove=move;
    try { if(move) localStorage.setItem(pendingKey,move); else localStorage.removeItem(pendingKey); } catch(_) {}
  }
  async function saveCompletion() {
    if(completionSaved || saving || !pendingMove || !data.completionUrl) return;
    saving=true;
    $('mateSaveRetry').hidden=true;
    $('mateSaveStatus').textContent='Salvataggio del completamento…';
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),15000);
    try {
      const csrf=(document.cookie.match(/(?:^|;\s*)csrftoken=([^;]*)/) || [,''])[1];
      const response=await fetch(data.completionUrl,{method:'POST',signal:controller.signal,
        headers:{'Content-Type':'application/json','X-CSRFToken':csrf},
        body:JSON.stringify({move:pendingMove,example_hash:data.exampleHash})});
      const result=await response.json();
      if(!response.ok || !result.ok) throw new Error(result.error || 'Salvataggio non riuscito.');
      completionSaved=true;remember(null);
      $('mateCompletedCount').textContent=result.completed_count+' / '+result.total_examples;
      $('mateExamplesProgress').value=result.completed_count;
      $('mateCompletionStatus').textContent='Questo esempio è completato.';
      $('mateSaveStatus').textContent='Completamento salvato. Ogni esempio conta una sola volta.';
      const link=document.querySelector('[data-current-example]');
      if(link) {link.textContent='Esempio '+data.exampleNumber+' ✓';link.classList.add('mate-example-completed');}
    } catch(error) {
      $('mateSaveStatus').textContent='Il matto è corretto, ma il completamento non è ancora salvato. '+(error.name==='AbortError'?'Riprova il salvataggio.':error.message);
      $('mateSaveRetry').hidden=false;
    } finally {clearTimeout(timeout);saving=false;}
  }
  const game=new Chess(data.frames[0]);
  const buttons=[];
  const board=Chessboard('mateBoard',{
    position:data.frames[0],orientation:data.orientation,draggable:true,
    pieceTheme:'/static/vendor/chessboardjs/img/{piece}.svg',
    onDragStart:(square,piece)=>practice && !finished && piece[0]===game.turn(),
    onDrop:(from,to)=>from===to ? 'snapback' : tryMove(from,to)?undefined:'snapback',
    onSnapEnd:()=>{
      board.position(game.fen(),false);
      if(selected) {
        const square=document.querySelector('#mateBoard [data-square="'+selected+'"]');
        if(square) square.classList.add('mate-selected');
      }
    },
  });
  function clearSelection() {
    selected=null;
    document.querySelectorAll('#mateBoard .mate-selected').forEach(el=>el.classList.remove('mate-selected'));
  }
  function tryMove(from,to,promotion) {
    if(!practice || finished) return false;
    clearSelection();
    if(!promotion && ChessPromotion.requiresPromotion(game,from,to)) {
      const promotionFen=game.fen();
      ChessPromotion.choose().then(choice=>{if(choice && practice && !finished && game.fen()===promotionFen) tryMove(from,to,choice);});
      return false;
    }
    const move=game.move({from,to,promotion:promotion || 'q'});
    if(!move) return false;
    if(game.in_checkmate()) {
      finished=true; board.position(game.fen(),false);
      $('mateFeedback').textContent='Corretto: '+move.san+' è scacco matto. Nessuna difesa legale!';
      $('matePositionLabel').textContent='Scacco matto';
      remember(move.from+move.to+(move.promotion || ''));
      if(completionSaved) remember(null); else saveCompletion();
      return true;
    }
    game.undo();
    $('mateFeedback').textContent='Questa mossa non dà matto. Controlla le fughe, le catture e le possibili interposizioni.';
    return false;
  }
  function show(next) {
    practice=false; finished=false; clearSelection();
    index=Math.max(0,Math.min(data.frames.length-1,next));
    game.load(data.frames[index]);board.position(game.fen(),false);
    $('matePrev').disabled=index===0; $('mateNext').disabled=index===data.frames.length-1;
    $('matePositionLabel').textContent=game.in_checkmate() ? 'Scacco matto' : `Passaggio ${index}/${data.moves.length} · muove il ${game.turn()==='w'?'Bianco':'Nero'}`;
    buttons.forEach((button,i)=>{button.disabled=false;button.classList.toggle('active',i===index-1);});
    $('mateFeedback').textContent=game.in_checkmate() ? 'La rete è completa: il re è sotto scacco e non ha risposte legali.' : '';
  }
  data.sans.forEach((san,i)=>{
    const button=document.createElement('button');button.type='button';
    const fen=data.frames[i].split(' ');
    button.textContent=fen[5]+(fen[1]==='w'?'.':'...')+' '+san;
    button.addEventListener('click',()=>show(i+1));buttons.push(button);$('mateMoveList').appendChild(button);
  });
  $('matePrev').addEventListener('click',()=>show(index-1));
  $('mateNext').addEventListener('click',()=>show(index+1));
  $('gameFlip').addEventListener('click',()=>{clearSelection();board.flip();});
  $('mateReset').addEventListener('click',()=>show(0));
  $('mateReveal').addEventListener('click',()=>show(data.frames.length-1));
  $('matePractice').addEventListener('click',()=>{
    clearSelection();practice=true;finished=false;game.load(data.practiceFen);board.position(game.fen(),false);
    $('matePrev').disabled=$('mateNext').disabled=true;buttons.forEach(button=>{button.disabled=true;button.classList.remove('active');});
    $('matePositionLabel').textContent='Trova il matto in una mossa · muove il '+(game.turn()==='w'?'Bianco':'Nero');
    $('mateFeedback').textContent='Tocca a te: trova uno scacco che non lasci alcuna difesa.';
  });
  function selectSquare(event) {
    if(!practice || finished) return;
    const square=event.target.closest('[data-square]');if(!square)return;
    const to=square.dataset.square;
    const piece=game.get(to);
    if(selected && selected!==to && (!piece || piece.color!==game.turn())) {tryMove(selected,to);return;}
    clearSelection();
    if(piece && piece.color===game.turn()) {selected=to;square.classList.add('mate-selected');}
  }
  // Capture before chessboard.js moves the pressed piece into its drag layer.
  $('mateBoard').addEventListener('mousedown',selectSquare,true);
  $('mateBoard').addEventListener('touchstart',selectSquare,{capture:true,passive:true});
  window.addEventListener('resize',()=>board.resize());
  $('mateSaveRetry').addEventListener('click',saveCompletion);
  window.addEventListener('online',saveCompletion);
  show(0);
  try {pendingMove=localStorage.getItem(pendingKey);} catch(_) {}
  if(completionSaved) remember(null); else if(pendingMove) saveCompletion();
})();
