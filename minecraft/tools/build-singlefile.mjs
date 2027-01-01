#!/usr/bin/env node
// Build a single self-contained HTML file (no server, no network needed).
//   node tools/build-singlefile.mjs
// Requires esbuild (npm i -D esbuild) — the bundle is produced with
//   esbuild src/game.js --bundle --format=esm --alias:three=../vendor/three.module.js
import { readFileSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..');            // …/minecraft
const repo = resolve(root, '..');            // repo root (holds vendor/)
const out = resolve(root, 'Minecraft-Realistic.html');

const esbuild = process.env.ESBUILD || 'esbuild';
const bundle = execFileSync(esbuild, [
  resolve(root, 'src/game.js'),
  '--bundle', '--format=esm', '--minify', '--target=es2020', '--legal-comments=none',
  `--alias:three=${resolve(root, 'vendor/three.module.js')}`,
], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });

const css = readFileSync(resolve(root, 'src/style.css'), 'utf8');
let html = readFileSync(resolve(root, 'index.html'), 'utf8');

html = html
  .replace(/<script type="importmap">[\s\S]*?<\/script>\s*/, '')
  .replace(/<link rel="stylesheet" href="src\/style\.css">/, () => `<style>\n${css}\n</style>`)
  .replace(/<script type="module" src="src\/game\.js"><\/script>/,
    () => `<script type="module">\n${bundle.replace(/<\/script/gi, '<\\/script')}\n</script>`);

writeFileSync(out, html);
const kb = (Buffer.byteLength(html) / 1024).toFixed(0);
console.log(`✅ ${out}  (${kb} KB, single file)`);
