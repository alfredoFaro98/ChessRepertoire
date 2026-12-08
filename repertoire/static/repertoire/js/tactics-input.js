(function(root){
  'use strict';
  class ChessBoardSelection {
    constructor(options){
      this.options=options;this.selected=null;this.press=null;
      options.root.addEventListener('pointerdown',event=>{
        if(event.isPrimary===false || (event.button!==undefined && event.button!==0))return;
        const square=event.target.closest('.square-55d63');
        this.press=square?{square:square.getAttribute('data-square'),x:event.clientX,y:event.clientY,id:event.pointerId}:null;
      },{capture:true,passive:true});
      options.document.addEventListener('pointerup',event=>{
        const press=this.press;
        if(!press || press.id!==event.pointerId)return;
        this.press=null;
        if(Math.abs(event.clientX-press.x)>8 || Math.abs(event.clientY-press.y)>8 || !options.canMove())return;
        const piece=options.game().get(press.square);
        if(piece && piece.color===options.playerColor()){
          if(this.selected===press.square)this.clear();else {this.selected=press.square;this.render();}
        }else if(this.selected){
          const from=this.selected;this.clear();options.onMove(from,press.square);
        }
      });
      options.document.addEventListener('pointercancel',()=>{this.press=null;this.clear();});
    }
    clear(){this.selected=null;this.render();}
    render(){
      const {root,game,canMove,playerColor}=this.options;
      root.querySelectorAll('.selected, .target').forEach(el=>el.classList.remove('selected','target'));
      if(!this.selected || !canMove())return;
      const piece=game().get(this.selected);
      if(!piece || piece.color!==playerColor()){this.selected=null;return;}
      const square=root.querySelector('.square-'+this.selected);
      if(square)square.classList.add('selected');
      game().moves({square:this.selected,verbose:true}).forEach(move=>{
        const target=root.querySelector('.square-'+move.to);if(target)target.classList.add('target');
      });
    }
  }
  if(typeof module!=='undefined'&&module.exports)module.exports=ChessBoardSelection;
  else root.ChessBoardSelection=ChessBoardSelection;
})(typeof window!=='undefined'?window:globalThis);
