import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

export function previewPdfAssets() {
  return {
    name: 'preview-pdf-assets',
    apply: 'build',
    generateBundle() {
      for (const folder of ['cmaps', 'standard_fonts']) {
        const directory = join('node_modules', 'pdfjs-dist', folder);
        for (const name of readdirSync(directory)) {
          this.emitFile({ type: 'asset', fileName: `pdf/${folder}/${name}`, source: readFileSync(join(directory, name)) });
        }
      }
    },
  };
}
