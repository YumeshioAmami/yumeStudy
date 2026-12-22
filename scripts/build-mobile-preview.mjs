import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { build } from 'vite';
import { previewPdfAssets } from './preview-pdf-assets.mjs';

const directory = process.argv[2];
const result = await build({
  configFile: false, base: './',
  plugins: [previewPdfAssets()],
  build: { write: false, assetsInlineLimit: 0,
    lib: { entry: 'frontend/preview-page.ts', name: 'YumeStudyPreview', formats: ['es'] },
    rolldownOptions: { output: { assetFileNames: 'pdf.worker.min.mjs' } },
  },
});
await mkdir(directory, { recursive: true });
for (const file of result[0].output) {
  const target = join(directory, file.fileName);
  await mkdir(dirname(target), { recursive: true });
  await writeFile(target, file.type === 'chunk' ? file.code : file.source);
}
const page = await readFile('preview.html', 'utf8');
const policy = "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src data: blob:; media-src blob:; font-src data:; frame-src 'self'; connect-src 'self'; worker-src 'self'";
const entry = result[0].output.find(file => file.type === 'chunk' && file.isEntry);
await writeFile(join(directory, 'index.html'), page
  .replace('</title>', `</title><meta http-equiv="Content-Security-Policy" content="${policy}">`)
  .replace('/frontend/preview-page.ts', './' + entry.fileName));
