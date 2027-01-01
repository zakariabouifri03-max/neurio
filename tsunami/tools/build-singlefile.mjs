#!/usr/bin/env node
// Package the game as ONE self-contained HTML file (double-click to play, works offline).
// The game code itself is untouched — this only inlines CSS + ES modules.
//   ESBUILD=/path/to/esbuild node tools/build-singlefile.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..');                  // …/tsunami
const out = resolve(root, 'TSUNAMI.html');
const esbuild = process.env.ESBUILD || 'esbuild';

const bundle = execFileSync(esbuild, [
  resolve(root, 'src/main.js'),
  '--bundle', '--format=esm', '--minify', '--target=es2020', '--legal-comments=none',
  `--alias:three=${resolve(root, 'vendor/three.module.js')}`,
  `--alias:three/addons/BufferGeometryUtils.js=${resolve(root, 'vendor/BufferGeometryUtils.js')}`,
], { encoding: 'utf8', maxBuffer: 128 * 1024 * 1024 });

const css = readFileSync(resolve(root, 'src/style.css'), 'utf8');
let html = readFileSync(resolve(root, 'index.html'), 'utf8');

html = html
  .replace(/<script type="importmap">[\s\S]*?<\/script>\s*/, () => '')
  .replace(/<link rel="stylesheet" href="\.\/src\/style\.css">/, () => `<style>\n${css}\n</style>`)
  .replace(/<script type="module" src="\.\/src\/main\.js"><\/script>/,
    () => `<script type="module">\n${bundle.replace(/<\/script/gi, '<\\/script')}\n</script>`);

writeFileSync(out, html);
console.log(`✅ ${out} (${(Buffer.byteLength(html) / 1024).toFixed(0)} KB single file)`);
