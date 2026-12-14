(function(root) {
  'use strict';
  class OpeningComments {
    constructor({element,positions=[],onJump=null,onContinue=null}) {
      this.element=element; this.positions=positions; this.onContinue=onContinue; this.waiting=false;
      this.annotated=positions.filter(p=>p.comment || p.symbols.length);
      this.label=element.querySelector('[data-comment-label]');
      this.text=element.querySelector('[data-comment-text]');
      this.proceed=element.querySelector('[data-comment-continue]');
      this.prev=element.querySelector('[data-comment-prev]');
      this.next=element.querySelector('[data-comment-next]');
      this.onJump=onJump; this.ply=0;
      this.proceed.addEventListener('click',()=>{
        if(!this.waiting)return;
        this.waiting=false;this.proceed.hidden=true;
        if(this.onContinue)this.onContinue();
      });
      this.prev.addEventListener('click',()=>{const p=this.annotated.filter(p=>p.ply<this.ply).at(-1);if(p&&onJump)onJump(p.ply);});
      this.next.addEventListener('click',()=>{const p=this.annotated.find(p=>p.ply>this.ply);if(p&&onJump)onJump(p.ply);});
    }
    show(ply,{pause=false,previousPly=null}={}) {
      this.ply=ply;
      this.previousPly=previousPly;
      const position=this.positions.find(p=>p.ply===ply);
      const previous=previousPly!==null && previousPly!==ply ? this.positions.find(p=>p.ply===previousPly) : null;
      const notes=[previous,position].filter(p=>p && (p.comment || p.symbols.length));
      const hasNote=notes.length>0;
      this.element.hidden=this.onJump ? !this.annotated.length : !hasNote;
      this.waiting=hasNote && pause;
      this.proceed.hidden=!this.waiting;
      this.label.textContent=hasNote ? notes.map(p=>[p.label,...p.symbols].join(' ')).join(' · ') : position ? [position.label,...position.symbols].join(' ') : 'Commenti della posizione';
      this.text.textContent=hasNote ? notes.map(p=>p.comment).filter(Boolean).join('\n\n') : 'Nessun commento per questa posizione.';
      this.text.scrollTop=0;
      this.prev.hidden=this.next.hidden=!this.onJump;
      this.prev.disabled=!this.annotated.some(p=>p.ply<ply);
      this.next.disabled=!this.annotated.some(p=>p.ply>ply);
      return this.waiting;
    }
  }
  if(typeof module!=='undefined'&&module.exports)module.exports=OpeningComments;
  else root.OpeningComments=OpeningComments;
})(typeof window!=='undefined'?window:globalThis);
