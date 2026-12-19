import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { api } from './api';
import type { Partner } from './api';

type Device = { id: string; name: string };
type Peer = { id: string; name: string; product_id: string };
type Summary = { id: string; friend_id: string; content: string };
type Summaries = { incoming: Summary[]; outgoing: Summary[] };

export function SyncView({ partner, close, onWorkspaceSync }: {
  partner?: Partner; close: () => void; onWorkspaceSync: () => Promise<void>;
}) {
  const [devices, setDevices] = useState<Device[]>([]);
  const [peers, setPeers] = useState<Peer[]>([]);
  const [peer, setPeer] = useState('');
  const [localPort, setLocalPort] = useState<number | null>(null);
  const [summaries, setSummaries] = useState<Summaries>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError('');
    try { await action(); }
    catch (error) { setError(error instanceof Error ? error.message : '同步失败'); }
    finally { setBusy(false); }
  }

  async function refresh() {
    const [found, connected, pairing] = await Promise.all([
      api<Device[]>('/sync/devices'), api<Peer[]>('/sync/peers'), api<{ port: number | null }>('/sync/pairing'),
    ]);
    setLocalPort(pairing.port);
    setDevices(found);
    setPeers(connected);
    return connected;
  }

  const root = '/sync/peers/' + peer;
  const studyPeer = peers.find(item => item.id === peer)?.product_id === 'yumeStudy';
  const descriptions = () => api<Summaries>(root + '/summaries').then(setSummaries);

  useEffect(() => { void run(async () => { await refresh(); }); }, []);
  useEffect(() => {
    setSummaries(undefined);
    if (peer) void run(descriptions);
  }, [peer]);

  async function pair(options: object) {
    await run(async () => {
      const result = await api<Peer>('/sync/pair', 'POST', options);
      await refresh();
      setPeer(result.id);
    });
  }

  function pairAddress(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void pair({ host: data.get('host'), port: Number(data.get('port')) });
  }

  return <div className="modal-backdrop" onKeyDown={event => { if (event.key === 'Escape') close(); }}>
    <section className="modal sync-modal" role="dialog" aria-modal="true" aria-labelledby="sync-heading">
      <div className="panel-head"><h2 id="sync-heading">生态同步</h2><button autoFocus onClick={close}>返回设置</button></div>
      <div className="actions">
        <button disabled={busy} onClick={() => void run(() => refresh())}>刷新设备</button>
        <button disabled={busy} onClick={() => void run(() => api('/sync/pairing', 'PUT', { enabled: true }))}>允许配对</button>
        <button disabled={busy} onClick={() => void run(() => api('/sync/pairing', 'PUT', { enabled: false }))}>关闭配对</button>
      </div>
      {localPort && <p className="secondary">本机配对端口 {localPort}</p>}
      {devices.map(device => <div className="file-row" key={device.id}>
        {device.name}<button disabled={busy} onClick={() => void pair({ device_id: device.id })}>配对</button>
      </div>)}
      <form className="actions" onSubmit={pairAddress}>
        <input name="host" aria-label="对端地址" placeholder="对端地址" required />
        <input name="port" type="number" min={1} max={65535} aria-label="端口" placeholder="端口" required />
        <button disabled={busy}>按地址配对</button>
      </form>
      <label>已配对设备<select value={peer} onChange={event => setPeer(event.target.value)}>
        <option value="">选择设备</option>
        {peers.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      {studyPeer && <button disabled={busy} onClick={() => void run(async () => {
        await api(root + '/workspace', 'POST');
        await onWorkspaceSync();
        setError('学习数据同步完成');
      })}>同步学习数据</button>}
      {peer && !studyPeer && <div className="actions">
        <button disabled={busy} onClick={() => void run(async () => { await api(root + '/run', 'POST'); await descriptions(); })}>同步摘要</button>
        {partner && <button disabled={busy} onClick={() => void run(async () => {
          const granted = summaries?.outgoing.some(item => item.friend_id === partner.id);
          await api(root + '/summary-grants/' + partner.id, granted ? 'DELETE' : 'PUT');
          await descriptions();
        })}>{summaries?.outgoing.some(item => item.friend_id === partner.id) ? '撤销' : '授权'}「{partner.name}」</button>}
      </div>}
      {summaries?.outgoing.map(item => <p className="secondary" key={item.id}>{item.content}</p>)}
      {summaries?.incoming.map(item => <div className="file-row" key={item.id}>
        <span>{item.content}</span>
        {partner && <button disabled={busy} onClick={() => void run(async () => {
          await api(root + '/summary-links/' + item.friend_id, 'PUT', { partner_id: partner.id });
          setError('已关联到「' + partner.name + '」的记忆');
        })}>关联伙伴</button>}
      </div>)}
      {error && <p role="status">{error}</p>}
    </section>
  </div>;
}
