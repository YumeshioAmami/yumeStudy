import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { api } from './api';
import type { Topic } from './api';

type ToolPack = { id: string; name: string; description: string; tools: { id: string; name: string }[] };
type EnabledPacks = { pack_ids: string[] };
type Material = { id: string; title: string } & (
  { kind: 'configuration'; content: { guidance: string } } |
  { kind: 'workflow'; content: { applies_to: string; steps: string[]; tool_ids: string[] } }
);

function PackMaterials({ path, pack }: { path: string; pack: ToolPack }) {
  const [materials, setMaterials] = useState<Material[]>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function load() {
    if (loading) return;
    setLoading(true);
    setError('');
    try {
      setMaterials(await api<Material[]>(path + '/' + pack.id + '/materials'));
    } catch (error) {
      setError(error instanceof Error ? error.message : '读取学习参考失败');
    } finally {
      setLoading(false);
    }
  }

  return <details className="pack-materials" onToggle={event => { if (event.currentTarget.open) void load(); }}>
    <summary>学习配置与流程</summary>
    {loading && <p className="secondary" role="status">正在加载…</p>}
    {error && <p role="alert">{error}</p>}
    {materials?.length === 0 && <p className="secondary">本主题还没有这类参考资料。</p>}
    {materials?.map(material => <details className="pack-material" key={material.id}>
      <summary>{material.kind === 'configuration' ? '学习配置' : '学习流程'} · {material.title}</summary>
      {material.kind === 'configuration' ? <p>{material.content.guidance}</p> : <>
        <p>{material.content.applies_to}</p>
        <ol>{material.content.steps.map((step, index) => <li key={index}>{step}</li>)}</ol>
        {material.content.tool_ids.length > 0 && <p className="secondary">
          建议工具　{material.content.tool_ids.map(id => pack.tools.find(tool => tool.id === id)?.name ?? id).join('、')}
        </p>}
      </>}
    </details>)}
  </details>;
}

export function TopicSettings({ topic, close, onSave }: {
  topic: Topic; close: () => void; onSave: (topic: Topic) => void;
}) {
  const [title, setTitle] = useState(topic.title);
  const [packs, setPacks] = useState<ToolPack[]>();
  const [enabled, setEnabled] = useState<string[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [filter, setFilter] = useState('');
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const path = '/topics/' + topic.id + '/tool-packs';
  const packsChanged = enabled.length !== selected.length || selected.some(id => !enabled.includes(id));
  const titleChanged = title.trim() !== topic.title;
  const selectedPacks = packs?.filter(pack => selected.includes(pack.id)) ?? [];
  const filteredPacks = packs?.filter(pack => (pack.name + ' ' + pack.tools.map(tool => tool.name).join(' '))
    .toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()));

  useEffect(() => {
    let active = true;
    Promise.all([api<ToolPack[]>('/tool-packs'), api<EnabledPacks>(path)]).then(([catalog, setting]) => {
      if (!active) return;
      setPacks(catalog);
      setEnabled(setting.pack_ids);
      setSelected(setting.pack_ids);
    }).catch(error => {
      if (active) setError(error instanceof Error ? error.message : '读取工具包失败');
    });
    return () => { active = false; };
  }, [path]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim() || (!titleChanged && !packsChanged) || saving) return;
    setSaving(true);
    setError('');
    try {
      const updated = await api<Topic>('/topics/' + topic.id, 'PATCH', {
        ...(titleChanged ? { title: title.trim() } : {}),
        ...(packsChanged ? { pack_ids: selected } : {}),
      });
      onSave(updated);
      close();
    } catch (error) {
      setError(error instanceof Error ? error.message : '保存主题设置失败');
      setSaving(false);
    }
  }

  return <div className="modal-backdrop" onClick={event => {
    if (!saving && event.target === event.currentTarget) close();
  }}>
    <form className="modal topic-settings-modal" role="dialog" aria-modal="true" aria-labelledby="topic-settings-heading"
      onSubmit={save} onKeyDown={event => {
        if (saving || event.key !== 'Escape') return;
        if (dropdownOpen) setDropdownOpen(false);
        else close();
      }}>
      <div className="panel-head">
        <h2 id="topic-settings-heading">主题设置</h2>
        <button type="button" disabled={saving} aria-label="关闭" onClick={close}>×</button>
      </div>
      <label>主题名称<input value={title} onChange={event => setTitle(event.target.value)} autoFocus required disabled={saving} /></label>
      <span id="topic-pack-label">工具包</span>
      {!packs && !error && <p role="status">正在读取工具包…</p>}
      {packs?.length === 0 && <p className="secondary">暂无可用工具包</p>}
      {!!packs?.length && <div className="pack-dropdown">
        <button type="button" className="pack-dropdown-trigger" disabled={saving} aria-expanded={dropdownOpen}
          aria-labelledby="topic-pack-label topic-pack-selection" aria-controls="topic-pack-options"
          onClick={() => setDropdownOpen(open => !open)}>
          <span id="topic-pack-selection">{selectedPacks.length ? '已选 ' + selectedPacks.length + ' 个工具包' : '选择工具包'}</span>
          <svg className={dropdownOpen ? 'chevron down' : 'chevron'} viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" /></svg>
        </button>
        {dropdownOpen && <div id="topic-pack-options" className="pack-dropdown-options" role="group" aria-labelledby="topic-pack-label">
          <input type="search" aria-label="搜索工具包" placeholder="搜索工具包" value={filter}
            onChange={event => setFilter(event.target.value)} />
          <div className="pack-options-scroll">
            {filteredPacks?.map(pack => <label className="pack-check" key={pack.id} title={pack.description}>
              <input type="checkbox" checked={selected.includes(pack.id)} disabled={saving} onChange={event => {
                const checked = event.target.checked;
                setSelected(current => checked ? [...current, pack.id] : current.filter(id => id !== pack.id));
              }} />
              <span>{pack.name}</span>
            </label>)}
            {filteredPacks?.length === 0 && <p className="secondary">没有匹配的工具包</p>}
          </div>
        </div>}
      </div>}
      {selectedPacks.length > 0 && <ul className="selected-packs">{selectedPacks.map(pack => <li key={pack.id}>
        <strong>{pack.name}</strong>
        <p className="secondary">{pack.tools.map(tool => tool.name).join('、')}</p>
        {enabled.includes(pack.id) && <PackMaterials path={path} pack={pack} />}
      </li>)}</ul>}
      {error && <p role="alert">{error}</p>}
      <div className="modal-actions">
        <button type="button" disabled={saving} onClick={close}>取消</button>
        <button className="primary" disabled={!title.trim() || (!titleChanged && !packsChanged) || saving}>{saving ? '正在保存…' : '保存'}</button>
      </div>
    </form>
  </div>;
}
