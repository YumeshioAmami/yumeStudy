import type { Attachment } from './api';
import { base } from './api';

const desktop = (window as Window & { studyWindow?: { preview: (file: { id: string; name: string; mime: string }) => void } }).studyWindow;
export function PreviewAction({ file }: { file: Attachment }) {
  function open() {
    if (desktop) desktop.preview({ id: file.id, name: file.name, mime: file.mime_type });
    else window.open(`/preview.html?id=${encodeURIComponent(file.id)}&name=${encodeURIComponent(file.name)}&mime=${encodeURIComponent(file.mime_type)}`, '_blank', 'noopener');
  }
  return <span className="actions"><button type="button" onClick={open}>预览 {file.name}</button><a href={`${base}/files/${encodeURIComponent(file.id)}/content`} download={file.name}>保存</a></span>;
}
