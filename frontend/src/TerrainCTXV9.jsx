import {terrainGrid} from './terrainGrid.js';
import React,{useEffect,useRef,useState} from 'react';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const ROUTECOLOR={corta:'#36e5ed',equilibrada:'#4068ff',conservadora:'#ff4fc3'};
export default function TerrainCTXV9({routes,selected,visible,points,reference,onFallback}){
 const mount=useRef(null),engine=useRef(null);const [data,setData]=useState(null);const [exag,setExag]=useState(5),[mode,setMode]=useState('ortho');const [textureReady,setTextureReady]=useState(false);
 useEffect(()=>{let active=true;fetch('/maps/jezero_ctx_terrain_v9.json').then(x=>{if(!x.ok)throw Error('No se encontró la malla 3D V9');return x.json()}).then(j=>{if(active)setData(j)}).catch(e=>{if(active)onFallback(e.message)});return()=>{active=false}},[]);
 useEffect(()=>{if(!data||!mount.current)return;let root=mount.current;
  let renderer;
  try { renderer=new THREE.WebGLRenderer({antialias:true}); }
  catch { onFallback('WebGL 2 no está disponible. Se conserva el mapa 2D y la ruta calculada.');return; }
  const lost=event=>{event.preventDefault();onFallback('Se perdió el contexto WebGL. Se conserva el mapa 2D.')};
  renderer.domElement.addEventListener('webglcontextlost',lost);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.7));renderer.setClearColor('#091522');renderer.outputColorSpace=THREE.SRGBColorSpace;
  root.appendChild(renderer.domElement);renderer.domElement.style.cssText='display:block;width:100%;height:100%';
  const scene=new THREE.Scene();scene.background=new THREE.Color('#091522');scene.fog=new THREE.Fog('#091522',160000,310000);
  const camera=new THREE.PerspectiveCamera(48,1,20,500000);camera.position.set(72000,59000,85000);
  const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.maxPolarAngle=Math.PI*0.49;controls.minDistance=1200;controls.maxDistance=220000;
  controls.target.set(0,330,0);controls.update();scene.add(new THREE.HemisphereLight('#d5e5ff','#2e2520',2.0));const sun=new THREE.DirectionalLight('#ffe5bf',2.4);sun.position.set(-30000,42000,-25000);scene.add(sun);
  const N=data.rows,M=data.cols,W=data.sourceCols*data.pixelSizeX,H=data.sourceRows*data.pixelSizeY;
  const verts=new Float32Array(N*M*3),clrs=new Float32Array(N*M*3),uvs=new Float32Array(N*M*2),idx=[];
  const {rows,cols,elevation,x,south}=terrainGrid(data);
  const xyz=(r,c,offset=20,scale=5)=>new THREE.Vector3(x(c),(elevation(r,c)-data.minElevation)*scale+offset,south(r));
  for(let r=0;r<N;r++)for(let c=0;c<M;c++){let i=r*M+c,z=data.elevations[i],t=Math.max(0,Math.min(1,(z-data.minElevation)/(data.maxElevation-data.minElevation||1)));verts.set([x(cols[c]),z-data.minElevation,south(rows[r])],3*i);let col=new THREE.Color().setRGB(.19+.51*t,.23+.41*t,.22+.28*t);clrs.set(col.toArray(),3*i);uvs.set([(cols[c]+.5)/data.sourceCols,1-(rows[r]+.5)/data.sourceRows],2*i);if(r<N-1&&c<M-1){let d=i+M;idx.push(i,d,i+1,i+1,d,d+1)}}
  const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.BufferAttribute(verts,3));geometry.setAttribute('color',new THREE.BufferAttribute(clrs,3));geometry.setAttribute('uv',new THREE.BufferAttribute(uvs,2));geometry.setIndex(idx);geometry.computeVertexNormals();
  const material=new THREE.MeshStandardMaterial({vertexColors:true,side:THREE.DoubleSide,roughness:1});scene.add(new THREE.Mesh(geometry,material));
  const dynamic=new THREE.Group();scene.add(dynamic);
  const box=new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(W,5,H)),new THREE.LineBasicMaterial({color:'#516676',transparent:true,opacity:.6}));box.position.y=-5;scene.add(box);
  const onResize=()=>{let width=Math.max(1,root.clientWidth),height=Math.max(1,root.clientHeight);camera.aspect=width/height;camera.updateProjectionMatrix();renderer.setSize(width,height,false)};const observer=new ResizeObserver(onResize);observer.observe(root);onResize();
  let active=true;let texture=null;
  new THREE.TextureLoader().load('/maps/jezero_ctx_ortho_v9.png',tex=>{if(!active){tex.dispose();return;}texture=tex;texture.colorSpace=THREE.SRGBColorSpace;texture.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());if(engine.current)engine.current.texture=texture;setTextureReady(true);},undefined,err=>{if(active)console.warn('No fue posible cargar la ortoimagen CTX en 3D',err)});
  let raf;const loop=()=>{raf=requestAnimationFrame(loop);controls.update();renderer.render(scene,camera)};loop();engine.current={data,geometry,material,dynamic,xyz,texture,camera,controls,render:()=>renderer.render(scene,camera)};
  return()=>{active=false;cancelAnimationFrame(raf);observer.disconnect();controls.dispose();dynamic.traverse(o=>{o.geometry?.dispose();o.material?.dispose()});geometry.dispose();material.dispose();texture?.dispose();box.geometry.dispose();box.material.dispose();renderer.domElement.removeEventListener("webglcontextlost",lost);renderer.dispose();root.removeChild(renderer.domElement);engine.current=null};
 },[data]);
 useEffect(()=>{let e=engine.current;if(!e)return;let {geometry,data,material}=e;let arr=geometry.attributes.position.array;for(let i=0;i<data.elevations.length;i++)arr[i*3+1]=(data.elevations[i]-data.minElevation)*exag;geometry.attributes.position.needsUpdate=true;geometry.computeVertexNormals();geometry.computeBoundingSphere();material.map=mode==='ortho'?e.texture:null;material.vertexColors=mode!=='ortho'||!e.texture;material.needsUpdate=true;let colors=geometry.attributes.color.array;for(let i=0;i<data.riskClasses.length;i++){let risk=data.riskClasses[i];let color=mode==='risk'?new THREE.Color(({0:'#3d4c5c',1:'#288d69',2:'#efc65e',3:'#ef9758',4:'#bd4654'})[risk]):new THREE.Color().setRGB(.19+.51*Math.min(1,Math.max(0,(data.elevations[i]-data.minElevation)/(data.maxElevation-data.minElevation||1))),.25+.36*Math.min(1,Math.max(0,(data.elevations[i]-data.minElevation)/(data.maxElevation-data.minElevation||1))),.22+.23*Math.min(1,Math.max(0,(data.elevations[i]-data.minElevation)/(data.maxElevation-data.minElevation||1))));colors.set(color.toArray(),3*i)}geometry.attributes.color.needsUpdate=true;e.render()},[data,exag,mode,textureReady]);
 useEffect(()=>{let e=engine.current;if(!e)return;e.dynamic.traverse(o=>{o.geometry?.dispose();o.material?.dispose()});e.dynamic.clear();
  const bounds=new THREE.Box3();
  if(reference){
    const segments=[];
    for(const line of reference.lines){
      let last=null;
      for(const [x,y] of line){
        const pt=e.xyz(data.sourceRows-y-.5,x-.5,18,exag);
        if(last)segments.push(last,pt);
        last=pt;
      }
    }
    if(segments.length){
      const track=new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(segments),
        new THREE.LineBasicMaterial({color:'#ffbf45',depthTest:false,transparent:true}));
      track.renderOrder=5;e.dynamic.add(track);bounds.setFromPoints(segments);
    }
  }
  Object.entries(routes||{}).forEach(([name,r])=>{if(!visible[name]||!r.path?.length)return;const p=r.path;let line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(p.map(([row,col])=>e.xyz(row,col,24,exag))),new THREE.LineBasicMaterial({color:ROUTECOLOR[name],linewidth:2,depthTest:false,transparent:true,opacity:name===selected?1:.75}));bounds.union(new THREE.Box3().setFromObject(line));line.renderOrder=name===selected?4:3;e.dynamic.add(line)});
  const size=bounds.getSize(new THREE.Vector3()).length();
  const radius=size?Math.min(150,Math.max(12,size*.014)):160;
  points.forEach((p,i)=>{let s=new THREE.Mesh(new THREE.SphereGeometry(radius,12,12),new THREE.MeshBasicMaterial({color:i===0?'#ffb36b':i===points.length-1?'#ffffff':'#6ce6ce'}));s.position.copy(e.xyz(p.row,p.col,radius*.6+20,exag));e.dynamic.add(s)});
  e.fit=()=>{
    if(size>0){
      const center=bounds.getCenter(new THREE.Vector3());
      const range=Math.max(1400,size*1.68/Math.min(1,e.camera.aspect));
      e.controls.target.copy(center);
      e.camera.position.copy(center).addScaledVector(new THREE.Vector3(.32,.82,.52).normalize(),range);
    }else{
      e.controls.target.set(0,330,0);e.camera.position.set(72000,59000,85000);
    }
    e.controls.update();e.render();
  };
  if(e.fitted!==routes || e.shown!==reference || e.scale!==exag){
    e.fit();e.fitted=routes;e.shown=reference;e.scale=exag;
  }
  e.render()},[data,routes,selected,visible,points,exag,reference]);
 return <div className="v8-3d"><div className="v8-3d-controls"><b>CTX JEZERO REGIONAL · 3D</b><label>Relieve <select value={mode} onChange={e=>setMode(e.target.value)}><option value="ortho">Ortoimagen CTX</option><option value="terrain">Altimetría</option><option value="risk">Pendientes</option></select></label><label>Exageración vertical {exag}×<input type="range" min="1" max="12" value={exag} onChange={e=>setExag(+e.target.value)}/></label><button type="button" onClick={()=>engine.current?.fit?.()}>Encuadrar</button><small>Malla visual ≈560 m · rutas sobre DEM ≈100 m. Líneas superpuestas, sin validación operativa.</small></div><div className="v8-canvas" ref={mount}/></div>
}
