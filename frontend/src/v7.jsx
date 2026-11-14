import React,{useEffect,useRef,useState} from 'react';
import{createRoot}from'react-dom/client';
import Map from 'ol/Map.js';import View from 'ol/View.js';import Projection from 'ol/proj/Projection.js';
import ImageLayer from 'ol/layer/Image.js';import Static from 'ol/source/ImageStatic.js';
import VectorLayer from 'ol/layer/Vector.js';import VectorSource from 'ol/source/Vector.js';
import Feature from 'ol/Feature.js';import Point from 'ol/geom/Point.js';import LineString from 'ol/geom/LineString.js';
import{Style,Stroke,Fill,Circle as CircleStyle}from'ol/style.js';
import'ol/ol.css';import './v7.css';
const API='http://127.0.0.1:8000';const COLORS={corta:'#36e5ed',equilibrada:'#4068ff',conservadora:'#ff4fc3'};
const NAMES={corta:'Corta',equilibrada:'Equilibrada',conservadora:'Conservadora'};
const toMap=(p,rows)=>[p.col+.5,rows-p.row-.5];
function App(){
 const mapEl=useRef(null),mapRef=useRef(null),sourceRef=useRef(null),riskRef=useRef(null),pointsRef=useRef([]);
 const [meta,setMeta]=useState(null),[points,setPoints]=useState([]),[routes,setRoutes]=useState(null),[selected,setSelected]=useState('equilibrada');
 const [tool,setTool]=useState('points'),[showRisk,setShowRisk]=useState(true),[opacity,setOpacity]=useState(38);
 const [speed,setSpeed]=useState(35),[stopTime,setStopTime]=useState(10),[loading,setLoading]=useState(false),[error,setError]=useState('');
 const [profile,setProfile]=useState(null),[visible,setVisible]=useState({corta:true,equilibrada:true,conservadora:true});
 const [cursor,setCursor]=useState(null);
 useEffect(()=>{let alive=true;let map;fetch(`${API}/v7/map/meta`).then(async r=>{if(!r.ok)throw Error(await r.text());return r.json()}).then(m=>{
  if(!alive)return;setMeta(m);const extent=[0,0,m.cols,m.rows],projection=new Projection({code:'MARS-V7-PIXEL',units:'pixels',extent});
  const base=new ImageLayer({source:new Static({url:m.base_image,imageExtent:extent,projection}),zIndex:1});
  riskRef.current=new ImageLayer({source:new Static({url:m.risk_image,imageExtent:extent,projection}),zIndex:2,opacity:.38});
  sourceRef.current=new VectorSource();map=new Map({target:mapEl.current,layers:[base,riskRef.current,new VectorLayer({source:sourceRef.current,zIndex:10})],
    view:new View({projection,center:[m.cols/2,m.rows/2],extent,zoom:1,showFullExtent:true})});
  map.getView().fit(extent,{size:map.getSize(),padding:[18,18,18,18]});mapRef.current=map;
  map.on('pointermove',e=>{if(e.dragging)return;const col=Math.floor(e.coordinate[0]),row=Math.floor(m.rows-e.coordinate[1]);setCursor(row>=0&&row<m.rows&&col>=0&&col<m.cols?{row,col}:null)});
  map.on('singleclick',e=>{const col=Math.floor(e.coordinate[0]),row=Math.floor(m.rows-e.coordinate[1]);if(row<0||col<0||row>=m.rows||col>=m.cols)return;
   const p={row,col};setPoints(old=>{const next=[...old,p].slice(0,5);pointsRef.current=next;return next});setRoutes(null);setProfile(null);setError('')});
 }).catch(e=>{if(alive)setError('No se pudo cargar el DEM V7: '+e.message)});
 return()=>{alive=false;if(map)map.setTarget(undefined);mapRef.current=null;sourceRef.current=null}},[]);
 useEffect(()=>{if(riskRef.current){riskRef.current.setVisible(showRisk);riskRef.current.setOpacity(opacity/100)}},[showRisk,opacity,meta]);
 useEffect(()=>{if(!meta||!sourceRef.current)return;let s=sourceRef.current;s.clear();
  if(routes)Object.entries(routes).forEach(([name,v])=>{if(!visible[name])return;let f=new Feature(new LineString(v.path.map(p=>[p[1]+.5,meta.rows-p[0]-.5])));f.setStyle(new Style({stroke:new Stroke({color:COLORS[name],width:selected===name?4.5:2}),zIndex:selected===name?20:10}));s.addFeature(f)});
  points.forEach((p,i)=>{let f=new Feature(new Point(toMap(p,meta.rows)));f.setStyle(new Style({image:new CircleStyle({radius:7,fill:new Fill({color:i===0?'#f4f7fa':i===points.length-1?'#ffae52':'#5bdfd0'}),stroke:new Stroke({color:'#071521',width:2})}),text:undefined,zIndex:40}));s.addFeature(f)})
 },[meta,points,routes,selected,visible]);
 async function calculate(){if(points.length<2)return;setLoading(true);setError('');try{
  const r=await fetch(`${API}/v7/routes/compare`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({points})});
  let j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:JSON.stringify(j.detail));setRoutes(j.profiles);setSelected('equilibrada')
 }catch(e){setError(e.message)}finally{setLoading(false)}}
 async function exportMission(){if(points.length<2)return;setError('');try{
 const r=await fetch(`${API}/v7/routes/mission`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({points,profile:selected,walking_speed_m_per_min:Number(speed),stop_minutes:Number(stopTime)})});
 const j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:JSON.stringify(j.detail));const report={project:'MARS NAV V7',data_resolution:'approx. 8m',created:new Date().toISOString(),...j};
 const blob=new Blob([JSON.stringify(report,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='marsnav_mission_report.json';a.click();URL.revokeObjectURL(url)
 }catch(e){setError(e.message)}}
 const curr=routes?.[selected];const stats=curr?.stats;
 return <div className="v7-app"><header><div><b>MARS NAV <em>V7</em></b><span>JEZERO / SCIENTIFIC TRAVERSE PLANNER</span></div><a href="/">Volver a V6.2 / visor 3D</a></header>
 <main><aside><div className="eyebrow">MISSION DESIGN · REGION 5 KM</div><h2>Planificador de misión científica</h2>
 <p>Haz clic en el relieve para crear inicio, paradas intermedias y destino (hasta 5 puntos). Cada ruta se calcula sobre datos de elevación.</p>
 <div className="v7-stats"><div><span>Área</span><strong>5 × 5 km</strong></div><div><span>Rejilla</span><strong>{meta?meta.rows+' × '+meta.cols:'—'}</strong></div></div>
 <h3>Itinerario <small>{points.length} / 5 puntos</small></h3>
 <div className="stops">{points.length?points.map((p,i)=><div key={i}><span>{i===0?'INICIO':i===points.length-1?'DESTINO':'PARADA '+i}</span><strong>Fila {p.row} · Col {p.col}</strong><button onClick={()=>{setPoints(old=>old.filter((_,n)=>n!==i));setRoutes(null)}} title="Eliminar">×</button></div>):<p>Selecciona el inicio y destino en el mapa.</p>}</div>
 <button className="primary" disabled={loading||points.length<2} onClick={calculate}>{loading?'Calculando…':'Calcular 3 alternativas'}</button>
 <div className="actions"><button onClick={()=>{setPoints([]);setRoutes(null);setError('')}}>Restablecer</button><button onClick={()=>setPoints(p=>p.slice(0,-1))} disabled={!points.length}>Deshacer punto</button></div>
 {error&&<p className="v7-error" role="alert">{error}</p>}
 <h3>Visualización de riesgos</h3><label className="toggle"><input type="checkbox" checked={showRisk} onChange={e=>setShowRisk(e.target.checked)}/> Mostrar clases de pendiente</label>
 {showRisk&&<label className="slider">Opacidad {opacity}%<input type="range" min="0" max="100" value={opacity} onChange={e=>setOpacity(+e.target.value)}/></label>}
 <div className="key"><span><i style={{background:'#1e9569'}}/>0–5°</span><span><i style={{background:'#e7c04c'}}/>5–10°</span><span><i style={{background:'#e67335'}}/>10–15°</span><span><i style={{background:'#c2303e'}}/>+15°</span></div>
 <h3>Comparación</h3>{routes?Object.entries(routes).map(([name,r])=><div key={name} className={'route-card '+(name===selected?'active':'')} onClick={()=>setSelected(name)}><div><b style={{color:COLORS[name]}}>{NAMES[name]}</b><strong>{(r.stats.distance_m/1000).toFixed(2)} km</strong></div><small>Ascenso {r.stats.ascent_m.toFixed(1)} m · Moderada {r.stats.risk_percent['2']}%</small><label onClick={e=>e.stopPropagation()}><input type="checkbox" checked={visible[name]} onChange={e=>setVisible(o=>({...o,[name]:e.target.checked}))}/> Mostrar ruta</label></div>):<p className="dim">Calcula una misión para comparar perfiles.</p>}
 <h3>Supuestos para informe</h3><label className="field">Velocidad hipotética (m/min)<input type="number" min="1" max="100" value={speed} onChange={e=>setSpeed(e.target.value)}/></label><label className="field">Tiempo por parada (min)<input type="number" min="0" max="120" value={stopTime} onChange={e=>setStopTime(e.target.value)}/></label>
 <button disabled={!routes} onClick={exportMission} className="primary">Exportar informe JSON</button>
 <p className="disclaimer">Clasificación experimental basada solo en pendiente. Rejilla ~8 m. No usar para navegación EVA real. La imagen de fondo es un sombreado topográfico del DEM, no una fotografía HiRISE alineada.</p></aside>
 <section><div className="map-stage"><div ref={mapEl} className="v7-map"/><div className="map-note">USGS / HiRISE DEM · SOMBREADO TOPOGRÁFICO · ~8 M/CELDA</div><div className="map-cursor">{cursor?`FILA ${cursor.row} · COL ${cursor.col}`:'MUEVE EL CURSOR SOBRE EL MAPA'}</div></div>
 <div className="v7-analysis"><h3>Resumen de la misión {stats&&<span>{NAMES[selected]} · {(stats.distance_m/1000).toFixed(2)} km</span>}</h3>
 {stats?<><div className="v7-metrics"><div>Distancia <strong>{stats.distance_m.toFixed(1)} m</strong></div><div>Ascenso <strong>{stats.ascent_m.toFixed(1)} m</strong></div><div>Descenso <strong>{stats.descent_m.toFixed(1)} m</strong></div><div>Baja pendiente <strong>{stats.risk_percent['1']}%</strong></div></div>
 <svg viewBox="0 0 800 148" role="img" aria-label="Perfil topográfico" preserveAspectRatio="none" className="mini-profile">{(()=>{const sam=curr.samples,z=sam.map(x=>x.elevation_m);const min=Math.min(...z),max=Math.max(...z),dist=Math.max(sam.at(-1).distance_m,1),r=max-min||1;const pts=sam.map(p=>`${(p.distance_m/dist*790+5).toFixed(2)},${(138-(p.elevation_m-min)/r*115).toFixed(2)}`).join(' ');return <polyline points={pts} fill="none" stroke="#5cd9f5" strokeWidth="2"/>})()}</svg>
 <small>Elevación relativa del DEM a lo largo de la ruta seleccionada.</small></>:<p className="dim">Selecciona puntos sobre la región de 5 km y calcula una ruta para consultar el resumen topográfico.</p>}</div></section></main></div>;
}
createRoot(document.getElementById('root')).render(<App/>);
