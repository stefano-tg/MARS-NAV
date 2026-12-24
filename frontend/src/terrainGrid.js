// Reproduce np.linspace(0, size-1, count).round() in build_v9_ctx.py.
// The V9 mesh has nonuniform 5/6-cell intervals, not uniformly spaced edges.
function samples(size, count) {
  return Array.from({length: count}, (_, i) => {
    const v = i * ((size - 1) / (count - 1));
    return v % 1 === 0.5 ? Math.round(v / 2) * 2 : Math.round(v);
  });
}

function interval(axis, value) {
  let lo = 0, hi = axis.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (axis[mid] <= value) lo = mid;
    else hi = mid;
  }
  return [lo, Math.min(1, Math.max(0, (value - axis[lo]) / (axis[hi] - axis[lo])))];
}

export function terrainGrid(data) {
  const rows = samples(data.sourceRows, data.rows);
  const cols = samples(data.sourceCols, data.cols);
  const z = (r,c) => data.elevations[r*data.cols+c];
  // Same two triangles as the rendered mesh, split from lower left to upper right.
  function elevation(row,col) {
    const [r,v] = interval(rows,row), [c,u] = interval(cols,col);
    return u + v <= 1
      ? (1-u-v)*z(r,c) + u*z(r,c+1) + v*z(r+1,c)
      : (u+v-1)*z(r+1,c+1) + (1-u)*z(r+1,c) + (1-v)*z(r,c+1);
  }
  const x = col => (col + .5 - data.sourceCols/2) * data.pixelSizeX;
  const south = row => (row + .5 - data.sourceRows/2) * data.pixelSizeY;
  return {rows,cols,elevation,x,south};
}
