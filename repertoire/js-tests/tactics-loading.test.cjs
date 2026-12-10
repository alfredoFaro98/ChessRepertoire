const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/tattica_allena.html'),'utf8');
const loader=template.slice(template.indexOf('  function setBoardLoading('),template.indexOf('  function uciObj('));
const next=template.slice(template.indexOf('  let loading = false;'),template.indexOf("  hintBtn.addEventListener('click'"));
function harness(fetch){
  const nodes=new Map();const $=id=>{if(!nodes.has(id))nodes.set(id,{hidden:true,setAttribute(k,v){this[k]=v;}});return nodes.get(id);};
  const context={$,busy:false,puzzle:null,finished:false,hintBtn:{},solutionBtn:{},nextBtn:{},promptEl:{},
    sessionStore:{ended:()=>false,state:{},save(){}},session:{},CONFIG:null,MODE:'misto',COLLECTION:'',THEME:'',seen:[],initialPuzzleId:'',URL_NEXT:'/next/',
    URLSearchParams,fetch,closeTrainingSession:async()=>{},startPuzzle(p){context.loaded=p;context.setBoardLoading(false);},
    showEmpty(message){context.error=message;context.setBoardLoading(false);}};
  vm.createContext(context);vm.runInContext(loader+next,context);return {context,$};
}
test('spinner covers the board and disables input throughout an asynchronous puzzle request',async()=>{
  let resolve;const h=harness(()=>new Promise(r=>resolve=r));
  const pending=h.context.loadNext();
  assert.equal(h.$('boardLoading').hidden,false);assert.equal(h.$('boardWrap')['aria-busy'],'true');assert.equal(h.context.hintBtn.disabled,true);
  resolve({ok:true,json:async()=>({ok:true,puzzle:{id:42}})});await pending;
  assert.equal(h.context.loaded.id,42);assert.equal(h.$('boardLoading').hidden,true);assert.equal(h.$('boardWrap')['aria-busy'],'false');
});
test('failed and exhausted puzzle requests remove the spinner',async()=>{
  for(const fetch of [async()=>{throw Error('offline');},async()=>({ok:true,json:async()=>({ok:true,puzzle:null,message:'Esauriti'})})]){
    const h=harness(fetch);await h.context.loadNext();assert.equal(h.$('boardLoading').hidden,true);assert.ok(h.context.error);
  }
});
test('a second click during loading cannot start a second request',async()=>{
  let resolve,count=0;const h=harness(()=>{count++;return new Promise(r=>resolve=r);});
  const pending=h.context.loadNext();await h.context.loadNext();assert.equal(count,1);
  resolve({ok:true,json:async()=>({ok:true,puzzle:{id:1}})});await pending;
});
