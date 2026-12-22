import { createContext, useContext, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import Markdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkGfm from 'remark-gfm';
import rehypeKatex from 'rehype-katex';
import type { Element, Root } from 'hast';
import 'katex/dist/katex.min.css';
import { api, base, send, upload } from './api';
import type { Attachment, Conversation, Graph, InlineArtifact, Message, Note, Partner, Route, SandboxScript, SandboxScriptSummary, Topic } from './api';
import { GraphView, NotesView } from './views';
import { SyncView } from './sync';
import { TopicSettings } from './tool-packs';
import { Animation } from './animation';
import { Kinematics, kinematicsType } from './kinematics';
import { Physics, mathType, physicsType } from './physics';
import { exam408Type } from './exam-408';
import { drawingType } from './drawing';
import { imageParagraph, chatMarkdown } from './chat-markdown';
import { WorkspacePanels, panelNames } from './workspace';
import type { PanelName } from './workspace';
import './style.css';

const themes = [['paper', '纸白'], ['sage', '苔绿'], ['slate', '石板蓝'], ['tea', '茶褐'], ['sakura', '樱粉']] as const;
const modes = [['light', '浅色'], ['dark', '深色'], ['system', '跟随系统']] as const;
type Appearance = { palette: typeof themes[number][0]; mode: typeof modes[number][0]; zoom: number };
const systemScheme = window.matchMedia('(prefers-color-scheme: dark)');
const defaultAppearance: Appearance = { palette: 'paper', mode: 'system', zoom: 100 };
const zoomLevels = [70, 80, 90, 100, 110, 120, 130, 140, 150];
const studyWindow = (window as Window & { studyWindow?: { setZoom: (percent: number) => void } }).studyWindow;
type FormKind = '伙伴' | '主题' | '对话' | '对话标题' | '模型';
type Model = { url: string; model: string; has_key: boolean };
type Pins = { topics: string[]; conversations: string[] };
const toolLabels: Partial<Record<string, string>> = {
  manage_sandbox_scripts: '脚本管理', run_code: '代码沙盒', manage_learning_materials: '学习参考管理',
  simulate_particle_motion: '质点运动与追及',
  rename_conversation: '更新对话标题',
  manage_notes: '笔记管理',
  create_route: '创建学习路线',
};

function fileUrl(file: Attachment) {
  return base + '/files/' + file.id + '/content';
}

function PartnerAvatar({ partner, className = '' }: { partner: Pick<Partner, 'name' | 'avatar_url'>; className?: string }) {
  return <span className={className || 'partner-avatar'} aria-hidden="true">
    {partner.avatar_url ? <img src={partner.avatar_url} alt="" /> : partner.name.trim().slice(0, 1) || '伙'}
  </span>;
}

function FileLink({ file }: { file: Attachment }) {
  return <a href={fileUrl(file)} download={file.name}>{file.name}</a>;
}

function SandboxScriptEntry({ topicId, script }: { topicId: string; script: SandboxScriptSummary }) {
  const [code, setCode] = useState<string>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function loadCode() {
    if (code !== undefined || loading) return;
    setLoading(true);
    setError('');
    try {
      const result = await api<SandboxScript>('/topics/' + topicId + '/sandbox-scripts/' + script.id);
      setCode(result.code);
    } catch (error) {
      setError(error instanceof Error ? error.message : '读取脚本失败');
    } finally {
      setLoading(false);
    }
  }

  return <details className="sandbox-script" onToggle={event => {
    if (event.currentTarget.open) void loadCode();
  }}>
    <summary>{script.name}</summary>
    <p>{script.description}</p>
    {script.inputs && <p className="secondary">所需输入　{script.inputs}</p>}
    {loading && <p role="status" className="secondary">正在读取代码…</p>}
    {error && <p role="alert">{error}</p>}
    {code !== undefined && <pre><code>{code}</code></pre>}
  </details>;
}

const ChatFigures = createContext({
  figures: new Map<string, Attachment>(),
  inlineData: new Map<string, unknown>(),
});

function ChatParagraph({ node, children }: { node?: Element; children?: ReactNode }) {
  const { figures, inlineData } = useContext(ChatFigures);
  const figure = figures.get(imageParagraph(node) ?? '');
  if (!figure) return <p>{children}</p>;
  const RenderFigure = figure.mime_type === kinematicsType ? Kinematics : Physics;
  return <RenderFigure key={figure.id} file={figure} inlineData={inlineData.get(figure.id)} />;
}

function ChatMessage({ message, pending }: { message: Message; pending?: InlineArtifact[] }) {
  const videoUrls = new Set(message.attachments.filter(file => file.mime_type === 'video/mp4').map(fileUrl));
  const animationUrls = new Set(message.attachments.filter(file => file.mime_type === 'image/gif').map(fileUrl));
  const figures = new Map(message.role === 'assistant' ? message.attachments
    .filter(file => [kinematicsType, physicsType, mathType, exam408Type, drawingType].includes(file.mime_type))
    .map(file => [fileUrl(file), file]) : []);
  const inlineData = new Map(pending?.map(result => [result.file.id, result.data]));

  function placeFigures() {
    return (tree: Root) => {
      const placed = new Set<string>();
      tree.children = tree.children.filter(node => {
        const url = imageParagraph(node);
        if (!url || !figures.has(url)) return true;
        if (placed.has(url)) return false;
        placed.add(url);
        return true;
      });
      if (pending) return;
      const missed: Element[] = Array.from(figures.keys()).filter(url => !placed.has(url)).map(url => ({
        type: 'element', tagName: 'p', properties: {}, children: [
          { type: 'element', tagName: 'img', properties: { src: url, alt: '交互动画' }, children: [] },
        ],
      }));
      if (missed.length) {
        const intro = tree.children.findIndex(node => node.type === 'element' && node.tagName === 'p' && !imageParagraph(node));
        tree.children.splice(intro === -1 ? tree.children.length : intro + 1, 0, ...missed);
      }
    };
  }
  return <article className={'message ' + message.role}>
    <ChatFigures.Provider value={{ figures, inlineData }}>
      <Markdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[rehypeKatex, placeFigures]} components={{
      p: ChatParagraph,
      table({ children }) {
        return <div className="markdown-table" tabIndex={0} aria-label="表格"><table>{children}</table></div>;
      },
      a({ href, children }) {
        return href && videoUrls.has(href) ? <video controls src={href} aria-label="讲解动画" />
          : <a href={href} target="_blank" rel="noreferrer">{children}</a>;
      },
      img({ src, alt }) {
        if (src && animationUrls.has(src)) return <Animation src={src} label={alt || ''} />;
        return src?.startsWith(base + '/files/') ? <img src={src} alt={alt} /> : alt || null;
      },
      }}>{chatMarkdown(message.content)}</Markdown>
    </ChatFigures.Provider>
    {!pending && message.attachments.map(file => <FileLink key={file.id} file={file} />)}
  </article>;
}

function PinIcon({ pinned }: { pinned: boolean }) {
  return <svg className={'pin-icon' + (pinned ? ' pinned' : '')} viewBox="0 0 20 20" aria-hidden="true">
    <path d="m10 2.5 2.3 4.7 5.2.8-3.8 3.7.9 5.3-4.6-2.5-4.6 2.5.9-5.3-3.8-3.7 5.2-.8L10 2.5Z" />
  </svg>;
}

function FolderIcon() {
  return <svg className="folder-icon" viewBox="0 0 20 20" aria-hidden="true">
    <path d="M2.5 5.5A1.5 1.5 0 0 1 4 4h3.3l1.8 2H16a1.5 1.5 0 0 1 1.5 1.5v7A1.5 1.5 0 0 1 16 16H4a1.5 1.5 0 0 1-1.5-1.5z" />
  </svg>;
}

function EditButton({ label, onClick }: { label: string; onClick: () => void }) {
  return <button type="button" className="row-edit" aria-label={label} title={label} aria-haspopup="dialog" onClick={onClick}>
    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="m4 12.5-.8 4.3 4.3-.8 8.5-8.5-3.5-3.5L4 12.5Zm7-7L14.5 9" /></svg>
  </button>;
}

function SettingsButton({ open }: { open: () => void }) {
  return <button type="button" className="settings-gear" title="设置" aria-label="设置" aria-haspopup="dialog" onClick={open}>
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M10.2 3.3h3.6l.5 2.3 1.5.9 2.3-.7 1.8 3.1-1.8 1.6v1.9l1.8 1.6-1.8 3.1-2.3-.7-1.5.9-.5 2.4h-3.6l-.5-2.4-1.5-.9-2.3.7L4 14l1.8-1.6v-1.9L4 8.9l1.9-3.1 2.3.7 1.5-.9z" />
      <circle cx="12" cy="11.5" r="2.8" />
    </svg>
  </button>;
}

function SpaceIcon({ name }: { name: 'graph' | 'notes' | 'files' }) {
  const paths = {
    graph: <><circle cx="12" cy="12" r="2.5" /><circle cx="5" cy="5" r="1.5" /><circle cx="19" cy="5" r="1.5" /><circle cx="5" cy="19" r="1.5" /><circle cx="19" cy="19" r="1.5" /><path d="m10.3 10.3-4-4m7.4 4 4-4m-7.4 3.4-4 4m7.4-4 4 4" /></>,
    notes: <><path d="M6 3.5h8l4 4V20H6z" /><path d="M14 3.5V8h4M9 12h6m-6 3h6" /></>,
    files: <><path d="M4 6.5h10l2 2H20V19H4z" /><path d="M7 3.5h8l2 3M7 10.5v5m4-5v5m4-5v5" /></>,
  };
  return <svg className="space-icon" viewBox="0 0 24 24" aria-hidden="true">{paths[name]}</svg>;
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
  const [scripts, setScripts] = useState<SandboxScriptSummary[]>([]);
  const [attachments, setAttachments] = useState<File[]>([]);
  const [panels, setPanels] = useState<PanelName[]>(['对话']);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [splits, setSplits] = useState({ column: 50, row: 50 });

  function openPanel(name: PanelName) {
    setPanels(current => current.includes(name) ? current : [...current, name]);
  }
  const [page, setPage] = useState<'home' | 'workspace'>('home');
  const [partnerMenuOpen, setPartnerMenuOpen] = useState(false);
  const [topicsOpen, setTopicsOpen] = useState(true);
  const [expandedTopics, setExpandedTopics] = useState<string[]>([]);
  const [pins, setPins] = useState<Pins>({ topics: [], conversations: [] });
  const [draft, setDraft] = useState('');
  const [partial, setPartial] = useState('');
  const [pendingArtifacts, setPendingArtifacts] = useState<InlineArtifact[]>([]);
  const [activity, setActivity] = useState<{ name: string; status: 'running' | 'completed' | 'failed' } | string>();
  const [sending, setSending] = useState(false);
  const activeSend = useRef<AbortController | null>(null);
  const [error, setError] = useState('');
  const [form, setForm] = useState<FormKind>();
  const [editing, setEditing] = useState(false);
  const [model, setModel] = useState<Model>();
  const [appearance, setAppearance] = useState<Appearance>();
  const { palette, mode, zoom } = appearance ?? defaultAppearance;
  const currentAppearance = useRef<Appearance>(undefined);
  const appearanceSave = useRef(Promise.resolve());
  const [menu, setMenu] = useState(false);
  const [syncOpen, setSyncOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTopic, setSettingsTopic] = useState<Topic>();
  const [renamingConversation, setRenamingConversation] = useState<Conversation>();
  const [renaming, setRenaming] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const currentTopic = useRef('');
  const partner = partners.find(item => item.id === partnerId);

  const report = (err: unknown) => setError(err instanceof Error ? err.message : '操作失败');

  async function refreshTopic(id: string) {
    const [record, newGraph, newRoutes, newNotes, newFiles, newScripts] = await Promise.all([
      api<Topic>('/topics/' + id),
      api<Graph | null>('/topics/' + id + '/graph'),
      api<Route[]>('/topics/' + id + '/routes'),
      api<Note[]>('/topics/' + id + '/notes'),
      api<Attachment[]>('/topics/' + id + '/knowledge-files'),
      api<SandboxScriptSummary[]>('/topics/' + id + '/sandbox-scripts'),
    ]);
    if (currentTopic.current !== id) return;
    setTopic(record);
    setGraph(newGraph);
    setRoutes(newRoutes);
    setNotes(newNotes);
    setFiles(newFiles);
    setScripts(newScripts);
  }

  async function reloadSyncedWorkspace() {
    const [records, currentPins] = await Promise.all([
      api<Partner[]>('/partners'), api<Pins>('/sidebar-pins'),
    ]);
    setPartners(records);
    setPins(currentPins);
    if (!records.some(record => record.id === partnerId)) {
      setPartnerId(records[0]?.id || '');
      setTopics([]);
      setTopicId('');
      setConversations([]);
      setConversation('');
      setPage('home');
      return;
    }
    const updatedTopics = await api<Topic[]>('/partners/' + partnerId + '/topics');
    setTopics(updatedTopics);
    if (!updatedTopics.some(record => record.id === topicId)) {
      setTopicId(updatedTopics[0]?.id || '');
      setConversations([]);
      setConversation('');
      return;
    }
    const updatedConversations = await api<Conversation[]>('/topics/' + topicId + '/conversations');
    setConversations(updatedConversations);
    await refreshTopic(topicId);
    if (updatedConversations.some(record => record.id === conversation)) {
      setMessages(await api<Message[]>('/conversations/' + conversation + '/messages'));
    } else {
      setConversation(updatedConversations[0]?.id || '');
    }
  }

  useEffect(() => {
    api<Pins>('/sidebar-pins').then(setPins).catch(report);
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
      setExpandedTopics(records[0] ? [records[0].id] : []);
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
    setScripts([]);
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
    api<Appearance>('/settings/appearance')
      .catch(error => { report(error); return defaultAppearance; })
      .then(saved => {
        currentAppearance.current = { ...defaultAppearance, ...saved };
        setAppearance(currentAppearance.current);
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

  useLayoutEffect(() => {
    document.documentElement.style.setProperty('--interface-scale', String(zoom / 100));
    if (studyWindow) studyWindow.setZoom(zoom);
    else document.documentElement.style.setProperty('--fallback-zoom', String(zoom / 100));
  }, [zoom]);

  function saveAppearance(change: Partial<Appearance>) {
    const previous = currentAppearance.current;
    if (!previous) return;
    const next = { ...previous, ...change };
    currentAppearance.current = next;
    setAppearance(next);
    appearanceSave.current = appearanceSave.current
      .then(() => api('/settings/appearance', 'PUT', next))
      .then(() => undefined, report);
  }

  function changeAppearance(change: Partial<Appearance>) {
    saveAppearance(change);
    setMenu(false);
  }

  useEffect(() => {
    function zoomByKeyboard(event: KeyboardEvent) {
      if (!event.ctrlKey || event.altKey || event.metaKey || event.isComposing || !currentAppearance.current) return;
      const key = event.key;
      if (!['-', '_', '+', '=', '0'].includes(key)) return;
      event.preventDefault();
      const current = currentAppearance.current.zoom;
      const delta = key === '-' || key === '_' ? -10 : 10;
      const next = key === '0' ? 100 : Math.min(150, Math.max(70, current + delta));
      if (next !== current) saveAppearance({ zoom: next });
    }
    window.addEventListener('keydown', zoomByKeyboard);
    return () => window.removeEventListener('keydown', zoomByKeyboard);
  }, []);

  useEffect(() => { bottom.current?.scrollIntoView({ block: 'nearest' }); }, [messages, partial, activity]);

  async function submitForm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const data: Record<string, FormDataEntryValue | null> = Object.fromEntries(new FormData(formElement));
    setError('');
    try {
      if (form === '伙伴') {
        const avatarFile = (formElement.elements.namedItem('avatar_file') as HTMLInputElement | null)?.files?.[0];
        delete data.avatar_file;
        if (data.avatar_url === '') data.avatar_url = null;
        if (avatarFile) {
          if (!avatarFile.type.startsWith('image/')) throw new Error('请选择图片文件。');
          if (avatarFile.size > 1_000_000) throw new Error('头像图片请控制在 1 MB 以内。');
          data.avatar_url = await new Promise<string>((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => typeof reader.result === 'string' ? resolve(reader.result) : reject(new Error('读取头像失败。'));
            reader.onerror = () => reject(new Error('读取头像失败。'));
            reader.readAsDataURL(avatarFile);
          });
        }
        const saved = await api<Partner>(editing ? '/partners/' + partnerId : '/partners', editing ? 'PATCH' : 'POST', data);
        setPartners(records => [...records.filter(item => item.id !== saved.id), saved]);
        if (!editing) {
          setTopics([]); setTopicId(''); setConversations([]); setConversation(''); setTopic(undefined);
        }
        setPartnerId(saved.id);
      } else if (form === '主题') {
        const saved = await api<{ topic: Topic; conversation: Conversation }>('/partners/' + partnerId + '/topics', 'POST', data);
        setTopics(records => [...records, saved.topic]);
        setTopicId(saved.topic.id);
        setConversation(saved.conversation.id);
        openPanel('对话');
        setPage('workspace');
        setExpandedTopics(ids => ids.includes(saved.topic.id) ? ids : [...ids, saved.topic.id]);
      } else if (form === '对话') {
        const title = String(data.title ?? '').trim();
        const saved = await api<Conversation>('/topics/' + topicId + '/conversations', 'POST', title ? { title } : {});
        setConversations(records => [...records, saved]);
        setConversation(saved.id);
        openPanel('对话');
        setPage('workspace');
      } else if (form === '对话标题' && renamingConversation) {
        if (renaming) return;
        const title = String(data.title ?? '').trim();
        if (!title) throw new Error('请输入对话标题');
        setRenaming(true);
        try {
          const saved = await api<Conversation>('/conversations/' + renamingConversation.id, 'PATCH', { title });
          setConversations(records => records.map(item => item.id === saved.id ? saved : item));
          setRenamingConversation(undefined);
        } finally {
          setRenaming(false);
        }
      } else if (form === '模型') {
        await api<Model>('/settings/model', 'PUT', data);
      }
      setForm(undefined);
    } catch (err) { report(err); }
  }

  async function togglePin(kind: 'topics' | 'conversations', id: string) {
    const itemType = kind === 'topics' ? 'topic' : 'conversation';
    const pinned = pins[kind].includes(id);
    try {
      await api('/sidebar-pins/' + itemType + '/' + id, pinned ? 'DELETE' : 'PUT');
      setPins(current => ({ ...current, [kind]: pinned ? current[kind].filter(item => item !== id) : [...current[kind], id] }));
    } catch (err) { report(err); }
  }

  async function removePartner() {
    if (!partner || !window.confirm(`删除“${partner.name}”及其全部学习内容？`)) return;
    try {
      await api('/partners/' + partner.id, 'DELETE');
      const remaining = partners.filter(item => item.id !== partner.id);
      setPartners(remaining);
      setPartnerMenuOpen(false);
      setTopics([]); setTopicId(''); setConversations([]); setConversation(''); setTopic(undefined);
      setPartnerId(remaining[0]?.id || '');
      setPage('home');
    } catch (err) { report(err); }
  }

  async function submitMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if ((!draft.trim() && !attachments.length) || !conversation || activeSend.current) return;
    const controller = new AbortController();
    activeSend.current = controller;
    const originalFiles = attachments;
    setSending(true);
    setError('');
    setPartial('');
    setPendingArtifacts([]);
    setActivity(attachments.length ? '正在上传附件…' : '思考中…');
    try {
      const uploaded = await Promise.all(attachments.map(file => upload('/conversations/' + conversation + '/files', file)));
      controller.signal.throwIfAborted();
      const content = draft;
      setMessages(records => [...records, { id: crypto.randomUUID(), role: 'user', content, attachments: uploaded }]);
      setDraft('');
      setAttachments([]);
      setActivity('思考中…');
      await send(conversation, content, uploaded.map(file => file.id), (kind, packet) => {
        if (kind === 'delta') {
          setActivity('');
          setPartial(text => text + packet.text);
        } else if (kind === 'artifact' && packet.file) {
          const artifact = { file: packet.file, data: packet.data };
          setPendingArtifacts(results => [...results, artifact]);
        } else if (kind === 'tool') {
          const status = packet.status === 'running' || packet.status === 'completed' ? packet.status : 'failed';
          const name = packet.name || '工具';
          setActivity({ name: toolLabels[name] ?? name, status });
          if (packet.name === 'update_mastery' && packet.status === 'completed') {
            void refreshTopic(topicId).catch(report);
          }
        } else if (kind === 'done' && packet.conversation_title) {
          const update = packet.conversation_title;
          setConversations(records => records.map(item => item.id === update.id && !item.title_is_manual
            ? { ...item, title: update.title } : item));
        }
      }, controller.signal);
    } catch (err) {
      if (controller.signal.aborted) {
        setDraft(draft);
        setAttachments(originalFiles);
        setError('已停止生成，可以修改后重发');
      } else report(err);
    }
    finally {
      try {
        setMessages(await api<Message[]>('/conversations/' + conversation + '/messages'));
        await refreshTopic(topicId);
      } catch (err) { report(err); }
      activeSend.current = null;
      setSending(false);
      setPartial('');
      setPendingArtifacts([]);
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

  function openSettings() {
    setError('');
    setMenu(false);
    setSettingsOpen(true);
  }

  async function modelSettings() {
    setError('');
    try {
      setModel(await api<Model>('/settings/model'));
      setForm('模型');
      setMenu(false);
    } catch (err) { report(err); }
  }

  return <div className="shell">
    <header className="top">
      {page === 'workspace' && <button className="top-home" onClick={() => setPage('home')}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5m7 7-7-7 7-7" /></svg><span>学习总览</span>
      </button>}
      {page === 'workspace' && !sidebarOpen && <button className="sidebar-toggle" aria-label="展开侧栏"
        title="展开侧栏" aria-expanded={false} aria-controls="workspace-sidebar"
        onClick={() => setSidebarOpen(true)}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3" /><path d="M9 4v16" /></svg>
      </button>}
      {page === 'workspace' && partner ? <div className="partner-switcher">
        <button className="partner-current" aria-expanded={partnerMenuOpen} onClick={() => setPartnerMenuOpen(open => !open)}>
          <PartnerAvatar partner={partner} className="partner-mark" />
          <span className="partner-current-name">{partner.name}</span>
          <svg className="partner-caret" viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" /></svg>
        </button>
        {partnerMenuOpen && <div className="partner-menu">
          <div className="menu-scroll">{partners.map(item => <button key={item.id} className={item.id === partnerId ? 'chosen' : ''} onClick={() => { setTopics([]); setTopicId(''); setConversations([]); setConversation(''); setPartnerId(item.id); setPartnerMenuOpen(false); }}><PartnerAvatar partner={item} className="partner-menu-avatar" /><span>{item.name}</span>{item.id === partnerId && <span aria-hidden="true">✓</span>}</button>)}</div>
          <div className="menu-actions"><button onClick={() => { setEditing(false); setForm('伙伴'); setPartnerMenuOpen(false); }}>＋ 新建伙伴</button><button className="danger-action" onClick={() => void removePartner()}>删除当前伙伴</button></div>
        </div>}
      </div> : <button className="home-brand" onClick={() => setPage('home')}>yumeStudy</button>}
      {page === 'workspace' && topic && <span className="secondary top-topic">{topic.title}</span>}
      {page === 'workspace' && partner && <button className="persona-icon" aria-label="编辑伙伴人格" title="编辑伙伴人格" onClick={() => { setEditing(true); setForm('伙伴'); }}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 8a7 7 0 0 1 14 0" /></svg></button>}
      {page === 'home' && <span className="secondary top-caption">学习进度与常用入口</span>}
      <div className="appearance">
        <button className="dots" aria-label="外观设置" aria-expanded={menu} aria-controls="theme-options" disabled={!appearance} onClick={() => setMenu(!menu)} onKeyDown={event => { if (event.key === 'Escape') setMenu(false); }}><i /><i /><i /></button>
        {menu && <div className="popover" id="theme-options"><div className="secondary" id="theme-palette-label">主题颜色</div><div className="palettes" role="group" aria-labelledby="theme-palette-label">{themes.map(([id, name]) => <button key={id} aria-pressed={id === palette} onClick={() => changeAppearance({ palette: id })}><i data-color={id} />{name}</button>)}</div><div className="mode" role="group" aria-label="明暗模式">{modes.map(([id, name]) => <button key={id} aria-pressed={id === mode} onClick={() => changeAppearance({ mode: id })}>{name}</button>)}</div></div>}
      </div>
    </header>

    {page === 'home' ? <main className="home-page">
      <section className="welcome"><div><span className="eyebrow">YUMESTUDY</span><h1>把想学的，慢慢学透。</h1><p>选择一位伙伴，继续你的学习旅程。</p></div><div className="overview-stats"><div><strong>{partners.length}</strong><span>学习伙伴</span></div><div><strong>{topics.length}</strong><span>所选伙伴主题</span></div><div><strong>{notes.length}</strong><span>当前主题笔记</span></div></div></section>
      <section className="home-section"><div className="section-heading"><div><h2>你的学习伙伴</h2><p>每位伙伴都有自己的主题、对话与学习资料</p></div><button className="primary" onClick={() => { setEditing(false); setForm('伙伴'); }}>＋ 添加伙伴</button></div>
        {partners.length ? <div className="partner-cards">{partners.map(item => <button className="partner-card" key={item.id} onClick={() => { setPartnerId(item.id); setPage('workspace'); openPanel('对话'); }}><PartnerAvatar partner={item} /><span className="partner-card-copy"><strong>{item.name}</strong><small>{item.personality || '开始一段新的学习'}</small></span><span className="card-arrow" aria-hidden="true"><svg viewBox="0 0 20 20"><path d="M5 15 15 5M6 5h9v9" /></svg></span></button>)}</div> : <div className="home-empty"><p>创建第一位伙伴，开始整理你的学习主题。</p><button className="primary" onClick={() => { setEditing(false); setForm('伙伴'); }}>创建学习伙伴</button></div>}
      </section>
      {topics.length > 0 && <section className="home-section"><div className="section-heading"><div><h2>最近的学习主题</h2><p>从一个主题继续学习</p></div></div><div className="recent-topics">{topics.map(item => <button key={item.id} onClick={() => { setTopicId(item.id); setPage('workspace'); openPanel('对话'); }}><span><PinIcon pinned={pins.topics.includes(item.id)} /></span><strong>{item.title}</strong><small>{pins.topics.includes(item.id) ? '已置顶' : '打开主题'}</small></button>)}</div></section>}
      <section className="home-section"><div className="section-heading"><div><h2>学习空间</h2><p>从最近的主题继续，或进入对应工具</p></div></div><div className="space-cards">
        <button onClick={() => { setPage('workspace'); openPanel('图谱'); }}><SpaceIcon name="graph" /><strong>知识图谱</strong><small>梳理知识结构与学习路线</small></button><button onClick={() => { setPage('workspace'); openPanel('笔记'); }}><SpaceIcon name="notes" /><strong>学习笔记</strong><small>查看和整理主题笔记</small></button><button onClick={() => { setPage('workspace'); openPanel('知识库'); }}><SpaceIcon name="files" /><strong>参考资料</strong><small>打开主题知识库</small></button>
      </div></section>
    </main> : <div className={'layout' + (sidebarOpen ? '' : ' sidebar-collapsed')}>
      <aside className="sidebar" id="workspace-sidebar" hidden={!sidebarOpen}>
        <div className="sidebar-top-actions"><button className="sidebar-toggle" aria-label="收起侧栏"
          title="收起侧栏" aria-expanded={true} aria-controls="workspace-sidebar"
          onClick={() => setSidebarOpen(false)}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3" /><path d="M9 4v16" /></svg>
        </button></div>
        <div className="sidebar-section"><button className="section-toggle" aria-expanded={topicsOpen} onClick={() => setTopicsOpen(open => !open)}><span>学习主题</span><svg className={topicsOpen ? 'chevron down' : 'chevron'} viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" /></svg></button>
        {topicsOpen && <><div className="topic-controls"><span>主题与对话</span><button aria-label="新建主题" disabled={sending || !partner} onClick={() => setForm('主题')}>＋</button></div>
          <div className="tree-list">
            {[...topics].sort((a, b) => Number(pins.topics.includes(b.id)) - Number(pins.topics.includes(a.id))).map(item => {
              const expanded = expandedTopics.includes(item.id);
              const active = item.id === topicId;
              const pinned = pins.topics.includes(item.id);
              return <section className="topic-tree" key={item.id}>
                <div className={'topic-row ' + (active ? 'current-topic' : '')}>
                  <button className="tree-chevron" aria-label={expanded ? '收起对话' : '展开对话'} aria-expanded={expanded}
                    onClick={() => setExpandedTopics(ids => expanded ? ids.filter(id => id !== item.id) : [...ids, item.id])}>
                    <svg className={expanded ? 'chevron down' : 'chevron'} viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" /></svg>
                  </button>
                  <button className="topic-name" title={item.title} onClick={() => { setTopicId(item.id); setPage('workspace'); openPanel('对话'); }}>
                    <FolderIcon /><span>{item.title}</span>
                  </button>
                  <button className="pin-button" aria-label={pinned ? '取消主题置顶' : '置顶主题'} title={pinned ? '取消置顶' : '置顶'}
                    onClick={() => void togglePin('topics', item.id)}><PinIcon pinned={pinned} /></button>
                  <EditButton label={'编辑主题：' + item.title} onClick={() => setSettingsTopic(item)} />
                </div>
                {expanded && <div className="conversation-tree">
                  {active && <button className="new-conversation" onClick={() => { setError(''); setForm('对话'); }}>＋ 新建对话</button>}
                  {active && conversations.map(record => {
                    const isPinned = pins.conversations.includes(record.id);
                    return <div className="conversation-row" key={record.id}>
                      <button className={'conversation-link ' + (record.id === conversation ? 'selected' : '')} title={record.title}
                        onClick={() => { setConversation(record.id); setPage('workspace'); openPanel('对话'); }}>{record.title}</button>
                      <button className="pin-button" aria-label={isPinned ? '取消对话置顶' : '置顶对话'} title={isPinned ? '取消置顶' : '置顶'}
                        onClick={() => void togglePin('conversations', record.id)}><PinIcon pinned={isPinned} /></button>
                      <EditButton label={'编辑对话标题：' + record.title} onClick={() => {
                        setError('');
                        setRenamingConversation(record);
                        setForm('对话标题');
                      }} />
                    </div>;
                  })}
                </div>}
              </section>;
            })}
          </div></>}
        </div>
        <div className="side-tools"><SettingsButton open={openSettings} /></div>
      </aside>
      {!sidebarOpen && <div className="collapsed-settings"><SettingsButton open={openSettings} /></div>}
      <main className="work">

        {error && <div className="notice" role="alert">{error}<button aria-label="关闭提示" onClick={() => setError('')}>×</button></div>}
        {!topic && <div className="empty"><div><h2>{partner ? '开始一个学习主题' : '先添加一位学习伙伴'}</h2><button className="primary" onClick={() => { setEditing(false); setForm(partner ? '主题' : '伙伴'); }}>{partner ? '创建学习主题' : '添加伙伴'}</button></div></div>}
        {topic && <WorkspacePanels visible={panels} onChange={setPanels} splits={splits}
          onResize={(axis, value) => setSplits(current => ({ ...current, [axis]: value }))}>
          {{
            '对话': <><div className="lesson"><div className="lesson-content">{messages.map(message => <ChatMessage message={message} key={message.id} />)}{partial && <ChatMessage pending={pendingArtifacts} message={{ id: 'pending', role: 'assistant', content: partial, attachments: pendingArtifacts.map(result => result.file) }} />}{!messages.length && !partial && !activity && <div className="chat-empty" aria-hidden="true" />}{sending && <div className={'tool-status ' + (typeof activity === 'object' ? activity.status : 'running')} role="status"><span className="tool-indicator" aria-hidden="true" />{typeof activity !== 'object' ? (activity || '正在生成回复…') : activity.status === 'running' ? (activity.name === '质点运动与追及' ? '正在计算运动读数并生成位移—时间图…' : `正在使用${activity.name}…`) : activity.status === 'failed' ? `${activity.name}调用失败，正在继续解答…` : `${activity.name}已完成，正在整理结果…`}</div>}<div ref={bottom} /></div></div>
          {conversation && <form className="composer" onSubmit={submitMessage}>{attachments.length > 0 && <div className="pending">{attachments.map((file,index)=><button type="button" key={index} onClick={() => setAttachments(list=>list.filter((_,i)=>i!==index))}>{file.name} ×</button>)}</div>}<textarea aria-label="消息" placeholder="想学什么？" value={draft} disabled={sending} onChange={event=>setDraft(event.target.value)} onKeyDown={event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();event.currentTarget.form?.requestSubmit();}}}/><div className="composer-actions"><label className="upload">添加附件<input type="file" multiple disabled={sending} onChange={event=>{setAttachments(items=>[...items,...Array.from(event.target.files||[])]);event.target.value='';}}/></label>{sending ? <button type="button" className="send-button" onClick={()=>activeSend.current?.abort()}>停止生成</button> : <button type="submit" className="send-button" disabled={!draft.trim()&&!attachments.length}>发送</button>}</div></form>}
        </>,
            '图谱': <GraphView key={topic.id} topic={topic} graph={graph} routes={routes} notes={notes} refresh={() => refreshTopic(topic.id)} report={report} />,
            '笔记': <NotesView key={topic.id} topic={topic} graph={graph} notes={notes} refresh={() => refreshTopic(topic.id)} report={report} />,
            '知识库': <section className="panel">
              <div className="panel-head"><label className="upload">上传资料<input type="file" multiple onChange={event => { void addReferences(event.target.files); }} /></label></div>
              <details className="sandbox-folder" key={topic.id}>
                <summary>代码沙盒</summary>
                {scripts.map(script => <SandboxScriptEntry key={script.id + script.updated_at} topicId={topic.id} script={script} />)}
                {!scripts.length && <p className="secondary">还没有保存的脚本。</p>}
              </details>
              {files.map(file => <div className="file-row" key={file.id}><FileLink file={file} /></div>)}
              {!files.length && <p className="secondary">还没有参考资料。</p>}
            </section>,
          }}
        </WorkspacePanels>}
      </main>
    </div>}
    {page === 'home' && <div className="home-footer"><SettingsButton open={openSettings} /></div>}
    {settingsOpen && !form && !syncOpen && <div className="modal-backdrop"
      onClick={event => { if (event.target === event.currentTarget) setSettingsOpen(false); }}>
      <section className="modal app-settings" role="dialog" aria-modal="true" aria-labelledby="app-settings-title"
        onKeyDown={event => { if (event.key === 'Escape') setSettingsOpen(false); }}>
        <div className="panel-head">
          <h2 id="app-settings-title">设置</h2>
          <button type="button" aria-label="关闭设置" onClick={() => setSettingsOpen(false)}>×</button>
        </div>
        <div className="zoom-settings">
          <label htmlFor="interface-zoom">界面缩放</label>
          <select id="interface-zoom" autoFocus value={zoom} disabled={!appearance}
            onChange={event => saveAppearance({ zoom: Number(event.target.value) })}>
            {zoomLevels.map(level => <option key={level} value={level}>{level}%</option>)}
          </select>
        </div>
        <p className="secondary zoom-shortcuts"><kbd>Ctrl + −</kbd> 缩小 <kbd>Ctrl + +</kbd> 放大 <kbd>Ctrl + 0</kbd> 重置</p>
        <div className="settings-links">
          <button type="button" onClick={() => void modelSettings()}>模型设置 <span aria-hidden="true">›</span></button>
          <button type="button" onClick={() => setSyncOpen(true)}>生态同步 <span aria-hidden="true">›</span></button>
        </div>
        {error && <p role="alert">{error}</p>}
      </section>
    </div>}
    {syncOpen && <SyncView partner={partner} close={() => setSyncOpen(false)} onWorkspaceSync={reloadSyncedWorkspace} />}
    {page === 'workspace' && settingsTopic && <TopicSettings key={settingsTopic.id} topic={settingsTopic}
      close={() => setSettingsTopic(undefined)} onSave={saved => {
        setTopics(records => records.map(item => item.id === saved.id ? saved : item));
        setTopic(current => current?.id === saved.id ? saved : current);
      }} />}
    {form && <div className="modal-backdrop" onClick={event => { if (!renaming && event.target === event.currentTarget) setForm(undefined); }}>
      <form className="modal" role="dialog" aria-modal="true" aria-labelledby="form-title" onSubmit={submitForm}
        onKeyDown={event => { if (!renaming && event.key === 'Escape') setForm(undefined); }}>
        <h2 id="form-title">{form === '模型' ? '模型设置' : form === '对话标题' ? '编辑对话标题'
          : (editing && form === '伙伴' ? '编辑' : '新建') + form}</h2>
        {form === '伙伴' ? <>
          <label>名称<input name="name" required autoFocus defaultValue={editing ? partner?.name : ''} /></label>
          <label>头像<input name="avatar_file" type="file" accept="image/png,image/jpeg,image/webp,image/gif" />
            <small className="secondary">支持 PNG、JPG、WebP 或 GIF，最大 1 MB。留空则显示名字首字。</small></label>
          <input type="hidden" name="avatar_url" defaultValue={editing ? partner?.avatar_url ?? '' : ''} />
          {editing && partner?.avatar_url && <button type="button" className="avatar-remove" onClick={event => {
            const form = event.currentTarget.form;
            const avatar = form?.elements.namedItem('avatar_url') as HTMLInputElement | null;
            if (avatar) avatar.value = '';
            event.currentTarget.remove();
          }}>移除当前头像</button>}
          <label>人格<textarea name="personality" defaultValue={editing ? partner?.personality : ''} /></label>
          <label>语气<input name="tone" defaultValue={editing ? partner?.tone : ''} /></label>
          <label>说话方式<textarea name="speaking_style" defaultValue={editing ? partner?.speaking_style : ''} /></label>
        </> : form === '模型' ? <>
          <label>服务地址<input name="url" type="url" required autoFocus placeholder="https://example.com/v1" defaultValue={model?.url} /></label>
          <label>模型名<input name="model" required defaultValue={model?.model} /></label>
          <label>访问密钥<input name="key" type="password" placeholder={model?.has_key ? '已配置' : ''} /></label>
        </> : form === '对话' || form === '对话标题' ? <label>对话标题
          <input name="title" maxLength={100} required={form === '对话标题'} autoFocus disabled={renaming}
            placeholder={form === '对话' ? '留空则由 AI 命名' : undefined}
            defaultValue={form === '对话标题' ? renamingConversation?.title : ''} />
        </label> : <label>名称<input name="title" required autoFocus /></label>}
        {error && <p role="alert">{error}</p>}
        <div className="modal-actions"><button type="button" disabled={renaming} onClick={() => setForm(undefined)}>{form === '模型' ? '返回设置' : '取消'}</button>
          <button className="primary" disabled={renaming}>保存</button></div>
      </form>
    </div>}
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
