import MultiLineString from 'ol/geom/MultiLineString.js';
import ResearchProfile from './ResearchProfile.jsx';
import React,{useEffect,useRef,useState} from 'react';
import{createRoot}from'react-dom/client';
import Map from 'ol/Map.js';import View from 'ol/View.js';import Projection from 'ol/proj/Projection.js';
import ImageLayer from 'ol/layer/Image.js';import Static from 'ol/source/ImageStatic.js';
import VectorLayer from 'ol/layer/Vector.js';import VectorSource from 'ol/source/Vector.js';
import GeoJSON from 'ol/format/GeoJSON.js';import Feature from 'ol/Feature.js';import Point from 'ol/geom/Point.js';import LineString from 'ol/geom/LineString.js';
import{Style,Stroke,Fill,Circle as CircleStyle}from'ol/style.js';
import'ol/ol.css';import './v7.css';import './v8.css';import './v9.css';import TerrainCTXV9 from './TerrainCTXV9.jsx';
const API=import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';const COLORS={corta:'#36e5ed',equilibrada:'#4068ff',conservadora:'#ff4fc3'};
const NAMES={corta:'Corta',equilibrada:'Equilibrada',conservadora:'Conservadora'};
const toMap=(p,rows)=>[p.col+.5,rows-p.row-.5];
const EQUIPMENT={navcam:{name:'Cámara de navegación',mass:1.2},spectrometer:{name:'Espectrómetro conceptual',mass:2.8},sampling:{name:'Kit de muestreo',mass:3.5},comms:{name:'Equipo de comunicaciones',mass:1.4},solar:{name:'Panel solar desplegable',mass:4.5},thermal:{name:'Protección térmica',mass:2.2}};
const VEHICLES={
 scout:{name:'Rover de reconocimiento',desc:'Propuesta conceptual: ligero, para reconocimiento y fotografía. No equivale a un vehículo NASA operativo.'},
 science:{name:'Rover científico (clase de referencia)',desc:'Concepto de plataforma con instrumentos de ciencia inspirado en rovers marcianos; las cifras son supuestos de simulación.'},
 cargo:{name:'Rover logístico',desc:'Concepto de transporte de instrumental y muestras; requiere simulación operativa específica.'},
 eva:{name:'Exploración humana EVA (hipotética)',desc:'Proyección pedagógica, no modelo operativo de traje o supervivencia.'}
};
const clamp=(v,min,max)=>Math.max(min,Math.min(max,Number(v)||0));
const download=(name,body,type='application/json')=>{let url=URL.createObjectURL(new Blob([body],{type}));let a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};

function App(){
 const mapEl=useRef(null),mapRef=useRef(null),sourceRef=useRef(null),riskRef=useRef(null),pointsRef=useRef([]);
 const [meta,setMeta]=useState(null),[points,setPoints]=useState([]),[routes,setRoutes]=useState(null),[selected,setSelected]=useState('equilibrada');
 const [tool,setTool]=useState('points'),[showRisk,setShowRisk]=useState(true),[opacity,setOpacity]=useState(38);
 const [penalizeAeb,setPenalizeAeb]=useState(false),[loading,setLoading]=useState(false),[error,setError]=useState('');
 const [profile,setProfile]=useState(null),[visible,setVisible]=useState({corta:true,equilibrada:true,conservadora:true});
 const [cursor,setCursor]=useState(null);
 const [mode3d,setMode3d]=useState(false),[mapRisk,setMapRisk]=useState(true),[vehicle,setVehicle]=useState('science');
 const [battery,setBattery]=useState(3),[reserve,setReserve]=useState(25),[instrument,setInstrument]=useState(0.12);
 const [duration,setDuration]=useState(12),[payload,setPayload]=useState(5),[brief,setBrief]=useState('Reconocimiento topográfico y observación científica del terreno');
 const [stopsInfo,setStopsInfo]=useState({}),[missionId,setMissionId]=useState('JEZERO-CTX-001');
 const job=useRef(0);
 const [reference,setReference]=useState(null),[refVisible,setRefVisible]=useState(true);
 const [mapNotice,setMapNotice]=useState('');
 const activeRef=reference&&refVisible?reference:null;
 async function loadJPL(key){
   if(pointsRef.current.length||pointBusyRef.current)return;
   pointBusyRef.current=true;setPointBusy(true);
   try{
     const response=await fetch('/maps/perseverance.json');
     if(!response.ok)throw Error('Traza JPL no disponible.');
     const ref=(await response.json())[key];
     setReference(ref);setRefVisible(true);setVehicle('science');setSelected('equilibrada');
     setPenalizeAeb(false);setPoints(ref.cells.map(([row,col])=>({row,col})));
     setVisible({corta:false,equilibrada:true,conservadora:false});
     changeMapAction('route');
   }catch(e){setError(e.message)}
   finally{pointBusyRef.current=false;setPointBusy(false)}
 }
 function fitMap(regional=false){
   const map=mapRef.current;
   if(!map||!meta)return;
   const extent=regional||!points.length?[0,0,meta.cols,meta.rows]:sourceRef.current.getExtent();
   if(!extent.every(Number.isFinite))return;
   map.getView().fit(extent,{size:map.getSize(),padding:[75,48,60,48],maxZoom:17});
 }
 useEffect(()=>{
   if(reference&&(points.length!==2||points.some((p,i)=>p.row!==reference.cells[i][0]||p.col!==reference.cells[i][1])))
     setReference(null);
 },[points,reference]);

 const [gear,setGear]=useState(['navcam','comms']),[showGeology,setShowGeology]=useState(false),[geologyCount,setGeologyCount]=useState(0),[geoSelected,setGeoSelected]=useState(null);
 const geologyRef=useRef(null),regionRowsRef=useRef(1014);
 const [mapAction,setMapAction]=useState('route');
 const mapActionRef=useRef('route');
 const [pointSuggestion,setPointSuggestion]=useState(null);
 const [pointBusy,setPointBusy]=useState(false);
 const pointBusyRef=useRef(false);
 const selectedGeoFeatureRef=useRef(null);
 const [geoPosition,setGeoPosition]=useState(null);
 function changeMapAction(action){mapActionRef.current=action;setMapAction(action);setPointSuggestion(null);setError('')}
 function addPoint(p){setPoints(old=>old.length>=5?old:[...old,p]);setRoutes(null);setProfile(null);setError('');setPointSuggestion(null)}
 function inspectGeologyAtMapCoordinate(coordinate){
  const fs=geologyRef.current?.getSource()?.getFeaturesAtCoordinate(coordinate)||[];
  if(selectedGeoFeatureRef.current)selectedGeoFeatureRef.current.setStyle(undefined);
  if(!fs.length){selectedGeoFeatureRef.current=null;setGeoSelected(null);setGeoPosition(null);setError('No hay polígono USGS en esta posición. Las unidades solo cubren parte de la región CTX.');return}
  const f=fs[fs.length-1];selectedGeoFeatureRef.current=f;
  f.setStyle(new Style({fill:new Fill({color:'rgba(249,186,77,0.28)'}),stroke:new Stroke({color:'#ffdd88',width:3})}));
  setGeoSelected({symbol:f.get('symbol')||f.get('unit')||'—',name:f.get('name')||'sin nombre'});
  setGeoPosition([Math.floor(regionRowsRef.current-coordinate[1]),Math.floor(coordinate[0])]);
  setError('');
 }
 async function choosePoint(p){
  if(pointBusyRef.current)return;
  if(pointsRef.current.length>=5){setError('Límite de 5 puntos. Elimina uno antes de agregar otro.');return}
  pointBusyRef.current=true;setPointBusy(true);setPointSuggestion(null);setError('');
  try{
   const response=await fetch(`${API}/v9/point/nearest`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({row:p.row,col:p.col,radius_cells:8})});
   const info=await response.json();
   if(!response.ok)throw Error(typeof info.detail==='string'?info.detail:JSON.stringify(info.detail));
   if(info.original_valid){addPoint(p)}
   else if(info.proposal){setPointSuggestion(info)}
   else setPointSuggestion(info);
  }catch(e){setError('No se pudo verificar el punto: '+e.message)}
  finally{pointBusyRef.current=false;setPointBusy(false)}
 }
 useEffect(()=>{pointsRef.current=points},[points]);
 useEffect(()=>{let alive=true;let map;fetch(`${API}/v9/map/meta`).then(async r=>{if(!r.ok)throw Error(await r.text());return r.json()}).then(m=>{
  if(!alive)return;regionRowsRef.current=m.rows;setMeta(m);const extent=[0,0,m.cols,m.rows],projection=new Projection({code:'MARS-V9-CTX-PIXEL',units:'pixels',extent});
  const base=new ImageLayer({source:new Static({url:'/maps/jezero_ctx_ortho_v9.png',imageExtent:extent,projection}),zIndex:1});
  riskRef.current=new ImageLayer({source:new Static({url:m.risk_image,imageExtent:extent,projection}),zIndex:2,opacity:.38});
  sourceRef.current=new VectorSource();geologyRef.current=new VectorLayer({source:new VectorSource(),visible:false,zIndex:4,style:new Style({fill:new Fill({color:'rgba(239,157,69,0.12)'}),stroke:new Stroke({color:'#e9aa5b',width:1.3,lineDash:[6,5]})})});map=new Map({target:mapEl.current,layers:[base,riskRef.current,geologyRef.current,new VectorLayer({source:sourceRef.current,zIndex:10})],
    view:new View({projection,center:[m.cols/2,m.rows/2],extent,zoom:1,showFullExtent:true})});
  map.getView().fit(extent,{size:map.getSize(),padding:[18,18,18,18]});mapRef.current=map;
  fetch('/maps/jezero_geology_ctx_v9.geojson').then(r=>{if(!r.ok)throw Error('Geología CTX no exportada');return r.json()}).then(j=>{if(!alive||!geologyRef.current)return;const fs=new GeoJSON().readFeatures(j,{dataProjection:projection,featureProjection:projection});geologyRef.current.getSource().addFeatures(fs);setGeologyCount(fs.length)}).catch(()=>{});
  map.on('pointermove',e=>{if(e.dragging)return;const col=Math.floor(e.coordinate[0]),row=Math.floor(m.rows-e.coordinate[1]);setCursor(row>=0&&row<m.rows&&col>=0&&col<m.cols?{row,col}:null)});
  map.on('singleclick',e=>{const col=Math.floor(e.coordinate[0]),row=Math.floor(m.rows-e.coordinate[1]);if(row<0||col<0||row>=m.rows||col>=m.cols)return;
   if(mapActionRef.current==='geology'){inspectGeologyAtMapCoordinate(e.coordinate);return}
   choosePoint({row,col});});
 }).catch(e=>{if(alive)setError('No se pudo cargar el DEM V9: '+e.message)});
 return()=>{alive=false;if(map)map.setTarget(undefined);mapRef.current=null;sourceRef.current=null}},[]);
 useEffect(()=>{if(riskRef.current){riskRef.current.setVisible(showRisk);riskRef.current.setOpacity(opacity/100)}},[showRisk,opacity,meta]);
 useEffect(()=>{if(geologyRef.current)geologyRef.current.setVisible(showGeology)},[showGeology,meta]);
 useEffect(()=>{if(!meta||!sourceRef.current)return;let s=sourceRef.current;s.clear();
  if(activeRef){
    const track=new Feature(new MultiLineString(activeRef.lines));
    track.setStyle([new Style({stroke:new Stroke({color:'#312516',width:5}),zIndex:24}),
      new Style({stroke:new Stroke({color:'#ffbf45',width:3}),zIndex:25})]);
    s.addFeature(track);
  }
  if(routes)Object.entries(routes).forEach(([name,v])=>{if(!visible[name])return;let f=new Feature(new LineString(v.path.map(p=>[p[1]+.5,meta.rows-p[0]-.5])));f.setStyle(new Style({stroke:new Stroke({color:COLORS[name],width:selected===name?4.5:2}),zIndex:selected===name?20:10}));s.addFeature(f)});
  points.forEach((p,i)=>{let f=new Feature(new Point(toMap(p,meta.rows)));f.setStyle(new Style({image:new CircleStyle({radius:7,fill:new Fill({color:i===0?'#f4f7fa':i===points.length-1?'#ffae52':'#5bdfd0'}),stroke:new Stroke({color:'#071521',width:2})}),text:undefined,zIndex:40}));s.addFeature(f)})
 },[meta,points,routes,selected,visible,activeRef]);
 useEffect(()=>{if(routes||reference||!points.length)fitMap()},[routes,reference,meta]);
 const gearMass=gear.reduce((sum,k)=>sum+EQUIPMENT[k].mass,0);
 const vehicleSpec=VEHICLES[vehicle];
 const plan={points,vehicle,equipment_kg:gearMass,stop_minutes:clamp(duration,0,240),
   instrument_kw:Math.max(0,Number(instrument)),penalize_aeb:penalizeAeb};
 const requestKey=JSON.stringify(plan);
 const [solvedKey,setSolvedKey]=useState('');
 useEffect(()=>{
   job.current+=1;
   setLoading(false);
   setRoutes(null);
   setError('');
 },[requestKey]);
 async function request(endpoint,body){
   const r=await fetch(API+'/v9/routes/'+endpoint,{method:'POST',
     headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
   const data=await r.json();
   if(!r.ok) throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
   const result=endpoint==='compare'?data.profiles.equilibrada:data;
   if(result?.model?.model!=='scientific'||result?.resources?.vehicle!==vehicle)
     throw Error('El servidor no aplicó el modelo experimental. Utiliza la API de esta rama.');
   return data;
 }
 async function calculate(){
   if(points.length<2)return;
   const id=++job.current;
   setLoading(true);setError('');
   try{
     const j=await request('compare',plan);
     if(id!==job.current)return;
     setSolvedKey(requestKey);setRoutes(j.profiles);
   }catch(e){if(id===job.current)setError(e.message)}
   finally{if(id===job.current)setLoading(false)}
 }
 async function exportMission(){
   if(!curr)return;
   const id=job.current;
   try{
     const j=await request('mission',{...plan,profile:selected});
     if(id===job.current)download('marsnav_research.json',JSON.stringify(j,null,2));
   }catch(e){if(id===job.current)setError(e.message)}
 }
 const curr=solvedKey===requestKey?routes?.[selected]:null;
 const archived=reference?.plans?.[(penalizeAeb?'science_aeb/':'science/')+selected];
 const comparison=curr&&archived&&vehicle==='science'&&JSON.stringify(archived.path)===JSON.stringify(curr.path)
   ? {model:archived,baseline:reference.plans['v9/'+selected]} : null;
 const stats=curr?.stats, budget=curr?.resources, params=budget?.parameters;
 const travelMin=budget?.travel_min??0, scienceMin=budget?.science_min??0;
 const energyKwh=budget?.electric_kwh??0;
 const availableKwh=Math.max(0,Number(battery))*(1-clamp(reserve,0,95)/100);
 const netEnergy=availableKwh-energyKwh;
 const angle=v=>v==null?'—':v.toFixed(2)+'°';
 const unitAtPoint=(p)=>{if(!meta||!geologyRef.current)return null;const matches=geologyRef.current.getSource().getFeaturesAtCoordinate(toMap(p,meta.rows));const f=matches?.[0];return f?{symbol:f.get('symbol')||f.get('unit')||null,name:f.get('name')||null}:null};
 const scientificStops=points.slice(1,-1).map((p,i)=>({number:i+1,cell:p,objective:stopsInfo[i+1]||'Observación geológica y registro panorámico',usgs_unit:unitAtPoint(p)}));
 const buildReport=()=>({project:'MARS NAV · experimental',mission_id:missionId,jpl_reference:reference?{sol:reference.sol,projected_m:reference.length_m,source:'NASA/JPL MMGIS sol 2072',comparison:'cell centers, no intermediate stops'}:null,mission_objective:brief,created:new Date().toISOString(),source:'NASA MRO CTX/USGS Jezero regional DEM 20m, planning grid ~100m',status:'EXPERIMENTAL - no operational certification',profile:selected,points,scientific_stops:scientificStops,routing:curr,vehicle_concept:{id:vehicle,...vehicleSpec},assumptions:{battery_kwh:Math.max(0,Number(battery)),reserve_percent:clamp(reserve,0,95),science_stop_min:plan.stop_minutes,instrument_draw_kw:plan.instrument_kw,penalize_aeb:penalizeAeb,payload_capacity_kg:Math.max(0,Number(payload)),equipment_assumed_mass_kg:gearMass},equipment:gear.map(k=>({id:k,...EQUIPMENT[k]})),resources:{travel_min:+travelMin.toFixed(1),science_min:scienceMin,total_min:+(travelMin+scienceMin).toFixed(1),estimated_energy_kwh:+energyKwh.toFixed(3),usable_energy_kwh:+availableKwh.toFixed(3),margin_kwh:+netEnergy.toFixed(3),scope:budget.scope},limitations:['Pendientes regionales remuestreadas a ~100m desde CTX DEM de 20m','Sin obstáculos pequeños, arena, temperatura, comunicaciones, energía solar o certificación EVA','Modelos de vehículos y consumos son hipotéticos, no especificaciones NASA','Geología SIM3464 a escala 1:75000; producto regional no validado para obstáculos locales']});
 const exportV8=()=>{if(!curr)return;download('MARS_NAV_research_mission.json',JSON.stringify(buildReport(),null,2))};
 const exportMarkdown=()=>{if(!curr)return;download('MARS_NAV_research_brief.md',`# MARS NAV · Experimental · ${missionId}\n\n**Objetivo:** ${brief}\n\n**Perfil:** ${NAMES[selected]} · **Distancia:** ${stats.distance_m.toFixed(1)} m · **Ascenso:** ${stats.ascent_m.toFixed(1)} m · **Descenso:** ${stats.descent_m.toFixed(1)} m\n\n**Paradas:** ${scientificStops.map(s=>s.objective).join('; ')||'Ninguna'}\n\n**Plataforma conceptual:** ${vehicleSpec.name} · ${params.mass_kg} kg · límite direccional ±${params.max_angle_deg}° · ${params.speed_m_min} m/min.

**Ángulo absoluto de trayectoria:** máximo ${angle(stats.max_abs_angle_deg)}, P95 ${angle(stats.p95_abs_angle_deg)}.

**Modelo:** k↑ ${curr.model.k_up}, k↓ ${curr.model.k_down}, p ${curr.model.power}, k Aeb ${curr.model.k_aeb}. Energía ${budget.scope}.\n\n**Presupuesto energético supuesto:** ${energyKwh.toFixed(2)} kWh requeridos de ${availableKwh.toFixed(2)} kWh utilizables (reserva ${clamp(reserve,0,95)}%).\n\n**Tiempo estimado:** ${(travelMin+scienceMin).toFixed(1)} min.\n\n**Limitaciones:** rejilla regional ~100 m, geología parcial, parámetros hipotéticos; no hay validación EVA ni certificación de rover.\n`, 'text/markdown')};

 return <div className="v7-app"><header><div><b>MARS NAV <em>LAB</em></b><span>JEZERO / CTX REGIONAL SCIENCE OPERATIONS</span></div><div className="v8-top-actions"><a href="/">V6.2 · 2 KM</a><a href="/mission-v8.html">Mission Control</a></div></header>
 <main><aside><div className="eyebrow">MISSION 01 · NASA MRO CTX · JEZERO REGIONAL</div><h2>Centro de operaciones marcianas</h2>
 <p>Planifica una travesía de hasta cinco puntos. Alterna los modelos topográficos 2D/3D, compara rutas y estima recursos mediante supuestos editables.</p>
 <details className="v9-quick-help"><summary>¿Cómo utilizar este panel?</summary><ol><li>Escribe el objetivo de la misión.</li><li>Haz clic de 2 a 5 veces sobre el mapa para marcar el itinerario.</li><li>Pulsa «Calcular 3 alternativas» y selecciona la ruta que quieras estudiar.</li><li>Si cambias de plataforma o de equipo, vuelve a calcular las rutas.</li><li>Exporta un informe JSON o Markdown.</li></ol><p>A* aplica el límite angular del explorador. El presupuesto eléctrico se calcula después.</p></details>
 <div className="v7-stats"><div><span>Área</span><strong>~89 × 101 km</strong></div><div><span>Rejilla</span><strong>{meta?meta.rows+' × '+meta.cols:'—'}</strong></div></div>
 <label className="field">Código de misión<input value={missionId} onChange={e=>setMissionId(e.target.value.slice(0,50))}/></label>
 <label className="field">Objetivo científico<textarea rows="2" value={brief} onChange={e=>setBrief(e.target.value.slice(0,250))}/></label>
 <div className="v9-map-actions"><strong>Acción del clic en el mapa</strong><div><button type="button" className={mapAction==='route'?'selected':''} onClick={()=>changeMapAction('route')}>+ Planificar ruta</button><button type="button" className={mapAction==='geology'?'selected':''} onClick={()=>{setShowGeology(true);changeMapAction('geology')}} disabled={!geologyCount}>Consultar geología USGS</button></div><small>{mapAction==='route'?'Los clics agregan inicio, paradas y destino. Si la celda está restringida, puedes aceptar otra cercana.':'Los clics consultan una unidad geológica; NO agregan puntos al itinerario.'}</small></div>
 <h3>Itinerario <small>{points.length} / 5 puntos</small></h3>
 {!points.length&&<div className="actions">
  <button disabled={pointBusy||!meta} onClick={()=>setPoints([{row:371,col:563},{row:340,col:594}])}>Caso CTX de referencia</button>
  <button disabled={pointBusy||!meta} onClick={()=>{setSelected('conservadora');setPoints([{row:483,col:210},{row:483,col:220}])}}>Ejemplo Aeb</button>
 </div>}
 {!points.length&&<div className="jpl-presets">
   <b>Perseverance · NASA/JPL</b>
   <button disabled={pointBusy||!meta} onClick={()=>loadJPL('mission')}>Misión · soles 13–2072</button>
   <button disabled={pointBusy||!meta} onClick={()=>loadJPL('hawksbill')}>Hawksbill Gap · soles 537–542</button>
 </div>}
 {reference&&<div className="jpl-presets">
   <label><input type="checkbox" checked={refVisible} onChange={e=>setRefVisible(e.target.checked)}/> Mostrar traza NASA/JPL</label>
   <small>Soles {reference.sol.join('–')} · {reference.length_m.toFixed(2)} m proyectados. A* conecta centros de celda sin paradas intermedias. Traza simplificada en pantalla.</small>
   {comparison&&<div className="jpl-contrast">
     <b>{NAMES[selected]} · contraste geométrico</b>
     <small>Porcentaje de la traza JPL a 100 m o menos de la ruta y separación media simétrica.</small>
     <div>V9 · {comparison.baseline.pct100.toFixed(2)} % · {comparison.baseline.mean_m.toFixed(2)} m</div>
     <div>Experimental · {comparison.model.pct100.toFixed(2)} % · {comparison.model.mean_m.toFixed(2)} m</div>
     <small>Medidas sobre la traza original. La cercanía no mide seguridad.</small>
   </div>}
 </div>}
 <div className="stops">{points.length?points.map((p,i)=><div key={i}><span>{i===0?'INICIO':i===points.length-1?'DESTINO':'PARADA '+i}</span><strong>Fila {p.row} · Col {p.col}</strong>{geologyCount>0&&unitAtPoint(p)&&<small className="v9-stop-unit">USGS: {unitAtPoint(p).symbol} — {unitAtPoint(p).name||'sin nombre'}</small>}<button onClick={()=>{setPoints(old=>old.filter((_,n)=>n!==i));setStopsInfo(prev=>Object.fromEntries(Object.entries(prev).filter(([n])=>Number(n)!==i).map(([n,v])=>[Number(n)>i?Number(n)-1:Number(n),v])));setRoutes(null)}} title="Eliminar">×</button></div>):<p>Selecciona el inicio y destino en el mapa.</p>}</div>
 {points.length>2&&<div className="v8-stop-notes"><small>OBJETIVOS DE LAS PARADAS</small>{points.slice(1,-1).map((p,i)=><label key={i}>Parada {i+1}<input value={stopsInfo[i+1]||''} placeholder="Fotografía, espectrometría, muestras..." onChange={e=>setStopsInfo(o=>({...o,[i+1]:e.target.value}))}/></label>)}</div>}
 <label className="field">Explorador experimental<select value={vehicle} onChange={e=>setVehicle(e.target.value)}>{Object.entries(VEHICLES).map(([k,v])=><option value={k} key={k}>{v.name}</option>)}</select></label>
 <label className="toggle"><input type="checkbox" checked={penalizeAeb} onChange={e=>setPenalizeAeb(e.target.checked)}/> Penalizar celdas tocadas por Aeb</label>
 <p className="v8-small">Hipótesis para equilibrada y conservadora. Sin cartografía no se puede evaluar la presencia de Aeb.</p>
 {meta&&!meta.research_vehicles&&<p className="v7-error">El servidor conectado es V9. Inicia la API experimental de esta rama.</p>}
 <button className="primary" disabled={loading||pointBusy||points.length<2||!meta?.research_vehicles} onClick={calculate} aria-busy={loading}>{loading?'Procesando rutas…':'Calcular 3 alternativas'}</button>
 <div className="actions"><button disabled={loading||pointBusy} onClick={()=>{setPoints([]);pointsRef.current=[];setStopsInfo({});setSelected('equilibrada');setVisible({corta:true,equilibrada:true,conservadora:true});setReference(null);setPenalizeAeb(false);setRoutes(null);setPointSuggestion(null);setError('')}}>Restablecer</button><button onClick={()=>{setPoints(p=>p.slice(0,-1));setStopsInfo(prev=>Object.fromEntries(Object.entries(prev).filter(([i])=>Number(i)<points.length-2)));setRoutes(null)}} disabled={loading||pointBusy||!points.length}>Deshacer punto</button></div>
 {pointBusy&&<p className="v9-point-check" role="status">Analizando la celda seleccionada…</p>}
 {pointSuggestion&&<div className="v9-point-proposal" role="status"><strong>Terreno restringido</strong><p>Tu selección: fila {pointSuggestion.original.row}, columna {pointSuggestion.original.col}. Motivo: {pointSuggestion.reason}.</p>{pointSuggestion.proposal?<><p>Alternativa: fila {pointSuggestion.proposal.row}, columna {pointSuggestion.proposal.col}, a {pointSuggestion.proposal.distance_m.toFixed(0)} m del punto solicitado. Pendiente: {pointSuggestion.proposal.risk_label}. <b>Ubicación aproximada, no navegación validada.</b></p><div className="v9-proposal-actions"><button type="button" className="primary" onClick={()=>addPoint(pointSuggestion.proposal)} disabled={points.length>=5}>Aceptar alternativa</button><button type="button" onClick={()=>setPointSuggestion(null)}>Cancelar</button></div></>:<p>No se encontró una alternativa válida a menos de 800 m. Elige otra zona.</p>}</div>}
 {error&&<p className="v7-error" role="alert">{error}</p>}
 <h3>Visualización de riesgos</h3><label className="toggle"><input type="checkbox" checked={showRisk} onChange={e=>setShowRisk(e.target.checked)}/> Mostrar clases de pendiente</label>
 {showRisk&&<label className="slider">Opacidad {opacity}%<input type="range" min="0" max="100" value={opacity} onChange={e=>setOpacity(+e.target.value)}/></label>}
 <div className="key"><span><i style={{background:'#1e9569'}}/>0–5°</span><span><i style={{background:'#e7c04c'}}/>5–10°</span><span><i style={{background:'#e67335'}}/>10–15°</span><span><i style={{background:'#c2303e'}}/>+15°</span></div>
 <label className="toggle v8-geo"><input type="checkbox" checked={showGeology} disabled={!geologyCount} onChange={e=>setShowGeology(e.target.checked)}/> Geología USGS regional · {geologyCount?geologyCount+' polígonos':'pendiente de exportar'}</label>
 <p className="v9-geo-help">Para consultar un polígono, pulsa «Consultar geología USGS» arriba y haz clic dentro de un contorno punteado ámbar. No son botones: cada polígono es una superficie cartografiada. Desactiva las pendientes para verlos mejor.</p>
 {geoSelected&&showGeology&&<div className="v8-geonote"><strong>Unidad {geoSelected.symbol||'—'}</strong><div>{geoSelected.name||'sin nombre'}</div><small>Localización consultada: fila {geoPosition?.[0]??'—'}, columna {geoPosition?.[1]??'—'} · escala USGS 1:75.000. La unidad no indica transitabilidad.</small><button type="button" className="v9-go-route" onClick={()=>changeMapAction('route')}>Volver a planificar la ruta</button></div>}
 <h3>Comparación</h3>{routes?Object.entries(routes).map(([name,r])=><div key={name} className={'route-card '+(name===selected?'active':'')} onClick={()=>{setSelected(name);setVisible(v=>({...v,[name]:true}))}}><div><b style={{color:COLORS[name]}}>{NAMES[name]}</b><strong>{(r.stats.distance_m/1000).toFixed(2)} km</strong></div><small>Ascenso {r.stats.ascent_m.toFixed(1)} m · Moderada {r.stats.risk_percent['2']}%</small><label onClick={e=>e.stopPropagation()}><input type="checkbox" checked={visible[name]} onChange={e=>setVisible(o=>({...o,[name]:e.target.checked}))}/> Mostrar ruta</label></div>):<p className="dim">Calcula una misión para comparar perfiles.</p>}
 <h3>Plataforma y recursos</h3>
 <p className="v8-small">{vehicleSpec.desc}</p>
 {params&&<p>Supuestos de la API · {params.mass_kg} kg + {gearMass.toFixed(1)} kg de equipo · {params.speed_m_min} m/min · límite ±{params.max_angle_deg}° · auxiliares {params.aux_kw} kW{params.crr!=null&&` · Crr ${params.crr} · eficiencia ${params.efficiency}`}</p>}
 <div className="v8-inputgrid"><label className="field">Batería supuesta (kWh)<input type="number" min="0" step="0.5" value={battery} onChange={e=>setBattery(e.target.value)}/></label><label className="field">Reserva (%)<input type="number" min="0" max="95" value={reserve} onChange={e=>setReserve(e.target.value)}/></label><label className="field">Parada (min)<input type="number" min="0" max="240" value={duration} onChange={e=>setDuration(e.target.value)}/></label><label className="field">Instrumentos (kW)<input type="number" min="0" step="0.05" value={instrument} onChange={e=>setInstrument(e.target.value)}/></label></div>
 {stats&&<div className="v8-resources"><div>Autonomía presupuestada <b>{availableKwh.toFixed(2)} kWh</b></div><div>Consumo ilustrativo <b>{energyKwh.toFixed(2)} kWh</b></div><div>Margen <b className={netEnergy>=0?'good':'bad'}>{netEnergy.toFixed(2)} kWh</b></div><div>Duración estimada <b>{(travelMin+scienceMin).toFixed(0)} min</b></div>{vehicle==='eva'?<p>Solo auxiliares e instrumentos. Sin estimación metabólica ni de soporte vital.</p>:<div>Tracción estimada <b>{budget.drive_kwh.toFixed(3)} kWh</b></div>}</div>}
<h3>Equipo de misión <small>Masas hipotéticas</small></h3>
 <label className="field">Capacidad de carga supuesta (kg)<input type="number" min="0" step="0.5" value={payload} onChange={e=>setPayload(e.target.value)}/></label>
 <div className="v8-manifest">{Object.entries(EQUIPMENT).map(([id,item])=><label key={id}><input type="checkbox" checked={gear.includes(id)} onChange={e=>setGear(o=>e.target.checked?[...o,id]:o.filter(a=>a!==id))}/><span>{item.name}</span><small>{item.mass.toFixed(1)} kg</small></label>)}</div>
 <p className={'v8-mass '+(gearMass>Number(payload)?'bad':'good')}>Instrumentos: {gearMass.toFixed(1)} / {Math.max(0,Number(payload)).toFixed(1)} kg {gearMass>Number(payload)?' · excede capacidad supuesta':' · dentro del presupuesto supuesto'}</p>
 <h3>Diagnóstico del recorrido</h3>
 {stats?<div className="v8-small">
 <p>Ángulo direccional absoluto · máx. {angle(stats.max_abs_angle_deg)} · P95 por distancia {angle(stats.p95_abs_angle_deg)}</p>
 <p>A* · {stats.expanded_nodes} nodos expandidos · {stats.runtime_ms.toFixed(1)} ms · coste {stats.weighted_cost_m.toFixed(1)} m ponderados</p>
 <p>Clases por distancia · baja {stats.risk_percent['1']} % · moderada {stats.risk_percent['2']} % · alta {stats.risk_percent['3']} %</p>
 {stats.geology?.center_mapped_pct!=null?<p>Centros cartografiados {stats.geology.center_mapped_pct.toFixed(1)} % · unidades {stats.geology.units.join(', ')||'ninguna'} · celdas tocadas por Aeb {stats.geology.aeb_touched_pct.toFixed(1)} % de la distancia. La cobertura y la huella Aeb usan criterios distintos.</p>:<p>Geología sin evaluar.</p>}
 </div>:<p className="dim">Calcula las rutas con el explorador elegido.</p>}
 <h3>Exportaciones y supuestos</h3>
 <div className="v8-inputgrid"><button disabled={!curr} onClick={exportV8} className="primary">Informe JSON</button><button disabled={!curr} onClick={exportMarkdown} className="primary">Informe Markdown</button></div><button disabled={!curr} onClick={exportMission} className="secondary-export">Exportar JSON regional</button>
 <h3>Fuentes para investigación</h3><div className="v8-source-links"><a href="https://trek.nasa.gov/mars/" target="_blank" rel="noreferrer">NASA Mars Trek</a><a href="https://www.usgs.gov/maps/geologic-map-jezero-crater-and-nili-planum-region-mars" target="_blank" rel="noreferrer">Mapa geológico USGS SIM3464</a><a href="https://mars.nasa.gov/mars2020/multimedia/raw-images/" target="_blank" rel="noreferrer">Imágenes NASA Perseverance</a></div>
 <p className="disclaimer">Modelo experimental. El terreno se deriva del DEM NASA/MRO CTX; las rutas utilizan una rejilla regional de ~100 m. Recursos y límites: supuestos exploratorios, NO capacidades NASA certificadas ni seguridad EVA. Sin obstáculos pequeños, clima, comunicaciones ni validación de ortoimagen.</p></aside>
 <section><div className="map-stage"><div className="v8-viewbar"><button className={!mode3d?'on':''} onClick={()=>setMode3d(false)}>MAPA 2D</button><button className={mode3d?'on':''} onClick={()=>{setMapNotice('');setMode3d(true)}}>TERRENO 3D</button>{!mode3d&&<><button onClick={()=>fitMap(true)}>Región</button><button disabled={!points.length} onClick={()=>fitMap()}>Ruta</button></>}</div><div ref={mapEl} className="v7-map" style={{visibility:mode3d?'hidden':'visible'}}/>{mode3d&&<TerrainCTXV9 reference={activeRef} onFallback={msg=>{setMode3d(false);setMapNotice(msg)}} routes={routes} selected={selected} visible={visible} points={points}/>}{loading&&<div className="v9-route-loading" role="status" aria-live="polite" aria-label="Calculando rutas regionales">
   <div className="v9-route-loading-panel">
    <div className="v9-route-spinner" aria-hidden="true"/>
    <span className="v9-loading-kicker">MARS NAV · MISSION COMPUTATION</span>
    <strong>Calculando rutas regionales</strong>
    <p>Comparando los perfiles corta, equilibrada y conservadora entre {points.length} puntos de misión.</p>
    <div className="v9-route-loading-track" aria-hidden="true"><span/></div>
    <small>Procesamiento del servidor · Mapa CTX de ~100 m/celda. Este indicador no representa un porcentaje de avance.</small>
   </div>
  </div>}
  {mapNotice&&<div className="webgl-notice" role="alert">{mapNotice}</div>}
  <div className="map-legend">
    {activeRef&&<span><i style={{background:'#ffbf45'}}/>JPL · {reference.sol.join('–')}</span>}
    {routes&&Object.keys(routes).filter(k=>visible[k]).map(k=><span key={k}><i style={{background:COLORS[k]}}/>{NAMES[k]}</span>)}
    {!routes&&!activeRef&&<span>CTX · rejilla de rutas ≈100 m</span>}
  </div>
  {!mode3d&&<div className="map-cursor">{cursor?`FILA ${cursor.row} · COL ${cursor.col}`:'MUEVE EL CURSOR SOBRE EL MAPA'}</div>}</div>
 <div className="v7-analysis"><h3>Resumen de la misión {stats&&<span>{NAMES[selected]} · {(stats.distance_m/1000).toFixed(2)} km</span>}</h3>
 {stats?<><div className="v7-metrics"><div>Distancia <strong>{stats.distance_m.toFixed(1)} m</strong></div><div>Ascenso <strong>{stats.ascent_m.toFixed(1)} m</strong></div><div>Descenso <strong>{stats.descent_m.toFixed(1)} m</strong></div><div>Baja pendiente <strong>{stats.risk_percent['1']}%</strong></div></div>
 <ResearchProfile samples={curr.samples}/>
 <small>DEM CTX · perfil de elevación muestreado · estadísticas sobre todos los tramos.</small></>:<p className="dim">Selecciona puntos sobre Jezero y calcula una ruta para consultar el resumen topográfico.</p>}</div></section></main></div>;
}
createRoot(document.getElementById('root')).render(<App/>);
