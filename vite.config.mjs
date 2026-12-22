import { defineConfig } from 'vite';
import { previewPdfAssets } from './scripts/preview-pdf-assets.mjs';

export default defineConfig({
  plugins: [previewPdfAssets()],
  esbuild: { jsx: 'automatic' },
  build: {
    rollupOptions: {
      input: { index: 'index.html', preview: 'preview.html' },
      output: {
        // The Windows static server can report .mjs as text/plain.
        assetFileNames: asset => asset.names.includes('pdf.worker.min.mjs')
          ? 'assets/pdf.worker-[hash].js' : 'assets/[name]-[hash][extname]',
      },
    },
  },
  server: {
    host: '127.0.0.1',
    proxy: { '/api': 'http://127.0.0.1:8765' },
  },
});
