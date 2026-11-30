const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/opening_list.html'),'utf8');
const source=template.slice(template.indexOf("document.querySelectorAll('.card-star-btn, .row-star-btn')"),template.lastIndexOf('</script>'));
function harness(fetchResponse){
  let handler,sorts=0;
  const requests=[],classes=new Set(),card={dataset:{id:'17',preferito:'false'}},status={hidden:true};
  const btn={disabled:false,attrs:{},closest:()=>card,addEventListener:(name,fn)=>{handler=fn;},
    classList:{toggle:(name,on)=>{if(on) classes.add(name);else classes.delete(name);}},setAttribute:(name,value)=>{btn.attrs[name]=value;}};
  vm.runInNewContext(source,{document:{querySelectorAll:()=>[btn],getElementById:()=>status},
    getCsrfToken:()=>'csrf-token',sortCards:()=>{sorts++;},fetch:async(url,settings)=>{requests.push({url,settings});return fetchResponse();}});
  return {btn,card,status,classes,requests,get sorts(){return sorts;},click:()=>handler.call(btn,{stopPropagation(){}})};
}
test('a saved favorite fills the star and can be removed again',async()=>{
  let favorite=false;
  const h=harness(async()=>({ok:true,json:async()=>({preferito:favorite=!favorite})}));
  await h.click();
  assert.equal(h.card.dataset.preferito,'true');assert.equal(h.classes.has('active'),true);
  assert.equal(h.btn.attrs['aria-pressed'],'true');assert.equal(h.btn.title,'Rimuovi dai preferiti');
  assert.equal(h.requests[0].url,'/opening/17/favorite/');assert.equal(h.requests[0].settings.headers['X-CSRFToken'],'csrf-token');
  assert.equal(h.requests[0].settings.method,'POST');assert.equal(h.sorts,1);
  await h.click();
  assert.equal(h.card.dataset.preferito,'false');assert.equal(h.classes.has('active'),false);
  assert.equal(h.btn.attrs['aria-pressed'],'false');assert.equal(h.btn.disabled,false);
});
test('failed saves keep the old favorite state and allow retry',async()=>{
  for(const response of [()=>({ok:false}),()=>{throw new Error('offline');},()=>({ok:true,json:async()=>({})})]){
    const h=harness(response);await h.click();
    assert.equal(h.card.dataset.preferito,'false');assert.equal(h.classes.has('active'),false);
    assert.equal(h.status.hidden,false);assert.match(h.status.textContent,/Riprova/);
    assert.equal(h.sorts,0);assert.equal(h.btn.disabled,false);
  }
});
test('repeated clicks while saving send only one request',async()=>{
  let resolve;
  const h=harness(()=>new Promise(done=>{resolve=done;}));
  const pending=h.click();assert.equal(h.btn.disabled,true);
  await h.click();assert.equal(h.requests.length,1);
  resolve({ok:true,json:async()=>({preferito:true})});await pending;
  assert.equal(h.btn.disabled,false);assert.equal(h.sorts,1);
});
