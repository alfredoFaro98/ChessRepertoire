const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/settings-modal.js'),'utf8');
const copy=value=>JSON.parse(JSON.stringify(value));

function harness({absent=false,saveError=false,initial={}}={}) {
  let document;
  class Element {
    constructor(tag='div'){this.tag=tag;this.children=[];this.listeners={};this.attrs={};this.dataset={};this.style={};this.open=false;this.hidden=false;this.isConnected=true;this.visible=true;this.textContent='';}
    append(...children){this.children.push(...children);}
    appendChild(child){this.append(child);return child;}
    setAttribute(key,value){this.attrs[key]=String(value);}
    addEventListener(type,fn){(this.listeners[type] ||= []).push(fn);}
    fire(type,event={}){for(const fn of this.listeners[type] || [])fn(event);}
    querySelectorAll(selector){
      const matches=node=>selector==='[data-settings-tab]'?'settingsTab' in node.dataset:
        selector==='[data-settings-panel]'?'settingsPanel' in node.dataset:
        selector==='[data-settings-preset]'?'settingsPreset' in node.dataset:
        selector==='img[data-piece]'?node.tag==='img' && 'piece' in node.dataset:false;
      const results=[];function visit(node){for(const child of node.children){if(matches(child))results.push(child);visit(child);}}visit(this);return results;
    }
    showModal(){this.open=true;this.showCalls=(this.showCalls || 0)+1;}
    close(){this.open=false;this.fire('close');}
    focus(options){document.activeElement=this;this.focusOptions=options;}
    getClientRects(){return this.visible?[{}]:[];}
    getBoundingClientRect(){return {left:100,right:900,top:100,bottom:700};}
  }
  const ids=new Map(['settingsDialog','suiteSettingsOpen','suiteNavToggle','suiteSidebar','settingsPreview','settingsPreviewBoard','settingsStatus','settingsPreviewCaption','settingsBoards','settingsPieces','settingsThemes','settingsBackgrounds','settingsPalettes','settingsPresets','settingsClose','settingsReset','settingsSave'].map(id=>[id,new Element()]));
  const dialog=ids.get('settingsDialog'),trigger=ids.get('suiteSettingsOpen'),tabs=[],panels=[];
  dialog.append(...Array.from(ids.values()).filter(node=>node!==dialog && node!==trigger));
  ids.get('settingsPreview').append(ids.get('settingsPreviewBoard'));
  for(const name of ['board','pieces','background','presets']) {
    const tab=new Element('button'),panel=new Element();tab.dataset.settingsTab=name;panel.dataset.settingsPanel=name;
    tabs.push(tab);panels.push(panel);dialog.append(tab,panel);
  }
  const defaults={version:1,theme:'dark',board:'green',pieces:'classic',background:'default',palette:'bosco'};
  let saved={...defaults,...initial};const saves=[],previews=[];
  const appearance={defaults,get:()=>copy(saved),normalize:value=>Object.fromEntries(Object.keys(defaults).map(key=>[key,value[key] || defaults[key]])),
    catalog:{boards:[{id:'green',name:'Verde',light:'#eeeed2',dark:'#769656'},{id:'wood',name:'Legno',light:'#e8c99e',dark:'#986b41',lightImage:'/wood-light.svg',darkImage:'/wood-dark.svg'}],
      pieces:[{id:'classic',name:'Classici'},{id:'merida',name:'Merida'}],backgrounds:[{id:'default',name:'Classico',color:'#171e1a',lightColor:'#f5f6f3'},{id:'slate',name:'Ardesia',color:'#222933',lightColor:'#e7edf3'}],
      palettes:[{id:'bosco',name:'Bosco',colors:['#1F352C','#3F6F5B']},{id:'prugna',name:'Prugna',colors:['#DCD5E0','#5C3F66']}],
      presets:[{id:'wooden',name:'Tradizionale',description:'Legno e Merida',board:'wood',pieces:'merida',background:'slate',theme:'light'}]},
    pieceUrl:(piece,set)=>`/pieces/${set}/${piece}.svg`,applyToPreview:(node,value)=>previews.push(copy(value)),
    save:value=>{saves.push(copy(value));if(saveError)return false;saved=copy(value);return true;},
  };
  const classes=new Set(['other-page-state']);
  document={getElementById:id=>absent?null:ids.get(id),createElement:tag=>new Element(tag),createElementNS:(_,tag)=>new Element(tag),activeElement:trigger,
    documentElement:{classList:{add:value=>classes.add(value),remove:value=>classes.delete(value)}}};
  vm.runInNewContext(source,{document,window:{ChessAppearance:appearance}});
  const button=(container,name)=>ids.get(container).children.find(item=>item.attrs['aria-label']===name || item.textContent===name);
  return {ids,dialog,trigger,tabs,panels,classes,document,appearance,saves,previews,button,saved:()=>copy(saved)};
}

test('settings start closed and generate a complete preview without applying or saving changes',()=>{
  const h=harness();assert.equal(h.dialog.open,false);assert.equal(h.saves.length,0);assert.equal(h.previews.length,0);
  assert.equal(h.ids.get('settingsPreviewBoard').children.length,64);
  assert.equal(h.ids.get('settingsPreviewBoard').querySelectorAll('img[data-piece]').length,32);
  assert.doesNotThrow(()=>harness({absent:true}));
  h.trigger.fire('click');h.trigger.fire('click');assert.equal(h.dialog.showCalls,1);
  assert.equal(h.classes.has('settings-modal-open'),true);assert.equal(h.trigger.attrs['aria-expanded'],'true');
});

test('board, piece, theme and preset changes are previewed locally; closing discards the draft',()=>{
  const h=harness();h.trigger.fire('click');h.button('settingsBoards','Legno').fire('click');
  h.tabs[1].fire('click');h.button('settingsPieces','Merida').fire('click');
  h.tabs[2].fire('click');h.button('settingsThemes','Chiaro').fire('click');
  assert.equal(h.previews.at(-1).board,'wood');assert.equal(h.previews.at(-1).theme,'light');
  assert.equal(h.saved().board,'green');assert.equal(h.saved().pieces,'classic');assert.equal(h.saves.length,0);
  assert.equal(h.ids.get('settingsPreviewBoard').querySelectorAll('img[data-piece]')[0].src,'/pieces/merida/bR.svg');
  h.ids.get('settingsClose').fire('click');h.trigger.fire('click');
  assert.equal(h.previews.at(-1).board,'green');assert.equal(h.previews.at(-1).theme,'dark');
  h.tabs[3].fire('click');h.ids.get('settingsPresets').children[0].fire('click');
  assert.equal(h.previews.at(-1).pieces,'merida');assert.equal(h.previews.at(-1).background,'slate');
  assert.equal(h.ids.get('settingsPresets').children[0].attrs['aria-pressed'],'true');
});

test('Save persists one draft and closes; resetting defaults requires Save too',()=>{
  const h=harness();h.trigger.fire('click');h.button('settingsBoards','Legno').fire('click');h.ids.get('settingsSave').fire('click');
  assert.equal(h.saved().board,'wood');assert.equal(h.saves.length,1);assert.equal(h.dialog.open,false);
  assert.equal(h.classes.has('settings-modal-open'),false);assert.equal(h.classes.has('other-page-state'),true);
  assert.equal(h.document.activeElement,h.trigger);assert.equal(h.trigger.focusOptions.preventScroll,true);
  h.trigger.fire('click');h.ids.get('settingsReset').fire('click');
  assert.equal(h.previews.at(-1).board,'green');assert.equal(h.saved().board,'wood');assert.equal(h.saves.length,1);
  h.ids.get('settingsSave').fire('click');assert.equal(h.saved().board,'green');assert.equal(h.saves.length,2);
});

test('storage failure keeps the draft open and gives a visible retry message',()=>{
  const h=harness({saveError:true});h.trigger.fire('click');h.button('settingsBoards','Legno').fire('click');h.ids.get('settingsSave').fire('click');
  assert.equal(h.dialog.open,true);assert.match(h.ids.get('settingsStatus').textContent,/Impossibile salvare/);
  assert.equal(h.saved().board,'green');h.button('settingsBoards','Verde').fire('click');assert.equal(h.ids.get('settingsStatus').textContent,'');
});

test('tabs support arrow/Home/End navigation while other dialog keys keep native behavior',()=>{
  const h=harness();h.trigger.fire('click');let prevented=false;
  h.tabs[0].fire('keydown',{key:'ArrowRight',preventDefault(){prevented=true;}});
  assert.equal(prevented,true);assert.equal(h.tabs[1].attrs['aria-selected'],'true');assert.equal(h.tabs[1].tabIndex,0);
  assert.equal(h.panels[0].hidden,true);assert.equal(h.panels[1].hidden,false);assert.equal(h.document.activeElement,h.tabs[1]);
  h.tabs[1].fire('keydown',{key:'End',preventDefault(){}});assert.equal(h.tabs[3].attrs['aria-selected'],'true');
  h.tabs[3].fire('keydown',{key:'ArrowRight',preventDefault(){}});assert.equal(h.tabs[0].attrs['aria-selected'],'true');
  h.tabs[0].fire('keydown',{key:'Home',preventDefault(){}});assert.equal(h.tabs[0].attrs['aria-selected'],'true');
  for(const key of ['Escape','Tab','ArrowLeft']){let stopped=false;h.dialog.fire('keydown',{key,stopPropagation(){stopped=true;},preventDefault(){assert.fail('native key cancelled');}});assert.equal(stopped,true);}
});

test('only backdrop clicks close, and hidden mobile openers restore focus to the navigation toggle',()=>{
  const h=harness();h.trigger.fire('click');h.trigger.visible=false;
  h.dialog.fire('click',{target:h.dialog,clientX:200,clientY:200});assert.equal(h.dialog.open,true);
  h.dialog.fire('click',{target:h.ids.get('settingsPreview'),clientX:5,clientY:5});assert.equal(h.dialog.open,true);
  h.dialog.fire('click',{target:h.dialog,clientX:5,clientY:5});assert.equal(h.dialog.open,false);
  assert.equal(h.document.activeElement,h.ids.get('suiteNavToggle'));assert.equal(h.trigger.attrs['aria-expanded'],'false');
  h.trigger.visible=true;h.trigger.focus();h.trigger.fire('click');h.dialog.close();assert.equal(h.document.activeElement,h.trigger);
});

test('a mobile drawer closed before the settings listener restores focus outside the inert sidebar',()=>{
  const h=harness();
  h.ids.get('suiteSidebar').inert=true;
  // Closing the drawer may move focus to body, while its hidden opener still has a layout box.
  h.document.activeElement=h.ids.get('settingsStatus');
  assert.equal(h.trigger.getClientRects().length,1);
  h.trigger.fire('click');h.dialog.close();
  assert.equal(h.document.activeElement,h.ids.get('suiteNavToggle'));
  h.ids.get('suiteSidebar').inert=false;
  h.document.activeElement=h.ids.get('settingsStatus');h.trigger.fire('click');h.dialog.close();
  assert.equal(h.document.activeElement,h.trigger);
});

test('a light palette is a draft too, shows the light theme and clears the page background',()=>{
  const h=harness({initial:{background:'slate'}});h.trigger.fire('click');
  const plum=h.ids.get('settingsPalettes').children[1];plum.fire('click');
  assert.equal(h.previews.at(-1).palette,'prugna');assert.equal(h.previews.at(-1).theme,'light');assert.equal(h.previews.at(-1).background,'default');
  assert.equal(plum.attrs['aria-pressed'],'true');assert.equal(h.saved().palette,'bosco');
  h.button('settingsThemes','Scuro').fire('click');assert.equal(plum.attrs['aria-pressed'],'false');
});
