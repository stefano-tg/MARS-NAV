import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import Map from 'ol/Map.js';
import View from 'ol/View.js';
import Projection from 'ol/proj/Projection.js';
import ImageLayer from 'ol/layer/Image.js';
import Static from 'ol/source/ImageStatic.js';
import VectorLayer from 'ol/layer/Vector.js';
import VectorSource from 'ol/source/Vector.js';
import GeoJSON from 'ol/format/GeoJSON.js';
import Feature from 'ol/Feature.js';
import Point from 'ol/geom/Point.js';
import LineString from 'ol/geom/LineString.js';
import { Style, Stroke, Fill, Circle as CircleStyle } from 'ol/style.js';
import ElevationProfile from './ElevationProfile.jsx';
import Terrain3D from './Terrain3D.jsx';
import 'ol/ol.css';
import './style.css';
import './profile.css';
import './geology.css';

const API = 'http://127.0.0.1:8000';
const COLORS = { corta: '#36e5ed', equilibrada: '#4068ff', conservadora: '#ff4fc3' };
const NAMES = { corta: 'Corta', equilibrada: 'Equilibrada', conservadora: 'Conservadora' };
const ORDER = ['corta', 'equilibrada', 'conservadora'];
const toMap = (row, col, rows) => [col + 0.5, rows - row - 0.5];
const fmt = (value, digits = 1) => Number(value ?? 0).toFixed(digits);

function App() {
  const mapEl = useRef(null);
  const mapRef = useRef(null);
  const routesLayerSource = useRef(null);
  const cursorLayerSource = useRef(null);
  const orthoLayer = useRef(null);
  const riskLayer = useRef(null);
  const geologyLayerRef = useRef(null);
  const pointRef = useRef({ start: null, goal: null });
  const requestRef = useRef(0);
  const [meta, setMeta] = useState(null);
  const [start, setStart] = useState(null);
  const [goal, setGoal] = useState(null);
  const [routes, setRoutes] = useState(null);
  const [selected, setSelected] = useState('equilibrada');
  const [visibleRoutes, setVisibleRoutes] = useState({ corta: true, equilibrada: true, conservadora: true });
  const [mode, setMode] = useState('both');
  const [showGeology, setShowGeology] = useState(false);
  const [geologyFeatures, setGeologyFeatures] = useState([]);
  const [geologyStatus, setGeologyStatus] = useState('Cargando cartografía...');
  const [geologyInfo, setGeologyInfo] = useState(null);
  const [opacity, setOpacity] = useState(45);
  const [expanded, setExpanded] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [orthoError, setOrthoError] = useState(false);
  const [profileData, setProfileData] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [cursorCell, setCursorCell] = useState(null);
  const [riskImageError, setRiskImageError] = useState(false);
  const [view3D, setView3D] = useState(false);
  const [profileBefore3D, setProfileBefore3D] = useState(true);

  useEffect(() => {
    let alive = true;
    let map;
    async function init() {
      try {
        const response = await fetch(`${API}/map/meta`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const m = await response.json();
        if (!alive) return;
        const extent = [0, 0, m.cols, m.rows];
        const projection = new Projection({ code: 'MARS-PIXEL', units: 'pixels', extent });
        const orthoSource = new Static({ url: '/maps/jezero_ortho.png', imageExtent: extent, projection });
        orthoSource.on('imageloaderror', () => { if (alive) setOrthoError(true); });
        orthoLayer.current = new ImageLayer({ source: orthoSource, zIndex: 1 });
        const riskSource = new Static({ url: `${API}/map/risk.png`, imageExtent: extent, projection });
        riskSource.on('imageloaderror', () => { if (alive) setRiskImageError(true); });
        riskLayer.current = new ImageLayer({ source: riskSource, zIndex: 2, opacity: 0.45 });
        // Overlay geológico USGS; estilo deliberadamente tenue para no ocultar HiRISE.
        const geologySource = new VectorSource();
        geologyLayerRef.current = new VectorLayer({
          source: geologySource,
          zIndex: 5,
          visible: false,
          style: new Style({
            fill: new Fill({ color: 'rgba(226, 166, 71, 0.13)' }),
            stroke: new Stroke({ color: 'rgba(249, 185, 79, 0.9)', width: 2, lineDash: [8, 5] }),
          }),
        });
        // Las coordenadas del GeoJSON están expresadas en píxeles MARS-NAV,
        // NO en EPSG:4326. No aplicar transformaciones terrestres aquí.
        try {
          const geologyResponse = await fetch('/maps/jezero_geology.geojson');
          if (!geologyResponse.ok) throw new Error(`HTTP ${geologyResponse.status}`);
          const geologyJSON = await geologyResponse.json();
          const geologyFormat = new GeoJSON();
          const features = geologyFormat.readFeatures(geologyJSON, {
            dataProjection: projection,
            featureProjection: projection,
          });
          geologySource.addFeatures(features);
          if (alive) {
            setGeologyFeatures(features.map((feature, index) => ({
              id: index,
              unit: feature.get('unit') || 'Sin código',
              symbol: feature.get('symbol') || 'Sin símbolo',
              name: feature.get('name') || 'Sin nombre documentado',
              area_m2_approx: feature.get('area_m2_approx'),
            })));
            setGeologyStatus(features.length ? `${features.length} polígono(s) cargado(s)` : 'No hay polígonos en el archivo');
          }
        } catch (err) {
          if (alive) setGeologyStatus(`Capa no cargada: ${err.message}. Comprueba public/maps/jezero_geology.geojson`);
        }
        routesLayerSource.current = new VectorSource();
        cursorLayerSource.current = new VectorSource();
        map = new Map({
          target: mapEl.current,
          layers: [
            orthoLayer.current,
            riskLayer.current,
            geologyLayerRef.current,
            new VectorLayer({ source: routesLayerSource.current, zIndex: 10 }),
            new VectorLayer({ source: cursorLayerSource.current, zIndex: 30 }),
          ],
          view: new View({ projection, center: [m.cols / 2, m.rows / 2], extent, zoom: 1, showFullExtent: true }),
        });
        map.getView().fit(extent, { size: map.getSize(), padding: [15, 15, 15, 15] });
        map.on('pointermove', event => {
          if (event.dragging) return;
          const col = Math.floor(event.coordinate[0]);
          const row = Math.floor(m.rows - event.coordinate[1]);
          if (row >= 0 && col >= 0 && row < m.rows && col < m.cols) setCursorCell([row, col]);
          else setCursorCell(null);
        });
        map.getViewport().addEventListener('pointerleave', () => { if (alive) setCursorCell(null); });
        map.on('singleclick', event => {
          // La consulta geológica no interrumpe la selección habitual de inicio/destino.
          const geologyHit = map.forEachFeatureAtPixel(event.pixel, feature => feature, {
            layerFilter: layer => layer === geologyLayerRef.current,
            hitTolerance: 2,
          });
          if (geologyHit && geologyLayerRef.current?.getVisible()) {
            setGeologyInfo({
              unit: geologyHit.get('unit') || 'Sin código',
              symbol: geologyHit.get('symbol') || 'Sin símbolo',
              name: geologyHit.get('name') || 'Sin nombre documentado',
              area_m2_approx: geologyHit.get('area_m2_approx'),
            });
          } else {
            setGeologyInfo(null);
          }
          const col = Math.floor(event.coordinate[0]);
          const row = Math.floor(m.rows - event.coordinate[1]);
          if (row < 0 || col < 0 || row >= m.rows || col >= m.cols) return;
          const p = [row, col];
          if (!pointRef.current.start || pointRef.current.goal) {
            pointRef.current = { start: p, goal: null };
            setStart(p); setGoal(null);
          } else {
            pointRef.current = { ...pointRef.current, goal: p };
            setGoal(p);
          }
          requestRef.current += 1;
          setRoutes(null); setError(''); setProfileData(null); setLoading(false);
          cursorLayerSource.current?.clear();
        });
        mapRef.current = map;
        setMeta(m);
      } catch (err) {
        if (alive) setError(`No se pudo conectar con FastAPI: ${err.message}`);
      }
    }
    init();
    return () => {
      alive = false;
      requestRef.current += 1;
      if (map) map.setTarget(undefined);
      mapRef.current = null;
      routesLayerSource.current = null;
      geologyLayerRef.current = null;
      cursorLayerSource.current = null;
    };
  }, []);

  useEffect(() => {
    if (!meta || !orthoLayer.current || !riskLayer.current) return;
    orthoLayer.current.setVisible(mode !== 'risk');
    riskLayer.current.setVisible(mode !== 'ortho');
    riskLayer.current.setOpacity(mode === 'risk' ? 1 : opacity / 100);
  }, [meta, mode, opacity]);

  useEffect(() => { geologyLayerRef.current?.setVisible(showGeology); }, [meta, showGeology]);

  useEffect(() => {
    if (!meta || !routesLayerSource.current) return;
    const source = routesLayerSource.current;
    source.clear();
    if (routes) ORDER.forEach(name => {
      const route = routes[name];
      if (!route || !visibleRoutes[name]) return;
      const feature = new Feature(new LineString(route.path.map(([r, c]) => toMap(r, c, meta.rows))));
      feature.setStyle(new Style({ stroke: new Stroke({ color: COLORS[name], width: name === selected ? 5 : 2.5 }), zIndex: name === selected ? 20 : 10 }));
      source.addFeature(feature);
    });
    [[start, '#ffffff'], [goal, '#101827']].forEach(([p, color]) => {
      if (!p) return;
      const feature = new Feature(new Point(toMap(p[0], p[1], meta.rows)));
      feature.setStyle(new Style({ image: new CircleStyle({ radius: 8, fill: new Fill({ color }), stroke: new Stroke({ color: '#101827', width: 2 }) }), zIndex: 60 }));
      source.addFeature(feature);
    });
  }, [meta, start, goal, routes, selected, visibleRoutes]);

  function handleProfileHover(sample) {
    if (!meta || !cursorLayerSource.current || !sample) return;
    cursorLayerSource.current.clear();
    const marker = new Feature(new Point(toMap(sample.row, sample.col, meta.rows)));
    marker.setStyle(new Style({ image: new CircleStyle({ radius: 9, fill: new Fill({ color: '#ffffff' }), stroke: new Stroke({ color: '#ff9a1f', width: 4 }) }) }));
    cursorLayerSource.current.addFeature(marker);
  }
  function clearProfileHover() { cursorLayerSource.current?.clear(); }

  async function calculate() {
    if (!start || !goal || loading) return;
    const id = ++requestRef.current;
    setLoading(true); setError(''); setRoutes(null); setProfileData(null);
    clearProfileHover();
    try {
      const response = await fetch(`${API}/routes/compare`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ start_row: start[0], start_col: start[1], goal_row: goal[0], goal_col: goal[1] }),
      });
      const json = await response.json();
      if (!response.ok) throw new Error(typeof json.detail === 'string' ? json.detail : JSON.stringify(json.detail));
      if (id !== requestRef.current) return;
      setRoutes(json.profiles); setSelected('equilibrada');
    } catch (err) { if (id === requestRef.current) setError(err.message); }
    finally { if (id === requestRef.current) setLoading(false); }
  }

  useEffect(() => {
    clearProfileHover();
    if (!routes || !start || !goal) {
      setProfileData(null); setProfileLoading(false); setProfileError(''); return;
    }
    const controller = new AbortController();
    setProfileLoading(true); setProfileData(null); setProfileError('');
    fetch(`${API}/routes/profile`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: controller.signal,
      body: JSON.stringify({ start_row: start[0], start_col: start[1], goal_row: goal[0], goal_col: goal[1], profile: selected }),
    }).then(async response => {
      const json = await response.json();
      if (!response.ok) throw new Error(typeof json.detail === 'string' ? json.detail : JSON.stringify(json.detail));
      return json;
    }).then(json => { if (!controller.signal.aborted) setProfileData(json); })
      .catch(err => { if (!controller.signal.aborted && err.name !== 'AbortError') setProfileError(err.message); })
      .finally(() => { if (!controller.signal.aborted) setProfileLoading(false); });
    return () => controller.abort();
  }, [routes, start, goal, selected]);

  // Regreso directo a 2D. Escape no altera rutas, perfil ni puntos.
  useEffect(() => {
    if (!view3D) return;
    function onEscape(event) {
      if (event.key === 'Escape') { setView3D(false); setExpanded(profileBefore3D); }
    }
    window.addEventListener('keydown', onEscape);
    return () => window.removeEventListener('keydown', onEscape);
  }, [view3D, profileBefore3D]);

  useEffect(() => { const id = requestAnimationFrame(() => mapRef.current?.updateSize()); return () => cancelAnimationFrame(id); }, [expanded, meta, sidebarOpen, view3D]);

  function reset() {
    requestRef.current += 1;
    pointRef.current = { start: null, goal: null };
    setStart(null); setGoal(null); setRoutes(null); setLoading(false); setError('');
    setProfileData(null); setProfileLoading(false); setProfileError(''); clearProfileHover();
  }

  const selectedRoute = routes?.[selected];
  const stats = selectedRoute?.stats;
  const startKm = stats ? (stats.distance_m / 1000).toFixed(3) : '—';
  const lowRisk = stats ? fmt(stats.risk_percent?.['1']) : '—';
  const moderateRisk = stats ? fmt(stats.risk_percent?.['2']) : '—';
  const highRisk = stats ? fmt(stats.risk_percent?.['3']) : '—';
  const backTo2D = () => { setView3D(false); setExpanded(profileBefore3D); };
  const open3D = () => { clearProfileHover(); setProfileBefore3D(expanded); setExpanded(false); setView3D(true); };

  return <div className="app mars-v5 mars-v6 mars-v61">
    <header className="mission-header">
      <div className="mission-brand"><span className="brand-mark">M</span><div><b>MARS NAV</b><span>JEZERO / MISSION CONTROL / EXPERIMENTAL</span></div></div>
      <div className="mission-head-right"><span className="mission-status"><i /> API {meta ? 'CONECTADA' : 'SIN VERIFICAR'}</span><span className="mission-tag">SPACE APPS 2026 · PROTOTIPO INDEPENDIENTE</span></div>
    </header>
    <div className="mission-ribbon"><span>MISSION 01</span><span>REGIÓN DE ANÁLISIS: JEZERO</span><span>COORDENADAS: CUADRÍCULA LOCAL</span><span className="mission-ribbon-warning">REGISTRO HiRISE PENDIENTE DE VALIDACIÓN</span></div>
    <main className={sidebarOpen ? 'sidebar-open' : 'sidebar-closed'}>
      <aside>
        <div className="sidebar-caption">OPERACIONES / ROUTE PLANNING</div><h2>Planificador EVA</h2>
        <p>Selecciona primero el inicio y después el destino haciendo clic en el mapa.</p>
        <div className="coord"><span>Inicio</span><strong>{start ? `Fila ${start[0]}, col. ${start[1]}` : 'Sin seleccionar'}</strong></div>
        <div className="coord"><span>Destino</span><strong>{goal ? `Fila ${goal[0]}, col. ${goal[1]}` : 'Sin seleccionar'}</strong></div>
        <button onClick={calculate} disabled={!start || !goal || loading}>{loading ? 'Calculando rutas…' : 'Calcular tres rutas'}</button>
        <button className="secondary" onClick={reset}>Restablecer</button>
        {error && <p className="error" role="alert">{error}</p>}
        <h3>Capas del mapa</h3>
        <div className="mars-layer-panel">
          <div className="mars-layer-modes">
            {[['ortho', 'Ortoimagen'], ['risk', 'Riesgos'], ['both', 'Combinado']].map(([id, label]) => <button key={id} type="button" className={`mars-layer-button ${mode === id ? 'is-active' : ''}`} onClick={() => setMode(id)}>{label}</button>)}
          </div>
          {mode === 'both' && <div className="mars-opacity-control"><div className="mars-opacity-heading"><span>Opacidad de riesgos</span><strong>{opacity}%</strong></div><input type="range" min="0" max="100" step="5" value={opacity} onChange={e => setOpacity(Number(e.target.value))} /></div>}
          <div className="geology-toggle-row">
            <label className="geology-switch"><input type="checkbox" checked={showGeology} onChange={e => setShowGeology(e.target.checked)} /> Mostrar geología USGS</label>
            <small>{geologyStatus}</small>
          </div>
          <small className="mars-layer-note">Ortoimagen HiRISE · Alineación provisional</small>
          {orthoError && <p className="error">No se pudo cargar la ortoimagen. Comprueba public/maps.</p>}
          {riskImageError && <p className="error">No se pudo cargar la capa de riesgos desde FastAPI.</p>}
        </div>
        <h3>Geología científica</h3>
        <div className="geology-info-card">
          {geologyFeatures.length ? <>
            <strong>{geologyInfo?.symbol || geologyFeatures[0]?.symbol}</strong>
            <span>{geologyInfo?.name || geologyFeatures[0]?.name}</span>
            <small>{geologyInfo ? 'Unidad consultada con clic en el mapa' : 'Unidad presente en la ventana de análisis'}</small>
          </> : <span>{geologyStatus}</span>}
          <small>USGS SIM 3464 · Escala 1:75.000. No es un mapa de obstáculos EVA ni una validación métrica de los contactos.</small>
        </div>
        <h3>Resumen de misión</h3>
        <div className="mission-summary-side" aria-live="polite">
          <div className="mission-summary-route"><span>RUTA SELECCIONADA</span><strong style={{ color: COLORS[selected] }}>{NAMES[selected].toUpperCase()}</strong></div>
          <div className="mission-summary-grid">
            <div><span>Distancia</span><strong>{startKm} {stats ? 'km' : ''}</strong></div>
            <div><span>Ascenso</span><strong>{stats ? fmt(stats.ascent_m) + ' m' : '—'}</strong></div>
            <div><span>Descenso</span><strong>{stats ? fmt(stats.descent_m) + ' m' : '—'}</strong></div>
            <div><span>Pendiente baja</span><strong>{lowRisk}{stats ? '%' : ''}</strong></div>
            <div><span>Moderada</span><strong>{moderateRisk}{stats ? '%' : ''}</strong></div>
            <div><span>Alta</span><strong>{highRisk}{stats ? '%' : ''}</strong></div>
          </div>
          {!stats && <small>Calcula una ruta para ver sus indicadores.</small>}
        </div>
        <h3>Comparación de rutas</h3>
        {routes ? ORDER.map(name => {
          const route = routes[name];
          if (!route) return null;
          const stats = route.stats;
          const risk = stats.risk_percent || {};
          return <div key={name} className={`route ${selected === name ? 'active' : ''}`} role="button" tabIndex={0} onClick={() => setSelected(name)} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSelected(name); } }}>
            <div className="mars-route-heading"><strong style={{ color: COLORS[name] }}>{NAMES[name].toUpperCase()}</strong><span>{fmt(stats.distance_m / 1000, 3)} km</span></div>
            <small>Ascenso: {fmt(stats.ascent_m)} m · Descenso: {fmt(stats.descent_m)} m</small>
            <div className="mars-risk-bar">{[1, 2, 3].map(category => <div key={category} className={`mars-risk-${category}`} style={{ width: `${Number(risk[category] ?? 0)}%` }} />)}</div>
            <small>Baja: {fmt(risk[1])}% · Moderada: {fmt(risk[2])}% · Alta: {fmt(risk[3])}%</small>
            <label className="mars-route-visibility" onClick={e => e.stopPropagation()}><input type="checkbox" checked={visibleRoutes[name]} onChange={() => setVisibleRoutes(previous => ({ ...previous, [name]: !previous[name] }))} /> Mostrar ruta</label>
          </div>;
        }) : <p className="muted">Sin rutas calculadas.</p>}
        <p className="notice">Riesgos experimentales por pendiente; la alineación HiRISE aún es provisional. No apto para navegación EVA real.</p>
      </aside>
      <section className={`mars-map-section ${expanded ? 'mars-profile-is-open' : ''}`}>
        <div className={`mars-map-stage ${view3D ? 'is-3d' : ''}`}>
          <div className="map" ref={mapEl} style={{display:view3D?'none':'block'}} />
          {view3D && <Terrain3D routes={routes} selected={selected} visibleRoutes={visibleRoutes} start={start} goal={goal} />}
          {!view3D && <button type="button" className="mission-view-toggle" onClick={open3D}>Ver terreno 3D</button>}
          {view3D && <button type="button" className="mission-return-2d" onClick={backTo2D}>← Volver al mapa 2D</button>}
          <button type="button" className="mission-sidebar-toggle" onClick={() => setSidebarOpen(x => !x)} aria-label={sidebarOpen ? 'Contraer panel de planificación' : 'Mostrar panel de planificación'}>{sidebarOpen ? '‹' : '›'}</button>
          {!view3D && <div className="mission-map-top"><span className="mission-map-kicker">ORBITAL VIEW / HIRISE</span><strong>JEZERO EXPLORATION ZONE</strong><small>REGIÓN ANALIZADA ≈ 2 × 2 KM · DEM 1,01 M/PX</small></div>}
          {!view3D && <div className="mission-cursor">{cursorCell ? `PÍXEL · FILA ${cursorCell[0]} / COL ${cursorCell[1]}` : 'MUEVE EL CURSOR SOBRE EL TERRENO'} <span>●</span> {start && goal ? '2 PUNTOS' : start ? '1 PUNTO' : 'SIN PUNTOS'}</div>}
          {!view3D && <div className="legend"><span><i className="green" />0–5°</span><span><i className="yellow" />5–10°</span><span><i className="orange" />10–15°</span><span><i className="red" />Más de 15°</span></div>}
        </div>
        <div className="mars-bottom-panel">
          <button type="button" className="mars-bottom-toggle" onClick={() => { clearProfileHover(); setExpanded(value => !value); }} aria-expanded={expanded}>
            <span>Perfil topográfico · {NAMES[selected]}</span><span>{expanded ? 'Ocultar ▾' : 'Expandir ▴'}</span>
          </button>
          {expanded && <ElevationProfile key={`${selected}-${start?.join('-')}-${goal?.join('-')}`} data={profileData} loading={profileLoading} error={profileError} onHoverPoint={handleProfileHover} onLeavePoint={clearProfileHover} />}
        </div>
      </section>
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
