(function(){
  'use strict';
  const data=JSON.parse(document.getElementById('tactics-activity-data').textContent),svg=document.getElementById('tacticsActivity');
  const ns='http://www.w3.org/2000/svg',points=data.points;
  function node(tag,attrs,text){const el=document.createElementNS(ns,tag);for(const [k,v]of Object.entries(attrs))el.setAttribute(k,v);if(text!==undefined)el.textContent=text;return el;}
  const maximum=Math.max(4,...points.map(p=>p.total)),step=Math.max(1,Math.ceil(maximum/4)),top=step*4;
  const x=i=>48+i*704/(points.length-1),y=value=>174-value*146/top;
  for(let i=0;i<=4;i++){const value=i*step;svg.append(node('path',{d:`M 48 ${y(value)} H 752`,stroke:'var(--border)','stroke-dasharray':'3 5'}),node('text',{x:36,y:y(value)+4,'text-anchor':'end'},value));}
  for(const [key,color]of [['total','var(--text-muted)'],['errors','var(--danger)'],['correct','var(--accent)']]){
    svg.append(node('path',{d:points.map((p,i)=>(i?'L':'M')+x(i)+' '+y(p[key])).join(' '),fill:'none',stroke:color,'stroke-width':key==='total'?2:2.5,'stroke-linecap':'round','stroke-linejoin':'round',...(key==='total'?{'stroke-dasharray':'5 5'}:{})}));
  }
  points.forEach((p,i)=>{const dot=node('circle',{cx:x(i),cy:y(p.total),r:p.total?4:2,fill:'var(--text-muted)',tabindex:0});dot.append(node('title',{},`${p.label}: ${p.total} esercizi · ${p.correct} corretti · ${p.errors} da rivedere`));svg.append(dot);});
  [0,Math.floor(points.length/2),points.length-1].forEach(i=>svg.append(node('text',{x:x(i),y:202,'text-anchor':i===0?'start':i===points.length-1?'end':'middle'},points[i].label)));
})();
