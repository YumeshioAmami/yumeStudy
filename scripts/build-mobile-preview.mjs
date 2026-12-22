import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { build } from 'vite';

const directory = process.argv[2];
const result = await build({
  configFile: false, base: './',
  build: { write: false, assetsInlineLimit: 0,
    lib: { entry: 'frontend/preview-page.ts', name: 'YumeStudyPreview', formats: ['es'] },
  },
});
await mkdir(directory, { recursive: true });
for (const file of result[0].output) {
  await writeFile(join(directory, file.fileName), file.type === 'chunk' ? file.code : file.source);
}
await writeFile(join(directory, 'index.html'), `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src data: blob:; media-src blob:; frame-src 'self'; connect-src 'self'; worker-src 'self' blob: data:"><style>body{margin:0;background:#f5f4ef;color:#28362e;font:15px/1.5 system-ui,sans-serif}header{padding:12px 20px;background:white}main{padding:18px;overflow:auto}canvas,.slide{display:block;max-width:100%;margin:16px auto 28px;background:white}.slide{width:min(960px,100%);aspect-ratio:16/9;border:0}.preview-image,.preview-media{max-width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}table{border-collapse:collapse}td{border:1px solid #ddd;padding:4px 8px}</style><header id="title">正在加载…</header><main id="content"></main><script type="module" src="./${result[0].output.find(f => f.type === 'chunk').fileName}"></script></html>`);
