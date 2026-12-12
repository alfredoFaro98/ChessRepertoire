(function(root) {
  'use strict';
  class TrainingReplay {
    constructor({game,board,element,document,onPosition=()=>{}}) {
      this.game=game;this.board=board;this.element=element;this.onPosition=onPosition;
      this.status=element.querySelector('[data-replay-status]');
      this.resumeButton=element.querySelector('[data-replay-resume]');
      this.resumeButton.addEventListener('click',()=>this.resume());
      document.addEventListener('keydown',event=>{
        if(event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
        if(event.target.closest('input,textarea,select,[contenteditable="true"],dialog[open]') || document.querySelector('dialog[open]')) return;
        if(!['ArrowLeft','ArrowRight','End'].includes(event.key)) return;
        event.preventDefault();
        if(event.key==='End') this.resume();
        else this.go((this.cursor===null ? this.frames.length-1 : this.cursor)+(event.key==='ArrowLeft' ? -1 : 1));
      });
      this.reset(game.fen());
    }
    get reviewing() {return this.cursor!==null;}
    get fen() {return this.reviewing ? this.frames[this.cursor].fen : this.game.fen();}
    reset(fen) {this.frames=[{fen,label:'Posizione iniziale',ply:0}];this.cursor=null;this.render();}
    record(fen,label) {
      const ply=this.frames.length;
      this.frames.push({fen,label,ply});this.render();return ply;
    }
    go(index) {
      index=Math.max(0,Math.min(index,this.frames.length-1));
      if(index===this.frames.length-1) {if(this.reviewing)this.resume();return;}
      this.cursor=index;
      const frame=this.frames[index];this.board.position(frame.fen,false);
      this.onPosition({...frame,reviewing:true});this.render();
    }
    resume() {
      if(!this.reviewing)return;
      this.cursor=null;
      const frame=this.frames.at(-1),fen=this.game.fen();this.board.position(fen,false);
      this.onPosition({...frame,fen,reviewing:false});this.render();
    }
    render() {
      this.status.textContent=this.reviewing ? 'Rivedi: '+this.frames[this.cursor].label+' · ← → per scorrere' : '← → per rivedere le mosse giocate';
      this.resumeButton.hidden=!this.reviewing;
      this.element.classList.toggle('is-reviewing',this.reviewing);
    }
  }
  if(typeof module!=='undefined'&&module.exports)module.exports=TrainingReplay;
  else root.TrainingReplay=TrainingReplay;
})(typeof window!=='undefined'?window:globalThis);
