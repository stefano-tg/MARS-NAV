import React, { useState } from 'react';

const WIDTH = 1040;
const HEIGHT = 270;
const MARGIN = { left: 72, right: 24, top: 20, bottom: 42 };

export default function ElevationProfile({ data, loading, error, onHoverPoint, onLeavePoint }) {
  const [hoverIndex, setHoverIndex] = useState(null);
  const samples = data?.samples ?? [];
  if (loading) return <div className="mars-profile-status">Calculando perfil topográfico…</div>;
  if (error) return <div className="mars-profile-status mars-profile-error">{error}</div>;
  if (!samples.length) return <div className="mars-profile-status">Calcula las rutas para consultar su perfil de elevación.</div>;

  const plotWidth = WIDTH - MARGIN.left - MARGIN.right;
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const maxDistance = Math.max(Number(data.stats.distance_m), 0.001);
  const heights = samples.map(p => Number(p.elevation_m));
  const minElevation = Math.min(...heights);
  const maxElevation = Math.max(...heights);
  const padding = Math.max((maxElevation - minElevation) * 0.12, 1);
  const low = minElevation - padding;
  const high = maxElevation + padding;
  const xOf = d => MARGIN.left + Number(d) / maxDistance * plotWidth;
  const yOf = elev => MARGIN.top + (high - Number(elev)) / (high - low) * plotHeight;
  const polyline = samples.map(p => `${xOf(p.distance_m)},${yOf(p.elevation_m)}`).join(' ');
  const active = hoverIndex === null ? null : samples[hoverIndex];

  function handlePointerMove(event) {
    const rect = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width * WIDTH;
    const distance = Math.max(0, Math.min(maxDistance, (x - MARGIN.left) / plotWidth * maxDistance));
    let lowIndex = 0, highIndex = samples.length - 1;
    while (lowIndex < highIndex) {
      const mid = Math.floor((lowIndex + highIndex) / 2);
      if (Number(samples[mid].distance_m) < distance) lowIndex = mid + 1;
      else highIndex = mid;
    }
    const idx = lowIndex > 0 && Math.abs(samples[lowIndex - 1].distance_m - distance) < Math.abs(samples[lowIndex].distance_m - distance)
      ? lowIndex - 1 : lowIndex;
    if (idx !== hoverIndex) {
      setHoverIndex(idx);
      onHoverPoint?.(samples[idx]);
    }
  }

  function handlePointerLeave() {
    setHoverIndex(null);
    onLeavePoint?.();
  }

  return <div className="mars-profile-expanded">
    <div className="mars-profile-summary">
      <strong>Elevación · {data.profile}</strong>
      <span>{(data.stats.distance_m / 1000).toFixed(3)} km</span>
      <span>Inicio: {data.stats.start_elevation_m.toFixed(1)} m</span>
      <span>Final: {data.stats.end_elevation_m.toFixed(1)} m</span>
      <span>Ascenso: {data.stats.ascent_m.toFixed(1)} m</span>
      <span>Descenso: {data.stats.descent_m.toFixed(1)} m</span>
    </div>
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="mars-profile-svg" role="img"
      aria-label={`Perfil de elevación para la ruta ${data.profile}`}
      onPointerMove={handlePointerMove} onPointerLeave={handlePointerLeave}>
      {[0, 1, 2, 3, 4].map(i => {
        const elevation = low + (high - low) * i / 4;
        return <g key={i}>
          <line x1={MARGIN.left} x2={WIDTH - MARGIN.right} y1={yOf(elevation)} y2={yOf(elevation)} stroke="#385267" strokeDasharray="4 5" />
          <text x={MARGIN.left - 9} y={yOf(elevation) + 4} textAnchor="end" fill="#b6cbde" fontSize="12">{elevation.toFixed(0)} m</text>
        </g>;
      })}
      <polyline points={polyline} fill="none" stroke="#64d9f9" strokeWidth="2.7" strokeLinejoin="round" />
      <text x={MARGIN.left} y={HEIGHT - 7} fontSize="12" fill="#b6cbde">0 m</text>
      <text x={WIDTH - MARGIN.right} y={HEIGHT - 7} textAnchor="end" fontSize="12" fill="#b6cbde">{maxDistance.toFixed(0)} m</text>
      {active && <g>
        <line x1={xOf(active.distance_m)} x2={xOf(active.distance_m)} y1={MARGIN.top} y2={HEIGHT - MARGIN.bottom} stroke="#ffffff" strokeDasharray="5 5" />
        <circle cx={xOf(active.distance_m)} cy={yOf(active.elevation_m)} r="6" fill="#f8fafc" stroke="#0f172a" strokeWidth="2" />
      </g>}
    </svg>
    <div className="mars-profile-readout">
      {active
        ? `Distancia: ${active.distance_m.toFixed(1)} m · Elevación: ${active.elevation_m.toFixed(2)} m · Fila: ${active.row}, columna: ${active.col}`
        : 'Pasa el cursor sobre la curva para ubicar ese punto en el mapa.'}
    </div>
    <small className="mars-profile-disclaimer">Alturas del DEM HiRISE original. El valor máximo de pendiente local puede ser sensible al ruido del modelo. Visualización experimental; no apta para navegación EVA real.</small>
  </div>;
}
