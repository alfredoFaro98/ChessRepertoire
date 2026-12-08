(function () {
  'use strict';
  const sidebar=document.getElementById('suiteSidebar');
  if(!sidebar) return;
  const toggle=document.getElementById('suiteNavToggle'), close=document.getElementById('suiteNavClose');
  const backdrop=document.getElementById('suiteNavBackdrop'), collapse=document.getElementById('suiteNavCollapse');
  const settings=document.getElementById('suiteSettingsOpen'), mobile=window.matchMedia('(max-width: 900px)');
  function setOpen(open, restoreFocus=false) {
    open=Boolean(open && mobile.matches);
    document.body.classList.toggle('suite-nav-open',open);
    toggle.setAttribute('aria-expanded',String(open));
    backdrop.hidden=!open;
    sidebar.inert=mobile.matches && !open;
    if(open) { sidebar.setAttribute('role','dialog');sidebar.setAttribute('aria-modal','true');sidebar.querySelector('a').focus(); }
    else {sidebar.removeAttribute('role');sidebar.removeAttribute('aria-modal');if(restoreFocus && mobile.matches)toggle.focus();}
  }
  function updateCollapse() {
    const compact=document.documentElement.classList.contains('nav-collapsed');
    const label=compact?'Espandi menu laterale':'Riduci menu laterale';
    collapse.setAttribute('aria-label',label);collapse.title=label;
    collapse.querySelector('use').setAttribute('href',compact?'#icon-arrow-right':'#icon-arrow-left');
  }
  toggle.addEventListener('click',()=>setOpen(!document.body.classList.contains('suite-nav-open')));
  close.addEventListener('click',()=>setOpen(false,true));backdrop.addEventListener('click',()=>setOpen(false,true));
  sidebar.querySelectorAll('a').forEach(link=>link.addEventListener('click',()=>setOpen(false)));
  collapse.addEventListener('click',()=>{
    const compact=document.documentElement.classList.toggle('nav-collapsed');
    try {localStorage.setItem('chessSidebarCollapsed',compact?'1':'0');} catch(_) {}
    updateCollapse();window.dispatchEvent(new Event('resize'));
  });
  settings.addEventListener('click',()=>setOpen(false));
  document.addEventListener('keydown',event=>{
    if(!document.body.classList.contains('suite-nav-open'))return;
    if(event.key==='Escape'){event.preventDefault();setOpen(false,true);}
    if(event.key==='Tab') {
      const focusable=Array.from(sidebar.querySelectorAll('a,button')).filter(el=>el.getClientRects().length);
      const first=focusable[0],last=focusable.at(-1);
      if(event.shiftKey && document.activeElement===first){event.preventDefault();last.focus();}
      else if(!event.shiftKey && document.activeElement===last){event.preventDefault();first.focus();}
    }
  });
  mobile.addEventListener('change',()=>setOpen(false));
  setOpen(false);updateCollapse();
})();
