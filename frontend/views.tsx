import { useState } from 'react';
import type { FormEvent } from 'react';
import Markdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import { api } from './api';
import type { Graph, GraphNode, Note, Route, Topic } from './api';

type Props = { topic: Topic; graph: Graph | null; refresh: () => Promise<void>; report: (error: unknown) => void };

export function GraphView({ topic, graph, routes, refresh, report }: Props & { routes: Route[] }) {
  const [chosen, setChosen] = useState('');
  const [editor, setEditor] = useState<'new' | 'edit' | 'edge' | 'merge'>();
  const nodes = graph?.nodes ?? [];
  const node = nodes.find(item => item.id === chosen);
  const route = routes.find(item => item.id === topic.active_route_id);
  const root = '/topics/' + topic.id;
  const coords = (index: number) => [16 + index % 3 * 214, 12 + Math.floor(index / 3) * 84];

  async function mutate(path: string, method: string, body?: unknown) {
    try {
      await api(root + path, method, body);
      await refresh();
      setEditor(undefined);
    } catch (error) { report(error); }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    if (editor === 'merge') {
      void mutate('/graph/nodes/' + chosen + '/merge', 'POST', { target_node_id: data.get('target') });
    } else if (editor === 'edge') {
      void mutate('/graph/edges', 'POST', { source_node_id: data.get('source'), target_node_id: data.get('target') });
    } else {
      const original = new Map((editor === 'edit' ? node?.items : [])?.map(item => [item.content, item]));
      const items = [...new Set(String(data.get('items')).split('\n').map(line => line.trim()).filter(Boolean))]
        .map(content => original.get(content) ?? { id: crypto.randomUUID(), content, covered: false });
      const updating = editor === 'edit';
      void mutate('/graph/nodes' + (updating ? '/' + chosen : ''), updating ? 'PATCH' : 'POST', { title: data.get('title'), items });
    }
  }

  function select(item: GraphNode) {
    setChosen(item.id);
    setEditor(undefined);
  }

  return <section className="panel">
    <div className="panel-head"><h2>知识图谱</h2><div className="actions">
      <button onClick={() => setEditor('new')}>添加节点</button>
      {nodes.length > 1 && <button onClick={() => setEditor('edge')}>添加关系</button>}
    </div></div>
    {!nodes.length && <p className="secondary">可以在对话中请伙伴建立知识图谱。</p>}
    {nodes.length > 0 && <>
      <div className="actions">
        <label>学习路线 <select value={route?.id || ''} onChange={event => void mutate('', 'PATCH', { active_route_id: event.target.value || null })}>
          <option value="">自由学习</option>
          {routes.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select></label>
        {topic.last_studied_node_id && <button onClick={() => { setChosen(topic.last_studied_node_id!); setEditor(undefined); }}>回到上次学习</button>}
      </div>
      <svg className="graph" viewBox={'0 0 658 ' + (Math.ceil(nodes.length / 3) * 84 + 5)} aria-label="知识图谱节点">
        {graph?.edges.map(edge => {
          const [x1, y1] = coords(nodes.findIndex(item => item.id === edge.source_node_id));
          const [x2, y2] = coords(nodes.findIndex(item => item.id === edge.target_node_id));
          const highlight = route?.node_ids.some((id, index) => id === edge.source_node_id && route.node_ids[index + 1] === edge.target_node_id);
          return <line key={edge.id} x1={x1 + 92} y1={y1 + 27} x2={x2 + 92} y2={y2 + 27}
            stroke={highlight ? route?.color : 'var(--line)'} strokeWidth={highlight ? 3 : 2} />;
        })}
        {nodes.map((item, index) => {
          const [x, y] = coords(index);
          return <foreignObject key={item.id} x={x} y={y} width={190} height={64}>
            <button className={'graph-node' + (chosen === item.id ? ' selected' : '')}
              style={{ borderColor: route?.node_ids.includes(item.id) ? route.color : undefined }} onClick={() => select(item)}>
              <span>{item.title}</span><progress aria-label="完成度" max={1} value={item.completion} /><small>{Math.round(item.completion * 100)}%</small>
            </button>
          </foreignObject>;
        })}
      </svg>
    </>}
    {node && !editor && <div>
      <div className="panel-head"><h3>{node.title}</h3><div className="actions">
        <button onClick={() => setEditor('edit')}>编辑节点</button>
        {nodes.length > 1 && <button onClick={() => setEditor('merge')}>合并节点</button>}
        <button onClick={() => { if (confirm('删除节点？笔记将移到未挂载。')) void mutate('/graph/nodes/' + node.id, 'DELETE'); }}>删除节点</button>
      </div></div>
      {node.items.map(item => <label className="check" key={item.id}>
        <input type="checkbox" checked={item.covered} onChange={event => void mutate('/graph/nodes/' + node.id, 'PATCH',
          { items: node.items.map(other => other.id === item.id ? { ...other, covered: event.target.checked } : other) })} />
        {item.content}
      </label>)}
      {graph?.edges.filter(edge => edge.source_node_id === node.id).map(edge => <div className="file-row" key={edge.id}>
        {nodes.find(item => item.id === edge.target_node_id)?.title}
        <button onClick={() => void mutate('/graph/edges/' + edge.id, 'DELETE')}>移除关系</button>
      </div>)}
    </div>}
    {editor && <form className="editor" key={editor + chosen} onSubmit={submit}>
      {(editor === 'new' || editor === 'edit') && <>
        <label>名称<input name="title" required defaultValue={editor === 'edit' ? node?.title : ''} /></label>
        <label>细分知识点（每行一项）<textarea name="items" defaultValue={editor === 'edit' ? node?.items.map(item => item.content).join('\n') : ''} /></label>
      </>}
      {editor === 'edge' && <label>起点<select name="source" defaultValue={chosen}>{nodes.map(item => <option value={item.id} key={item.id}>{item.title}</option>)}</select></label>}
      {(editor === 'edge' || editor === 'merge') && <label>目标节点<select name="target" required>
        <option value="">选择节点</option>{nodes.filter(item => editor !== 'merge' || item.id !== chosen).map(item => <option value={item.id} key={item.id}>{item.title}</option>)}
      </select></label>}
      <div className="actions"><button className="primary">保存</button><button type="button" onClick={() => setEditor(undefined)}>取消</button></div>
    </form>}
  </section>;
}

export function NotesView({ topic, graph, notes, refresh, report }: Props & { notes: Note[] }) {
  const [folder, setFolder] = useState('all');
  const [editing, setEditing] = useState<Note | null>();
  const [viewId, setViewId] = useState('');
  const view = notes.find(note => note.id === viewId);
  const nodes = graph?.nodes ?? [];
  const visible = notes.filter(note => folder === 'all' || (folder === 'favorite' ? note.is_favorite : folder === 'none' ? !note.node_id : note.node_id === folder));
  const root = '/topics/' + topic.id + '/notes';

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    try {
      const saved = await api<Note>(root + (editing ? '/' + editing.id : ''), editing ? 'PATCH' : 'POST', {
        title: data.get('title'), body_md: data.get('body_md'), node_id: data.get('node_id') || null,
      });
      await refresh();
      setEditing(undefined);
      setViewId(saved.id);
    } catch (error) { report(error); }
  }

  async function toggle(note: Note) {
    try {
      await api(root + '/' + note.id, 'PATCH', { is_favorite: !note.is_favorite });
      await refresh();
    } catch (error) { report(error); }
  }

  return <section className="panel">
    <div className="panel-head"><h2>笔记</h2><button onClick={() => setEditing(null)}>新建笔记</button></div>
    <label>文件夹 <select value={folder} onChange={event => setFolder(event.target.value)}>
      <option value="all">全部</option><option value="none">未挂载</option><option value="favorite">收藏</option>
      {nodes.map(node => <option key={node.id} value={node.id}>{node.title}</option>)}
    </select></label>
    {visible.map(note => <div className="file-row" key={note.id}>
      <button onClick={() => { setEditing(undefined); setViewId(note.id); }}>{note.title}</button>
      <button aria-pressed={note.is_favorite} onClick={() => void toggle(note)}>{note.is_favorite ? '已收藏' : '收藏'}</button>
    </div>)}
    {editing !== undefined ? <form className="editor" key={editing?.id || 'new'} onSubmit={save}>
      <label>标题<input name="title" defaultValue={editing?.title} required /></label>
      <label>节点<select name="node_id" defaultValue={editing ? editing.node_id ?? '' : nodes.some(node => node.id === folder) ? folder : ''}>
        <option value="">未挂载</option>{nodes.map(node => <option key={node.id} value={node.id}>{node.title}</option>)}
      </select></label>
      <label>Markdown<textarea name="body_md" defaultValue={editing?.body_md} rows={8} /></label>
      <div className="actions"><button className="primary">保存</button><button type="button" onClick={() => setEditing(undefined)}>取消</button></div>
    </form> : view && <article><div className="panel-head"><h3>{view.title}</h3><button onClick={() => setEditing(view)}>编辑</button></div>
      <Markdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>{view.body_md}</Markdown></article>}
  </section>;
}
