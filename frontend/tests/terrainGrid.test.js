import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {terrainGrid} from '../src/terrainGrid.js';

test('height follows each mesh triangle with row south and column east', () => {
  const grid = terrainGrid({rows:2, cols:2, sourceRows:5, sourceCols:9,
    elevations:[0,8,40,80], pixelSizeX:10, pixelSizeY:5});
  assert.equal(grid.elevation(0,8),8);
  assert.equal(grid.elevation(4,0),40);
  assert.equal(grid.elevation(1,2),12);
  assert.equal(grid.elevation(2,4),24);
  assert.equal(grid.elevation(3,6),52);
  assert.equal(grid.x(4),0);
  assert.equal(grid.south(2),0);
  assert.equal(grid.south(4),10);
});

test('irregular V9 mesh matches source pixel centers and NumPy rounding', () => {
  const data = JSON.parse(readFileSync(new URL('../public/maps/jezero_ctx_terrain_v9.json',import.meta.url)));
  const grid = terrainGrid(data);
  assert.equal(grid.rows[90],507);
  assert.equal(grid.cols[79],446);
  assert.equal(grid.rows.at(-1),1013);
  assert.equal(grid.cols.at(-1),891);
  assert.deepEqual(terrainGrid({sourceRows:6,sourceCols:8,rows:3,cols:3}).rows,[0,2,5]);
  for (const [i,r] of grid.rows.entries()) {
    for (const [j,c] of grid.cols.entries()) {
      assert.equal(grid.elevation(r,c),data.elevations[i*data.cols+j]);
    }
  }
});
