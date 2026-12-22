import { renderAsync } from 'docx-preview';
import { pptxToHtml } from '@jvmr/pptx-to-html';
import readXlsxFile from 'read-excel-file/browser';
import * as pdfjs from 'pdfjs-dist';
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url&no-inline';

pdfjs.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

const extension = (name: string) => name.split('.').pop()?.toLowerCase() ?? '';
const textExtensions = new Set(['txt', 'md', 'py', 'js', 'ts', 'tsx', 'json', 'xml', 'html', 'css', 'log', 'yaml', 'yml', 'ini', 'sql', 'csv']);
const imageExtensions = new Set(['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg']);
const audioExtensions = new Set(['mp3', 'wav', 'ogg', 'm4a', 'aac', 'flac']);
const videoExtensions = new Set(['mp4', 'webm', 'mov']);

function message(root: HTMLElement, text: string) {
  const paragraph = document.createElement('p');
  paragraph.textContent = text;
  root.append(paragraph);
}

export async function renderPreview(root: HTMLElement, name: string, mime: string, bytes: Uint8Array): Promise<void> {
  root.replaceChildren();
  const ext = extension(name);
  const blob = new Blob([new Uint8Array(bytes)], { type: mime || 'application/octet-stream' });
  if (ext === 'docx') {
    await renderAsync(blob, root, undefined, { renderAltChunks: false, useBase64URL: true });
  } else if (ext === 'pptx') {
    const slides = await pptxToHtml(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer, {
      width: 960, height: 540, scaleToFit: true,
    });
    for (const [index, html] of slides.entries()) {
      const label = document.createElement('h2');
      label.textContent = `第 ${index + 1} 页`;
      const frame = document.createElement('iframe');
      frame.title = label.textContent;
      const container = document.createElement('div');
      container.className = 'slide';
      container.style.overflow = 'hidden';
      Object.assign(frame.style, { border: '0', display: 'block', width: '960px', height: '540px', transformOrigin: 'top left' });
      frame.setAttribute('sandbox', '');
      frame.srcdoc = '<meta http-equiv="Content-Security-Policy" content="default-src data: blob:; script-src \'none\'; style-src \'unsafe-inline\' data:; img-src data: blob:"><meta name="viewport" content="width=device-width,initial-scale=1">' + html;
      container.append(frame);
      root.append(label, container);
      new ResizeObserver(([entry]) => {
        frame.style.transform = `scale(${entry.contentRect.width / 960})`;
      }).observe(container);
    }
  } else if (ext === 'xlsx') {
    const sheets = await readXlsxFile(blob);
    for (const sheet of sheets) {
      const rows = sheet.data;
      const heading = document.createElement('h2');
      heading.textContent = sheet.sheet;
      root.append(heading);
      const table = document.createElement('table');
      for (const row of rows.slice(0, 2000)) {
        const tr = document.createElement('tr');
        for (const value of row) {
          const cell = document.createElement('td');
          cell.textContent = value instanceof Date ? value.toLocaleString() : String(value ?? '');
          tr.append(cell);
        }
        table.append(tr);
      }
      root.append(table);
      if (rows.length > 2000) message(root, `仅显示前 2000 行，共 ${rows.length} 行。`);
    }
  } else if (ext === 'pdf' || mime === 'application/pdf') {
    const pdfDocument = await pdfjs.getDocument({
      data: bytes, useSystemFonts: true, useWorkerFetch: false,
      cMapUrl: new URL('./pdf/cmaps/', location.href).href, cMapPacked: true,
      standardFontDataUrl: new URL('./pdf/standard_fonts/', location.href).href,
    }).promise;
    for (let index = 1; index <= pdfDocument.numPages; index++) {
      const page = await pdfDocument.getPage(index);
      const viewport = page.getViewport({ scale: Math.min(devicePixelRatio || 1, 2) * 1.25 });
      const canvas = document.createElement('canvas');
      canvas.width = viewport.width;
      canvas.height = viewport.height;
      canvas.style.maxWidth = '100%';
      const context = canvas.getContext('2d');
      if (!context) throw new Error('无法绘制 PDF');
      await page.render({ canvasContext: context, viewport }).promise;
      root.append(canvas);
      page.cleanup();
    }
  } else if (imageExtensions.has(ext) || mime.startsWith('image/')) {
    const image = document.createElement('img');
    image.alt = name;
    image.className = 'preview-image';
    const url = URL.createObjectURL(blob);
    image.src = url;
    image.onload = image.onerror = () => URL.revokeObjectURL(url);
    root.append(image);
  } else if (audioExtensions.has(ext) || mime.startsWith('audio/') || videoExtensions.has(ext) || mime.startsWith('video/')) {
    const media = document.createElement(videoExtensions.has(ext) || mime.startsWith('video/') ? 'video' : 'audio');
    media.controls = true;
    media.className = 'preview-media';
    media.src = URL.createObjectURL(blob);
    root.append(media);
    window.addEventListener('pagehide', () => URL.revokeObjectURL(media.src), { once: true });
  } else if (textExtensions.has(ext) || mime.startsWith('text/')) {
    const pre = document.createElement('pre');
    pre.textContent = new TextDecoder('utf-8').decode(bytes);
    root.append(pre);
  } else {
    message(root, '此格式暂不支持应用内预览，可保存原文件后用其他应用打开。');
  }
}
