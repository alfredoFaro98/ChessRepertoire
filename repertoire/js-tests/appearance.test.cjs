const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/appearance.js'),'utf8');
function node() {
  const styles=new Map(),attrs=new Map(),classes=new Set();
  return {styles,attrs,classes,style:{setProperty:(name,value)=>styles.set(name,value),removeProperty:name=>styles.delete(name)},
    setAttribute:(name,value)=>attrs.set(name,value),removeAttribute:name=>attrs.delete(name),classList:{toggle(name,on){on?classes.add(name):classes.delete(name);}}};
}
function boot(values={},blocked=false) {
  const storage=new Map(Object.entries(values)),root=node(),events={},dispatches=[];
  const access={blocked};
  const localStorage={getItem(key){if(access.blocked)throw Error('disabled');return storage.get(key) || null;},
    setItem(key,value){if(access.blocked)throw Error('disabled');storage.set(key,value);},removeItem(key){if(access.blocked)throw Error('disabled');storage.delete(key);}};
  const window={localStorage,addEventListener:(name,fn)=>events[name]=fn,dispatchEvent:event=>dispatches.push(event)};
  const document={documentElement:root,body:null,readyState:'loading',addEventListener(){}};
  vm.runInNewContext(source,{window,document,CustomEvent:class{constructor(type,options){this.type=type;this.detail=options.detail;}}});
  return {api:window.ChessAppearance,root,storage,events,access,dispatches};
}
test('appearance boots before the body, preserves the old light preference and handles unavailable storage',()=>{
  const light=boot({darkMode:'0'});
  assert.equal(light.api.get().theme,'light');assert.equal(light.root.classes.has('dark'),false);
  assert.equal(light.root.styles.get('--line-light'),'#eeeed2');
  const blocked=boot({},true);assert.equal(blocked.api.get().theme,'dark');assert.equal(blocked.root.classes.has('dark'),true);
  assert.equal(boot({chessTrainerAppearance:'not json'}).api.get().board,'green');
});
test('only known choices are accepted and callers cannot mutate the saved preference through get()',()=>{
  const {api}=boot();
  const valid=api.normalize({theme:'light',board:'wood',pieces:'merida',background:'warm',unknown:true});
  assert.equal(valid.board,'wood');assert.equal(valid.version,1);assert.equal('unknown' in valid,false);
  const invalid=api.normalize({theme:'evil',board:'url(https://example.test)',pieces:'../../x',background:'none'});
  assert.equal(invalid.board,'green');assert.equal(invalid.pieces,'classic');
  const copy=api.get();copy.board='wood';assert.equal(api.get().board,'green');
  assert.equal(api.pieceUrl('../file','merida'),'');
});
test('draft previews are isolated, including theme, textures and background',()=>{
  const h=boot(),preview=node();
  h.api.applyToPreview(preview,{theme:'light',board:'ice',pieces:'chessnut',background:'slate'});
  assert.equal(preview.styles.get('--line-light'),'#dce8ed');
  assert.match(preview.styles.get('--appearance-dark-image'),/ice-dark\.svg/);
  assert.equal(preview.styles.get('--settings-preview-bg'),'#e9edf1');
  assert.equal(h.api.get().board,'green');assert.equal(h.root.classes.has('dark'),true);
  assert.equal(h.storage.size,0);
});
test('Save applies all choices atomically and persists them across a fresh page',()=>{
  const h=boot();
  assert.equal(h.api.save({theme:'light',board:'wood',pieces:'merida',background:'warm'}),true);
  assert.equal(h.root.classes.has('dark'),false);assert.equal(h.root.styles.get('--bg'),'#f1ece5');
  assert.equal(h.root.attrs.get('data-piece-theme'),'merida');assert.equal(h.storage.get('darkMode'),'0');
  assert.match(h.api.pieceUrl('bN'),/pieces\/merida\/bN\.svg$/);
  assert.equal(boot(Object.fromEntries(h.storage)).api.get().board,'wood');
  assert.equal(h.dispatches[0].type,'chess:appearance-changed');
  h.api.save(h.api.defaults);assert.equal(h.root.styles.has('--bg'),false);
});
test('storage failures leave the active settings unchanged and changes in another tab apply',()=>{
  const h=boot();h.access.blocked=true;
  assert.equal(h.api.save({theme:'light',board:'blue'}),false);assert.equal(h.api.get().theme,'dark');
  assert.equal(h.root.attrs.get('data-board-theme'),'green');assert.equal(h.dispatches.length,0);
  h.access.blocked=false;
  h.storage.set('chessTrainerAppearance',JSON.stringify({theme:'light',board:'blue',pieces:'chessnut',background:'slate'}));
  h.events.storage({key:'chessTrainerAppearance'});
  assert.equal(h.api.get().pieces,'chessnut');assert.equal(h.root.styles.get('--line-dark'),'#7896ab');
});
test('every advertised piece and texture is a bundled local asset',()=>{
  const {api}=boot();
  for(const set of api.catalog.pieces)for(const color of ['w','b'])for(const piece of 'KQRBNP') {
    const url=api.pieceUrl(color+piece,set.id);
    assert.ok(fs.existsSync(path.join(__dirname,'../static',url.replace('/static/',''))),url);
  }
  for(const board of api.catalog.boards)for(const side of ['lightImage','darkImage'])if(board[side]) {
    assert.ok(fs.existsSync(path.join(__dirname,'../static',board[side].replace('/static/',''))));
  }
});
test('the light palette uses the key shared by the suite and follows Save, reset and other tabs',()=>{
  const h=boot({'suite-palette':'prugna'});
  assert.equal(h.api.get().palette,'prugna');assert.equal(h.root.attrs.get('data-palette'),'prugna');
  h.api.save({...h.api.get(),palette:'sabbia',theme:'light'});
  assert.equal(h.storage.get('suite-palette'),'sabbia');assert.equal(h.root.attrs.get('data-palette'),'sabbia');
  h.storage.set('suite-palette','ardesia');h.events.storage({key:'suite-palette'});assert.equal(h.api.get().palette,'ardesia');
  h.api.save(h.api.defaults);assert.equal(h.storage.has('suite-palette'),false);assert.equal(h.root.attrs.has('data-palette'),false);
  assert.equal(boot({'suite-palette':'"><script>'}).api.get().palette,'bosco');
});
