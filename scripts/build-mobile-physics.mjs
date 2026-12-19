import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { build } from 'vite';

const outputDirectory = process.argv[2];
const bundle = await build({
  configFile: false,
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  oxc: { jsx: { runtime: 'automatic' } },
  build: {
    write: false,
    lib: {
      entry: 'frontend/mobile-physics.tsx',
      name: 'YumeStudyPhysics',
      formats: ['iife'],
    },
    cssCodeSplit: false,
    minify: true,
  },
});
const files = bundle[0].output;
const javascript = files.find(file => file.type === 'chunk').code;
const stylesheet = files.find(file => file.type === 'asset' && file.fileName.endsWith('.css')).source;
await mkdir(outputDirectory, { recursive: true });
await Promise.all([
  writeFile(join(outputDirectory, 'figure.js'), javascript),
  writeFile(join(outputDirectory, 'figure.css'), stylesheet),
]);
