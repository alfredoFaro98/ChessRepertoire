const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');

for(const name of ['line_training','finale_line_training']) {
  const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/'+name+'.html'),'utf8');
  const end=template.indexOf('  function resetTraining(');
  const source=template.slice(template.indexOf('  function alignHintArrow('),end<0?template.indexOf('  function setSide('):end);
  function harness(orientation='white') {
    const nodes=new Map(),timers=new Map();let sequence=0;
    const bounds={left:107,top:207,width:50,height:50};
    for(const id of ['hintArrowSvg','hintArrowPath','hintArrowOutline','hintArrowOrigin','hintArrowTarget']) {
      nodes.set(id,{style:{},attrs:{hidden:''},setAttribute(key,value){this.attrs[key]=String(value);},removeAttribute(key){delete this.attrs[key];}});
    }
    const context={document:{getElementById:id=>nodes.get(id),querySelector:()=>({getBoundingClientRect:()=>bounds})},
      board:{orientation:()=>orientation},boardShellEl:{getBoundingClientRect:()=>({left:100,top:200})},arrowTimeout:null,
      setTimeout(fn,delay){const id=++sequence;timers.set(id,{fn,delay});return id;},clearTimeout:id=>timers.delete(id)};
    vm.runInNewContext(source,context);
    return {nodes,context,timers,bounds,show:context.showHintArrow,hide:context.hideHintArrow,align:context.alignHintArrow};
  }
  test(name+': hints point to square centres in both board orientations',()=>{
    const white=harness();white.show('e2','e4');
    assert.equal(white.nodes.get('hintArrowPath').attrs.d,'M 4.5 6.5 L 4.5 4.5');
    assert.equal(white.nodes.get('hintArrowOutline').attrs.d,'M 4.5 6.5 L 4.5 4.5');
    assert.equal(white.nodes.get('hintArrowOrigin').attrs.cx,'4.5');
    assert.equal(white.nodes.get('hintArrowTarget').attrs.cy,'4.5');
    assert.equal('hidden' in white.nodes.get('hintArrowSvg').attrs,false);
    const black=harness('black');black.show('e2','e4');
    assert.equal(black.nodes.get('hintArrowPath').attrs.d,'M 3.5 1.5 L 3.5 3.5');
    black.show('g8','f6');assert.equal(black.nodes.get('hintArrowPath').attrs.d,'M 1.5 7.5 L 2.5 5.5');
  });
  test(name+': borders and responsive resizing do not shift arrow endpoints',()=>{
    const h=harness();h.show('b1','c3');const svg=h.nodes.get('hintArrowSvg');
    assert.equal(svg.style.left,'7px');assert.equal(svg.style.top,'7px');
    assert.equal(svg.style.width,'400px');assert.equal(svg.style.height,'400px');
    const original=h.nodes.get('hintArrowPath').attrs.d;
    h.bounds.width=25;h.bounds.height=25;h.align();
    assert.equal(svg.style.width,'200px');assert.equal(svg.style.height,'200px');
    assert.equal(h.nodes.get('hintArrowPath').attrs.d,original);
  });
  test(name+': repeated hints cancel the old timer and hiding clears the overlay',()=>{
    const h=harness();h.show('e2','e4');h.show('d2','d4');
    assert.equal(h.timers.size,1);const timer=[...h.timers.values()][0];
    assert.equal(timer.delay,2500);timer.fn();
    assert.equal('hidden' in h.nodes.get('hintArrowSvg').attrs,true);assert.equal(h.timers.size,0);
    h.show('g1','f3');h.hide();
    assert.equal(h.timers.size,0);assert.equal('hidden' in h.nodes.get('hintArrowSvg').attrs,true);
  });
}
