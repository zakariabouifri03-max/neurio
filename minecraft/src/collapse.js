// Structural integrity check for voxel walls.
// Pulled out of game.js so it can be unit-tested without a DOM.
import { B, BLOCKS, isSolid } from './blocks.js';

const NEIGHBOURS = [[0, 1, 0], [1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1]];

/**
 * Flood-fill the blocks that lost their support around a removed block.
 * Returns [] if the structure is still anchored (or if it is too big to matter),
 * otherwise the list of [x, y, z] blocks that should fall.
 *
 * @param {object} world     object exposing getBlock(x, y, z)
 * @param {number} ox,oy,oz  coordinates of the block that was just removed
 * @param {object} [opts]    { maxCells = 170, radius = 6, height = 13, heightLimit = 64 }
 */
export function findCollapsingBlocks(world, ox, oy, oz, opts = {}) {
  const maxCells = opts.maxCells ?? 170;
  const R_XZ = opts.radius ?? 6;
  const R_UP = opts.height ?? 13;
  const heightLimit = opts.heightLimit ?? 64;

  const key = (x, y, z) => `${x},${y},${z}`;
  const visited = new Set();
  const queue = [];

  const supported = (x, y, z) => {
    const below = world.getBlock(x, y - 1, z);
    return isSolid(below) && below !== B.WATER;
  };

  const canTraverse = (x, y, z) => {
    if (Math.abs(x - ox) > R_XZ || Math.abs(z - oz) > R_XZ) return false;
    if (y > oy + R_UP || y <= 1 || y >= heightLimit) return false;
    const id = world.getBlock(x, y, z);
    if (!isSolid(id) || id === B.BEDROCK || id === B.WATER || BLOCKS[id]?.cross) return false;
    // resting on solid ground = anchored
    if (supported(x, y, z) && !visited.has(key(x, y - 1, z))) return false;
    return true;
  };

  const seeds = [[0, 1, 0], [1, 1, 0], [-1, 1, 0], [0, 1, 1], [0, 1, -1],
                 [1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1]];
  for (const [dx, dy, dz] of seeds) {
    const x = ox + dx, y = oy + dy, z = oz + dz;
    if (!visited.has(key(x, y, z)) && canTraverse(x, y, z)) {
      visited.add(key(x, y, z));
      queue.push([x, y, z]);
    }
  }

  const cells = [];
  for (let qi = 0; qi < queue.length && visited.size < maxCells; qi++) {
    const [x, y, z] = queue[qi];
    cells.push([x, y, z]);
    // reached the edge of the search box → probably connected to the terrain
    if (Math.abs(x - ox) >= R_XZ || Math.abs(z - oz) >= R_XZ || y >= oy + R_UP) return [];
    if (supported(x, y, z) && !visited.has(key(x, y - 1, z))) return [];
    for (const [dx, dy, dz] of NEIGHBOURS) {
      const nx = x + dx, ny = y + dy, nz = z + dz, nk = key(nx, ny, nz);
      if (!visited.has(nk) && canTraverse(nx, ny, nz)) {
        visited.add(nk);
        queue.push([nx, ny, nz]);
      }
    }
  }
  return cells;
}
