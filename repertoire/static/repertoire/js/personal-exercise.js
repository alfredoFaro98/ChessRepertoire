(function () {
  'use strict';
  const data=JSON.parse(document.getElementById('exercise-data').textContent), $=id=>document.getElementById(id);
  const game=new Chess(data.fen), csrf=(document.cookie.match(/(?:^|;\s*)csrftoken=([^;]*)/) || [,''])[1];
  const storageKey='personalExercisePending:'+data.id;
  let selected=null, busy=false, finished=false, pending=null, solution=[], solutionIndex=0, choosing=false;
  const board=Chessboard('exerciseBoard',{position:data.fen,orientation:game.turn()==='b'?'black':'white',draggable:true,pieceTheme:'/static/vendor/chessboardjs/img/{piece}.svg',
    onDragStart:(source,piece)=>!busy && !finished && !pending && !choosing && piece[0]===game.turn(),
    onDrop:(from,to)=>{if(from!==to)tryMove(from,to);return 'snapback';},onSnapEnd:()=>{board.position(game.fen(),false);if(selected){const square=document.querySelector('#exerciseBoard [data-square="'+selected+'"]');if(square)square.classList.add('selected-square');}}});
  window.addEventListener('resize',()=>board.resize());
  $('exerciseTurn').textContent='Muove il '+(game.turn()==='w'?'Bianco':'Nero');
  function clearSelection() { selected=null; document.querySelectorAll('#exerciseBoard .selected-square').forEach(el=>el.classList.remove('selected-square')); }
  async function tryMove(from,to) {
    if(busy || finished || pending || choosing) return;
    clearSelection();
    const options=game.moves({verbose:true}).filter(m=>m.from===from && m.to===to);
    if(!options.length) return;
    let promotion;
    if(options.some(m=>m.promotion)) { choosing=true; promotion=await ChessPromotion.choose(); choosing=false; if(!promotion) return; }
    const move=game.move({from,to,promotion});
    if(!move) return;
    board.position(game.fen(),false);
    pending={token:data.token,action:'move',move:move.from+move.to+(move.promotion||'')};
    send();
  }
  function selectSquare(event) {
    if(busy || finished || pending || choosing) return;
    const square=event.target.closest('[data-square]'); if(!square) return;
    const target=square.dataset.square, piece=game.get(target);
    if(selected && selected!==target && (!piece || piece.color!==game.turn())) {tryMove(selected,target);return;}
    clearSelection(); if(piece && piece.color===game.turn()) {selected=target;square.classList.add('selected-square');}
  }
  // Select before chessboard.js moves the pressed piece into its drag overlay.
  $('exerciseBoard').addEventListener('mousedown',selectSquare,true);
  $('exerciseBoard').addEventListener('touchstart',selectSquare,{capture:true,passive:true});
  async function send() {
    if(busy || !pending) return;
    busy=true; $('revealExercise').disabled=true; $('retryExerciseSave').hidden=true;
    try { sessionStorage.setItem(storageKey,JSON.stringify(pending)); } catch(_) {}
    $('exerciseSaveStatus').textContent='Salvataggio della risposta…';
    const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),20000);
    try {
      const response=await fetch(data.url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(pending),signal:controller.signal});
      const result=await response.json();
      if(!response.ok || !result.ok) throw new Error(result.error || 'Risposta non salvata.');
      finished=true; solution=result.solution; solutionIndex=0;
      try {sessionStorage.removeItem(storageKey);} catch(_) {}
      $('exerciseFeedback').textContent=result.success?'Corretto!':result.assisted?'Studia la variante e riprova al prossimo ripasso.':'Questa non è la proposta del motore. Confronta la variante.';
      $('exerciseSaveStatus').textContent='Tentativo salvato · prossimo ripasso '+new Date(result.due_at).toLocaleString('it-IT');
      const stats=$('exerciseStats'); if(stats) stats.textContent=`${result.successes}/${result.attempts} risposte corrette · prossimo ripasso ${new Date(result.due_at).toLocaleString('it-IT')}`;
      const counts=$('exerciseCounts'); if(counts) counts.textContent=`${result.due_count} da ripassare · ${counts.dataset.total} posizioni dalle tue partite`;
      $('exercisePv').textContent='Variante: '+result.san.join(' ');
      $('exerciseSolution').hidden=false; $('nextExercise').hidden=false; $('revealExercise').hidden=true;
      game.load(data.fen); board.position(game.fen(),false);
    } catch(error) { $('exerciseSaveStatus').textContent='Salvataggio in attesa: '+(error.name==='AbortError'?'il server non ha risposto.':error.message); $('retryExerciseSave').hidden=false; }
    finally {clearTimeout(timer);busy=false;}
  }
  $('revealExercise').addEventListener('click',()=>{if(!busy && !finished){clearSelection();pending={token:data.token,action:'reveal'};send();}});
  $('retryExerciseSave').addEventListener('click',send);
  $('solutionReset').addEventListener('click',()=>{game.load(data.fen);solutionIndex=0;board.position(game.fen(),false);$('solutionNext').disabled=false;});
  $('solutionNext').addEventListener('click',()=>{if(solutionIndex>=solution.length)return;const uci=solution[solutionIndex++];game.move({from:uci.slice(0,2),to:uci.slice(2,4),promotion:uci[4]});board.position(game.fen(),false);$('solutionNext').disabled=solutionIndex>=solution.length;});
  try { const stored=JSON.parse(sessionStorage.getItem(storageKey)||'null'); if(stored && stored.token) {pending=stored;send();} } catch(_) {}
})();
