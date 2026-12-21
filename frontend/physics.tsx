import { useEffect, useState } from 'react';
import type { Attachment } from './api';
import { base } from './api';
import { MathSpatialView, type SpatialFigure } from './math-spatial';
import { Exam408Figure, exam408Type, type Exam408Data } from './exam-408';
import { DrawingFigure, drawingType, type DrawingData } from './drawing';
import './physics.css';

export const physicsType = 'application/vnd.yumestudy.physics+json';
export const mathType = 'application/vnd.yumestudy.math+json';

type Point = [number, number];
type Curve = { label: string; points: Point[] };
type Marker = { label: string; x: number; y: number; open?: boolean };
type PlotData = { x: string; y: string; curves: Curve[]; equal_axes: boolean; markers?: Marker[];
  vertical_lines?: number[]; discrete?: boolean; title?: string; regions?: Curve[]; arrows?: Curve[]; stems?: boolean };
type Reading = { label: string; value: number; unit: string };
export type PhysicsData = {
  title: string; readings: Reading[]; plots: PlotData[]; equations: string[]; note: string;
  columns: string[]; rows: (number | string | null)[][]; scene?: SceneData; spatial_figure?: SpatialFigure;
};
type ParticleFrame = { name: string; x_m: number; y_m: number };
type SceneFrame = { [key: string]: unknown; time_s?: number; particles?: ParticleFrame[] };
type SceneData = { kind: string; duration_s: number; frames?: SceneFrame[]; [key: string]: unknown };

const colors = ['#2286c3', '#da7337', '#168e77', '#9467bc', '#b85678', '#958122'];
const format = (number: number) => Number(number.toPrecision(7)).toString();
const left = 62, right = 399, top = 22, bottom = 163;

function bounds(values: number[]) {
  let min = Infinity, max = -Infinity;
  for (const value of values) { min = Math.min(min, value); max = Math.max(max, value); }
  if (!Number.isFinite(min)) return [0, 1];
  const padding = max === min ? (Math.abs(min) || 1) * .05 : (max - min) * .06;
  return [min - padding, max + padding];
}

function PhysicsPlot({ plot }: { plot: PlotData }) {
  const curves = plot.curves.filter(curve => curve.points.length);
  const choices = curves.filter(curve => curve.points.length > 1 && !plot.stems);
  const [series, setSeries] = useState(0);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const currentCurve = choices[series] ?? curves[0];
  const currentPoint = currentCurve?.points[index];
  const last = (currentCurve?.points.length ?? 1) - 1;
  useEffect(() => {
    if (!playing) return;
    if (index >= last) { setPlaying(false); return; }
    const timer = window.setTimeout(() => setIndex(current => Math.min(last, current + Math.max(1, Math.floor(last / 120)))), 40);
    return () => window.clearTimeout(timer);
  }, [index, last, playing]);
  const points = [...curves, ...(plot.regions ?? []), ...(plot.arrows ?? [])].flatMap(curve => curve.points);
  points.push(...(plot.markers ?? []).map(({ x, y }): Point => [x, y]));
  if (plot.stems) points.push([points[0]?.[0] ?? 0, 0]);
  let [minX, maxX] = bounds(points.map(point => point[0]));
  let [minY, maxY] = bounds(points.map(point => point[1]));
  if (plot.equal_axes) {
    const unit = Math.max((maxX - minX) / (right - left), (maxY - minY) / (bottom - top));
    const midX = (minX + maxX) / 2, midY = (minY + maxY) / 2;
    [minX, maxX] = [midX - unit * (right - left) / 2, midX + unit * (right - left) / 2];
    [minY, maxY] = [midY - unit * (bottom - top) / 2, midY + unit * (bottom - top) / 2];
  }
  const x = (value: number) => left + (value - minX) / (maxX - minX) * (right - left);
  const y = (value: number) => bottom - (value - minY) / (maxY - minY) * (bottom - top);
  const labels = [...new Set([...curves, ...(plot.regions ?? []), ...(plot.arrows ?? [])].map(curve => curve.label))];
  const color = (name: string) => colors[labels.indexOf(name) % colors.length];
  const markerGroups = new Map<string, { x: number; y: number; open?: boolean; labels: string[] }>();
  for (const marker of plot.markers ?? []) {
    const key = [marker.x, marker.y, !!marker.open].join(',');
    const group = markerGroups.get(key);
    if (group) group.labels.push(marker.label);
    else markerGroups.set(key, { ...marker, labels: [marker.label] });
  }
  return <>
    {plot.title && <div className="math-chart-title">{plot.title}</div>}
    <svg className="physics-chart" viewBox="0 0 420 205" role="img" aria-label={plot.title || plot.y + ' 对 ' + plot.x}
      onClick={event => {
        const transform = event.currentTarget.getScreenCTM();
        if (!transform || !currentCurve) return;
        const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse());
        setPlaying(false);
        let nearest = Infinity, selected = 0;
        currentCurve.points.forEach(([a, b], i) => {
          const squared = (x(a) - point.x) ** 2 + (y(b) - point.y) ** 2;
          if (squared < nearest) { nearest = squared; selected = i; }
        });
        setIndex(selected);
      }}>
      <text x={left} y="13">{plot.y}</text>
      {[0, .25, .5, .75, 1].map(tick => {
        const tx = left + tick * (right - left), ty = bottom - tick * (bottom - top);
        return <g key={tick}>
          <path className="physics-grid" d={['M', tx, top, 'V', bottom, 'M', left, ty, 'H', right].join(' ')} />
          <text x={tx} y={bottom + 15} textAnchor="middle">{format(minX + tick * (maxX - minX))}</text>
          <text x={left - 6} y={ty} textAnchor="end" dominantBaseline="middle">{format(minY + tick * (maxY - minY))}</text>
        </g>;
      })}
      <text x={right} y="198" textAnchor="end">{plot.x}</text>
      {plot.markers && minX <= 0 && maxX >= 0 &&
        <path className="math-axis" d={`M ${x(0)} ${top} V ${bottom}`} />}
      {plot.markers && minY <= 0 && maxY >= 0 &&
        <path className="math-axis" d={`M ${left} ${y(0)} H ${right}`} />}
      {plot.regions?.map((region, i) => <polygon className="math-chart-region" key={i}
        fill={color(region.label)} points={region.points.map(([a, b]) => x(a) + ',' + y(b)).join(' ')}>
        <title>{region.label}</title>
      </polygon>)}
      {plot.vertical_lines?.filter(value => minX <= value && value <= maxX).map(value =>
        <path key={value} className="math-axis math-asymptote" d={['M', x(value), top, 'V', bottom].join(' ')}>
          <title>渐近线 x = {format(value)}</title>
        </path>)}
      {curves.map((curve, i) => curve.points.length > 1 && !plot.discrete && !plot.stems
        ? <polyline key={i} fill="none" stroke={color(curve.label)} strokeWidth="1.7"
            points={curve.points.map(([a, b]) => x(a) + ',' + y(b)).join(' ')} />
        : <g key={i}>{curve.points.map(([a, b], j) => <g key={j}>
            {plot.stems && <line x1={x(a)} x2={x(a)} y1={y(0)} y2={y(b)} stroke={color(curve.label)} strokeWidth="2" />}
            <circle fill={color(curve.label)} r="3" cx={x(a)} cy={y(b)}><title>{format(a)}，{format(b)}</title></circle>
          </g>)}</g>)}
      {plot.arrows?.map(({ label, points }, i) => {
        const [[a, b], [c, d]] = points;
        const ax = x(a), ay = y(b), bx = x(c), by = y(d);
        const angle = Math.atan2(by - ay, bx - ax) * 180 / Math.PI;
        return <g className="math-chart-arrow" key={i} fill={color(label)} stroke={color(label)}>
          <title>{label}</title>
          <line x1={ax} y1={ay} x2={bx} y2={by} strokeWidth="1.6" />
          {Math.hypot(bx - ax, by - ay) > 1 && <path d="M 0 0 L -7 -3 L -7 3 Z" transform={`translate(${bx} ${by}) rotate(${angle})`} />}
        </g>;
      })}
      {currentPoint && !plot.stems && <circle className="physics-cursor" r="4.1" cx={x(currentPoint[0])} cy={y(currentPoint[1])} />}
      {[...markerGroups.entries()].map(([key, marker], i) => <g className="math-marker" data-open={marker.open || undefined} key={key}>
        <title>{marker.labels.join('、')}（{format(marker.x)}, {format(marker.y)}）</title>
        <circle r="6.7" cx={x(marker.x)} cy={y(marker.y)} />
        <text x={x(marker.x)} y={y(marker.y)} dominantBaseline="central" textAnchor="middle">{i + 1}</text>
      </g>)}
    </svg>
    {plot.title && labels.length > 0 && <ul className="math-spatial-legend" aria-label="图例">
      {labels.map(label => <li key={label}><span style={{ background: color(label) }} />{label}</li>)}
    </ul>}
    {markerGroups.size > 0 && <ol className="math-markers" aria-label="图中关键点">
      {[...markerGroups.entries()].map(([key, marker]) => <li key={key}>
        {marker.labels.join('、')}（{format(marker.x)}, {format(marker.y)}）
      </li>)}
    </ol>}
    {choices.length > 0 && currentPoint && <div className="physics-query">
      {choices.length <= 20 && choices.length > 1 && <select aria-label="读数曲线" value={series} onChange={event => {
        setSeries(Number(event.target.value)); setIndex(0); setPlaying(false);
      }}>{choices.map((curve, i) => <option key={i} value={i}>{curve.label}</option>)}</select>}
      {!plot.markers && last >= 12 && <button type="button" onClick={() => {
        if (!playing && index >= last) setIndex(0);
        setPlaying(!playing);
      }}>{playing ? '暂停' : '播放'}</button>}
      <input type="range" aria-label="采样点" min={0} max={last} value={index}
        onChange={event => { setPlaying(false); setIndex(Number(event.target.value)); }} />
      <output aria-live="polite">{format(currentPoint[0])}，{format(currentPoint[1])}</output>
    </div>}
  </>;
}

function PhysicsScene({ scene }: { scene: SceneData }) {
  const frames = scene.frames ?? [];
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const last = Math.max(0, frames.length - 1);
  const frame = frames[index] ?? {};
  useEffect(() => {
    if (!playing) return;
    if (index >= last) { setPlaying(false); return; }
    const timer = window.setTimeout(() => setIndex(value => Math.min(last, value + 1)), 45);
    return () => window.clearTimeout(timer);
  }, [index, last, playing]);
  const time = Number(frame.time_s ?? 0);
  const line = (points: number[][]) => points.map(([x, y]) => `${x},${y}`).join(' ');
  let drawing;
  if (scene.kind === 'incline') {
    const angle = Number(scene.angle_deg ?? 30) * Math.PI / 180;
    const distance = Number(frame.position_m ?? 0);
    const span=Math.max(.1,...frames.map(item=>Math.abs(Number(item.position_m ?? 0))));
    const scale=205/span;
    const x = 280 - distance * scale * Math.cos(angle), y = 28 + distance * scale * Math.sin(angle);
    drawing = <><path className="scene-object-outline" d="M38 103 L288 103 L38 25 Z" />
      <path className="scene-ground" d="M28 110 H330" />
      <g transform={`translate(${x} ${y}) rotate(${-Number(scene.angle_deg ?? 30)})`}>
        <rect x="-11" y="-17" width="28" height="22" rx="3" className="scene-block" />
      </g><text x="42" y="18">斜面滑块</text></>;
  } else if (scene.kind === 'spring') {
    const displacement = Number(frame.displacement_m ?? 0);
    const massX = 210 + displacement * 420;
    const coil = Array.from({ length: 17 }, (_, i) => [36 + (massX - 54) * i / 16, 72 + (i % 2 ? 12 : -12)]);
    drawing = <><path className="scene-ground" d="M35 105 H365" />
      <path className="scene-object-outline" d="M35 40 V112" />
      <polyline className="scene-spring" points={line([[36,72], ...coil.slice(1,-1), [massX-10,72]])} />
      <rect x={massX-10} y="53" width="36" height="38" rx="5" className="scene-block" />
      <text x="38" y="32">{String(scene.label ?? '弹簧振子')}</text></>;
  } else if (scene.kind === 'pulley') {
    const maxDisplacement=Math.max(.001,...frames.map(item=>Math.abs(Number(item.displacement_m ?? 0))));
    const shift=Number(frame.displacement_m ?? 0)/maxDisplacement*34;
    drawing=<><line className="scene-rope" x1="112" y1="33" x2="112" y2="51"/><line className="scene-rope" x1="308" y1="33" x2="308" y2="51"/>
      <path className="scene-rope" d="M112 51 A98 36 0 0 1 308 51"/><circle className="scene-pivot" cx="210" cy="50" r="8"/>
      <line className="scene-rope" x1="112" y1="51" x2="112" y2={78+shift}/><line className="scene-rope" x1="308" y1="51" x2="308" y2={78-shift}/>
      <rect x="94" y={78+shift} width="36" height="29" rx="3" className="scene-block"/><rect x="290" y={78-shift} width="36" height="29" rx="3" className="scene-block-alt"/>
      <text x="98" y="127">A</text><text x="294" y="127">B</text></>;
  } else if (scene.kind === 'elevator') {
    const position=Number(frame.position_m ?? 0);
    drawing=<><rect x="138" y={36-position*22} width="144" height="76" rx="4" className="scene-object-outline"/>
      <line className="scene-ground" x1="138" y1={112-position*22} x2="282" y2={112-position*22}/>
      <circle className="scene-mass" cx="210" cy={89-position*22} r="13"/><text x="28" y="24">电梯与视重</text></>;
  } else if (scene.kind === 'pendulum') {
    const angle = Number(frame.angle_rad ?? 0);
    const length = Math.min(75, Number(scene.length_m ?? 1) * 58);
    const x = 210 + length * Math.sin(angle), y = 35 + length * Math.cos(angle);
    drawing = <><circle className="scene-pivot" cx="210" cy="35" r="4" />
      <line className="scene-rope" x1="210" y1="35" x2={x} y2={y} />
      <circle className="scene-mass" cx={x} cy={y} r="13" /><text x="22" y="28">单摆</text></>;
  } else if (scene.kind === 'orbit') {
    const xs = frames.map(item => Number(item.x_m ?? 0)), ys = frames.map(item => Number(item.y_m ?? 0));
    const span = Math.max(1, ...xs.map(Math.abs), ...ys.map(Math.abs));
    const map = (x: number, y: number) => [210 + x/span*145, 76-y/span*55];
    const path = frames.map(item => map(Number(item.x_m ?? 0), Number(item.y_m ?? 0)));
    const [x,y] = map(Number(frame.x_m ?? 0), Number(frame.y_m ?? 0));
    drawing = <><ellipse className="scene-orbit" cx="210" cy="76" rx={Math.max(30,145*Math.max(...xs.map(Math.abs))/span)} ry={Math.max(16,55*Math.max(...ys.map(Math.abs))/span)} />
      <polyline className="scene-trail" points={line(path.slice(0,index+1))} />
      <circle className="scene-star" cx="210" cy="76" r="9" /><circle className="scene-mass" cx={x} cy={y} r="6" /></>;
  } else if (scene.kind === 'collision') {
    const x1=210+Number(frame.a_x ?? 0)*13, y1=73-Number(frame.a_y ?? 0)*13;
    const x2=210+Number(frame.b_x ?? 0)*13, y2=73-Number(frame.b_y ?? 0)*13;
    drawing = <><line className="scene-ground" x1="35" y1="73" x2="385" y2="73" />
      <circle className="scene-mass" cx={x1} cy={y1} r="6" /><circle className="scene-block-alt" cx={x2} cy={y2} r="6" />
      <text x="28" y="28">{String(frame.phase ?? '碰前')}</text>
      <text x="218" y="130">A</text><text x="244" y="130">B</text></>;
  } else if (scene.kind === 'wave') {
    const amplitude=Number(scene.amplitude_m ?? .02), wavelength=Number(scene.wavelength_m ?? 1);
    const maxA=Math.max(.001,Math.abs(amplitude)*(1+Number(scene.reflected_ratio ?? 0))+Math.abs(Number(scene.second_amplitude_m ?? 0)));
    const points=Array.from({length:100},(_,i)=>{
      const x=Number(scene.x_end_m ?? 2)*i/99, phase=2*Math.PI*x/wavelength;
      const value=amplitude*Math.cos(phase-2*Math.PI*Number(scene.frequency_hz ?? 1)*time+Number(scene.phase_deg ?? 0)*Math.PI/180)
        +amplitude*Number(scene.reflected_ratio ?? 0)*Math.cos(phase+2*Math.PI*Number(scene.frequency_hz ?? 1)*time+Number(scene.phase_deg ?? 0)*Math.PI/180)
        +Number(scene.second_amplitude_m ?? 0)*Math.cos(phase-2*Math.PI*Number(scene.frequency_hz ?? 1)*time+Number(scene.second_phase_deg ?? 0)*Math.PI/180);
      return [35+i*3.5,75-value/maxA*48];
    });
    drawing=<><path className="scene-ground" d="M35 75 H385"/><polyline className="scene-wave" points={line(points)} /><text x="30" y="22">介质质点位移</text></>;
  } else if (scene.kind === 'path') {
    const xs=frames.map(item=>Number(item.x_m ?? 0)), ys=frames.map(item=>Number(item.y_m ?? 0));
    const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
    const map=(x:number,y:number)=>[35+(x-minX)/Math.max(1e-9,maxX-minX)*350,112-(y-minY)/Math.max(1e-9,maxY-minY)*90];
    const points=frames.map(item=>map(Number(item.x_m ?? 0),Number(item.y_m ?? 0)));
    const [x,y]=map(Number(frame.x_m ?? 0),Number(frame.y_m ?? 0));
    drawing=<><path className="scene-ground" d="M30 115 H390"/><polyline className="scene-trail" points={line(points.slice(0,index+1))}/>
      <circle className="scene-mass" cx={x} cy={y} r="7"/><text x="30" y="22">运动轨迹</text></>;
  } else if (scene.kind === 'particles') {
    const particles=frame.particles;
    const all=frames.flatMap(item=>item.particles ?? []);
    const maxX=Math.max(1,...all.map(item=>item.x_m)), maxY=Math.max(1,...all.map(item=>item.y_m));
    const trails=(particles ?? []).map(particle=>frames.slice(0,index+1).flatMap(item=>{
      const point=item.particles?.find(entry=>entry.name===particle.name);
      return point ? [[42+point.x_m/maxX*330,110-point.y_m/maxY*78]] : [];
    }));
    drawing=<><path className="scene-ground" d="M30 118 H390"/><text x="30" y="20">平抛与自由落体</text>
      {trails.map((points,i)=><polyline key={i} className="scene-trail" points={line(points)} />)}
      {particles?.map((particle,i)=><g key={particle.name}>
        <circle className={i ? 'scene-block-alt' : 'scene-mass'} cx={42+particle.x_m/maxX*330} cy={110-particle.y_m/maxY*78} r="7"/>
        <text x={50+particle.x_m/maxX*330} y={112-particle.y_m/maxY*78}>{particle.name}</text>
      </g>)}</>;
  } else if (scene.kind === 'rays') {
    const pts=(scene.tracks as { points: number[][] }[] | undefined)?.[0]?.points;
    drawing=<><line className="scene-lens" x1="210" y1="26" x2="210" y2="124"/>
      {pts && <polyline className="scene-ray" points={line(pts.map(([x,y])=>[210+x*30,75-y*28]))}/>}
      <text x="30" y="22">透镜成像光路</text></>;
  }
  return <div className="physics-scene-wrap">
    <svg className="physics-scene" viewBox="0 0 420 145" role="img" aria-label="物理模型动态示意">{drawing}</svg>
    {frames.length > 1 && <div className="physics-query scene-controls">
      <button type="button" onClick={() => { if (!playing && index >= last) setIndex(0); setPlaying(value => !value); }}>{playing ? '暂停' : '播放'}</button>
      <input type="range" aria-label="模拟时间" min={0} max={last} value={index}
        onChange={event => { setPlaying(false); setIndex(Number(event.target.value)); }} />
      <output>{format(time)} s</output>
    </div>}
  </div>;
}

export function PhysicsResult({ data }: { data: PhysicsData }) {
  const [plot, setPlot] = useState(0);
  const [view, setView] = useState<'scene'|'plot'|'spatial'>(data.scene ? 'scene' : 'plot');
  const spatial = data.spatial_figure;
  return <section className="physics-card" aria-label={data.title}>
    <header>
      <strong>{data.title}</strong>
      {spatial && <div className="physics-view-switch" aria-label="空间模型视图">
        <button type="button" aria-pressed={view !== 'spatial'} onClick={() => setView('plot')}>2D</button>
        <button type="button" aria-pressed={view === 'spatial'} onClick={() => setView('spatial')}>3D</button>
      </div>}
      {data.scene && data.plots.length > 0 && <div className="physics-view-switch">
        <button type="button" aria-pressed={view==='scene'} onClick={() => setView('scene')}>动态示意</button>
        <button type="button" aria-pressed={view==='plot'} onClick={() => setView('plot')}>曲线</button>
      </div>}
      {data.plots.length > 1 && view !== 'spatial' && <select aria-label="选择图表" value={plot} onChange={event => setPlot(Number(event.target.value))}>
        {data.plots.map((entry, index) => <option value={index} key={index}>{entry.title || `${entry.y} · ${entry.x}`}</option>)}
      </select>}
    </header>
    {spatial && <div hidden={view !== 'spatial'}><MathSpatialView figure={spatial} /></div>}
    {!(spatial && view === 'spatial') &&
      (view === 'scene' && data.scene ? <PhysicsScene key={data.title} scene={data.scene} />
        : data.plots[plot] && <PhysicsPlot key={plot} plot={data.plots[plot]} />)}
    {!!data.readings.length && <ul className="physics-readings">
      {data.readings.slice(0, 4).map(({ label, value, unit }, index) =>
        <li key={index}><span>{label}</span><strong>{format(value)} {unit}</strong></li>)}
    </ul>}
    {(data.equations.length > 0 || data.rows.length > 0 || data.readings.length > 4 || data.note) && <details>
      <summary>方程、数据与说明</summary>
      {data.readings.length > 4 && <ul className="physics-readings">
        {data.readings.slice(4).map(({ label, value, unit }, index) =>
          <li key={index}><span>{label}</span><strong>{format(value)} {unit}</strong></li>)}
      </ul>}
      {data.equations.map((equation, index) => <p className="physics-equation" key={index}>{equation}</p>)}
      {data.note && <p className="secondary">{data.note}</p>}
      {!!data.rows.length && <div className="markdown-table" tabIndex={0} aria-label="计算数据">
        <table><thead><tr>{data.columns.map((column, i) => <th key={i}>{column}</th>)}</tr></thead>
          <tbody>{data.rows.map((row, i) => <tr key={i}>{row.map((cell, j) =>
            <td key={j}>{typeof cell === 'number' ? format(cell) : (cell ?? '—')}</td>)}</tr>)}</tbody></table>
      </div>}
    </details>}
  </section>;
}

export function Physics({ file, inlineData }: { file: Attachment; inlineData?: unknown }) {
  const direct = inlineData as PhysicsData | Exam408Data | DrawingData | undefined;
  const [downloaded, setDownloaded] = useState<PhysicsData | Exam408Data | DrawingData>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (direct) return;
    const controller = new AbortController();
    fetch(base + '/files/' + file.id + '/content', { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      }).then(setDownloaded).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [direct, file.id]);
  const data = direct ?? downloaded;
  if (data && file.mime_type === drawingType) return <DrawingFigure data={data as DrawingData} />;
  if (data) return file.mime_type === exam408Type ? <Exam408Figure data={data as Exam408Data} /> :
    <PhysicsResult data={data as PhysicsData} />;
  const label = file.mime_type === drawingType ? '学习图解' :
    file.mime_type === exam408Type ? '408 图解' : file.mime_type === mathType ? '数学图解' : '物理图解';
  return <p className="secondary" role="status">{failed ? label + '加载失败' : '正在加载' + label + '…'}</p>;
}
