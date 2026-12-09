import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import Markdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import { api, base, send, upload } from './api';
import type { Attachment, Conversation, Graph, Message, Note, Partner, Route, Topic } from './api';
import { GraphView, NotesView } from './views';
import { SyncView } from './sync';
import { Animation } from './animation';
import './style.css';

const themes = [['paper', '纸白'], ['sage', '苔绿'], ['slate', '石板蓝'], ['tea', '茶褐'], ['sakura', '樱粉']] as const;
const modes = [['light', '浅色'], ['dark', '深色'], ['system', '跟随系统']] as const;
type Appearance = { palette: typeof themes[number][0]; mode: typeof modes[number][0] };
const systemScheme = window.matchMedia('(prefers-color-scheme: dark)');
const defaultAppearance: Appearance = { palette: 'paper', mode: 'system' };
const tabs = ['对话', '图谱', '笔记', '资料'] as const;
type FormKind = '伙伴' | '主题' | '对话' | '模型';
type Model = { url: string; model: string; has_key: boolean };

function FileLink({ file }: { file: Attachment }) {
  return <a href={base + '/files/' + file.id + '/content'} download={file.name}>{file.name}</a>;
}

function ChatMessage({ message }: { message: Message }) {
  const videoUrls = new Set(message.attachments.filter(file => file.mime_type === 'video/mp4')
    .map(file => base + '/files/' + file.id + '/content'));
  const animationUrls = new Set(message.attachments.filter(file => file.mime_type === 'image/gif')
    .map(file => base + '/files/' + file.id + '/content'));
  return <article className={'message ' + message.role}>
    <Markdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]} components={{
      a({ href, children }) {
        return href && videoUrls.has(href) ? <video controls src={href} aria-label="讲解动画" />
          : <a href={href} target="_blank" rel="noreferrer">{children}</a>;
      },
      img({ src, alt }) {
        if (src && animationUrls.has(src)) return <Animation src={src} label={alt || ''} />;
        return src?.startsWith(base + '/files/') ? <img src={src} alt={alt} /> : alt || null;
      },
    }}>{message.content}</Markdown>
    {message.attachments.map(file => <FileLink key={file.id} file={file} />)}
  </article>;
}

function App() {
  const [partners, setPartners] = useState<Partner[]>([]);
  const [partnerId, setPartnerId] = useState('');
  const [topics, setTopics] = useState<Topic[]>([]);
  const [topicId, setTopicId] = useState('');
  const [topic, setTopic] = useState<Topic>();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversation, setConversation] = useState('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [graph, setGraph] = useState<Graph | null>(null);
  const [routes, setRoutes] = useState<Route[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [files, setFiles] = useState<Attachment[]>([]);
  const [attachments, setAttachments] = useState<File[]>([]);
  const [tab, setTab] = useState<typeof tabs[number]>('对话');
  const [draft, setDraft] = useState('');
  const [partial, setPartial] = useState('');
  const [activity, setActivity] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState<FormKind>();
  const [editing, setEditing] = useState(false);
  const [model, setModel] = useState<Model>();
  const [appearance, setAppearance] = useState<Appearance>();
  const { palette, mode } = appearance ?? defaultAppearance;
  const appearanceSave = useRef(Promise.resolve());
  const [menu, setMenu] = useState(false);
  const [syncOpen, setSyncOpen] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const currentTopic = useRef('');
  const partner = partners.find(item => item.id === partnerId);

  const report = (err: unknown) => setError(err instanceof Error ? err.message : '操作失败');

  async function refreshTopic(id: string) {
    const [record, newGraph, newRoutes, newNotes, newFiles] = await Promise.all([
      api<Topic>('/topics/' + id),
      api<Graph | null>('/topics/' + id + '/graph'),
      api<Route[]>('/topics/' + id + '/routes'),
      api<Note[]>('/topics/' + id + '/notes'),
      api<Attachment[]>('/topics/' + id + '/knowledge-files'),
    ]);
    if (currentTopic.current !== id) return;
    setTopic(record);
    setGraph(newGraph);
    setRoutes(newRoutes);
    setNotes(newNotes);
    setFiles(newFiles);
  }

  useEffect(() => {
    api<Partner[]>('/partners').then(records => {
      setPartners(records);
      setPartnerId(records[0]?.id || '');
    }).catch(report);
  }, []);

  useEffect(() => {
    let current = true;
    if (partnerId) api<Topic[]>('/partners/' + partnerId + '/topics').then(records => {
      if (!current) return;
      setTopics(records);
      setTopicId(id => records.some(record => record.id === id) ? id : records[0]?.id || '');
    }).catch(report);
    return () => { current = false; };
  }, [partnerId]);

  useEffect(() => {
    let current = true;
    currentTopic.current = topicId;
    setTopic(undefined);
    setGraph(null);
    setRoutes([]);
    setNotes([]);
    setFiles([]);
    if (topicId) {
      refreshTopic(topicId).catch(report);
      api<Conversation[]>('/topics/' + topicId + '/conversations').then(records => {
        if (!current) return;
        setConversations(records);
        setConversation(id => records.some(record => record.id === id) ? id : records[0]?.id || '');
      }).catch(report);
    }
    return () => { current = false; };
  }, [topicId]);

  useEffect(() => {
    let current = true;
    setMessages([]);
    setAttachments([]);
    if (conversation) api<Message[]>('/conversations/' + conversation + '/messages').then(records => {
      if (current) setMessages(records);
    }).catch(report);
    return () => { current = false; };
  }, [conversation]);

  useEffect(() => {
    api<Appearance>('/settings/appearance').then(setAppearance).catch(error => {
      setAppearance(defaultAppearance);
      report(error);
    });
  }, []);

  useLayoutEffect(() => {
    const root = document.documentElement;
    function applyScheme() {
      root.dataset.scheme = mode === 'system' ? (systemScheme.matches ? 'dark' : 'light') : mode;
    }
    root.dataset.palette = palette;
    root.dataset.mode = mode;
    applyScheme();
    if (mode === 'system') {
      systemScheme.addEventListener('change', applyScheme);
      return () => systemScheme.removeEventListener('change', applyScheme);
    }
  }, [palette, mode]);

  function changeAppearance(change: Partial<Appearance>) {
    const next = { palette, mode, ...change };
    setAppearance(next);
    setMenu(false);
    appearanceSave.current = appearanceSave.current
      .then(() => api('/settings/appearance', 'PUT', next))
      .then(() => undefined, report);
  }

  useEffect(() => { bottom.current?.scrollIntoView({ block: 'nearest' }); }, [messages, partial]);

  async function submitForm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setError('');
    try {
      if (form === '伙伴') {
        const saved = await api<Partner>(editing ? '/partners/' + partnerId : '/partners', editing ? 'PATCH' : 'POST', data);
        setPartners(records => [...records.filter(item => item.id !== saved.id), saved]);
        setPartnerId(saved.id);
      } else if (form === '主题') {
        const saved = await api<{ topic: Topic; conversation: Conversation }>('/partners/' + partnerId + '/topics', 'POST', data);
        setTopics(records => [...records, saved.topic]);
        setTopicId(saved.topic.id);
        setConversation(saved.conversation.id);
        setTab('对话');
      } else if (form === '对话') {
        const saved = await api<Conversation>('/topics/' + topicId + '/conversations', 'POST', data);
        setConversations(records => [...records, saved]);
        setConversation(saved.id);
        setTab('对话');
      } else if (form === '模型') {
        await api<Model>('/settings/model', 'PUT', data);
      }
      setForm(undefined);
    } catch (err) { report(err); }
  }

  async function submitMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if ((!draft.trim() && !attachments.length) || !conversation || sending) return;
    setSending(true);
    setError('');
    setPartial('');
    setActivity('正在准备回复');
    try {
      const uploaded = await Promise.all(attachments.map(file => upload('/conversations/' + conversation + '/files', file)));
      const content = draft;
      setMessages(records => [...records, { id: crypto.randomUUID(), role: 'user', content, attachments: uploaded }]);
      setDraft('');
      setAttachments([]);
      await send(conversation, content, uploaded.map(file => file.id), (kind, packet) => {
        if (kind === 'delta') {
          setActivity('');
          setPartial(text => text + packet.text);
        } else if (kind === 'tool') {
          setActivity(packet.status === 'running' ? '正在运行 ' + packet.name : '');
        }
      });
    } catch (err) { report(err); }
    finally {
      try {
        setMessages(await api<Message[]>('/conversations/' + conversation + '/messages'));
        await refreshTopic(topicId);
      } catch (err) { report(err); }
      setSending(false);
      setPartial('');
      setActivity('');
    }
  }

  async function addReferences(selected: FileList | null) {
    if (!selected) return;
    try {
      for (const file of selected) await upload('/topics/' + topicId + '/knowledge-files', file);
      await refreshTopic(topicId);
    } catch (err) { report(err); }
  }

  async function modelSettings() {
    try {
      setModel(await api<Model>('/settings/model'));
      setForm('模型');
      setMenu(false);
    } catch (err) { report(err); }
  }

  return <div className="shell">
    <header className="top">
      <strong>yumeStudy</strong>
      {topic && <span className="secondary">{partner?.name} / {topic.title}</span>}
      <div className="appearance">
        <button className="dots" aria-label="主题设置" aria-expanded={menu} aria-controls="theme-options"
          disabled={!appearance} onClick={() => setMenu(!menu)} onKeyDown={event => { if (event.key === 'Escape') setMenu(false); }}>
          <i /><i /><i />
        </button>
        {menu && <div className="popover" id="theme-options">
          <div className="secondary" id="theme-palette-label">主题颜色</div>
          <div className="palettes" role="group" aria-labelledby="theme-palette-label">
            {themes.map(([id, name]) => <button key={id} aria-pressed={id === palette} onClick={() => changeAppearance({ palette: id })}>
              <i data-color={id} />{name}
            </button>)}
          </div>
          <div className="mode" role="group" aria-label="明暗模式">
            {modes.map(([id, name]) => <button key={id} aria-pressed={id === mode} onClick={() => changeAppearance({ mode: id })}>{name}</button>)}
          </div>
        </div>}
      </div>
    </header>

    <div className="layout">
      <aside className="sidebar">
        <div className="side-head"><strong>伙伴</strong><button aria-label="新建伙伴" onClick={() => { setEditing(false); setForm('伙伴'); }}>＋</button></div>
        {partners.length > 0 && <div className="side-select">
          <select aria-label="选择伙伴" disabled={sending} value={partnerId} onChange={event => { setTopics([]); setTopicId(''); setConversations([]); setConversation(''); setPartnerId(event.target.value); }}>
            {partners.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <button aria-label="编辑伙伴" onClick={() => { setEditing(true); setForm('伙伴'); }}>编辑</button>
        </div>}

        {partner && <>
          <div className="side-head"><strong>主题</strong><button aria-label="新建主题" disabled={sending} onClick={() => setForm('主题')}>＋</button></div>
          <div className="side-list">{topics.map(item => <button className={topicId === item.id ? 'selected' : ''} key={item.id} disabled={sending} onClick={() => {
            if (item.id !== topicId) { setConversation(''); setConversations([]); setTopicId(item.id); }
          }}>{item.title}</button>)}</div>
        </>}

        {topicId && <>
          <div className="side-head"><strong>对话</strong><button aria-label="新建对话" disabled={sending} onClick={() => setForm('对话')}>＋</button></div>
          <div className="side-list">{conversations.map(item => <button key={item.id} className={item.id === conversation ? 'selected' : ''} disabled={sending} onClick={() => { setConversation(item.id); setTab('对话'); }}>{item.title}</button>)}</div>
        </>}
        <div className="side-tools">
          <button onClick={() => void modelSettings()}>模型设置</button>
          <button onClick={() => setSyncOpen(true)}>生态同步</button>
        </div>
      </aside>

      <main className="work">
        {topic && <nav className="tabs" aria-label="主题视图">{tabs.map(name => <button key={name} className={name === tab ? 'active' : ''} aria-current={name === tab ? 'page' : undefined} onClick={() => setTab(name)}>{name}</button>)}</nav>}
        {error && <div className="notice" role="alert">{error}<button aria-label="关闭提示" onClick={() => setError('')}>×</button></div>}
        {!topic && <div className="empty">
          <div>
            <h2>{partner ? '今天想学什么？' : '先创建一位学习伙伴'}</h2>
            <button className="primary" onClick={() => { setEditing(false); setForm(partner ? '主题' : '伙伴'); }}>
              {partner ? '创建学习主题' : '创建伙伴'}
            </button>
          </div>
        </div>}

        {topic && tab === '对话' && <>
          <div className="lesson">
            {messages.map(message => <ChatMessage message={message} key={message.id} />)}
            {partial && <article className="message assistant"><Markdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>{partial}</Markdown></article>}
            {activity && <div className="secondary" role="status">{activity}</div>}
            <div ref={bottom} />
          </div>
          {conversation && <form className="composer" onSubmit={submitMessage}>
            {attachments.length > 0 && <div className="pending">{attachments.map((file, index) => <button type="button" key={index} onClick={() => setAttachments(list => list.filter((_, i) => i !== index))}>{file.name} ×</button>)}</div>}
            <textarea aria-label="消息" placeholder="想学什么？" value={draft} onChange={event => setDraft(event.target.value)} onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }} />
            <div className="composer-actions">
              <label className="upload">添加附件<input type="file" multiple disabled={sending} onChange={event => { setAttachments(items => [...items, ...Array.from(event.target.files || [])]); event.target.value = ''; }} /></label>
              <button type="submit" className="send-button" disabled={sending || (!draft.trim() && !attachments.length)}>发送</button>
            </div>
          </form>}
        </>}

        {topic && tab === '图谱' && <GraphView key={topic.id} topic={topic} graph={graph} routes={routes} refresh={() => refreshTopic(topic.id)} report={report} />}
        {topic && tab === '笔记' && <NotesView key={topic.id} topic={topic} graph={graph} notes={notes} refresh={() => refreshTopic(topic.id)} report={report} />}
        {topic && tab === '资料' && <section className="panel">
          <div className="panel-head"><h2>知识库</h2><label className="upload">上传资料<input type="file" multiple onChange={event => { void addReferences(event.target.files); }} /></label></div>
          {files.map(file => <div className="file-row" key={file.id}><FileLink file={file} /></div>)}
          {!files.length && <p className="secondary">还没有参考资料。</p>}
        </section>}
      </main>
    </div>
    {syncOpen && <SyncView partner={partner} close={() => setSyncOpen(false)} />}
    {form && <div className="modal-backdrop" onClick={event => { if (event.target === event.currentTarget) setForm(undefined); }}>
      <form className="modal" onSubmit={submitForm} onKeyDown={event => { if (event.key === 'Escape') setForm(undefined); }}>
        <h2>{form === '模型' ? '模型设置' : (editing && form === '伙伴' ? '编辑' : '新建') + form}</h2>
        {form === '伙伴' ? <>
          <label>名称<input name="name" required autoFocus defaultValue={editing ? partner?.name : ''} /></label>
          <label>人格<textarea name="personality" defaultValue={editing ? partner?.personality : ''} /></label>
          <label>语气<input name="tone" defaultValue={editing ? partner?.tone : ''} /></label>
          <label>说话方式<textarea name="speaking_style" defaultValue={editing ? partner?.speaking_style : ''} /></label>
        </> : form === '模型' ? <>
          <label>服务地址<input name="url" type="url" required autoFocus placeholder="https://example.com/v1" defaultValue={model?.url} /></label>
          <label>模型名<input name="model" required defaultValue={model?.model} /></label>
          <label>访问密钥<input name="key" type="password" placeholder={model?.has_key ? '已配置' : ''} /></label>
        </> : <label>名称<input name="title" required autoFocus /></label>}
        {error && <p role="alert">{error}</p>}
        <div className="modal-actions"><button type="button" onClick={() => setForm(undefined)}>取消</button><button className="primary">保存</button></div>
      </form>
    </div>}
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
