export type Partner = { id: string; name: string; personality: string; tone: string; speaking_style: string; avatar_url: string | null };
export type Topic = { id: string; title: string; active_route_id: string | null; last_studied_node_id: string | null };
export type Conversation = { id: string; title: string; title_is_manual: boolean };
export type Attachment = { id: string; name: string; mime_type: string };
export type InlineArtifact = { file: Attachment; data: unknown };
export type SandboxScriptSummary = { id: string; name: string; description: string; inputs: string; updated_at: string };
export type SandboxScript = SandboxScriptSummary & { code: string };
export type Message = { id: string; role: 'assistant' | 'user'; content: string; attachments: Attachment[] };
export type Item = { id: string; content: string; mastery: number };
export type GraphNode = { id: string; title: string; items: Item[]; mastery: number; parent_node_id: string | null; difficulty: number | null };
export type Edge = { id: string; source_node_id: string; target_node_id: string };
export type Graph = { nodes: GraphNode[]; edges: Edge[] };
export type Route = { id: string; title: string; node_ids: string[]; color: string };
export type Note = { id: string; title: string; body_md: string; node_id: string | null; is_favorite: boolean };

export const base = '/api/v1';

async function checked(response: Response) {
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === 'string' ? body.detail : '操作失败');
  }
  return response;
}

export async function api<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  const isForm = data instanceof FormData;
  const response = await checked(await fetch(base + path, {
    method,
    body: data === undefined ? undefined : isForm ? data : JSON.stringify(data),
    headers: data === undefined || isForm ? undefined : { 'Content-Type': 'application/json' },
  }));
  return response.status === 204 ? undefined as T : response.json();
}

export function upload(path: string, file: File) {
  const form = new FormData();
  form.append('file', file);
  return api<Attachment>(path, 'POST', form);
}

export async function send(conversation: string, content: string, fileIds: string[], receive: (event: string, data: {
  text?: string; name?: string; status?: string; message?: Message | string;
  conversation_title?: Pick<Conversation, 'id' | 'title'> | null;
  file?: Attachment; data?: unknown;
}) => void, signal?: AbortSignal) {
  const response = await checked(await fetch(base + '/conversations/' + conversation + '/messages', {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content, file_ids: fileIds }),
  }));
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  let completed = false;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      let boundary: number;
      while ((boundary = buffer.indexOf('\n\n')) !== -1) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        const [kind, data] = frame.split('\n');
        if (!kind?.startsWith('event: ') || !data?.startsWith('data: ')) continue;
        const event = kind.slice(7);
        const payload = JSON.parse(data.slice(6));
        if (event === 'error') throw new Error(payload.message);
        receive(event, payload);
        if (event === 'done') completed = true;
      }
    }
    if (!completed) throw new Error('回复连接已中断');
  } finally {
    await reader.cancel();
  }
}
