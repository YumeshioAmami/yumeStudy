import { useEffect, useMemo, useState } from 'react';
import { base } from './api';
import type { Attachment } from './api';
import './kinematics.css';

export const kinematicsType = 'application/vnd.yumestudy.kinematics+json';
type Vector = [number, number];
type State = { position: Vector; velocity: Vector; acceleration: Vector };
type Segment = State & { start_s: number; end_s: number };
type Track = { name: string; segments: Segment[] };
type MotionEvent = { kind: 'landing' | 'meeting' | 'overlap'; names: string[]; time_s: number; end_s?: number };
type Motion = {
  title: string; duration_s: number; ground_y: number | null; tracks: Track[];
  events: MotionEvent[]; queries: { time_s: number }[];
};
type Point = [number, number];
type Series = { points: Point[]; color: string; key: string; dash?: string };
type Metric = keyof State;

const colors = ['#2484c5', '#d87537', '#168d73', '#9b6cce', '#b84f76', '#958126'];
const metrics: { group: Metric; axis: 0 | 1; label: string; unit: string }[] = [
  { group: 'position', axis: 0, label: 'x 位置', unit: 'm' },
  { group: 'position', axis: 1, label: 'y 位置', unit: 'm' },
  { group: 'velocity', axis: 0, label: 'vₓ 速度', unit: 'm/s' },
  { group: 'velocity', axis: 1, label: 'vᵧ 速度', unit: 'm/s' },
  { group: 'acceleration', axis: 0, label: 'aₓ 加速度', unit: 'm/s²' },
  { group: 'acceleration', axis: 1, label: 'aᵧ 加速度', unit: 'm/s²' },
];

function number(value: number) {
  if (value === 0) return '0';
  return Number(value.toPrecision(7)).toString().replace(/^-/u, '−');
}

function vector(value: Vector) {
  return '(' + value.map(number).join(', ') + ')';
}

function segmentAt(track: Track, time: number) {
  for (let index = track.segments.length - 1; index >= 0; index--) {
    const segment = track.segments[index];
    if (time >= segment.start_s && time <= segment.end_s) return segment;
  }
}

function stateAt(segment: Segment, time: number): State {
  const elapsed = time - segment.start_s;
  const [ax, ay] = segment.acceleration;
  const [x, y] = segment.position;
  const [vx, vy] = segment.velocity;
  return {
    position: [x + elapsed * (vx + 0.5 * ax * elapsed), y + elapsed * (vy + 0.5 * ay * elapsed)],
    velocity: [vx + ax * elapsed, vy + ay * elapsed],
    acceleration: segment.acceleration,
  };
}

function samples(segment: Segment) {
  const duration = segment.end_s - segment.start_s;
  const times = Array.from({ length: 37 }, (_, index) => segment.start_s + duration * index / 36);
  times[36] = segment.end_s;
  for (const axis of [0, 1] as const) {
    const turning = -segment.velocity[axis] / segment.acceleration[axis];
    if (turning > 0 && turning < duration) times.push(segment.start_s + turning);
  }
  return times.sort((a, b) => a - b).map(time => ({ time, ...stateAt(segment, time) }));
}

function extent(values: number[]) {
  const low = Math.min(...values);
  const high = Math.max(...values);
  const padding = high === low ? Math.max(1, Math.abs(low) * 0.08) : (high - low) * 0.08;
  return [low - padding, high + padding] as const;
}

function Plot({ series, markers, xLabel, yLabel, cursor, ground, duration, scrub }: {
  series: Series[]; markers: Series[]; xLabel: string; yLabel: string;
  cursor?: number; ground?: number | null; duration?: number; scrub?: (time: number) => void;
}) {
  const points = series.flatMap(line => line.points);
  const left = 80, right = 506, top = 26, bottom = 217;
  let [minX, maxX] = duration === undefined ? extent(points.map(point => point[0])) : [0, duration];
  let [minY, maxY] = extent([...points.map(point => point[1]), ...(ground == null ? [] : [ground])]);
  if (duration === undefined) {
    const scale = Math.max((maxX - minX) / (right - left), (maxY - minY) / (bottom - top));
    const centerX = (minX + maxX) / 2, centerY = (minY + maxY) / 2;
    const halfWidth = scale * (right - left) / 2, halfHeight = scale * (bottom - top) / 2;
    [minX, maxX] = [centerX - halfWidth, centerX + halfWidth];
    [minY, maxY] = [centerY - halfHeight, centerY + halfHeight];
  }
  const x = (value: number) => left + (value - minX) / (maxX - minX) * (right - left);
  const y = (value: number) => bottom - (value - minY) / (maxY - minY) * (bottom - top);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  return <svg className="motion-plot" viewBox="0 0 550 260" role="img" aria-label={yLabel + ' 对 ' + xLabel}
    onClick={scrub ? event => {
      const svg = event.currentTarget;
      const transform = svg.getScreenCTM();
      if (!transform) return;
      const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse());
      if (point.x >= left && point.x <= right && point.y >= top && point.y <= bottom) {
        scrub(minX + (point.x - left) / (right - left) * (maxX - minX));
      }
    } : undefined}>
    <text x={left} y={16}>{yLabel}</text>
    {ticks.map(tick => {
      const horizontal = left + tick * (right - left), vertical = bottom - tick * (bottom - top);
      return <g key={tick}>
        <path className="motion-grid" d={'M' + horizontal + ' ' + top + 'V' + bottom + ' M' + left + ' ' + vertical + 'H' + right} />
        <text x={horizontal} y={bottom + 18} textAnchor="middle">{Number((minX + tick * (maxX - minX)).toPrecision(4))}</text>
        <text x={left - 7} y={vertical} dominantBaseline="middle" textAnchor="end">{Number((minY + tick * (maxY - minY)).toPrecision(4))}</text>
      </g>;
    })}
    <text x={right} y={bottom + 35} textAnchor="end">{xLabel}</text>
    {ground != null && <line className="motion-ground" x1={left} x2={right} y1={y(ground)} y2={y(ground)} />}
    {cursor !== undefined && <line className="motion-cursor" x1={x(cursor)} x2={x(cursor)} y1={top} y2={bottom} />}
    {series.map(line => <polyline key={line.key} fill="none" stroke={line.color} strokeWidth={2} strokeDasharray={line.dash}
      points={line.points.map(([px, py]) => x(px) + ',' + y(py)).join(' ')} />)}
    {markers.map(({ key, color, points: [[px, py]] }) =>
      <circle key={key} cx={x(px)} cy={y(py)} r={5} fill={color} className="motion-marker" />)}
  </svg>;
}

function expression(terms: [number, string][]) {
  const nonzero = terms.filter(([value]) => value !== 0);
  return nonzero.map(([value, variable], index) => {
    const sign = value < 0 ? (index ? ' − ' : '−') : (index ? ' + ' : '');
    return sign + (variable && Math.abs(value) === 1 ? '' : number(Math.abs(value))) + variable;
  }).join('') || '0';
}

function Equation({ track, time, seek }: { track: Track; time: number; seek: (time: number) => void }) {
  const segment = segmentAt(track, time);
  return <div className="motion-equations">
    {track.segments.length > 1 && <div className="motion-chips" aria-label="选择运动阶段">
      {track.segments.map((phase, index) => <button key={phase.start_s} type="button"
        aria-pressed={phase === segment} onClick={() => seek(phase.start_s)}>
        第 {index + 1} 段
      </button>)}
    </div>}
    {segment ? <>
      <p className="secondary">τ = t − ({number(segment.start_s)} s) · {number(segment.start_s)} 至 {number(segment.end_s)} s · SI 单位</p>
      <div className="motion-formulas">
        {(['x', 'y'] as const).map((axis, i) => <div key={axis}>
          <div>{axis}(t) = {expression([[segment.position[i], ''], [segment.velocity[i], 'τ'], [0.5 * segment.acceleration[i], 'τ²']])}</div>
          <div>v<sub>{axis}</sub>(t) = {expression([[segment.velocity[i], ''], [segment.acceleration[i], 'τ']])}</div>
          <div>a<sub>{axis}</sub>(t) = {number(segment.acceleration[i])}</div>
        </div>)}
      </div>
    </> : <p className="secondary">当前时刻没有运动方程。请跳到物体的活动区间。</p>}
  </div>;
}

function MotionView({ data }: { data: Motion }) {
  const [time, setTime] = useState(data.queries[0]?.time_s ?? 0);
  const [playFrom, setPlayFrom] = useState<number>();
  const playing = playFrom !== undefined;
  const [metricIndex, setMetricIndex] = useState(data.tracks.some(track =>
    track.segments.some(segment => segment.velocity[1] || segment.acceleration[1])) ? 1 : 0);
  const [trackIndex, setTrackIndex] = useState(0);
  const metric = metrics[metricIndex];
  const prepared = useMemo(() => data.tracks.flatMap((track, index) => track.segments.map(segment => ({
    key: index + ':' + segment.start_s, color: colors[index], samples: samples(segment),
    dash: [undefined, '7 4', '3 3', '8 3 2 3', '5 5', '2 4'][index],
  }))), [data]);
  const trajectory = useMemo(() => prepared.map(line => ({
    key: line.key, color: line.color, dash: line.dash, points: line.samples.map(state => state.position),
  })), [prepared]);
  const curves = useMemo(() => prepared.map(line => ({
    key: line.key, color: line.color, points: line.samples.map((state): Point => [state.time, state[metric.group][metric.axis]]),
  })), [metric, prepared]);
  const states = data.tracks.map((track, index) => {
    const segment = segmentAt(track, time);
    return { name: track.name, color: colors[index], start: track.segments[0].start_s,
      state: segment && stateAt(segment, time) };
  });
  const active = states.flatMap(track => track.state ? [{ ...track, state: track.state }] : []);

  useEffect(() => {
    if (playFrom === undefined) return;
    let frame: number;
    let started: number | undefined;
    const from = playFrom;
    function animate(now: number) {
      started ??= now;
      const current = Math.min(data.duration_s, from + (now - started) / 1000 * Math.max(1, data.duration_s / 15));
      setTime(current);
      if (current >= data.duration_s) setPlayFrom(undefined);
      else frame = requestAnimationFrame(animate);
    }
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
  }, [playFrom, data.duration_s]);

  function seek(value: number) {
    setPlayFrom(undefined);
    setTime(Math.max(0, Math.min(value, data.duration_s)));
  }

  return <section className="motion-card" aria-label="质点运动与追及">
    <header><h3>{data.title}</h3></header>
    <div className="motion-transport">
      <button type="button" onClick={() => {
        if (playing) setPlayFrom(undefined);
        else setPlayFrom(time >= data.duration_s ? 0 : time);
      }}>{playing ? '暂停' : '播放'}</button>
      <input aria-label="运动时间轴" type="range" min={0} max={data.duration_s} step="any" value={time}
        onChange={event => seek(event.currentTarget.valueAsNumber)} />
      <label className="motion-time">{playing ? <output aria-label="当前时刻（秒）">{number(time)}</output> :
        <input key={time} aria-label="当前时刻（秒）" type="number" min={0}
          max={data.duration_s} step="any" defaultValue={time} onBlur={event => {
          const value = event.currentTarget.valueAsNumber;
          if (Number.isFinite(value)) {
            seek(value);
            event.currentTarget.value = String(Math.max(0, Math.min(value, data.duration_s)));
          } else event.currentTarget.value = String(time);
          }} onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur(); }} />} s</label>
    </div>
    <div className="motion-chart motion-trajectory">
      <div className="motion-key">{states.map(track => <span key={track.name}>
        <span className="motion-dot" style={{ background: track.color }} />{track.name}
      </span>)}</div>
      <Plot xLabel="x (m)" yLabel="y (m)" ground={data.ground_y}
        series={trajectory}
        markers={active.map(track => ({ key: track.name, color: track.color, points: [track.state.position] }))} />
    </div>
    <div className="motion-readings">
      <table>
        <thead><tr><th>物体</th><th>位置 (m)</th><th>速度 (m/s)</th><th>加速度 (m/s²)</th></tr></thead>
        <tbody>{states.map(track => <tr key={track.name}>
          <th scope="row"><span className="motion-dot" style={{ background: track.color }} />{track.name}</th>
          {track.state ? <><td>{vector(track.state.position)}</td><td>{vector(track.state.velocity)}</td>
            <td>{vector(track.state.acceleration)}</td></> : <td colSpan={3} className="secondary">
              {time < track.start ? '尚未开始' : '已结束运动'}
            </td>}
        </tr>)}</tbody>
      </table>
    </div>
    <details className="motion-details">
      <summary>{data.events.length > 0 ? '查看曲线、方程和事件' : '查看曲线和方程'}</summary>
      <div className="motion-chips">
        <button type="button" onClick={() => seek(0)}>回到起点</button>
        {data.queries.map(query => <button key={query.time_s} type="button" aria-pressed={time === query.time_s}
          onClick={() => seek(query.time_s)}>{number(query.time_s)} s 读数</button>)}
        {data.events.map((event, index) => <button key={index} type="button" onClick={() => seek(event.time_s)}>
          {event.names.join(' / ')} {event.kind === 'landing' ? '落地' : event.kind === 'overlap' ? '重合' : '交会'} · {number(event.time_s)}
          {event.kind === 'overlap' && '–' + number(event.end_s!)} s
        </button>)}
      </div>
      <div className="motion-chart">
        <label>变化曲线 <select aria-label="曲线变量" value={metricIndex} onChange={event => setMetricIndex(Number(event.target.value))}>
          {metrics.map((item, index) => <option key={item.label} value={index}>{item.label}</option>)}
        </select></label>
        <Plot xLabel="t (s)" yLabel={metric.label + ' (' + metric.unit + ')'} cursor={time} duration={data.duration_s} scrub={seek}
          series={curves}
          markers={active.map(track => ({ key: track.name, color: track.color, points: [[time, track.state[metric.group][metric.axis]]] }))} />
      </div>
      <h4 className="motion-equation-heading">当前分段方程</h4>
      {data.tracks.length > 1 && <div className="motion-chips">{data.tracks.map((track, index) => <button
        key={track.name} type="button" aria-pressed={trackIndex === index} onClick={() => setTrackIndex(index)}>
        <span className="motion-dot" style={{ background: colors[index] }} />{track.name}
      </button>)}</div>}
      <Equation track={data.tracks[trackIndex]} time={time} seek={seek} />
    </details>
  </section>;
}

export function Kinematics({ file, inlineData }: { file: Attachment; inlineData?: unknown }) {
  if (inlineData) return <MotionView data={inlineData as Motion} />;
  return <SavedKinematics file={file} />;
}

function SavedKinematics({ file }: { file: Attachment }) {
  const [data, setData] = useState<Motion>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch(base + '/files/' + file.id + '/content', { signal: controller.signal }).then(response => {
      if (!response.ok) throw new Error('读取失败');
      return response.json() as Promise<Motion>;
    }).then(setData).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [file.id]);
  if (failed) return <p role="alert">运动图读取失败。</p>;
  return data ? <MotionView data={data} /> : <p role="status">正在加载运动图…</p>;
}
