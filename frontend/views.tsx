import { useState } from 'react';
import type { FormEvent } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import { api } from './api';
import type { Graph, GraphNode, Note, Route, Topic } from './api';
import { KnowledgeGraph } from './knowledge-graph';

type Props = { topic: Topic; graph: Graph | null; refresh: () => Promise<void>; report: (error: unknown) => void };

const emptyNodes: GraphNode[] = [];

export function GraphView({ topic, graph, routes, notes, refresh, report }: Props & { routes: Route[]; notes: Note[] }) {
  const [chosen, setChosen] = useState('');
  const [showRoute, setShowRoute] = useState(false);
  const [focusRequest, setFocusRequest] = useState<{ id: string } | null>(null);
  const [editor, setEditor] = useState<'new' | 'edit' | 'merge'>();
  const nodes = graph?.nodes ?? emptyNodes;
  const node = nodes.find(item => item.id === chosen);
  const route = routes.find(item => item.id === topic.active_route_id);
  const root = '/topics/' + topic.id;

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
    } else {
      const original = new Map((editor === 'edit' ? node?.items : [])?.map(item => [item.content, item]));
      const items = [...new Set(String(data.get('items')).split('\n').map(line => line.trim()).filter(Boolean))]
        .map(content => original.get(content) ?? { id: crypto.randomUUID(), content, mastery: 0 });
      const updating = editor === 'edit';
      void mutate('/graph/nodes' + (updating ? '/' + chosen : ''), updating ? 'PATCH' : 'POST', { title: data.get('title'), items, parent_node_id: data.get('parent') || null, difficulty: data.get('difficulty') ? Number(data.get('difficulty')) : null });
    }
  }

  function select(item: GraphNode) {
    setChosen(item.id);
    setEditor(undefined);
  }

  return <section className="panel graph-panel">
    <div className="panel-head"><h2>知识图谱</h2><div className="actions">
      <button onClick={() => setEditor('new')}>添加节点</button>
    </div></div>
    {!nodes.length && <p className="secondary">可以在对话中请伙伴建立知识图谱。</p>}
    {nodes.length > 0 && <>
      <div className="actions">
        <label>学习路线图层 <select value={route?.id || ''} onChange={event => void mutate('', 'PATCH', { active_route_id: event.target.value || null })}>
          <option value="">自由学习</option>
          {routes.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select></label>
        <label className="route-visibility"><input type="checkbox" checked={showRoute} disabled={!route} onChange={event => setShowRoute(event.target.checked)} />显示学习路线</label>
        <span className="graph-legend">颜色深浅表示掌握度 · 节点越大难度越高</span>
        {showRoute && route && <span className="route-layer-key"><i style={{ borderColor: route.color }} />{route.title}</span>}
        {topic.last_studied_node_id && <button onClick={() => { setChosen(topic.last_studied_node_id!); setEditor(undefined); }}>回到上次学习</button>}
      </div>
      <KnowledgeGraph title={topic.title} nodes={nodes} edges={graph?.edges ?? []}
        route={showRoute ? route : undefined} chosen={chosen} focusRequest={focusRequest} select={select} />
    </>}
    {node && !editor && <div className="graph-details">
      <button className="graph-details-close" aria-label="关闭节点详情" onClick={() => setChosen('')}>×</button>
      <div className="panel-head"><h3>{node.title}</h3><div className="actions">
        <button onClick={() => { setFocusRequest({ id: node.id }); setChosen(''); }}>聚焦此分支</button>
        <button onClick={() => setEditor('edit')}>编辑节点</button>
        {nodes.length > 1 && <button onClick={() => setEditor('merge')}>合并节点</button>}
        <button onClick={() => { if (confirm('删除节点？笔记将移到未挂载。')) void mutate('/graph/nodes/' + node.id, 'DELETE'); }}>删除节点</button>
      </div></div>
      <p className="secondary">难度 {node.difficulty ?? '未设置'}</p>
      <div className="mastery-list">{node.items.map(item => <div className="mastery-item" key={item.id}>
        <span>{item.content}</span><div className="mastery-value"><i style={{ width: Math.round(item.mastery * 100) + '%' }} /><small>{Math.round(item.mastery * 100)}%</small></div>
      </div>)}</div>
      {notes.some(note => note.node_id === node.id) && <details>
        <summary>关联笔记</summary>
        {notes.filter(note => note.node_id === node.id).map(note => <details key={note.id}>
          <summary>{note.title}</summary>
          <Markdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[rehypeKatex]}>{note.body_md}</Markdown>
        </details>)}
      </details>}
    </div>}
    {editor && <form className="editor graph-details" key={editor + chosen} onSubmit={submit}>
      {(editor === 'new' || editor === 'edit') && <>
        <label>名称<input name="title" required defaultValue={editor === 'edit' ? node?.title : ''} /></label>
        <label>父节点<select name="parent" defaultValue={editor === 'edit' ? node?.parent_node_id ?? '' : ''}>
          <option value="">主题中心</option>
          {nodes.filter(item => item.id !== (editor === 'edit' ? chosen : '')).map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select></label>
        <label>难度<select name="difficulty" defaultValue={editor === 'edit' ? node?.difficulty ?? '' : ''}>
          <option value="">未设置</option>{[1, 2, 3, 4, 5].map(value => <option key={value} value={value}>{value}</option>)}
        </select></label>
        <label>细分知识点（每行一项）<textarea name="items" defaultValue={editor === 'edit' ? node?.items.map(item => item.content).join('\n') : ''} /></label>
      </>}
      {editor === 'merge' && <label>目标节点<select name="target" required>
        <option value="">选择节点</option>{nodes.filter(item => item.id !== chosen).map(item => <option value={item.id} key={item.id}>{item.title}</option>)}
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
      <Markdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[rehypeKatex]}>{view.body_md}</Markdown></article>}
  </section>;
}
