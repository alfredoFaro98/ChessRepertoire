const test=require('node:test'),assert=require('node:assert/strict');
const Selection=require('../static/repertoire/js/tactics-input.js');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
function harness(){
 const game=new Chess(),events={},squares=new Map(),moves=[];
 for(const f of 'abcdefgh')for(const r of '12345678'){const classes=new Set();squares.set(f+r,{classList:{add:(...keys)=>keys.forEach(k=>classes.add(k)),remove:(...keys)=>keys.forEach(k=>classes.delete(k))},classes,getAttribute:()=>f+r});}
 const root={addEventListener:(key,fn)=>events[key]=fn,querySelector:selector=>squares.get(selector.replace('.square-','')),querySelectorAll:()=>[...squares.values()]};
 const document={addEventListener:(key,fn)=>events[key]=fn};
 const input=new Selection({root,document,game:()=>game,canMove:()=>game.turn()==='b',playerColor:()=> 'b',onMove:(from,to)=>{moves.push(from+to);game.move({from,to});}});
 function tap(square){const event={pointerId:1,clientX:0,clientY:0,button:0,target:{closest:()=>squares.get(square)}};events.pointerdown(event);events.pointerup(event);}
 return {game,input,squares,moves,events,tap};
}
test('legal targets remain available after the first answer and the opponent reply',()=>{
 const h=harness();h.game.move('e4');h.tap('e7');assert(h.squares.get('e5').classes.has('target'));
 h.tap('e5');assert.deepEqual(h.moves,['e7e5']);h.game.move('Nf3');
 h.tap('b8');assert(h.squares.get('c6').classes.has('target'));
 // The board library can redraw after animation/snapback: restore annotations.
 h.squares.forEach(s=>s.classes.clear());h.input.render();assert(h.squares.get('b8').classes.has('selected'));assert(h.squares.get('c6').classes.has('target'));
 h.tap('c6');h.game.move('Bc4');h.tap('g8');assert(h.squares.get('f6').classes.has('target'));
});
test('one pointer tap does not toggle selection twice through synthetic mouse events',()=>{
 const h=harness();h.game.move('e4');h.tap('e7');assert.equal(h.input.selected,'e7');
 assert.equal(h.events.mouseup,undefined);assert.equal(h.events.touchend,undefined);
 h.tap('e7');assert.equal(h.input.selected,null);
});
