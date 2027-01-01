// neurio Craft — main game: renderer, first-person physics, day/night,
// breaking/building, animals, particles, synth SFX, desktop + touch input.
import * as THREE from 'three';
import { Noise } from './noise.js';
import { B, BLOCKS, PLACEABLE, tileFor, isSolid } from './blocks.js';
import { buildAtlas, tileUV } from './textures.js';
import { World, CHUNK, HEIGHT, SEA, chunkKey } from './world.js';
import { buildChunkGeometries } from './mesher.js';
import { findCollapsingBlocks } from './collapse.js';

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const SEED = params.get('seed') || 'neurio-212';
const IS_TOUCH = matchMedia('(pointer: coarse)').matches || 'ontouchstart' in window;
const STORE_EDITS = `neurioCraft:edits:${SEED}`;

// ── saved player edits ────────────────────────────────────────────────────────
let editMap = new Map();
try { editMap = new Map(JSON.parse(localStorage.getItem(STORE_EDITS) || '[]')); } catch { editMap = new Map(); }
let saveTimer = 0;
function persistEdits() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    try { localStorage.setItem(STORE_EDITS, JSON.stringify([...editMap])); } catch { /* storage full */ }
  }, 700);
}

// ── renderer / scene ──────────────────────────────────────────────────────────
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;   // filmic = the "realistic" look
renderer.toneMappingExposure = 1.12;
renderer.outputColorSpace = THREE.SRGBColorSpace;
$('app').appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x87ceeb);
const camera = new THREE.PerspectiveCamera(75, innerWidth / innerHeight, 0.1, 1200);
camera.rotation.order = 'YXZ';

const hemi = new THREE.HemisphereLight(0xbfd9ff, 0x8a7a5f, 0.9);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xffffff, 2.4);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = sun.shadow.camera.bottom = -90;
sun.shadow.camera.right = sun.shadow.camera.top = 90;
sun.shadow.camera.near = 1; sun.shadow.camera.far = 320;
sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.6;
scene.add(sun, sun.target);

// ── textures & materials ──────────────────────────────────────────────────────
const { atlas, waterTex, cloudTex, icons } = buildAtlas();
const MAT = {
  opaque: new THREE.MeshStandardMaterial({ map: atlas, bumpMap: atlas, bumpScale: 0.6, vertexColors: true, roughness: 0.96, metalness: 0 }),
  trans: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, transparent: true, roughness: 0.12, metalness: 0.05, side: THREE.DoubleSide, depthWrite: false }),
  water: new THREE.MeshStandardMaterial({ map: waterTex, vertexColors: true, transparent: true, opacity: 0.72, roughness: 0.15, metalness: 0, side: THREE.DoubleSide, depthWrite: false }),
  plant: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, alphaTest: 0.45, side: THREE.DoubleSide, roughness: 1 }),
};

// ── survival items: blocks + tools ───────────────────────────────────────────
const TOOL = {
  pickaxe: { name: 'Iron Pickaxe', icon: '⛏️', speed: 2.6, damage: 3 },
  sword:   { name: 'Iron Sword',   icon: '⚔️', speed: 1.5, damage: 5 },
  axe:     { name: 'Iron Axe',     icon: '🪓', speed: 2.2, damage: 4 },
  torch:   { name: 'Torch',        icon: '🔥', speed: 1, damage: 1 },
  compass: { name: 'Compass',      icon: '🧭', speed: 1, damage: 1 },
  meat:    { name: 'Raw Meat',     icon: '🍖', speed: 1, damage: 1, food: true },
};
const TOOL_KEYS = Object.keys(TOOL);
const isBlockItem = (item) => typeof item === 'number';
const itemName = (item) => isBlockItem(item) ? BLOCKS[item].name : TOOL[item].name;
const itemIcon = (item) => isBlockItem(item) ? blockIcon(item) : TOOL[item].icon;

// Build a single textured cube using the same atlas tiles as the chunk mesher.
// Used for falling debris and the first-person held item.
const CUBE_FACES = [
  { dy: 0, shade: 0.78, c: [[0,1,0,0,1],[0,0,0,0,0],[0,1,1,1,1],[0,0,1,1,0]] },
  { dy: 0, shade: 0.78, c: [[1,1,1,0,1],[1,0,1,0,0],[1,1,0,1,0],[1,0,0,1,0]] },
  { dy: -1, shade: 0.55, c: [[1,0,1,1,0],[0,0,1,0,0],[1,0,0,1,1],[0,0,0,0,1]] },
  { dy: 1, shade: 1.0, c: [[0,1,1,1,1],[1,1,1,0,1],[0,1,0,1,0],[1,1,0,0,0]] },
  { dy: 0, shade: 0.66, c: [[1,0,0,0,0],[0,0,0,1,0],[1,1,0,0,1],[0,1,0,1,1]] },
  { dy: 0, shade: 0.66, c: [[0,0,1,0,0],[1,0,1,1,0],[0,1,1,0,1],[1,1,1,1,1]] },
];
function makeBlockGeometry(id) {
  const pos = [], uv = [], col = [], idx = [];
  let n = 0;
  for (const f of CUBE_FACES) {
    const [u0, v0, u1, v1] = tileUV(tileFor(id, f.dy));
    for (const [x, y, z, u, v] of f.c) {
      pos.push(x - 0.5, y - 0.5, z - 0.5);
      uv.push(u ? u1 : u0, v ? v1 : v0);
      col.push(f.shade, f.shade, f.shade);
    }
    idx.push(n, n + 1, n + 2, n + 2, n + 1, n + 3);
    n += 4;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  return g;
}
const geoCache = new Map();
const blockGeo = (id) => {
  if (!geoCache.has(id)) geoCache.set(id, makeBlockGeometry(id));
  return geoCache.get(id);
};

// ── world & chunk streaming ───────────────────────────────────────────────────
const world = new World(SEED, editMap);
const QUALITIES = { low: { R: 4, shadow: 1024, dpr: 1.25 }, med: { R: 6, shadow: 2048, dpr: 1.75 }, high: { R: 8, shadow: 2048, dpr: 2 } };
let quality = 'med';
try { quality = localStorage.getItem('neurioCraft:quality') || (IS_TOUCH ? 'low' : 'med'); } catch { quality = IS_TOUCH ? 'low' : 'med'; }
if (!QUALITIES[quality]) quality = 'med';
let R = QUALITIES[quality].R;
function applyQuality(q) {
  quality = q; try { localStorage.setItem('neurioCraft:quality', q); } catch { /* private mode */ }
  R = QUALITIES[q].R;
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, QUALITIES[q].dpr));
  if (sun.shadow.mapSize.x !== QUALITIES[q].shadow) {
    sun.shadow.mapSize.set(QUALITIES[q].shadow, QUALITIES[q].shadow);
    if (sun.shadow.map) { sun.shadow.map.dispose(); sun.shadow.map = null; }
  }
  scene.fog = new THREE.Fog(0x87ceeb, R * CHUNK * 0.52, R * CHUNK * 0.97);
}
applyQuality(quality);

const meshMap = new Map();   // key → THREE.Group
const dirty = new Set();     // chunk keys needing (re)meshing

function remeshChunk(cx, cz) {
  const key = chunkKey(cx, cz);
  const old = meshMap.get(key);
  if (old) { scene.remove(old); old.traverse((o) => o.geometry?.dispose()); meshMap.delete(key); }
  const geo = buildChunkGeometries(world, cx, cz);
  if (!geo) return;
  const grp = new THREE.Group();
  if (geo.opaque) { const m = new THREE.Mesh(geo.opaque, MAT.opaque); m.castShadow = m.receiveShadow = true; grp.add(m); }
  if (geo.trans) grp.add(new THREE.Mesh(geo.trans, MAT.trans));
  if (geo.water) grp.add(new THREE.Mesh(geo.water, MAT.water));
  if (geo.plant) { const m = new THREE.Mesh(geo.plant, MAT.plant); m.castShadow = true; grp.add(m); }
  scene.add(grp);
  meshMap.set(key, grp);
}

function updateChunks(centreX, centreZ, meshBudget = 1) {
  const pcx = Math.floor(centreX / CHUNK), pcz = Math.floor(centreZ / CHUNK);
  // 1) generate raw chunk data out to R+1 (mesher needs the border ring)
  const needData = [];
  for (let dz = -R - 1; dz <= R + 1; dz++) for (let dx = -R - 1; dx <= R + 1; dx++) {
    if (!world.chunks.has(chunkKey(pcx + dx, pcz + dz))) needData.push([dx * dx + dz * dz, pcx + dx, pcz + dz]);
  }
  needData.sort((a, b) => a[0] - b[0]);
  for (let i = 0; i < Math.min(3, needData.length); i++) world.getChunkData(needData[i][1], needData[i][2], true);

  // 2) mesh dirty / missing chunks inside R, nearest first
  const want = [];
  for (let dz = -R; dz <= R; dz++) for (let dx = -R; dx <= R; dx++) {
    const key = chunkKey(pcx + dx, pcz + dz);
    if (!meshMap.has(key) || dirty.has(key)) want.push([dx * dx + dz * dz, pcx + dx, pcz + dz, key]);
  }
  want.sort((a, b) => a[0] - b[0]);
  let meshed = 0;
  for (const [, cx, cz, key] of want) {
    if (meshed >= meshBudget) break;
    if (!world.chunks.has(key)) continue;
    remeshChunk(cx, cz); dirty.delete(key); meshed++;
  }
  // 3) unload far-away meshes/data
  for (const [key, grp] of meshMap) {
    const [cx, cz] = key.split(',').map(Number);
    if (Math.abs(cx - pcx) > R + 2 || Math.abs(cz - pcz) > R + 2) {
      scene.remove(grp); grp.traverse((o) => o.geometry?.dispose()); meshMap.delete(key);
    }
  }
  if (world.chunks.size > 900) {
    for (const key of world.chunks.keys()) {
      const [cx, cz] = key.split(',').map(Number);
      if (Math.abs(cx - pcx) > R + 5 || Math.abs(cz - pcz) > R + 5) world.chunks.delete(key);
    }
  }
  return { loading: needData.length + want.length };
}

// ── spawn: search a nice dry spot near origin using pure terrain height ──────
function findSpawn() {
  for (let rad = 0; rad < 90; rad += 3) {
    for (let a = 0; a < Math.PI * 2; a += Math.PI / 7) {
      const x = Math.round(8 + Math.cos(a) * rad), z = Math.round(8 + Math.sin(a) * rad);
      const h = world.terrainHeight(x, z);
      if (h > SEA + 1 && h < 38) return new THREE.Vector3(x + 0.5, h + 1.01, z + 0.5);
    }
  }
  return new THREE.Vector3(8.5, 45, 8.5);
}
const spawn = findSpawn();
// pre-build the neighbourhood so the menu cinematic & first frame are solid
{
  const scx = Math.floor(spawn.x / CHUNK), scz = Math.floor(spawn.z / CHUNK);
  for (let dz = -3; dz <= 3; dz++) for (let dx = -3; dx <= 3; dx++) world.getChunkData(scx + dx, scz + dz, true);
  for (let dz = -2; dz <= 2; dz++) for (let dx = -2; dx <= 2; dx++) remeshChunk(scx + dx, scz + dz);
  spawn.y = world.surfaceY(Math.floor(spawn.x), Math.floor(spawn.z)) + 1.01;
}

// ── sky: sun/moon discs, stars, drifting clouds ───────────────────────────────
const skyGroup = new THREE.Group(); scene.add(skyGroup);
const sunDisc = new THREE.Mesh(new THREE.CircleGeometry(18, 24), new THREE.MeshBasicMaterial({ color: 0xffdf6b, fog: false }));
const moonDisc = new THREE.Mesh(new THREE.CircleGeometry(11, 24), new THREE.MeshBasicMaterial({ color: 0xe8edf5, fog: false }));
skyGroup.add(sunDisc, moonDisc);
{
  const n = 700, p = new Float32Array(n * 3), rnd = new Noise('stars');
  for (let i = 0; i < n; i++) {
    const t = rnd.hash2(i, 1) * Math.PI * 2, ph = Math.acos(2 * rnd.hash2(i, 2) - 1);
    p[i * 3] = 430 * Math.sin(ph) * Math.cos(t); p[i * 3 + 1] = Math.abs(430 * Math.cos(ph)); p[i * 3 + 2] = 430 * Math.sin(ph) * Math.sin(t);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  var stars = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xffffff, size: 1.6, sizeAttenuation: false, transparent: true, opacity: 0, fog: false, depthWrite: false }));
  skyGroup.add(stars);
}
cloudTex.repeat.set(7, 7);
const clouds = new THREE.Mesh(
  new THREE.PlaneGeometry(900, 900),
  new THREE.MeshBasicMaterial({ map: cloudTex, transparent: true, opacity: 0.5, depthWrite: false, fog: false })
);
clouds.rotation.x = -Math.PI / 2; clouds.position.y = 88;
scene.add(clouds);

// ── player ────────────────────────────────────────────────────────────────────
const player = {
  pos: spawn.clone(), vel: new THREE.Vector3(),
  yaw: Math.PI * 0.75, pitch: -0.08,
  onGround: false, fly: false, inWater: false, bobT: 0, stepAcc: 0,
};
const HALF = 0.3, PHEIGHT = 1.8, EYE = 1.62;
const getB = (x, y, z) => world.getBlock(Math.floor(x), Math.floor(y), Math.floor(z));

function collides(p) {
  const x0 = Math.floor(p.x - HALF), x1 = Math.floor(p.x + HALF - 1e-4);
  const y0 = Math.floor(p.y), y1 = Math.floor(p.y + PHEIGHT - 1e-4);
  const z0 = Math.floor(p.z - HALF), z1 = Math.floor(p.z + HALF - 1e-4);
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) {
    if (isSolid(world.getBlock(x, y, z))) return true;
  }
  return false;
}

function moveAxis(axis, amt) {
  if (!amt) return;
  const p = player.pos, old = p[axis];
  p[axis] += amt;
  if (!collides(p)) return;
  // one-block auto-step: walk up ledges & climb out of water like in Minecraft
  if (axis !== 'y' && (player.onGround || player.inWater)) {
    const oldY = p.y; p.y += 1.01;
    if (!collides(p)) return;
    p.y = oldY;
  }
  p[axis] = old;
  if (axis === 'y') { if (amt < 0) player.onGround = true; player.vel.y = 0; }
}

const keys = {};
let joyVec = { x: 0, y: 0 }, touchJump = false, touchBreak = false, touchPlace = false;

function stepPlayer(dt) {
  const p = player;
  p.inWater = getB(p.pos.x, p.pos.y + 0.4, p.pos.z) === B.WATER || getB(p.pos.x, p.pos.y + EYE, p.pos.z) === B.WATER;

  const fwdIn = (keys.KeyW || keys.ArrowUp ? 1 : 0) - (keys.KeyS || keys.ArrowDown ? 1 : 0) - joyVec.y;
  const strIn = (keys.KeyD || keys.ArrowRight ? 1 : 0) - (keys.KeyA || keys.ArrowLeft ? 1 : 0) + joyVec.x;
  const sprint = keys.ShiftLeft && !p.fly;
  const speed = (p.fly ? 13 : sprint ? 8.4 : 5.3) * (p.inWater && !p.fly ? 0.55 : 1);
  const fx = -Math.sin(p.yaw), fz = -Math.cos(p.yaw);
  const rx = Math.cos(p.yaw), rz = -Math.sin(p.yaw);
  let mx = (fx * fwdIn + rx * strIn), mz = (fz * fwdIn + rz * strIn);
  const len = Math.hypot(mx, mz) || 1;
  mx = mx / len * speed; mz = mz / len * speed;
  if (!fwdIn && !strIn) { mx = 0; mz = 0; }

  const accel = p.onGround || p.fly ? 14 : 3.5; // snappy on ground, drifty in air
  p.vel.x += (mx - p.vel.x) * Math.min(1, accel * dt);
  p.vel.z += (mz - p.vel.z) * Math.min(1, accel * dt);

  const jumping = keys.Space || touchJump;
  if (p.fly) {
    const vy = (jumping ? 10 : 0) - (keys.ShiftLeft || keys.KeyC ? 10 : 0);
    p.vel.y += (vy - p.vel.y) * Math.min(1, 10 * dt);
  } else if (p.inWater) {
    p.vel.y -= 7 * dt;
    if (jumping) p.vel.y = Math.min(p.vel.y + 32 * dt, 3.6);
    p.vel.y *= Math.pow(0.12, dt); // water drag
  } else {
    p.vel.y -= 27 * dt;
    if (p.vel.y < -48) p.vel.y = -48;
    if (jumping && p.onGround) { p.vel.y = 9.3; p.onGround = false; }
  }

  const fallSpeed = p.vel.y;
  p.onGround = false;
  moveAxis('x', p.vel.x * dt);
  moveAxis('z', p.vel.z * dt);
  moveAxis('y', p.vel.y * dt);
  if (p.onGround && fallSpeed < -17 && !p.inWater && !p.fly) damage(Math.round((-fallSpeed - 15) * 1.1));
  if (p.fly && p.vel.y < 0 && collides(p)) p.fly = false;

  const hSpeed = Math.hypot(p.vel.x, p.vel.z);
  if (p.onGround && hSpeed > 0.6) {
    p.bobT += dt * hSpeed * 1.5;
    p.stepAcc += hSpeed * dt;
    if (p.stepAcc > 2.3) { p.stepAcc = 0; SFX.step(); }
  }
  if (p.pos.y < -12) { p.pos.copy(spawn); p.vel.set(0, 0, 0); toast('↩️ Rje3ti l bidaya — رجعتي للبداية'); }

  camera.position.set(p.pos.x, p.pos.y + EYE + Math.sin(p.bobT) * 0.05, p.pos.z);
  camera.rotation.y = p.yaw; camera.rotation.x = p.pitch;
  const targetFov = sprint && hSpeed > 5 ? 82 : 75;
  if (Math.abs(camera.fov - targetFov) > 0.1) { camera.fov += (targetFov - camera.fov) * Math.min(1, 8 * dt); camera.updateProjectionMatrix(); }
}

// ── voxel raycast (Amanatides & Woo DDA) ──────────────────────────────────────
const _dir = new THREE.Vector3();
function raycast(maxDist = 7) {
  camera.getWorldDirection(_dir);
  const o = camera.position;
  let x = Math.floor(o.x), y = Math.floor(o.y), z = Math.floor(o.z);
  const stepX = _dir.x > 0 ? 1 : -1, stepY = _dir.y > 0 ? 1 : -1, stepZ = _dir.z > 0 ? 1 : -1;
  const tDeltaX = Math.abs(1 / (_dir.x || 1e-9)), tDeltaY = Math.abs(1 / (_dir.y || 1e-9)), tDeltaZ = Math.abs(1 / (_dir.z || 1e-9));
  let tMaxX = ((_dir.x > 0 ? x + 1 - o.x : o.x - x)) * tDeltaX;
  let tMaxY = ((_dir.y > 0 ? y + 1 - o.y : o.y - y)) * tDeltaY;
  let tMaxZ = ((_dir.z > 0 ? z + 1 - o.z : o.z - z)) * tDeltaZ;
  let nx = 0, ny = 0, nz = 0, t = 0;
  for (let i = 0; i < 128; i++) {
    const id = world.getBlock(x, y, z);
    if (id && id !== B.WATER && t > 0) return { x, y, z, nx, ny, nz, id };
    if (tMaxX < tMaxY && tMaxX < tMaxZ) { x += stepX; t = tMaxX; tMaxX += tDeltaX; nx = -stepX; ny = nz = 0; }
    else if (tMaxY < tMaxZ) { y += stepY; t = tMaxY; tMaxY += tDeltaY; ny = -stepY; nx = nz = 0; }
    else { z += stepZ; t = tMaxZ; tMaxZ += tDeltaZ; nz = -stepZ; nx = ny = 0; }
    if (t > maxDist) return null;
  }
  return null;
}

// highlight wireframe around the targeted block
const highlight = new THREE.LineSegments(
  new THREE.EdgesGeometry(new THREE.BoxGeometry(1.004, 1.004, 1.004)),
  new THREE.LineBasicMaterial({ color: 0x0a0a0a, transparent: true, opacity: 0.75 })
);
highlight.visible = false; scene.add(highlight);

// ── particles ─────────────────────────────────────────────────────────────────
const particleGeo = new THREE.BoxGeometry(0.09, 0.09, 0.09);
const particleMats = new Map();
const particles = [];
function spawnParticles(x, y, z, color, n = 16, power = 3.2) {
  if (!particleMats.has(color)) particleMats.set(color, new THREE.MeshBasicMaterial({ color }));
  const mat = particleMats.get(color);
  for (let i = 0; i < n && particles.length < 380; i++) {
    const m = new THREE.Mesh(particleGeo, mat);
    m.position.set(x + Math.random(), y + Math.random(), z + Math.random());
    m.userData.vel = new THREE.Vector3((Math.random() - 0.5) * power, Math.random() * power, (Math.random() - 0.5) * power);
    m.userData.life = 0.55 + Math.random() * 0.5;
    scene.add(m); particles.push(m);
  }
}
function updateParticles(dt) {
  for (let i = particles.length - 1; i >= 0; i--) {
    const m = particles[i];
    m.userData.vel.y -= 14 * dt;
    m.position.addScaledVector(m.userData.vel, dt);
    m.rotation.x += dt * 6; m.rotation.y += dt * 5;
    if ((m.userData.life -= dt) <= 0) { scene.remove(m); particles.splice(i, 1); }
  }
}

// ── physics debris + structural collapse ─────────────────────────────────────
const debris = [];
const fuses = [];
const MAX_DEBRIS = 240;
function spawnDebris(x, y, z, id, vel = null, spin = 1) {
  if (!id || BLOCKS[id]?.cross || id === B.WATER) return;
  const m = new THREE.Mesh(blockGeo(id), MAT.opaque);
  m.castShadow = m.receiveShadow = true;
  m.position.set(x, y, z);
  m.rotation.set(Math.random() * 0.4, Math.random() * 0.4, Math.random() * 0.4);
  m.userData = {
    id,
    vel: vel ? vel.clone() : new THREE.Vector3((Math.random() - 0.5) * 2.4, Math.random() * 1.8, (Math.random() - 0.5) * 2.4),
    spin: new THREE.Vector3((Math.random() - 0.5) * spin * 4, (Math.random() - 0.5) * spin * 4, (Math.random() - 0.5) * spin * 4),
    life: 45,
  };
  scene.add(m); debris.push(m);
  if (debris.length > MAX_DEBRIS) { const old = debris.shift(); scene.remove(old); }
}
function updateDebris(dt) {
  for (let i = debris.length - 1; i >= 0; i--) {
    const m = debris[i], u = m.userData;
    u.vel.y -= 25 * dt;
    if (u.vel.y < -38) u.vel.y = -38;
    const nx = m.position.x + u.vel.x * dt;
    const ny = m.position.y + u.vel.y * dt;
    const nz = m.position.z + u.vel.z * dt;
    const hitAt = (px, py, pz) => isSolid(world.getBlock(Math.floor(px), Math.floor(py), Math.floor(pz)));
    if (hitAt(nx, m.position.y, m.position.z)) u.vel.x *= -0.28; else m.position.x = nx;
    if (hitAt(m.position.x, m.position.y, nz)) u.vel.z *= -0.28; else m.position.z = nz;
    if (hitAt(m.position.x, ny, m.position.z)) {
      if (u.vel.y < -2) SFX.thud();
      u.vel.y = Math.abs(u.vel.y) > 2 ? -u.vel.y * 0.22 : 0;
      u.vel.x *= 0.72; u.vel.z *= 0.72;
      u.spin.multiplyScalar(0.7);
    } else m.position.y = ny;
    m.rotation.x += u.spin.x * dt; m.rotation.y += u.spin.y * dt; m.rotation.z += u.spin.z * dt;
    if ((u.life -= dt) <= 0 || m.position.y < -10) { scene.remove(m); debris.splice(i, 1); }
  }
}
function grabDebris() {
  const p = player.pos;
  let best = null, bestD = 5;
  for (const m of debris) {
    const d = m.position.distanceTo(new THREE.Vector3(p.x, p.y + 0.9, p.z));
    if (d < bestD) { bestD = d; best = m; }
  }
  if (!best) { toast('✋ No debris nearby — break a wall or blow up TNT first'); return; }
  const id = best.userData.id;
  const slot = hotbar.findIndex((s) => s.item === id);
  if (slot >= 0) hotbar[slot].count += 1;
  else {
    const empty = hotbar.findIndex((s) => !s.item || s.count <= 0);
    if (empty >= 0) hotbar[empty] = { item: id, count: 1 };
    else hotbar[sel] = { item: id, count: 1 };
  }
  spawnParticles(best.position.x - 0.5, best.position.y - 0.5, best.position.z - 0.5, BLOCKS[id].color, 6, 1.6);
  scene.remove(best); debris.splice(debris.indexOf(best), 1);
  SFX.pickup(); renderHotbar();
  toast(`✋ +1 ${BLOCKS[id].name}`);
}

// Flood-fill blocks that lost their support, turn them into falling debris.
function collapseUnsupported(ox, oy, oz) {
  const cells = findCollapsingBlocks(world, ox, oy, oz, { heightLimit: HEIGHT });
  if (!cells.length) return 0;
  const cap = Math.min(cells.length, 130);
  for (let i = 0; i < cells.length; i++) {
    const [x, y, z] = cells[i];
    const id = world.getBlock(x, y, z);
    if (!id) continue;
    applyEdit(x, y, z, 0, false);
    if (i < cap) spawnDebris(x + 0.5, y + 0.5, z + 0.5, id,
      new THREE.Vector3((Math.random() - 0.5) * 1.1, -Math.random() * 0.6, (Math.random() - 0.5) * 1.1), 1.5);
  }
  persistEdits();
  SFX.collapse(); shake = Math.min(1, shake + 0.28);
  const last = cells[cells.length - 1];
  spawnParticles(last[0], last[1], last[2], 0x9a8b78, 22, 2.4);
  return cells.length;
}

// ── block editing ─────────────────────────────────────────────────────────────
let shake = 0;
function applyEdit(x, y, z, id, save = true) {
  for (const k of world.setBlock(x, y, z, id, save)) dirty.add(k);
  if (save) persistEdits();
}
function igniteTNT(x, y, z, fuse = 0.85) {
  if (world.getBlock(x, y, z) !== B.TNT) return;
  if (fuses.some((f) => f.x === x && f.y === y && f.z === z)) return;
  fuses.push({ x, y, z, t: fuse });
  SFX.fuse();
}
function updateFuses(dt) {
  for (let i = fuses.length - 1; i >= 0; i--) {
    const f = fuses[i];
    f.t -= dt;
    if (Math.random() < dt * 18) spawnParticles(f.x, f.y + 0.8, f.z, 0xffcc44, 2, 1.2);
    if (f.t <= 0) { fuses.splice(i, 1); explode(f.x + 0.5, f.y + 0.5, f.z + 0.5); }
  }
}
function breakBlock() {
  const hit = raycast();
  if (!hit) return;
  const def = BLOCKS[hit.id];
  if (def.unbreakable) { toast('🪨 Bedrock cannot be broken'); return; }
  if (def.explosive) { igniteTNT(hit.x, hit.y, hit.z, 0.75); toast('💣 TNT lit — run!'); return; }
  const item = hotbar[sel].item;
  const power = isBlockItem(item) ? 1 : (TOOL[item]?.speed || 1);
  if (hit.id === B.STONE || hit.id === B.COBBLE || hit.id === B.STONEBRICK ||
      hit.id === B.DIAMOND_ORE || hit.id === B.GOLD_ORE || hit.id === B.COAL_ORE) {
    if (power < 2) { toast('⛏️ Select a pickaxe (2) to mine stone'); SFX.thud(); return; }
  }
  applyEdit(hit.x, hit.y, hit.z, 0);
  const above = world.getBlock(hit.x, hit.y + 1, hit.z); // plants fall with their soil
  if (BLOCKS[above]?.cross) applyEdit(hit.x, hit.y + 1, hit.z, 0);
  spawnParticles(hit.x, hit.y, hit.z, def.color);
  // A broken block turns into collectable debris — press E to pick it up.
  spawnDebris(hit.x + 0.5, hit.y + 0.5, hit.z + 0.5, hit.id,
    new THREE.Vector3((Math.random() - 0.5) * 1.4, 1.4 + Math.random(), (Math.random() - 0.5) * 1.4), 2);
  SFX.breakBlock(hit.id);
  const collapsed = collapseUnsupported(hit.x, hit.y, hit.z);
  if (collapsed > 3) toast(`🏚️ Wall collapsed! ${collapsed} blocks fell · E = grab debris`);
}
function placeBlock() {
  const hit = raycast();
  if (!hit) return;
  const slot = hotbar[sel];
  const item = slot.item;
  if (!isBlockItem(item)) {
    if (item === 'meat') {
      if (health < 20) { health = Math.min(20, health + 6); slot.count--; if (slot.count <= 0) slot.count = 0; renderHearts(); renderHotbar(); SFX.pickup(); toast('🍖 +3 hearts'); }
      else toast('❤️ Health is already full');
    } else if (item === 'compass') toast(`🧭 Spawn is ${Math.round(player.pos.distanceTo(spawn))} blocks away`);
    else if (item === 'torch') toast('🔥 Torch — press T for day/night');
    return;
  }
  const id = item;
  let { x, y, z } = hit;
  if (!BLOCKS[hit.id]?.cross) { x += hit.nx; y += hit.ny; z += hit.nz; }
  if (y < 1 || y >= HEIGHT) return;
  const existing = world.getBlock(x, y, z);
  if (existing && existing !== B.WATER && !BLOCKS[existing]?.cross) return;
  if (BLOCKS[id].cross) {
    const below = world.getBlock(x, y - 1, z);
    if (below !== B.GRASS && below !== B.DIRT && below !== B.SAND) return;
  } else {
    const p = player.pos;
    if (x + 1 > p.x - HALF && x < p.x + HALF && z + 1 > p.z - HALF && z < p.z + HALF && y + 1 > p.y && y < p.y + PHEIGHT) return;
  }
  applyEdit(x, y, z, id);
  if (slot.count > 0) slot.count--;
  renderHotbar();
  SFX.place();
}
function explode(cx, cy, cz) {
  SFX.boom(); shake = Math.min(1, shake + 0.85);
  spawnParticles(cx - 0.5, cy - 0.5, cz - 0.5, 0xff7b33, 46, 9);
  spawnParticles(cx - 0.5, cy - 0.5, cz - 0.5, 0x555555, 34, 7);
  const rad = 3.6, broken = [];
  const bx = Math.floor(cx), by = Math.floor(cy), bz = Math.floor(cz);
  if (world.getBlock(bx, by, bz) === B.TNT) applyEdit(bx, by, bz, 0, false); // the charge itself is consumed
  for (let x = Math.floor(cx - rad); x <= cx + rad; x++)
    for (let y = Math.max(1, Math.floor(cy - rad)); y <= cy + rad; y++)
      for (let z = Math.floor(cz - rad); z <= cz + rad; z++) {
        const d = Math.hypot(x + 0.5 - cx, y + 0.5 - cy, z + 0.5 - cz);
        if (d > rad * (0.75 + Math.random() * 0.3)) continue;
        const id = world.getBlock(x, y, z);
        if (!id || id === B.WATER || BLOCKS[id].unbreakable) continue;
        if (BLOCKS[id].explosive && (x !== bx || y !== by || z !== bz)) { igniteTNT(x, y, z, 0.16 + Math.random() * 0.14); continue; }
        broken.push([x, y, z, id]);
        applyEdit(x, y, z, 0, false);
      }
  // Blast throws a portion of the destroyed blocks out as pickable debris.
  for (let i = 0; i < broken.length; i++) {
    const [x, y, z, id] = broken[i];
    if (i % 2 === 0 || broken.length < 20) {
      const v = new THREE.Vector3(x + 0.5 - cx, y + 0.5 - cy + 0.8, z + 0.5 - cz).multiplyScalar(2.2);
      spawnDebris(x + 0.5, y + 0.5, z + 0.5, id, v, 3);
    }
  }
  persistEdits();
  // Check structural integrity at the base & rim of the crater.
  const check = [
    [Math.floor(cx), Math.floor(cy - rad * 0.55), Math.floor(cz)],
    [Math.floor(cx - rad * 0.6), Math.floor(cy), Math.floor(cz)],
    [Math.floor(cx + rad * 0.6), Math.floor(cy), Math.floor(cz)],
  ];
  for (const [x, y, z] of check) if (y >= 2) collapseUnsupported(x, y, z);
  const d = player.pos.distanceTo(new THREE.Vector3(cx, cy, cz)); // knockback + damage
  if (d < 9) {
    const push = player.pos.clone().sub(new THREE.Vector3(cx, cy, cz)).normalize().multiplyScalar((9 - d) * 2.6);
    player.vel.add(push); player.vel.y += 5;
    if (d < 5.5) damage(Math.round((5.5 - d) * 2.2));
  }
}

// ── synthesised SFX (Web Audio, zero audio files) ────────────────────────────
const SFX = {
  ctx: null,
  init() {
    if (this.ctx) { this.ctx.resume?.(); return; }
    try {
      this.ctx = new (window.AudioContext || window.webkitAudioContext)();
      const len = this.ctx.sampleRate * 0.5;
      this.noiseBuf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
      const d = this.noiseBuf.getChannelData(0);
      for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    } catch { /* no audio */ }
  },
  burst(freq, dur, gain = 0.16, type = 'bandpass') {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    const src = this.ctx.createBufferSource(); src.buffer = this.noiseBuf;
    const f = this.ctx.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.Q.value = 0.9;
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(gain, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    src.connect(f).connect(g).connect(this.ctx.destination);
    src.start(t, Math.random() * 0.3); src.stop(t + dur);
  },
  breakBlock(id) {
    const soft = [B.DIRT, B.GRASS, B.SAND, B.GRAVEL, B.SNOW].includes(id);
    this.burst(soft ? 480 : 1150, soft ? 0.16 : 0.12, 0.2);
  },
  place() { this.burst(720, 0.07, 0.12); },
  step() { this.burst(380 + Math.random() * 120, 0.05, 0.045); },
  thud() { this.burst(180, 0.09, 0.1, 'lowpass'); },
  pickup() {
    if (!this.ctx) return;
    const t = this.ctx.currentTime, o = this.ctx.createOscillator(), g = this.ctx.createGain();
    o.type = 'triangle'; o.frequency.setValueAtTime(620, t); o.frequency.exponentialRampToValueAtTime(980, t + 0.09);
    g.gain.setValueAtTime(0.09, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.12);
    o.connect(g).connect(this.ctx.destination); o.start(t); o.stop(t + 0.13);
  },
  collapse() { this.burst(240, 0.55, 0.34, 'lowpass'); this.burst(900, 0.3, 0.18); },
  fuse() { this.burst(2600, 0.35, 0.06, 'highpass'); },
  boom() { this.burst(110, 0.7, 0.55, 'lowpass'); this.burst(600, 0.25, 0.25); },
  chirp() {
    if (!this.ctx) return;
    const t = this.ctx.currentTime, o = this.ctx.createOscillator(), g = this.ctx.createGain();
    o.type = 'sine';
    o.frequency.setValueAtTime(2400 + Math.random() * 900, t);
    o.frequency.exponentialRampToValueAtTime(3200 + Math.random() * 700, t + 0.09);
    o.frequency.exponentialRampToValueAtTime(2100, t + 0.18);
    g.gain.setValueAtTime(0.035, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.2);
    o.connect(g).connect(this.ctx.destination); o.start(t); o.stop(t + 0.22);
  },
};

// ── animals: blocky pigs / sheep / cows wandering the world ──────────────────
const animals = [];
function box(w, h, d, color, x, y, z) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color, roughness: 0.95 }));
  m.position.set(x, y, z); m.castShadow = true;
  return m;
}
function makeAnimal(kind) {
  const g = new THREE.Group();
  const cfg = {
    pig:   { body: 0xf2a0b5, head: 0xf2a0b5, leg: 0xd9829c, snout: 0xe07090 },
    sheep: { body: 0xece7dd, head: 0x9a8f80, leg: 0x84796a, snout: 0x9a8f80 },
    cow:   { body: 0x8a6642, head: 0x8a6642, leg: 0x6e5133, snout: 0xc9a186 },
  }[kind];
  g.add(box(0.62, 0.55, 0.95, cfg.body, 0, 0.62, 0));
  if (kind === 'cow') { g.add(box(0.3, 0.2, 0.4, 0xf0e8dd, 0.18, 0.78, -0.15)); g.add(box(0.64, 0.18, 0.5, 0x8a6642, 0, 0.95, 0.12)); }
  const head = box(0.5, 0.46, 0.46, cfg.head, 0, 0.78, 0.68);
  g.add(head, box(0.24, 0.18, 0.08, cfg.snout, 0, 0.7, 0.93));
  g.add(box(0.07, 0.07, 0.03, 0x1a1a1a, -0.14, 0.86, 0.915), box(0.07, 0.07, 0.03, 0x1a1a1a, 0.14, 0.86, 0.915)); // eyes
  const legs = [];
  for (const [lx, lz] of [[-0.2, 0.32], [0.2, 0.32], [-0.2, -0.32], [0.2, -0.32]]) {
    const leg = box(0.15, 0.4, 0.15, cfg.leg, lx, 0.2, lz);
    leg.geometry.translate(0, -0.14, 0); leg.position.y = 0.34;
    legs.push(leg); g.add(leg);
  }
  g.userData = { legs, dir: Math.random() * Math.PI * 2, timer: Math.random() * 4, phase: Math.random() * 9, moving: 0 };
  const a = Math.random() * Math.PI * 2, dist = 8 + Math.random() * 26;
  g.position.set(spawn.x + Math.cos(a) * dist, 40, spawn.z + Math.sin(a) * dist);
  g.position.y = world.surfaceY(Math.floor(g.position.x), Math.floor(g.position.z)) + 1;
  scene.add(g); animals.push(g);
  return g;
}
['pig', 'sheep', 'cow', 'pig', 'sheep', 'cow', 'pig', 'sheep', 'pig', 'cow'].forEach(makeAnimal);

function updateAnimals(dt) {
  for (const g of animals) {
    const u = g.userData;
    u.timer -= dt;
    if (u.timer <= 0) { u.timer = 2 + Math.random() * 4; u.dir = Math.random() * Math.PI * 2; u.moving = Math.random() < 0.65 ? 1 : 0; }
    // stay useful: teleport back near the player if left behind
    if (g.position.distanceTo(player.pos) > 85) {
      const a = Math.random() * Math.PI * 2;
      g.position.set(player.pos.x + Math.cos(a) * 22, 40, player.pos.z + Math.sin(a) * 22);
    }
    if (u.moving) {
      const nx = g.position.x + Math.sin(u.dir) * dt * 1.15;
      const nz = g.position.z + Math.cos(u.dir) * dt * 1.15;
      const surf = world.surfaceY(Math.floor(nx), Math.floor(nz));
      if (world.getBlock(Math.floor(nx), surf + 1, Math.floor(nz)) === B.WATER || Math.abs(surf + 1 - g.position.y) > 1.6) {
        u.dir += Math.PI; // avoid lakes & cliffs — turn around
      } else {
        g.position.x = nx; g.position.z = nz;
        u.phase += dt * 7;
      }
      g.rotation.y = u.dir;
    }
    const targetY = world.surfaceY(Math.floor(g.position.x), Math.floor(g.position.z)) + 1;
    g.position.y += (targetY - g.position.y) * Math.min(1, 9 * dt);
    const swing = u.moving ? Math.sin(u.phase) * 0.55 : 0;
    u.legs[0].rotation.x = u.legs[3].rotation.x = swing;
    u.legs[1].rotation.x = u.legs[2].rotation.x = -swing;
  }
}

// ── day / night cycle ─────────────────────────────────────────────────────────
let tod = 9.2; // time of day, hours
const SKY_STOPS = [
  [0, 0x0b1026], [4.8, 0x0b1026], [6.2, 0xdf8a52], [8, 0x87ceeb], [16.5, 0x87ceeb],
  [18.2, 0xf0924a], [19.6, 0x27304f], [21, 0x0b1026], [24, 0x0b1026],
];
const _c1 = new THREE.Color(), _c2 = new THREE.Color();
function skyColorAt(t) {
  for (let i = 1; i < SKY_STOPS.length; i++) {
    if (t <= SKY_STOPS[i][0]) {
      const [t0, c0] = SKY_STOPS[i - 1], [t1, c1] = SKY_STOPS[i];
      return _c1.setHex(c0).lerp(_c2.setHex(c1), (t - t0) / (t1 - t0));
    }
  }
  return _c1.setHex(0x0b1026);
}
function updateSky(dt) {
  tod = (tod + dt * (24 / 720)) % 24; // a full day = 12 real minutes
  const ang = ((tod - 6) / 12) * Math.PI;           // sunrise 6h → sunset 18h
  const elev = Math.sin(ang);
  const sunDir = new THREE.Vector3(Math.cos(ang) * 0.55, elev, 0.35).normalize();
  const sky = skyColorAt(tod);
  scene.background.copy(sky);
  if (scene.fog) scene.fog.color.copy(sky);

  const isDay = elev > -0.06;
  const lightDir = isDay ? sunDir : sunDir.clone().negate().setY(Math.abs(elev) + 0.25).normalize(); // moonlight
  sun.position.copy(camera.position).addScaledVector(lightDir, 160);
  sun.target.position.copy(camera.position);
  sun.intensity = isDay ? 0.25 + Math.max(0, elev) * 2.3 : 0.32;
  sun.color.setHSL(0.11, isDay ? Math.max(0, 0.55 - elev * 0.55) : 0.05, isDay ? 0.72 : 0.75);
  hemi.intensity = 0.18 + Math.max(0, elev) * 0.85;

  skyGroup.position.copy(camera.position);
  sunDisc.position.copy(sunDir).multiplyScalar(430); sunDisc.lookAt(camera.position);
  sunDisc.material.color.setHSL(0.1, 0.85, 0.55 + Math.max(0, elev) * 0.15);
  sunDisc.visible = elev > -0.12;
  moonDisc.position.copy(sunDir).multiplyScalar(-430); moonDisc.lookAt(camera.position);
  moonDisc.visible = elev < 0.12;
  stars.material.opacity = THREE.MathUtils.clamp(-elev * 1.6, 0, 0.95);
  clouds.position.x = camera.position.x; clouds.position.z = camera.position.z;
  clouds.material.opacity = 0.14 + Math.max(0, elev) * 0.4;
  clouds.material.color.setScalar(0.25 + Math.max(0, elev) * 0.75);
  cloudTex.offset.x += dt * 0.0035; cloudTex.offset.y += dt * 0.0009;
  waterTex.offset.y += dt * 0.035;

  $('timeIcon').textContent = elev > 0.25 ? '☀️' : elev > -0.05 ? '🌅' : '🌙';
  return elev;
}

// ── weather (R) ──────────────────────────────────────────────────────────────
const WEATHERS = ['clear', 'overcast', 'rain', 'fog', 'storm'];
const WEATHER_LABEL = { clear: '☀️ Clear sky', overcast: '☁️ Overcast', rain: '🌧️ Rain', fog: '🌫️ Thick fog', storm: '⛈️ Thunderstorm' };
let weatherIdx = 0;
function cycleWeather() {
  weatherIdx = (weatherIdx + 1) % WEATHERS.length;
  const w = WEATHERS[weatherIdx];
  $('btnWeather').textContent = { clear: '🌤️', overcast: '☁️', rain: '🌧️', fog: '🌫️', storm: '⛈️' }[w];
  toast(WEATHER_LABEL[w]);
  SFX.place();
}
const RAIN_N = 850;
const rainPos = new Float32Array(RAIN_N * 3);
for (let i = 0; i < RAIN_N; i++) {
  rainPos[i * 3] = (Math.random() - 0.5) * 44;
  rainPos[i * 3 + 1] = Math.random() * 34;
  rainPos[i * 3 + 2] = (Math.random() - 0.5) * 44;
}
const rainGeo = new THREE.BufferGeometry();
rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
const rain = new THREE.Points(rainGeo, new THREE.PointsMaterial({ color: 0xc9d8ee, size: 0.13, transparent: true, opacity: 0.65, depthWrite: false }));
rain.frustumCulled = false; rain.visible = false; scene.add(rain);
let flash = 0;
function updateWeather(dt) {
  const w = WEATHERS[weatherIdx];
  const rainy = w === 'rain' || w === 'storm';
  rain.visible = rainy;
  const dark = w === 'overcast' ? 0.82 : w === 'rain' ? 0.66 : w === 'fog' ? 0.88 : w === 'storm' ? 0.5 : 1;
  sun.intensity *= dark;                                        // sky pass re-bases these each frame
  hemi.intensity *= w === 'storm' ? 0.66 : rainy || w === 'overcast' ? 0.86 : 1;
  if (w === 'storm' && Math.random() < dt * 0.2) { flash = 0.9; SFX.boom(); }
  if (flash > 0) { sun.intensity += flash * 3; flash = Math.max(0, flash - dt * 3.4); }
  if (scene.fog) {
    const base = R * CHUNK;
    scene.fog.near = (w === 'fog' ? 3 : rainy || w === 'overcast' ? base * 0.28 : base * 0.52);
    scene.fog.far = (w === 'fog' ? 34 : rainy || w === 'overcast' ? base * 0.66 : base * 0.97);
    if (w !== 'clear') {
      const tint = w === 'storm' ? 0x3f4b58 : w === 'fog' ? 0xa2abae : w === 'rain' ? 0x717d8a : 0x9aa7b5;
      scene.fog.color.lerp(new THREE.Color(tint), 0.55);
      scene.background.copy(scene.fog.color);
      if (flash > 0) scene.background.lerp(new THREE.Color(0xf2f6ff), flash * 0.7);
    }
  }
  rain.material.opacity = w === 'storm' ? 0.8 : 0.6;
  if (rainy) {
    const a = rainGeo.attributes.position.array;
    for (let i = 0; i < RAIN_N; i++) {
      a[i * 3 + 1] -= (w === 'storm' ? 38 : 27) * dt;
      if (a[i * 3 + 1] < -8) {
        a[i * 3] = camera.position.x + (Math.random() - 0.5) * 44;
        a[i * 3 + 1] = camera.position.y + 24 + Math.random() * 10;
        a[i * 3 + 2] = camera.position.z + (Math.random() - 0.5) * 44;
      }
    }
    rainGeo.attributes.position.needsUpdate = true;
  }
}

// ── first-person held item (viewmodel) ───────────────────────────────────────
const vmScene = new THREE.Scene();
const vmCam = new THREE.PerspectiveCamera(58, innerWidth / innerHeight, 0.01, 10);
vmScene.add(new THREE.HemisphereLight(0xffffff, 0x555555, 1.5));
const vmLight = new THREE.DirectionalLight(0xffffff, 1.8);
vmLight.position.set(1, 2, 2); vmScene.add(vmLight);
const vmGroup = new THREE.Group();
vmScene.add(vmGroup);
// torch light that follows the camera while the torch item is selected
const torchLight = new THREE.PointLight(0xffb066, 0, 16, 1.7);
torchLight.position.set(0, 0, 0);
scene.add(torchLight);
let swingT = 0, bobT = 0;
function updateViewmodel() {
  vmGroup.clear();
  const it = hotbar[sel].item;
  let obj;
  if (isBlockItem(it)) {
    obj = new THREE.Mesh(blockGeo(it), MAT.opaque);
    obj.scale.setScalar(0.62);
  } else {
    obj = new THREE.Group();
    const handle = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.62, 0.07), new THREE.MeshStandardMaterial({ color: 0x7a5530, roughness: 0.9 }));
    const headColor = it === 'torch' ? 0xffaa33 : it === 'meat' ? 0xc45a52 : it === 'compass' ? 0xd8d2c0 : 0xb9c2cc;
    const head = new THREE.Mesh(new THREE.BoxGeometry(it === 'torch' ? 0.14 : 0.34, 0.13, 0.09), new THREE.MeshStandardMaterial({ color: headColor, roughness: 0.55, metalness: it === 'torch' ? 0 : 0.6 }));
    head.position.y = 0.28;
    obj.add(handle, head);
    if (it === 'sword') head.scale.set(0.4, 3.4, 0.6);
  }
  vmGroup.add(obj);
  vmGroup.position.set(0.44, -0.34, -0.86);
  vmGroup.rotation.set(0.15, -0.52, 0.08);
}
function animateViewmodel(dt, moving) {
  if (swingT > 0) swingT = Math.max(0, swingT - dt * 4.2);
  if (moving) bobT += dt * 8;
  const swing = Math.sin(swingT * Math.PI);
  vmGroup.position.set(0.44 + Math.cos(bobT) * 0.016 - swing * 0.16, -0.34 + Math.abs(Math.sin(bobT)) * 0.018 - swing * 0.14, -0.86 + swing * 0.12);
  vmGroup.rotation.set(0.15 - swing * 0.7, -0.52 + Math.cos(bobT) * 0.02, 0.08 + swing * 0.25);
  torchLight.position.copy(camera.position);
  const want = hotbar[sel].item === 'torch' ? 2.1 : 0;
  torchLight.intensity += (want - torchLight.intensity) * Math.min(1, dt * 8);
}

// ── survival health ──────────────────────────────────────────────────────────
let health = 20;
const HEART_FULL = '<svg viewBox="0 0 16 16"><path fill="#e02f2f" stroke="#5a0d0d" stroke-width="1.3" d="M8 14.5 1.6 8.2C-.2 6.2.6 3 3.3 2.3 5 1.9 6.8 2.8 8 4.4 9.2 2.8 11 1.9 12.7 2.3 15.4 3 16.2 6.2 14.4 8.2Z"/><path fill="#ff8b8b" d="M3.6 4.1c1.1-.5 2.4.2 3 1.2l-1.5 1.2C4.3 5.7 3.6 5 3.6 4.1Z"/></svg>';
const HEART_EMPTY = '<svg viewBox="0 0 16 16"><path fill="#2b2424" stroke="#5a0d0d" stroke-width="1.3" d="M8 14.5 1.6 8.2C-.2 6.2.6 3 3.3 2.3 5 1.9 6.8 2.8 8 4.4 9.2 2.8 11 1.9 12.7 2.3 15.4 3 16.2 6.2 14.4 8.2Z"/></svg>';
const HEART_HALF = '<svg viewBox="0 0 16 16"><path fill="#2b2424" stroke="#5a0d0d" stroke-width="1.3" d="M8 14.5 1.6 8.2C-.2 6.2.6 3 3.3 2.3 5 1.9 6.8 2.8 8 4.4 9.2 2.8 11 1.9 12.7 2.3 15.4 3 16.2 6.2 14.4 8.2Z"/><path fill="#e02f2f" d="M8 14.5 1.6 8.2C-.2 6.2.6 3 3.3 2.3 5 1.9 6.8 2.8 8 4.4Z"/></svg>';
function renderHearts() {
  let h = '';
  for (let i = 0; i < 10; i++) h += `<span class="heart">${health >= (i + 1) * 2 ? HEART_FULL : health === i * 2 + 1 ? HEART_HALF : HEART_EMPTY}</span>`;
  $('hearts').innerHTML = h;
}
function damage(amount) {
  if (state !== 'playing' || player.fly) return;
  health = Math.max(0, health - amount);
  renderHearts();
  SFX.thud();
  if (health <= 0) {
    health = 20; renderHearts();
    player.pos.copy(spawn); player.vel.set(0, 0, 0);
    toast('💀 You died — respawned at world spawn');
  }
}

// ── hotbar / inventory UI ─────────────────────────────────────────────────────
let hotbar = [
  { item: B.COBBLE, count: 13 },
  { item: 'pickaxe', count: 1 },
  { item: 'meat', count: 1 },
  { item: B.DIRT, count: 4 },
  { item: 'torch', count: 8 },
  { item: 'sword', count: 1 },
  { item: 'axe', count: 1 },
  { item: 'compass', count: 63 },
  { item: B.TNT, count: 64 },
];
let sel = 8; // TNT in hand, as in the classic survival HUD
function blockIcon(id) { return icons[tileFor(id, 0)]; }
function renderHotbar() {
  $('hotbar').innerHTML = hotbar.map((s, i) => {
    const icon = isBlockItem(s.item) ? `<img src="${blockIcon(s.item)}" alt="">` : `<span class="itemIcon">${TOOL[s.item]?.icon || ''}</span>`;
    const count = s.count > 1 ? `<span class="count">${s.count}</span>` : '';
    return `<div class="slot${i === sel ? ' sel' : ''}" data-i="${i}">${icon}${count}<span class="num">${i + 1}</span></div>`;
  }).join('');
  document.querySelectorAll('#hotbar .slot').forEach((el) =>
    el.addEventListener('pointerdown', (e) => { e.preventDefault(); selectSlot(+el.dataset.i); }));
  showBlockName();
  updateViewmodel();
}
let blockNameTimer = 0;
function showBlockName() {
  const el = $('blockName');
  el.textContent = itemName(hotbar[sel].item);
  el.style.opacity = 1;
  clearTimeout(blockNameTimer);
  blockNameTimer = setTimeout(() => el.style.opacity = 0, 1400);
}
function selectSlot(i) { sel = ((i % 9) + 9) % 9; renderHotbar(); }
$('invGrid').innerHTML = [...PLACEABLE, ...TOOL_KEYS].map((it) => {
  const label = itemName(it);
  const icon = isBlockItem(it) ? `<img src="${blockIcon(it)}" alt="">` : `<span class="itemIcon">${TOOL[it].icon}</span>`;
  return `<button class="invItem" data-item="${isBlockItem(it) ? it : it}"><span data-icon>${icon}</span><span>${label}</span></button>`;
}).join('');
document.querySelectorAll('.invItem').forEach((el) =>
  el.addEventListener('click', () => {
    const raw = el.dataset.item;
    const it = /^\d+$/.test(raw) ? +raw : raw;
    hotbar[sel] = { item: it, count: isBlockItem(it) ? 64 : 1 };
    renderHotbar(); SFX.place();
  }));

let toastTimer = 0;
function toast(msg) {
  const el = $('toast');
  el.textContent = msg; el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2300);
}

// ── game state / overlays ─────────────────────────────────────────────────────
let state = 'menu'; // menu | playing
let uiOpen = false; // pause or inventory visible
let menuAngle = 0;

function setPaused(open) {
  uiOpen = open;
  $('pause').classList.toggle('show', open);
  if (!open) $('inventory').classList.remove('show');
}
function lockPointer() {
  if (!IS_TOUCH) renderer.domElement.requestPointerLock?.()?.catch?.(() => {});
}
function startGame() {
  const wantedSeed = $('seedInput').value.trim();
  if (wantedSeed && wantedSeed !== SEED) { location.search = `?seed=${encodeURIComponent(wantedSeed)}`; return; }
  applyQuality($('qualitySel').value);
  SFX.init();
  state = 'playing';
  $('menu').classList.add('hidden');
  $('hud').classList.add('show');
  if (IS_TOUCH) $('touch').classList.add('show');
  lockPointer();
  renderHearts();
  toast('⛏️ Minecraft Realistic — knock out a wall base to collapse it · E = grab debris');
}
$('btnPlay').addEventListener('click', startGame);
$('btnResume').addEventListener('click', () => { setPaused(false); lockPointer(); });
$('btnInvClose').addEventListener('click', () => { $('inventory').classList.remove('show'); uiOpen = false; lockPointer(); });
$('btnInv').addEventListener('click', () => toggleInventory());
$('btnWeather').addEventListener('click', cycleWeather);
$('btnResetWorld').addEventListener('click', () => { try { localStorage.removeItem(STORE_EDITS); } catch { /* ignore */ } location.reload(); });
$('btnNewWorld').addEventListener('click', () => { location.search = `?seed=${Math.floor(Math.random() * 99999)}`; });
$('seedInput').value = SEED;
$('pauseSeed').textContent = SEED;
$('qualitySel').value = quality;

function toggleInventory(force) {
  const inv = $('inventory');
  const open = force !== undefined ? force : !inv.classList.contains('show');
  inv.classList.toggle('show', open);
  uiOpen = open;
  if (open) document.exitPointerLock?.();
  else lockPointer();
}
function toggleFly() {
  player.fly = !player.fly;
  player.vel.y = 0;
  $('btnFly').classList.toggle('on', player.fly);
  toast(player.fly ? '🕊️ Mode l-vol (fly) khdam — Space ⬆ / Shift ⬇' : '🚶 Rje3ti katmchi');
}
$('btnFly').addEventListener('click', toggleFly);
$('btnFly2').addEventListener('click', () => { toggleFly(); setPaused(false); lockPointer(); });
function cycleTime() {
  tod = tod < 12 ? 17.4 : tod < 19 ? 22 : 7.8;
  toast(tod === 7.8 ? '☀️ Sbah — صباح' : tod === 17.4 ? '🌅 Ghrub — غروب' : '🌙 Lil — ليل');
}
$('btnTime').addEventListener('click', cycleTime);
$('btnMenuTop').addEventListener('click', () => { document.exitPointerLock?.(); setPaused(true); });
document.addEventListener('pointerlockchange', () => {
  if (state === 'playing' && !document.pointerLockElement && !IS_TOUCH && !$('inventory').classList.contains('show')) setPaused(true);
});

// ── input ─────────────────────────────────────────────────────────────────────
let mouseBreak = false, mousePlace = false, breakTimer = 0, placeTimer = 0;
document.addEventListener('mousemove', (e) => {
  if (state !== 'playing' || uiOpen || document.pointerLockElement !== renderer.domElement) return;
  player.yaw -= e.movementX * 0.0023;
  player.pitch = THREE.MathUtils.clamp(player.pitch - e.movementY * 0.0023, -1.55, 1.55);
});
document.addEventListener('mousedown', (e) => {
  if (state !== 'playing' || uiOpen) return;
  if (!IS_TOUCH && document.pointerLockElement !== renderer.domElement) return;
  if (e.button === 0) { mouseBreak = true; swingT = 1; breakBlock(); breakTimer = 0.28; }
  if (e.button === 2) { mousePlace = true; swingT = 1; placeBlock(); placeTimer = 0.28; }
  if (e.button === 1) { const h = raycast(); if (h && PLACEABLE.includes(h.id)) { hotbar[sel] = { item: h.id, count: 64 }; renderHotbar(); } e.preventDefault(); }
});
document.addEventListener('mouseup', (e) => { if (e.button === 0) mouseBreak = false; if (e.button === 2) mousePlace = false; });
document.addEventListener('contextmenu', (e) => e.preventDefault());
document.addEventListener('wheel', (e) => { if (state === 'playing' && !uiOpen) selectSlot(sel + (e.deltaY > 0 ? 1 : -1)); }, { passive: true });
document.addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
  keys[e.code] = true;
  if (e.code === 'Space') e.preventDefault();
  if (state !== 'playing') return;
  if (/^Digit[1-9]$/.test(e.code)) selectSlot(+e.code.slice(5) - 1);
  else if (e.code === 'KeyE') grabDebris();
  else if (e.code === 'KeyI' || e.code === 'KeyB') toggleInventory();
  else if (e.code === 'KeyR') cycleWeather();
  else if (e.code === 'KeyF') toggleFly();
  else if (e.code === 'KeyT') cycleTime();
});
document.addEventListener('keyup', (e) => keys[e.code] = false);
addEventListener('resize', () => {
  camera.aspect = vmCam.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix(); vmCam.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

// ── touch controls ────────────────────────────────────────────────────────────
if (IS_TOUCH) {
  const joy = $('joy'), knob = $('joyKnob');
  let joyId = null, lookId = null, lookLast = { x: 0, y: 0 };
  const setKnob = (dx, dy) => knob.style.transform = `translate(${dx * 32}px,${dy * 32}px)`;
  addEventListener('touchstart', (e) => {
    if (state !== 'playing' || uiOpen) return;
    for (const t of e.changedTouches) {
      if (t.clientX < innerWidth * 0.42 && t.clientY > innerHeight * 0.45 && joyId === null) {
        joyId = t.identifier;
        joy.style.left = `${t.clientX - 60}px`; joy.style.top = `${t.clientY - 60}px`; joy.style.bottom = 'auto';
        joy.dataset.cx = t.clientX; joy.dataset.cy = t.clientY;
      } else if (lookId === null && !e.target.closest('button,.slot,#hudTop')) {
        lookId = t.identifier; lookLast = { x: t.clientX, y: t.clientY };
      }
    }
  }, { passive: true });
  addEventListener('touchmove', (e) => {
    for (const t of e.changedTouches) {
      if (t.identifier === joyId) {
        let dx = (t.clientX - joy.dataset.cx) / 48, dy = (t.clientY - joy.dataset.cy) / 48;
        const l = Math.hypot(dx, dy); if (l > 1) { dx /= l; dy /= l; }
        joyVec = { x: dx, y: dy }; setKnob(dx, dy);
      } else if (t.identifier === lookId) {
        player.yaw -= (t.clientX - lookLast.x) * 0.006;
        player.pitch = THREE.MathUtils.clamp(player.pitch - (t.clientY - lookLast.y) * 0.006, -1.55, 1.55);
        lookLast = { x: t.clientX, y: t.clientY };
      }
    }
    if (state === 'playing') e.preventDefault();
  }, { passive: false });
  const endTouch = (e) => {
    for (const t of e.changedTouches) {
      if (t.identifier === joyId) { joyId = null; joyVec = { x: 0, y: 0 }; setKnob(0, 0); }
      if (t.identifier === lookId) lookId = null;
    }
  };
  addEventListener('touchend', endTouch); addEventListener('touchcancel', endTouch);
  const hold = (id, set) => {
    const el = $(id);
    el.addEventListener('touchstart', (e) => { e.preventDefault(); set(true); }, { passive: false });
    el.addEventListener('touchend', (e) => { e.preventDefault(); set(false); }, { passive: false });
  };
  hold('btnJump', (v) => touchJump = v);
  hold('btnBreak', (v) => { touchBreak = v; if (v) { swingT = 1; breakBlock(); breakTimer = 0.28; } });
  hold('btnPlace', (v) => { touchPlace = v; if (v) { swingT = 1; placeBlock(); placeTimer = 0.28; } });
  $('btnGrab').addEventListener('click', grabDebris);
  $('btnWeatherT').addEventListener('click', cycleWeather);
  $('btnFlyT').addEventListener('click', toggleFly);
}
renderHotbar();
renderHearts();

// ── main loop ─────────────────────────────────────────────────────────────────
const clock = new THREE.Clock();
let fpsAcc = 0, fpsN = 0, fpsTimer = 0, birdTimer = 5;
function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  const elev = updateSky(dt);
  updateWeather(dt);
  updateDebris(dt);
  updateFuses(dt);

  if (state === 'menu') {
    menuAngle += dt * 0.055;
    camera.position.set(spawn.x + Math.cos(menuAngle) * 30, spawn.y + 16 + Math.sin(menuAngle * 0.7) * 3, spawn.z + Math.sin(menuAngle) * 30);
    camera.lookAt(spawn.x, spawn.y + 3, spawn.z);
    const { loading } = updateChunks(spawn.x, spawn.z, 3);
    $('loadTip').textContent = loading > 4 ? `⏳ Kan-3ammer l-3alam… (${loading} chunks)` : '✅ L-3alam wajed — اضغط العب!';
    updateAnimals(dt);
  } else {
    if (!uiOpen) {
      let remaining = dt; // fixed-ish physics substeps
      while (remaining > 0) { const s = Math.min(remaining, 1 / 60); stepPlayer(s); remaining -= s; }
      if (mouseBreak || touchBreak) { breakTimer -= dt; if (breakTimer <= 0) { swingT = 1; breakBlock(); breakTimer = 0.24; } }
      if (mousePlace || touchPlace) { placeTimer -= dt; if (placeTimer <= 0) { swingT = 1; placeBlock(); placeTimer = 0.24; } }
      animateViewmodel(dt, Math.hypot(player.vel.x, player.vel.z) > 0.6);
      if (shake > 0.003) {
        camera.position.x += (Math.random() - 0.5) * shake * 0.35;
        camera.position.y += (Math.random() - 0.5) * shake * 0.35;
        shake *= Math.pow(0.02, dt);
      }
    }
    updateChunks(player.pos.x, player.pos.z);
    updateAnimals(dt);
    birdTimer -= dt;
    if (birdTimer <= 0) { birdTimer = 6 + Math.random() * 9; if (elev > 0.15) SFX.chirp(); }

    const hit = uiOpen ? null : raycast();
    highlight.visible = !!hit;
    if (hit) highlight.position.set(hit.x + 0.5, hit.y + 0.5, hit.z + 0.5);

    fpsAcc += dt; fpsN++; fpsTimer -= dt;
    if (fpsTimer <= 0) {
      fpsTimer = 0.5;
      const fps = Math.round(fpsN / Math.max(fpsAcc, 1e-4)); fpsAcc = 0; fpsN = 0;
      const p = player.pos;
      $('info').textContent = `📍 ${Math.floor(p.x)}, ${Math.floor(p.y)}, ${Math.floor(p.z)} · ${fps} FPS${hit ? ` · 🎯 ${BLOCKS[hit.id].name}` : ''}`;
    }
  }
  updateParticles(dt);
  renderer.render(scene, camera);
  if (state === 'playing') {           // first-person held item, drawn on top
    renderer.autoClear = false;
    renderer.clearDepth();
    renderer.render(vmScene, vmCam);
    renderer.autoClear = true;
  }
}
animate();
