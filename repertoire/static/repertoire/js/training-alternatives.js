(function(root) {
  'use strict';
  class TrainingAlternatives {
    constructor(positions={}) {this.positions=positions;}
    static positionKey(game) {
      const fields=game.fen().split(' ');
      if(fields[3]!=='-' && !game.moves({verbose:true}).some(move=>move.flags.includes('e'))) fields[3]='-';
      return fields.slice(0,4).join(' ');
    }
    describe(game,move,expected) {
      const fields=game.fen().split(' '),prefix=fields[5]+(fields[1]==='w'?'. ':'… ');
      const reference=this.positions[TrainingAlternatives.positionKey(game)]?.[move.from+move.to+(move.promotion||'')];
      if(reference) {
        const source='linea '+reference.number+(reference.title?' · '+reference.title:'');
        return {kind:'alternative',text:`${prefix}${move.san} è un’alternativa del repertorio (${source}). Qui alleniamo ${prefix}${expected || '-'}.`};
      }
      return {kind:'off-line',text:`Fuori dalla linea: hai giocato ${prefix}${move.san}; qui alleniamo ${prefix}${expected || '-'}.`};
    }
  }
  if(typeof module!=='undefined'&&module.exports)module.exports=TrainingAlternatives;
  else root.TrainingAlternatives=TrainingAlternatives;
})(typeof window!=='undefined'?window:globalThis);
