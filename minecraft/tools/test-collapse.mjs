#!/usr/bin/env node
// Unit tests for the structural-collapse flood fill (no DOM / no Three.js needed).
//   node tools/test-collapse.mjs
import { findCollapsingBlocks } from '../src/collapse.js';
import { B } from '../src/blocks.js';

let failed = 0;
const check = (name, cond, extra = '') => {
  if (cond) console.log(`  ✅ ${name}`);
  else { console.log(`  ❌ ${name} ${extra}`); failed++; }
};

// A tiny stand-in for World: a Set of filled cells + a solid ground plane.
function makeWorld(groundY = 9) {
  const cells = new Map();
  const key = (x, y, z) => `${x},${y},${z}`;
  return {
    cells,
    groundY,
    getBlock(x, y, z) {
      if (y <= this.groundY) return B.STONE;
      return cells.get(key(x, y, z)) ?? 0;
    },
    set(x, y, z, id = B.COBBLE) { cells.set(key(x, y, z), id); },
    clear(x, y, z) { cells.delete(key(x, y, z)); },
    box(x0, y0, z0, x1, y1, z1, id = B.COBBLE) {
      for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) for (let z = z0; z <= z1; z++) this.set(x, y, z, id);
    },
  };
}

console.log('structural collapse');

// 1. removing the whole bottom course of a wall drops the courses above it
{
  const w = makeWorld(9);
  w.box(0, 10, 0, 2, 14, 2);                 // 3×5×3 wall standing on the ground
  for (let x = 0; x <= 2; x++) for (let z = 0; z <= 2; z++) w.clear(x, 10, z);
  const cells = findCollapsingBlocks(w, 1, 10, 1, { heightLimit: 64 });
  check('wall above a removed base course collapses', cells.length === 36, `(got ${cells.length}, expected 36)`);
  check('every falling block is above the cut', cells.every(([, y]) => y >= 11));
}

// 2. a wall still resting on its base does not collapse
{
  const w = makeWorld(9);
  w.box(0, 10, 0, 2, 14, 2);
  w.clear(1, 10, 1);                          // single hole in the bottom course
  const cells = findCollapsingBlocks(w, 1, 10, 1, { heightLimit: 64 });
  check('anchored wall stays up (only the loose column above falls)',
    cells.length === 4 && cells.every(([x, , z]) => x === 1 && z === 1), `(got ${JSON.stringify(cells)})`);
}

// 3. nothing above the removed block → nothing falls
{
  const w = makeWorld(9);
  const cells = findCollapsingBlocks(w, 4, 10, 4, { heightLimit: 64 });
  check('no blocks above a hole → no collapse', cells.length === 0);
}

// 4. a floating slab attached to the far terrain is reported as anchored
{
  const w = makeWorld(9);
  w.box(-20, 12, -1, 20, 12, 1);              // long floating bridge
  w.set(-20, 11, 0, B.COBBLE);                // ...propped up far away
  const cells = findCollapsingBlocks(w, 0, 11, 0, { heightLimit: 64 });
  check('structure reaching the search boundary counts as anchored', cells.length === 0, `(got ${cells.length})`);
}

// 5. a free-floating 2×2×2 chunk with nothing under it detaches as a whole
{
  const w = makeWorld(9);
  w.box(0, 20, 0, 1, 21, 1);
  const cells = findCollapsingBlocks(w, 0, 19, 0, { heightLimit: 64 });
  check('floating chunk is detected', cells.length === 8, `(got ${cells.length})`);
}

// 6. bedrock never falls
{
  const w = makeWorld(9);
  w.box(0, 20, 0, 1, 21, 1, B.BEDROCK);
  const cells = findCollapsingBlocks(w, 0, 19, 0, { heightLimit: 64 });
  check('bedrock is ignored', cells.length === 0, `(got ${cells.length})`);
}

console.log(failed ? `\n${failed} test(s) failed` : '\nall collapse tests passed');
process.exit(failed ? 1 : 0);
