<script>
/* ---------- iPad / Touch / Tastatur / Maus (iPad-Ausgabe) ---------- */
(()=>{
const IPAD=/iPad/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
const STANDALONE=matchMedia('(display-mode: standalone),(display-mode: fullscreen)').matches||navigator.standalone===true;
document.documentElement.classList.toggle('standalone',STANDALONE);

/* Vollbild: WebKit-Präfixe nachrüsten */
const de=document.documentElement;
if(!de.requestFullscreen&&de.webkitRequestFullscreen){
  Element.prototype.requestFullscreen=function(){try{const r=this.webkitRequestFullscreen();return r&&r.then?r:Promise.resolve();}catch(e){return Promise.reject(e);}};
  Document.prototype.exitFullscreen=function(){try{this.webkitExitFullscreen();}catch(e){}return Promise.resolve();};
  Object.defineProperty(Document.prototype,'fullscreenElement',{get(){return this.webkitFullscreenElement||null;}});
}
if(STANDALONE) $('#zfs').style.display='none'; // Home-Bildschirm-App ist schon Vollbild

/* ===== Touch: 1 Finger verschieben, 2 Finger zoomen, Doppeltipp, langes Drücken ===== */
const P=new Map(); let pinch=null, lpT=0, lastTap=null, synth=false, lastTouch=0, ctxLock=false;
const pt=e=>({x:e.clientX,y:e.clientY});
function abortDrag(e){ if(!drag) return; try{onUp(e);}catch(err){drag=null;} marq.hidden=true; vp.classList.remove('panning'); }
function ctxAt(target,x,y){
  showCtx({clientX:x,clientY:y},target); ctxLock=true; ctx.style.pointerEvents='none'; // Finger hebt sich nicht auf einen Menüpunkt
}
addEventListener('pointerup',()=>{ if(ctxLock){ctxLock=false; setTimeout(()=>ctx.style.pointerEvents='',60);} },true);

addEventListener('pointerdown',e=>{
  if(e.pointerType!=='touch') return;
  lastTouch=Date.now();
  P.set(e.pointerId,{s:pt(e),c:pt(e),t:Date.now(),e});
  if(P.size===2&&e.target.closest('#vp')){
    clearTimeout(lpT); const [a,b]=[...P.values()];
    abortDrag(a.e);
    if(typeof chainId!=='undefined'&&chainId&&!e.target.closest('.cadd')) {}
    pinch={d:Math.hypot(a.c.x-b.c.x,a.c.y-b.c.y)||1,m:{x:(a.c.x+b.c.x)/2,y:(a.c.y+b.c.y)/2},v:{...S.view},moved:false,t:Date.now()};
    e.stopPropagation(); e.preventDefault(); return;
  }
  if(P.size>2){e.stopPropagation();return;}
  if(!e.target.closest('#vp')) return;
  if(e.target.closest('[contenteditable=plaintext-only],[contenteditable=true],.fname:not([readonly])')) return;
  const onItem=e.target.closest('[data-id]'), special=e.target.closest('.cadd,.lp,.ch,.rsz,.chk,.att');
  // langes Drücken → Menü (wie Rechtsklick)
  clearTimeout(lpT);
  if(!special&&(tool==='select'||tool==='hand')){
    const tg=e.target, sx=e.clientX, sy=e.clientY;
    lpT=setTimeout(()=>{
      const q=P.get(e.pointerId); if(!q||pinch||Math.hypot(q.c.x-sx,q.c.y-sy)>10) return;
      if(onItem&&itemEls.get(onItem.dataset.id)){
        const r=itemEls.get(onItem.dataset.id).getBoundingClientRect();
        ctxAt(tg,Math.max(8,r.left),r.bottom+14);
        const h=ctx.offsetHeight; // Menü unter oder über die Notiz, nie darüber legen
        if(r.bottom+14+h<=innerHeight-8) ctx.style.top=(r.bottom+14)+'px';
        else if(r.top-14-h>=8) ctx.style.top=(r.top-14-h)+'px';
        else { const w=ctx.offsetWidth, g=70, x=r.right+g+w<=innerWidth-8?r.right+g:Math.max(8,r.left-g-w); /* neben den + */ ctx.style.left=x+'px'; }
      } else { abortDrag(q.e); ctxAt(tg,sx+6,sy+6); }
    },560);
  }
  // leere Fläche mit dem Finger → verschieben statt Auswahlrahmen
  if(tool==='select'&&!onItem&&!special&&!spaceDown){
    e.stopPropagation(); e.preventDefault(); cancelAnimationFrame(anim);
    document.activeElement&&document.activeElement.blur&&document.activeElement.blur();
    if(drag) return; startPan(e);
  }
},true);

addEventListener('pointermove',e=>{
  if(e.pointerType!=='touch') return;
  const q=P.get(e.pointerId); if(!q) return; q.c=pt(e); q.e=e;
  if(pinch&&P.size>=2){
    e.stopImmediatePropagation();
    const [a,b]=[...P.values()], d=Math.hypot(a.c.x-b.c.x,a.c.y-b.c.y)||1, m={x:(a.c.x+b.c.x)/2,y:(a.c.y+b.c.y)/2};
    const v0=pinch.v, nz=Math.min(3,Math.max(.25,v0.z*d/pinch.d));
    const wx=(pinch.m.x-v0.x)/v0.z, wy=(pinch.m.y-v0.y)/v0.z;
    S.view.z=nz; S.view.x=m.x-wx*nz; S.view.y=m.y-wy*nz;
    if(Math.abs(d-pinch.d)>8||Math.hypot(m.x-pinch.m.x,m.y-pinch.m.y)>8) pinch.moved=true;
    applyView();
  } else if(pinch) e.stopImmediatePropagation();
},true);

function touchEnd(e){
  if(e.pointerType!=='touch') return;
  const q=P.get(e.pointerId); P.delete(e.pointerId); clearTimeout(lpT);
  if(pinch){
    e.stopImmediatePropagation();
    if(!P.size){ // 2-Finger-Tipp = Rückgängig
      if(!pinch.moved&&Date.now()-pinch.t<300&&e.type==='pointerup'){undo();toast('⟦Undo¦Rückgängig⟧');}
      pinch=null;
    }
    return;
  }
  if(!q||e.type!=='pointerup') return;
  // Doppeltipp erkennen (iPad schickt kein zuverlässiges dblclick)
  const tap=Date.now()-q.t<320&&Math.hypot(q.c.x-q.s.x,q.c.y-q.s.y)<10;
  if(!tap){lastTap=null;return;}
  const now=Date.now();
  if(lastTap&&now-lastTap.t<360&&Math.hypot(q.c.x-lastTap.x,q.c.y-lastTap.y)<30){
    lastTap=null;
    const el=document.elementFromPoint(q.c.x,q.c.y);
    if(el&&el.closest('#vp')&&!el.closest('[contenteditable=plaintext-only],[contenteditable=true]')){
      synth=true; el.dispatchEvent(new MouseEvent('dblclick',{bubbles:true,cancelable:true,clientX:q.c.x,clientY:q.c.y})); synth=false;
    }
  } else lastTap={t:now,x:q.c.x,y:q.c.y};
}
addEventListener('pointerup',touchEnd,true); addEventListener('pointercancel',touchEnd,true);
// echtes dblclick nach Touch unterdrücken (sonst doppelt)
addEventListener('dblclick',e=>{if(!synth&&Date.now()-lastTouch<900){e.stopPropagation();e.preventDefault();}},true);
// Safari-Gesten (Zoom der ganzen Seite) abschalten; Trackpad-Pinch zoomt das Board
let gz=1;
addEventListener('gesturestart',e=>{e.preventDefault();gz=1;},{passive:false});
addEventListener('gesturechange',e=>{e.preventDefault(); if(P.size) return; const f=e.scale/gz; gz=e.scale; zoomAt(e.clientX||innerWidth/2,e.clientY||innerHeight/2,f);},{passive:false});
addEventListener('gestureend',e=>e.preventDefault(),{passive:false});

/* Trackpad am iPad: zwei Finger wischen = verschieben, Pinch/Strg = zoomen; Mausrad = zoomen */
if(IPAD) addEventListener('wheel',e=>{
  if(!e.target.closest||!e.target.closest('#vp')) return;
  const mouseWheel=e.deltaMode!==0||(e.deltaX===0&&Number.isInteger(e.deltaY)&&Math.abs(e.deltaY)>=50);
  if(e.ctrlKey||mouseWheel) return; // normales Verhalten: zoomen
  e.preventDefault(); e.stopPropagation(); cancelAnimationFrame(anim);
  S.view.x-=e.deltaX; S.view.y-=e.deltaY; applyView();
},{capture:true,passive:false});

/* ===== Sichern als .nx in einen Ordner deiner Wahl (Dateien-App / iCloud Drive) ===== */
const FILES=!window.showDirectoryPicker&&!NATIVE;
if(!FILES) return;
const LS='nexus-filesave';
const lastSave=()=>{try{return +localStorage.getItem(LS)||0}catch(e){return 0}};
const markSaved=()=>{try{localStorage.setItem(LS,String(Date.now()))}catch(e){} dirty=false; updBtn();};
let dirty=false;
const _save=save; save=function(){_save.apply(this,arguments); dirty=true; updBtn(); try{window.nxOnSave&&window.nxOnSave();}catch(e){}};
async function saveToFolder(){
  if(NX.mode==='none') await NX.saveAs(); else await NX.flush(true);
  markSaved();
}
const _rs=renderSettings;
renderSettings=function(){
  _rs.apply(this,arguments);
  const t=lastSave();
  $('#sFsInfo').textContent='⟦Runs automatically in the app. With 💾 you save everything as a .nx file in a folder of your choice (Files app, iCloud Drive).¦Läuft automatisch in der App. Mit 💾 sicherst du alles als .nx-Datei in einen Ordner deiner Wahl (Dateien-App, iCloud Drive).⟧ '
    +(t?'⟦Last saved:¦Zuletzt gesichert:⟧ '+new Date(t).toLocaleString(LOC,{dateStyle:'short',timeStyle:'short'}):'⟦Never saved yet.¦Noch nie gesichert.⟧');
  $('#sFsPick').textContent='⟦Save as .nx¦Als .nx sichern⟧'; $('#sFsLoad').textContent='⟦Open .nx¦.nx öffnen⟧';
};
fsPick=async()=>saveToFolder();
fsLoad=async()=>NX.open();
$('#zfs').insertAdjacentHTML('afterend','<button class="ib" id="zsave" title="⟦Save as .nx file (⌘S)¦Als .nx-Datei sichern (⌘S)⟧"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 3h11l3 3v13a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2z"/><path d="M7 3v5h8V3M7 21v-7h10v7"/></svg><i></i></button>');
const zb=$('#zsave'); zb.onclick=saveToFolder;
function updBtn(){zb.classList.toggle('dirty',dirty);}
addEventListener('keydown',e=>{
  if((e.metaKey||e.ctrlKey)&&!e.shiftKey&&e.key.toLowerCase()==='s'){e.preventDefault();e.stopImmediatePropagation();saveToFolder();}
},true);
setTimeout(()=>{
  const has=S.pages.some(p=>(p.items||[]).length); if(!has) return;
  const t=lastSave(), days=(Date.now()-t)/864e5;
  if(!t) toast('⟦Tip: use 💾 at the bottom left to save a .nx file in a folder of your choice¦Tipp: Mit 💾 unten links als .nx-Datei in einen Ordner deiner Wahl sichern⟧');
  else if(days>3) toast('⟦Last saved¦Letzte Sicherung vor⟧ '+Math.floor(days)+' ⟦days ago – tap 💾¦Tagen – 💾 tippen⟧');
},5000);
try{navigator.storage?.persist?.();}catch(e){}
if('serviceWorker' in navigator&&location.protocol==='https:') navigator.serviceWorker.register('sw.js').catch(()=>{});
})();
</script>
