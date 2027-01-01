# ⛏️ Minecraft Realistic — Physics Survival

Lo3ba **Minecraft 3D wa9i3iya** f l-moutasaffih (browser): bni, kesser, w **sour  kaythaddou**
(theme collapse), **TNT** kaytferga3, **debris** katjme3ha b `E`, w **taqs** kaytbeddel b `R`. 💥

A first-person voxel **survival** sandbox: realistic procedural textures, structural collapse
physics, TNT demolition with flying debris you can pick up, dynamic weather, and a SURVIVAL
hearts HUD. Everything runs offline in one file — no server, no downloads, no assets.

## ▶ Play — direct download (single file)

**[⬇️ Download `Minecraft-Realistic.html`](https://raw.githubusercontent.com/zakariabouifri03-max/neurio/arena/e480dd6f-neurio/minecraft/Minecraft-Realistic.html)**

Open the downloaded file in Chrome / Edge / Firefox / Safari (double-click) — the whole game is
inside that one HTML file (~545 KB, Three.js inlined). Works offline, and on phones too.

Or serve the folder and open `/minecraft/`:

```bash
python3 -m http.server 8000     # → http://localhost:8000/minecraft/
```

## 🎮 Controls — كيفاش تلعب

| Action | PC | 📱 Mobile |
|---|---|---|
| Move — تحرك | `W A S D` | left joystick |
| Look — شوف | mouse (pointer lock) | drag the right side |
| Break block / hit TNT — كسّر / فرقّع | left click (hold) | ⛏️ (hold) |
| Place block / use — بني / خدم | right click (hold) | 🧱 |
| **Grab debris** — جمع الحطام | **`E`** | ✋ |
| **Weather** — الطقس | **`R`** | 🌧️ |
| Jump / swim | `Space` | ⬆️ |
| Sprint | `Shift` | — |
| Fly | `F` | 🕊️ |
| Inventory | `I` (`B` too) | 🎒 |
| Select item | `1–9` / wheel | tap the hotbar |
| Time of day | `T` | 🕐 |
| Pause | `Esc` | ⏸ |

## 💥 The physics that make it "Realistic"

- **Structural collapse** — bite the bottom out of a wall and a flood-fill check runs: if the
  remaining blocks have no path down to the ground, the whole slab detaches, turns into tumbling
  debris cubes (real collision + bounce + spin), shakes the camera and rumbles. `E` collects the
  nearest debris piece straight into your hotbar.
- **TNT demolition** — hit TNT to light a fuse, it blows a 3.6-block crater, chain-ignites
  neighbouring TNT blocks, launches half the destroyed blocks as pickable debris, knocks you back
  and hurts you if you stand too close.
- **Debris physics** — every mesh falls with gravity, bounces on real voxel collision, decays
  after 45 s (max 240 live pieces, pooled geometry per block type).
- **Weather (`R`)** — clear → overcast → rain → thick fog → thunderstorm with lightning flashes,
  re-tinted fog/sky, dimmed sun & hemisphere light, and 850 GPU rain particles that follow you.
- **SURVIVAL HUD** — 10 red hearts, 9-slot hotbar with item counts, damage from TNT blasts,
  wall collapses and hard falls, plus respawn at world spawn. Raw meat heals 3 hearts.
- **Realism layer** — per-vertex AO, a 64px procedural texture atlas reused as a bump map,
  ACES filmic tone mapping, PCF soft shadows, distance fog, day/night sun & moon, stars, drifting
  clouds, animated water, blocky wildlife, break particles, screen shake and synth SFX.

## 🗂️ Files

```
minecraft/
├── Minecraft-Realistic.html   # ⭐ single-file build — download & double-click
├── index.html                 # dev entry (title screen, HUD, inventory, pause, touch UI)
├── vendor/three.module.js     # Three.js r170 (vendored, offline)
├── tools/build-singlefile.mjs # rebuild the single file: node tools/build-singlefile.mjs
└── src/
    ├── game.js      # renderer, physics, debris, collapse, TNT, weather, HUD, input, SFX
    ├── world.js     # chunk storage + seeded terrain / biomes / caves / ores / trees
    ├── mesher.js    # culled chunk meshing with vertex AO + face shading
    ├── textures.js  # procedural canvas atlas (materials, water, clouds, UI icons)
    ├── blocks.js    # block registry + tile mapping
    ├── noise.js     # seeded 2D/3D value-noise & fBm
    └── style.css
```

Edits are auto-saved per seed in `localStorage`; change the seed on the title screen (or 🎲 in the
pause menu) for a brand-new world, and `🗑️ Reset World` clears it.
