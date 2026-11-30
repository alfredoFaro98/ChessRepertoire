const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/navigation.js'),'utf8');
function harness(mobile=false) {
  function classes(){const values=new Set();return {contains:key=>values.has(key),toggle(key,force){const value=force===undefined?!values.has(key):force;value?values.add(key):values.delete(key);return value;}};}
  const nodes=new Map(),events={},storage=new Map(),resizes=[];
  const doc={body:{classList:classes()},documentElement:{classList:classes()},getElementById:id=>nodes.get(id),addEventListener:(name,fn)=>{events[name]=fn;}};
  function element(){return {listeners:{},attrs:{},classList:classes(),children:{},focus(){doc.activeElement=this;},setAttribute(k,v){this.attrs[k]=v;},removeAttribute(k){delete this.attrs[k];},addEventListener(k,fn){this.listeners[k]=fn;},querySelector(k){return this.children[k];},getClientRects:()=>[{}]};}
  for(const id of ['suiteSidebar','suiteNavToggle','suiteNavClose','suiteNavBackdrop','suiteNavCollapse','suiteThemeToggle'])nodes.set(id,element());
  const links=[element(),element()],side=nodes.get('suiteSidebar');side.children.a=links[0];side.querySelectorAll=selector=>selector==='a'?links:links.concat(nodes.get('suiteNavClose'));
  for(const id of ['suiteNavCollapse','suiteThemeToggle']){nodes.get(id).children.use=element();nodes.get(id).children.span=element();}
  const media={matches:mobile,addEventListener(name,fn){this.change=fn;}};
  vm.runInNewContext(source,{document:doc,window:{matchMedia:()=>media,dispatchEvent:event=>resizes.push(event.type)},localStorage:{setItem:(k,v)=>storage.set(k,v)},Event:class{constructor(type){this.type=type;}}});
  return {nodes,doc,events,storage,resizes,links};
}
test('collapsing desktop navigation persists the choice and resizes the board',()=>{
  const h=harness();h.nodes.get('suiteNavCollapse').listeners.click();
  assert.equal(h.storage.get('chessSidebarCollapsed'),'1');assert.equal(h.doc.documentElement.classList.contains('nav-collapsed'),true);
  assert.deepEqual(h.resizes,['resize']);assert.equal(h.nodes.get('suiteNavCollapse').attrs['aria-label'],'Espandi menu laterale');
});
test('mobile navigation is inert while closed and Escape restores focus to its opener',()=>{
  const h=harness(true),side=h.nodes.get('suiteSidebar');assert.equal(side.inert,true);
  h.nodes.get('suiteNavToggle').listeners.click();assert.equal(side.inert,false);assert.equal(side.attrs['aria-modal'],'true');
  h.events.keydown({key:'Escape',preventDefault(){}});assert.equal(side.inert,true);assert.equal(h.doc.activeElement,h.nodes.get('suiteNavToggle'));
});
test('mobile tab focus remains in the drawer and theme selection persists',()=>{
  const h=harness(true);h.nodes.get('suiteNavToggle').listeners.click();h.doc.activeElement=h.nodes.get('suiteNavClose');
  h.events.keydown({key:'Tab',shiftKey:false,preventDefault(){}});assert.equal(h.doc.activeElement,h.links[0]);
  h.nodes.get('suiteThemeToggle').listeners.click();assert.equal(h.storage.get('darkMode'),'1');assert.equal(h.nodes.get('suiteThemeToggle').attrs['aria-label'],'Passa al tema chiaro');
});
