const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/tattica_allena.html'),'utf8');
const source=template.slice(template.indexOf('  function sizeBoard()'),template.indexOf("  window.addEventListener('resize', sizeBoard)"));

function resize(viewportWidth,viewportHeight,contentWidth) {
  const properties={},wrap={style:{},getBoundingClientRect:()=>({height:Math.floor((parseInt(wrap.style.width)-2)/8)*8+2})};
  const layout={clientWidth:contentWidth,style:{setProperty:(name,value)=>properties[name]=value}};
  let resized=0,marks=0;
  const context={window:{innerWidth:viewportWidth,innerHeight:viewportHeight},$:()=>wrap,
    document:{querySelector:()=>layout},getComputedStyle:()=>({getPropertyValue:name=>'20px'}),
    board:{resize:()=>resized++},restoreBoardMarks:()=>marks++};
  vm.runInNewContext(source,context);context.sizeBoard();
  return {properties,size:parseInt(wrap.style.width),resized,marks};
}

test('desktop board and panel keep a four-to-three ratio and use the rendered board height',()=>{
  const result=resize(1300,900,890);
  assert.equal(result.size,497);
  assert.equal(result.properties['--tactics-side-width'],'372.75px');
  assert.equal(result.properties['--tactics-board-height'],'490px');
  assert.equal(result.resized,1);assert.equal(result.marks,1);
});

test('short desktop windows fit the board and wide screens use the available width',()=>{
  assert.equal(resize(1600,520,1200).size,412);
  assert.equal(resize(2400,1400,2000).size,1131);
});

test('narrow content stacks even with the navigation expanded on desktop',()=>{
  assert.equal(resize(1100,800,600).size,600);
  assert.equal(resize(390,800,338).size,338);
  assert.equal(resize(900,600,800).size,640);
});
