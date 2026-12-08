const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/opening-groups.js'),'utf8');

function harness(grouped=true) {
  function button(key) {
    const classes=new Set();
    return {dataset:{sort:key},attrs:{},classes,disabled:false,listeners:{},classList:{toggle(name,on){on?classes.add(name):classes.delete(name);}},
      setAttribute(name,value){this.attrs[name]=value;},addEventListener(name,fn){this.listeners[name]=fn;}};
  }
  const buttons=['study','numero','mosse','completamenti'].map(button),ascending=button(),descending=button();
  const row=(id,index,moves,completions)=>({id,dataset:{numero:String(id),originalIndex:String(index),mosse:String(moves),completamenti:String(completions)}});
  const base=row(101,0,9,0),first=row(9,1,18,3),second=row(3,2,18,3),extra=row(104,0,12,4),extraContinuation=row(105,1,21,0);
  function group(rows,open) {
    return {rows,open,querySelectorAll:()=>rows.slice(),appendChild(row){const index=rows.indexOf(row);if(index<0)throw Error('Row moved between families');rows.splice(index,1);rows.push(row);}};
  }
  const groups=[group([second,base,first],true),group([extraContinuation,extra],false)];
  const controls={querySelectorAll:()=>buttons};
  const list={dataset:{grouped:String(grouped)},querySelectorAll:()=>groups,appendChild(){throw Error('Flattened grouped rows');}};
  const nodes={lineList:list,sortControls:controls,dirAsc:ascending,dirDesc:descending};
  vm.runInNewContext(source,{document:{getElementById:id=>nodes[id]}});
  return {groups,buttons,ascending,descending,click:key=>buttons.find(button=>button.dataset.sort===key).listeners.click(),
    order:()=>groups.map(group=>group.rows.map(row=>row.id))};
}
test('the study path puts base lines before continuations and keeps families separate',()=>{
  const h=harness();
  assert.deepEqual(h.order(),[[101,9,3],[104,105]]);
  assert.equal(h.ascending.disabled,true);assert.equal(h.descending.disabled,true);
  assert.equal(h.buttons[0].attrs['aria-pressed'],'true');
});
test('numeric sorting remains within each family, preserves open groups and has stable ties',()=>{
  const h=harness();h.click('completamenti');h.descending.listeners.click();
  assert.deepEqual(h.order(),[[9,3,101],[104,105]]);
  assert.equal(h.groups[0].open,true);assert.equal(h.groups[1].open,false);
  h.click('mosse');
  assert.deepEqual(h.order(),[[9,3,101],[105,104]]);
  h.click('numero');h.ascending.listeners.click();
  assert.deepEqual(h.order(),[[3,9,101],[104,105]]);
});
test('returning to Percorso restores the backend order even after descending sorts',()=>{
  const h=harness();h.click('numero');h.descending.listeners.click();
  h.click('study');
  assert.deepEqual(h.order(),[[101,9,3],[104,105]]);
  assert.equal(h.ascending.attrs['aria-pressed'],'true');assert.equal(h.descending.disabled,true);
  h.descending.listeners.click();assert.deepEqual(h.order(),[[101,9,3],[104,105]]);
});
test('ordinary opening lists keep their existing sorter without grouped event handlers',()=>{
  const h=harness(false);
  assert.equal(h.buttons[0].listeners.click,undefined);
  assert.deepEqual(h.order(),[[3,101,9],[105,104]]);
  assert.doesNotThrow(()=>vm.runInNewContext(source,{document:{getElementById:()=>null}}));
});
