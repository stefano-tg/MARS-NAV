import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import './terrain3d.css';

const ROUTE_COLORS = { corta: '#36e5ed', equilibrada: '#4068ff', conservadora: '#ff4fc3' };
const ROUTE_KEYS = ['corta', 'equilibrada', 'conservadora'];

function colorForElevation(elevation, min, max) {
  const t = Math.max(0, Math.min(1, (elevation - min) / Math.max(0.001, max - min)));
  return new THREE.Color().setRGB(0.14 + 0.49 * t, 0.22 + 0.41 * t, 0.20 + 0.30 * t);
}

function colorForRisk(risk) {
  return new THREE.Color(({1:'#218b64',2:'#f2c94c',3:'#ea8b3c',4:'#c3444d',0:'#5a6170'})[risk] || '#5a6170');
}

function sampleHeight(terrain, row, col) {
  const r = Math.max(0, Math.min(terrain.rows - 1, row / (terrain.sourceRows - 1) * (terrain.rows - 1)));
  const c = Math.max(0, Math.min(terrain.cols - 1, col / (terrain.sourceCols - 1) * (terrain.cols - 1)));
  const r0 = Math.floor(r), c0 = Math.floor(c);
  const r1 = Math.min(terrain.rows - 1, r0 + 1), c1 = Math.min(terrain.cols - 1, c0 + 1);
  const dr = r - r0, dc = c - c0;
  const at = (rr,cc) => terrain.elevations[rr * terrain.cols + cc];
  return at(r0,c0)*(1-dr)*(1-dc) + at(r0,c1)*(1-dr)*dc + at(r1,c0)*dr*(1-dc) + at(r1,c1)*dr*dc;
}

function toXYZ(terrain, row, col, exag, offset = 0) {
  return new THREE.Vector3(
    (col - (terrain.sourceCols - 1)/2) * terrain.pixelSizeX,
    (sampleHeight(terrain, row, col) - terrain.minElevation) * exag + offset,
    (row - (terrain.sourceRows - 1)/2) * terrain.pixelSizeY,
  );
}

export default function Terrain3D({ routes, selected, visibleRoutes, start, goal }) {
  const container = useRef(null);
  const sceneRef = useRef(null);
  const [terrain, setTerrain] = useState(null);
  const [error, setError] = useState('');
  const [displayMode, setDisplayMode] = useState('relief');
  const [exaggeration, setExaggeration] = useState(5);
  const [showRoutes, setShowRoutes] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    fetch('/maps/jezero_terrain_3d.json', { signal: controller.signal })
      .then(async response => { if (!response.ok) throw Error(`HTTP ${response.status} — falta exportar la malla 3D`); return response.json(); })
      .then(json => {
        if (json.schema !== 'marsnav.terrain.v1' || json.elevations?.length !== json.rows * json.cols || json.riskClasses?.length !== json.rows * json.cols) {
          throw Error('Formato del archivo de terreno incompatible');
        }
        if (!controller.signal.aborted) setTerrain(json);
      })
      .catch(e => { if (e.name !== 'AbortError') setError(e.message); });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!terrain || !container.current) return;
    const root = container.current;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#09131d');
    scene.fog = new THREE.Fog('#09131d', 2600, 4800);
    const camera = new THREE.PerspectiveCamera(47, 1, 2, 7500);
    camera.position.set(1450, 1450, 1550);
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    root.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.075;
    controls.minDistance = 180;
    controls.maxDistance = 5200;
    controls.maxPolarAngle = Math.PI * 0.48;
    controls.target.set(0, (terrain.maxElevation - terrain.minElevation) * 1.6, 0);
    controls.update();
    scene.add(new THREE.HemisphereLight('#c5dcff', '#4f3421', 2.0));
    const sun = new THREE.DirectionalLight('#fff0d6', 2.1);
    sun.position.set(-850, 1800, -650);
    scene.add(sun);

    const width = (terrain.sourceCols - 1) * terrain.pixelSizeX;
    const depth = (terrain.sourceRows - 1) * terrain.pixelSizeY;
    const geometry = new THREE.BufferGeometry();
    const positions = new Float32Array(terrain.rows * terrain.cols * 3);
    const colors = new Float32Array(terrain.rows * terrain.cols * 3);
    const riskColors = new Float32Array(terrain.rows * terrain.cols * 3);
    const uvs = new Float32Array(terrain.rows * terrain.cols * 2);
    const indices = [];
    for (let r = 0; r < terrain.rows; r++) {
      for (let c = 0; c < terrain.cols; c++) {
        const i = r * terrain.cols + c;
        const elev = terrain.elevations[i];
        positions[3*i] = (c/(terrain.cols-1) - 0.5) * width;
        positions[3*i+1] = elev - terrain.minElevation;
        positions[3*i+2] = (r/(terrain.rows-1) - 0.5) * depth;
        const normal = colorForElevation(elev, terrain.minElevation, terrain.maxElevation);
        const danger = colorForRisk(terrain.riskClasses[i]);
        colors.set(normal.toArray(), 3*i);
        riskColors.set(danger.toArray(), 3*i);
        uvs[2*i] = c/(terrain.cols-1);
        uvs[2*i+1] = 1-r/(terrain.rows-1);
        if (r < terrain.rows-1 && c < terrain.cols-1) {
          const below = i+terrain.cols;
          indices.push(i,below,i+1, i+1,below,below+1);
        }
      }
    }
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    geometry.setIndex(indices);
    geometry.computeVertexNormals();
    const material = new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 0.92, metalness: 0 });
    const mesh = new THREE.Mesh(geometry, material);
    scene.add(mesh);
    const border = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(width, 1, depth)), new THREE.LineBasicMaterial({ color:'#506274', transparent:true, opacity:0.45 }));
    border.position.y = -3;
    scene.add(border);

    let texture = null;
    const onTexture = new THREE.TextureLoader();
    onTexture.load('/maps/jezero_ortho.png', tex => {
      if (!sceneRef.current || sceneRef.current.scene !== scene) { tex.dispose(); return; }
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = Math.min(renderer.capabilities.getMaxAnisotropy(), 8);
      texture = tex;
      sceneRef.current.applyMaterial();
    }, undefined, () => {});

    function render() {
      if (!root.isConnected) return;
      renderer.render(scene, camera);
    }
    let raf = 0;
    function drawLoop() {
      raf = requestAnimationFrame(drawLoop);
      if (controls.update()) render();
    }
    const resize = () => {
      const w = Math.max(root.clientWidth, 1), h = Math.max(root.clientHeight, 1);
      camera.aspect = w/h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      render();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(root);
    controls.addEventListener('change', render);
    sceneRef.current = { scene, camera, renderer, controls, mesh, material, geometry, colors, riskColors, terrain, texture: () => texture,
      applyMaterial: () => {
        if (!sceneRef.current || sceneRef.current.scene !== scene) return;
        const shown = sceneRef.current.mode;
        const tex = shown === 'ortho' ? texture : null;
        material.map = tex;
        material.vertexColors = !tex;
        geometry.getAttribute('color').array.set(shown === 'risk' ? riskColors : colors);
        geometry.getAttribute('color').needsUpdate = true;
        material.needsUpdate = true;
        render();
      }, render };
    resize();
    drawLoop();
    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
      controls.removeEventListener('change', render);
      controls.dispose();
      sceneRef.current = null;
      scene.traverse(obj => {
        if (obj.userData?.marsDynamic) {
          obj.geometry?.dispose();
          obj.material?.dispose();
        }
      });
      geometry.dispose();material.dispose();
      border.geometry.dispose();border.material.dispose();
      if (texture) texture.dispose();
      renderer.dispose();
      root.removeChild(renderer.domElement);
    };
  }, [terrain]);

  useEffect(() => {
    const item = sceneRef.current;
    if (!item) return;
    const pos = item.geometry.getAttribute('position');
    for (let i=0;i<terrain.elevations.length;i++) pos.array[i*3+1] = (terrain.elevations[i]-terrain.minElevation)*exaggeration;
    pos.needsUpdate = true;
    item.geometry.computeVertexNormals();
    item.mode=displayMode;
    item.applyMaterial();
  }, [terrain, exaggeration, displayMode]);

  useEffect(() => {
    const item = sceneRef.current;
    if (!item || !terrain) return;
    const { scene } = item;
    const previous = scene.children.filter(child => child.userData?.marsDynamic);
    previous.forEach(obj => { scene.remove(obj);obj.geometry?.dispose();obj.material?.dispose(); });
    const addSphere = (pixel, color, radius) => {
      if (!pixel || !Array.isArray(pixel)) return;
      const p = toXYZ(terrain, pixel[0], pixel[1], exaggeration, 10);
      const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 12, 12), new THREE.MeshBasicMaterial({ color }));
      mesh.position.copy(p);
      mesh.userData.marsDynamic = true;
      scene.add(mesh);
    };
    if (showRoutes && routes) {
      ROUTE_KEYS.forEach(name => {
        const path = routes[name]?.path;
        if (!visibleRoutes[name] || !Array.isArray(path) || path.length < 2) return;
        const step = Math.max(1, Math.floor(path.length / 650));
        const pixels = path.filter((_,i) => i % step === 0);
        if (pixels[pixels.length-1] !== path[path.length-1]) pixels.push(path[path.length-1]);
        const coords = pixels.map(([row,col]) => toXYZ(terrain,row,col,exaggeration,name === selected ? 12 : 9));
        const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(coords), new THREE.LineBasicMaterial({ color:ROUTE_COLORS[name], transparent:true, opacity:name === selected?1:0.70, depthTest:false }));
        line.renderOrder = name===selected ? 4 : 3;
        line.userData.marsDynamic=true;
        scene.add(line);
      });
    }
    addSphere(start,'#ffffff',11);
    addSphere(goal,'#ffb05e',11);
    item.render();
  }, [terrain, routes, selected, visibleRoutes, start, goal, showRoutes, exaggeration]);

  return <div className="mars3d-root">
    <div ref={container} className="mars3d-canvas" />
    {!terrain && <div className="mars3d-loading">{error ? `Error de terreno: ${error}` : 'Cargando elevaciones del DEM…'}</div>}
    <div className="mars3d-toolbar">
      <div className="mars3d-mode-row"><button className={displayMode==='relief'?'active':''} onClick={()=>setDisplayMode('relief')}>Relieve</button><button className={displayMode==='risk'?'active':''} onClick={()=>setDisplayMode('risk')}>Pendientes</button><button className={displayMode==='ortho'?'active':''} onClick={()=>setDisplayMode('ortho')}>HiRISE</button></div>
      <label className="mars3d-slider">Exageración vertical: <strong>×{exaggeration}</strong><input type="range" min="1" max="12" step="1" value={exaggeration} onChange={e=>setExaggeration(Number(e.target.value))}/></label>
      <label className="mars3d-show"><input type="checkbox" checked={showRoutes} onChange={e=>setShowRoutes(e.target.checked)}/> Dibujar rutas 3D</label>
      <button className="mars3d-reset" onClick={() => { if (!sceneRef.current) return; const {camera,controls,render} = sceneRef.current; camera.position.set(1450,1450,1550); controls.target.set(0, (terrain.maxElevation-terrain.minElevation)*1.6, 0); controls.update(); render(); }}>Restablecer cámara</button>
    </div>
    <div className="mars3d-footnote">Arrastra para rotar · Rueda para zoom · Clic derecho para desplazar · DEM reducido a {terrain?.rows || '…'} × {terrain?.cols || '…'} puntos · Textura HiRISE provisional</div>

  </div>;
}
