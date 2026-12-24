import {test,expect,vi} from 'vitest';
const wait=f=>vi.waitFor(()=>expect(f()).toBeTruthy(),{timeout:15000,interval:150});
const button=t=>[...document.querySelectorAll('button')].find(b=>b.textContent===t);
const pause=ms=>new Promise(r=>setTimeout(r,ms));
test("MARS NAV - CTX reference through FastAPI and three.js",async()=>{
 document.body.innerHTML='<div id="root"></div>';
 await import('../../src/v9.jsx');
 await wait(()=>button('Caso CTX de referencia')?.disabled===false);
 button('Caso CTX de referencia').click();
 await wait(()=>button('Calcular 3 alternativas')?.disabled===false);
 button('Calcular 3 alternativas').click();
 await wait(()=>document.querySelectorAll('.route-card').length===3);
 await pause(900);
 button('TERRENO 3D').click();
 await wait(()=>document.querySelector('.v8-canvas canvas'));
 await pause(1400);
 const canvas=document.querySelector('.v8-canvas canvas');
 expect(canvas.getContext('webgl2')).toBeTruthy();
 button('MAPA 2D').click();
 await wait(()=>!document.querySelector('.v8-canvas canvas'));
 for(const [key,btn] of [['mission','Misión · soles 13–2072'],['hawk','Hawksbill Gap · soles 537–542']]){
   button('Restablecer').click();await wait(()=>button(btn));
   button(btn).click();
   await wait(()=>button('Calcular 3 alternativas')?.disabled===false);
   button('Calcular 3 alternativas').click();
   await wait(()=>document.querySelectorAll('.route-card').length===3);
   await pause(600);
   expect(document.querySelector('.map-legend').textContent).toContain('JPL');
   expect(document.querySelector('.jpl-contrast').textContent).toContain(key==='mission'?'11.95 % · 655.95 m':'100.00 % · 26.55 m');
   if(key==='mission'){
    button('TERRENO 3D').click();await wait(()=>document.querySelector('.v8-canvas canvas'));await pause(1200);
    button('MAPA 2D').click();await wait(()=>!document.querySelector('.v8-canvas canvas'));
   }
 }
 const old=HTMLCanvasElement.prototype.getContext;
 HTMLCanvasElement.prototype.getContext=function(type,...rest){return type==='webgl2'?null:old.call(this,type,...rest)};
 button('TERRENO 3D').click();
 await wait(()=>document.querySelector('.webgl-notice'));
 HTMLCanvasElement.prototype.getContext=old;
 expect(document.querySelectorAll('.route-card').length).toBe(3);
 expect(document.querySelector('.v7-map').style.visibility).toBe('visible');
});
