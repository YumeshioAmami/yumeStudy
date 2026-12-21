import { useId, useState } from 'react';
import './exam-408.css';

export const exam408Type = 'application/vnd.yumestudy.exam408+json';

type Table = { columns: string[]; rows: (string | number | null)[][] };
type Node = { id: string; label: string; x?: number; depth?: number };
type Diagram = { nodes: Node[]; edges: { from: string; to: string; label: string }[]; directed?: boolean;
  wide_labels?: boolean; leaf_order?: string[] };
type Frame = { label: string; state: Table; active?: string[]; selected?: [string, string][]; cells?: number[]; diagram?: Diagram };
type Interval = { start: number; end: number; label: string };
export type Exam408Data = {
  title: string; caption?: string; frames?: Frame[]; diagram?: Diagram;
  timeline?: Interval[]; table?: Table; table_label?: string;
};

function TraceTable({ table, label, cells }: { table: Table; label: string; cells?: number[] }) {
  return <div className="markdown-table exam408-table" tabIndex={0} aria-label={label}>
    <table><thead><tr>{table.columns.map((column, i) => <th key={i} scope="col">{column}</th>)}</tr></thead>
      <tbody>{table.rows.map((row, i) => <tr key={i}>{row.map((value, j) =>
        <td key={j} data-active={cells?.includes(j) || undefined}>{value ?? '—'}</td>)}</tr>)}</tbody></table>
  </div>;
}

function NodeDiagram({ diagram, frame }: { diagram: Diagram; frame?: Frame }) {
  const arrow = useId();
  const tree = diagram.nodes.some(node => node.depth !== undefined);
  const nodeWidth = (node: Node) => diagram.wide_labels ? Math.max(36, node.label.length * 8 + 12) : 32;
  const maxNodeWidth = Math.max(32, ...diagram.nodes.map(nodeWidth));
  const width = tree ? Math.max(320, diagram.nodes.length * (diagram.wide_labels ? maxNodeWidth + 24 : 43)) :
    Math.max(320, diagram.nodes.length * 25);
  const depth = Math.max(...diagram.nodes.map(node => node.depth ?? 0));
  const height = tree ? 70 + depth * 52 : width * .66;
  const radius = Math.min(width, height) / 2;
  const points = new Map(diagram.nodes.map((node, i) => {
    const angle = -Math.PI / 2 + 2 * Math.PI * i / diagram.nodes.length;
    const inset = maxNodeWidth / 2 + 4;
    const x = tree ? inset + (width - 2 * inset) * (node.x ?? .5) : width / 2 + (width / 2 - 30) * Math.cos(angle);
    const y = tree ? 33 + (node.depth ?? 0) * 52 : height / 2 + (radius - 28) * Math.sin(angle);
    return [node.id, { ...node, x, y }];
  }));
  return <div className="exam408-diagram">
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={tree ? '树结构' : '图与选中结点'}
      style={{ minWidth: Math.min(width, tree ? width : 550) }}>
      <defs><marker id={arrow} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M 1 1 L 9 5 L 1 9" /></marker></defs>
      {diagram.edges.map(({ from, to, label }, i) => {
        const a = points.get(from)!, b = points.get(to)!;
        const length = Math.hypot(b.x - a.x, b.y - a.y);
        const reverse = from !== to && diagram.directed && diagram.edges.some(edge => edge.from === to && edge.to === from);
        const ux = length ? (b.x - a.x) / length : 0;
        const uy = length ? (b.y - a.y) / length : 0;
        const edgeInset = (node: Node) => diagram.wide_labels
          ? Math.min(17 / Math.max(.0001, Math.abs(uy)), (nodeWidth(node) / 2 + 2) / Math.max(.0001, Math.abs(ux))) : 17;
        const fromInset = edgeInset(a), toInset = edgeInset(b);
        const x = a.x + ux * fromInset, y = a.y + uy * fromInset;
        const ex = b.x - ux * toInset, ey = b.y - uy * toInset;
        const offset = reverse ? 22 : 0;
        const mx = (a.x + b.x) / 2 - uy * offset, my = (a.y + b.y) / 2 + ux * offset;
        const active = frame?.selected?.some(([left, right]) =>
          left === from && right === to || !diagram.directed && left === to && right === from);
        return <g key={i} data-active={active || undefined}>
          <path d={length ? `M ${x},${y} Q ${mx},${my} ${ex},${ey}` :
            `M ${a.x - 12},${a.y + 12} C ${a.x - 40},${a.y + 35} ${a.x + 40},${a.y + 35} ${a.x + 12},${a.y + 12}`}
            markerEnd={diagram.directed ? `url(#${arrow})` : undefined}><title>{a.label} → {b.label} {label}</title></path>
          {diagram.nodes.length <= 14 && <text x={mx - uy * 8} y={length ? my + ux * 8 : a.y + 38} textAnchor="middle">{label}</text>}
        </g>;
      })}
      {diagram.leaf_order?.slice(1).map((target, i) => {
        const a = points.get(diagram.leaf_order![i])!, b = points.get(target)!;
        return <path key={target} className="exam408-leaf-link"
          d={`M ${a.x + nodeWidth(a) / 2 + 2},${a.y} H ${b.x - nodeWidth(b) / 2 - 3}`}
          markerEnd={`url(#${arrow})`}><title>B+ 树叶链</title></path>;
      })}
      {[...points.values()].map(node => <g key={node.id} data-active={frame?.active?.includes(node.id) || undefined}>
        {diagram.wide_labels ? <rect x={node.x - nodeWidth(node)/2} y={node.y - 14}
          width={nodeWidth(node)} height={28} rx={5}/> : <circle cx={node.x} cy={node.y} r={16} />}
        <text x={node.x} y={node.y} textAnchor="middle" dominantBaseline="central">
          <title>{node.label}</title>{diagram.wide_labels || node.label.length <= 5 ? node.label : node.label.slice(0, 4) + '…'}
        </text>
      </g>)}
    </svg>
  </div>;
}

function Schedule({ intervals }: { intervals: Interval[] }) {
  const end = intervals.at(-1)?.end ?? 0;
  const processes = [...new Set(intervals.map(interval => interval.label))];
  return <div className="exam408-diagram" tabIndex={0} aria-label="调度时间线">
    <div className="exam408-timeline" style={{ minWidth: Math.max(320, intervals.length * 38) }}>
      {intervals.map((interval, i) => <div key={i} className="exam408-segment"
        style={{ flexGrow: interval.end - interval.start }} data-color={processes.indexOf(interval.label) % 4}
        title={`${interval.label} [${interval.start}, ${interval.end})`}>
        <span>{interval.label}</span><small>{interval.start}</small>
      </div>)}
      <small className="exam408-end">{end}</small>
    </div>
  </div>;
}

export function Exam408Figure({ data }: { data: Exam408Data }) {
  const [index, setIndex] = useState(0);
  const frames = data.frames ?? [];
  const frame = frames[index];
  const diagram = frame?.diagram ?? data.diagram;
  return <section className="physics-card exam408-figure" aria-label={data.title}>
    <header><strong>{data.title}</strong></header>
    {!!diagram?.nodes.length && <NodeDiagram diagram={diagram} frame={frame}/>}
    {!!data.timeline?.length && <Schedule intervals={data.timeline}/>}
    {frame && <>
      <div className="exam408-steps">
        {frames.length > 1 && <>
          <button type="button" onClick={() => setIndex(index - 1)} disabled={index === 0}>上一步</button>
          <button type="button" onClick={() => setIndex(index + 1)} disabled={index === frames.length - 1}>下一步</button>
          <label className="exam408-slider">步骤
            <input type="range" min={1} max={frames.length} value={index + 1}
              onChange={event => setIndex(event.currentTarget.valueAsNumber - 1)}/>
          </label>
        </>}
        <span aria-live="polite">{index + 1}/{frames.length} · {frame.label}</span>
      </div>
      <TraceTable table={frame.state} label={frame.label} cells={frame.cells} />
    </>}
    {data.table && <TraceTable table={data.table} label={data.table_label ?? data.title} />}
    {data.caption && <p className="exam408-caption">{data.caption}</p>}
  </section>;
}
