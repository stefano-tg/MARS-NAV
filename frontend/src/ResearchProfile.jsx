import React from 'react';

export default function ResearchProfile({ samples }) {
  const heights = samples.map(p => p.elevation_m);
  const low = Math.floor(Math.min(...heights));
  const high = Math.max(low + 1, Math.ceil(Math.max(...heights)));
  const distance = samples.at(-1).distance_m;
  if (!distance) return <p>Los puntos coinciden. No hay tramos para calcular pendientes.</p>;
  const x = d => 84 + 670 * d / distance;
  const y = z => 143 - 118 * (z - low) / (high - low);
  const line = samples.map(p => [x(p.distance_m), y(p.elevation_m)].join(',')).join(' ');
  return <svg viewBox="0 0 820 205" role="img" aria-label="Elevación del DEM en metros frente a distancia horizontal en metros"
    className="mini-profile" style={{height:'auto',display:'block',color:'#bcd6e7',fontSize:14}}>
    <g fill="currentColor">
      <text x="8" y="16">Elevación (m)</text>
      {[0,.25,.5,.75,1].map(t => {
        const z = low + (high-low)*t;
        return <g key={t}>
          <line x1="84" x2="754" y1={y(z)} y2={y(z)} stroke="#29485f"/>
          <text x="77" textAnchor="end" y={y(z)+5}>{z.toFixed(high-low < 5 ? 2 : 0)}</text>
          <text x={x(distance*t)} textAnchor="middle" y="165">{(distance*t).toFixed(0)}</text>
        </g>;
      })}
      <path d="M84 25 V143 H754" stroke="currentColor" fill="none"/>
      <text x="419" y="193" textAnchor="middle">Distancia horizontal acumulada (m)</text>
    </g>
    <polyline points={line} fill="none" stroke="#5cd9f5" strokeWidth="2.4"/>
  </svg>;
}
