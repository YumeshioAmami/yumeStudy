import { useState } from 'react';
import { api, base, upload } from './api';
import type { LibraryFile } from './api';

const folderMime = 'application/x-yumestudy-folder';
const folderPath = (file: LibraryFile) => [file.folder, file.name].filter(Boolean).join('/');

export function KnowledgeFiles({ topicId, files, refresh, report }: {
  topicId: string; files: LibraryFile[]; refresh: () => Promise<void>; report: (err: unknown) => void;
}) {
  const [folder, setFolder] = useState('');
  const [newName, setNewName] = useState<string>();
  const [busy, setBusy] = useState(false);
  const root = '/topics/' + topicId;
  const folders = files.filter(file => file.mime_type === folderMime);
  const current = folders.some(file => folderPath(file) === folder) ? folder : '';
  const visible = files.filter(file => file.folder === current).sort((a, b) =>
    Number(b.mime_type === folderMime) - Number(a.mime_type === folderMime) || a.name.localeCompare(b.name));

  async function mutate(action: () => Promise<unknown>) {
    setBusy(true);
    try { await action(); } catch (error) { report(error); }
    finally {
      try { await refresh(); } catch (error) { report(error); }
      setBusy(false);
    }
  }

  return <section className="panel">
    <div className="panel-head">
      <div className="actions">
        {current && <button onClick={() => setFolder(current.split('/').slice(0, -1).join('/'))}>返回上一级</button>}
        <strong>{current || '知识库'}</strong>
      </div>
      <div className="actions">
        <button disabled={busy} onClick={() => setNewName('')}>新建文件夹</button>
        <label className="upload">上传文件<input type="file" multiple disabled={busy} onChange={event => {
          const selected = Array.from(event.target.files ?? []);
          event.target.value = '';
          if (selected.length) void mutate(async () => {
            for (const file of selected) await upload(root + '/knowledge-files?folder=' + encodeURIComponent(current), file);
          });
        }} /></label>
      </div>
    </div>
    {newName !== undefined && <form className="actions" onSubmit={event => {
      event.preventDefault();
      void mutate(async () => {
        await api(root + '/knowledge-folders', 'POST', { name: newName, folder: current });
        setNewName(undefined);
      });
    }}>
      <input aria-label="文件夹名称" value={newName} required autoFocus onChange={event => setNewName(event.target.value)} />
      <button disabled={busy}>创建</button>
      <button type="button" onClick={() => setNewName(undefined)}>取消</button>
    </form>}
    {visible.map(file => <div className="file-row" key={file.id}>
      {file.mime_type === folderMime
        ? <button onClick={() => setFolder(folderPath(file))}>📁 {file.name}</button>
        : <a href={base + '/files/' + file.id + '/content'} download={file.name} title={file.description}>{file.name}</a>}
      <div className="actions">
        {file.mime_type !== folderMime && folders.length > 0 &&
          <select aria-label={`移动 ${file.name}`} value="" disabled={busy} onChange={event => {
            const destination = event.target.value;
            void mutate(() => api(root + '/knowledge-files/' + file.id, 'PATCH', { folder: destination === '/' ? '' : destination }));
          }}>
            <option value="" disabled>移动到</option>
            {current && <option value="/">根目录</option>}
            {folders.filter(item => folderPath(item) !== current)
              .map(item => <option key={item.id} value={folderPath(item)}>{folderPath(item)}</option>)}
          </select>}
        <button disabled={busy} onClick={() => {
          if (confirm(`从知识库移除「${file.name}」？`)) void mutate(() => api(root + '/knowledge-files/' + file.id, 'DELETE'));
        }}>移除</button>
      </div>
    </div>)}
    {!visible.length && <p className="secondary">此文件夹为空。</p>}
  </section>;
}
