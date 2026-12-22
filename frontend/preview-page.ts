import { renderPreview } from './file-preview';

const title = document.getElementById('title')!;
const content = document.getElementById('content')!;
const params = new URLSearchParams(location.search);
const id = params.get('id');
const source = id ? `/api/v1/files/${encodeURIComponent(id)}/content` : '/document';
async function start() {
  const response = await fetch(source);
  if (!response.ok) throw new Error(`无法读取文件（${response.status}）`);
  const name = params.get('name') || response.headers.get('X-File-Name') || '文件';
  title.textContent = name;
  document.title = `${name} - yumeStudy`;
  await renderPreview(content, name, params.get('mime') || response.headers.get('Content-Type') || '', new Uint8Array(await response.arrayBuffer()));
}
start().catch(error => { content.textContent = error instanceof Error ? error.message : '预览失败'; });
