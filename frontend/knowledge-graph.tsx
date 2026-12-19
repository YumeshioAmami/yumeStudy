import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { MouseEvent, PointerEvent } from 'react';
import type { Edge, GraphNode, Route } from './api';

type Point = { x: number; y: number };
type Branch = { node: GraphNode; point: Point; parent: Point; depth: number; children: Branch[] };
type Camera = { center: Point; scale: number };
type Bounds = { left: number; top: number; right: number; bottom: number };
const zero = { x: 0, y: 0 };
const topicRadius = 48;
const maxScale = 12;
const zoomStep = 1.35;
const labelLineHeight = 13;

function layout(nodes: GraphNode[]) {
  const ids = new Set(nodes.map(node => node.id));
  const children = new Map<string | null, GraphNode[]>();
  const weights = new Map<string, number>();
  for (const node of nodes) {
    const parent = node.parent_node_id && ids.has(node.parent_node_id) ? node.parent_node_id : null;
    children.set(parent, [...(children.get(parent) ?? []), node]);
  }
  function weight(node: GraphNode): number {
    const result = Math.max(1, (children.get(node.id) ?? []).reduce((sum, child) => sum + weight(child), 0));
    weights.set(node.id, result);
    return result;
  }
  const roots = children.get(null) ?? [];
  roots.forEach(weight);
  const rings: number[][] = [];
  function measureRing(list: GraphNode[], start: number, span: number, depth: number) {
    const total = list.reduce((sum, node) => sum + weights.get(node.id)!, 0);
    let angle = start;
    for (const node of list) {
      const sector = span * weights.get(node.id)! / total;
      (rings[depth] ??= []).push(angle + sector / 2);
      measureRing(children.get(node.id) ?? [], angle, sector, depth + 1);
      angle += sector;
    }
  }
  const start = -Math.PI / 2;
  measureRing(roots, start, 2 * Math.PI, 0);
  let previousRadius = 0;
  const radii = rings.map(angles => {
    const averageGap = 2 * Math.PI / angles.length;
    const gaps = angles.map((angle, index) => (angles[index + 1] ?? angles[0] + 2 * Math.PI) - angle);
    // Keep dense sectors readable without letting one tight pair stretch the whole graph.
    const gap = Math.max(averageGap * .65, Math.min(...gaps));
    previousRadius = Math.max(previousRadius + 136, 116 / gap);
    return previousRadius;
  });
  const branches = new Map<string, Branch>();
  const bounds = { left: -topicRadius, top: -topicRadius, right: topicRadius, bottom: topicRadius };
  function place(list: GraphNode[], parent: Point, start: number, span: number, depth: number): Branch[] {
    const total = list.reduce((sum, node) => sum + weights.get(node.id)!, 0);
    let angle = start;
    return list.map(node => {
      const sector = span * weights.get(node.id)! / total;
      const middle = angle + sector / 2;
      const point = { x: radii[depth - 1] * Math.cos(middle), y: radii[depth - 1] * Math.sin(middle) };
      const branch: Branch = { node, point, parent, depth, children: [] };
      branches.set(node.id, branch);
      branch.children = place(children.get(node.id) ?? [], point, angle, sector, depth + 1);
      angle += sector;
      const radius = 25 + 4 * (node.difficulty ?? 3);
      const hx = branch.children.length ? radius * 1.5 : radius;
      const hy = branch.children.length ? radius * .72 : radius;
      bounds.left = Math.min(bounds.left, point.x - hx);
      bounds.top = Math.min(bounds.top, point.y - hy);
      bounds.right = Math.max(bounds.right, point.x + hx);
      bounds.bottom = Math.max(bounds.bottom, point.y + hy);
      return branch;
    });
  }
  place(roots, zero, start, 2 * Math.PI, 1);
  return { branches: [...branches.values()], byId: branches, bounds };
}

function labelText(ctx: CanvasRenderingContext2D, title: string, width: number, maxLines: number) {
  ctx.font = '11px Inter, "Microsoft YaHei UI", sans-serif';
  const lines: string[] = [];
  let line = '';
  for (const char of title.trim().replace(/\s+/g, ' ')) {
    if (line && ctx.measureText(line + char).width > width) {
      if (lines.length === maxLines - 1) {
        while (line && ctx.measureText(line + '…').width > width) line = [...line].slice(0, -1).join('');
        line += '…';
        break;
      }
      lines.push(line.trimEnd());
      line = char.trimStart();
    } else line += char;
  }
  lines.push(line);
  return { lines, width: Math.max(...lines.map(item => ctx.measureText(item).width)) };
}

function Text({ lines, center, className, size = 1 }: { lines: string[]; center: Point; className?: string; size?: number }) {
  return <text className={className} x={center.x} y={center.y} style={{ fontSize: 11 * size }} aria-hidden="true">
    {lines.map((line, index) => <tspan key={index} x={center.x} y={center.y + (index - (lines.length - 1) / 2) * labelLineHeight * size}>{line}</tspan>)}
  </text>;
}

function labelBounds(point: Point, width: number, height: number): Bounds {
  return { left: point.x - width / 2, right: point.x + width / 2,
    top: point.y - height / 2, bottom: point.y + height / 2 };
}

function overlaps(a: Bounds, b: Bounds) {
  return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
}

// Expand node spacing more slowly than node zoom.
function spacingScale(scale: number, fitScale: number) {
  return fitScale * (scale / fitScale) ** .4;
}

function zoomCamera(camera: Camera, factor: number, anchor: Point, middle: Point, fitScale: number): Camera {
  const scale = Math.max(fitScale * .5, Math.min(maxScale, camera.scale * factor));
  if (scale === camera.scale) return camera;
  const shift = 1 / spacingScale(camera.scale, fitScale) - 1 / spacingScale(scale, fitScale);
  return { scale, center: { x: camera.center.x + (anchor.x - middle.x) * shift,
    y: camera.center.y + (anchor.y - middle.y) * shift } };
}

type Props = { title: string; nodes: GraphNode[]; edges: Edge[]; route?: Route; chosen: string; focusRequest: { id: string } | null; select: (node: GraphNode) => void };

export function KnowledgeGraph({ title, nodes, edges, route, chosen, focusRequest, select }: Props) {
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<{ id: number; point: Point } | null>(null);
  const clickTimer = useRef<number | undefined>(undefined);
  const handledFocus = useRef<Props['focusRequest']>(null);
  const [viewport, setViewport] = useState(zero);
  const [camera, setCamera] = useState<Camera | null>(null);
  const { branches, byId, bounds } = useMemo(() => layout(nodes), [nodes]);
  const textContext = useMemo(() => document.createElement('canvas').getContext('2d')!, []);
  useLayoutEffect(() => {
    const element = svg.current!;
    const resize = () => setViewport({ x: element.clientWidth, y: element.clientHeight });
    const observer = new ResizeObserver(resize);
    resize(); observer.observe(element);
    return () => { observer.disconnect(); window.clearTimeout(clickTimer.current); };
  }, []);
  const scaleToFit = (area: typeof bounds) => Math.min(Math.max(viewport.x - 96, viewport.x * .5, 1) / (area.right - area.left), Math.max(viewport.y - 96, viewport.y * .5, 1) / (area.bottom - area.top));
  const fitScale = viewport.x && viewport.y ? Math.min(1, scaleToFit(bounds)) : .01;
  const fitCenter = { x: (bounds.left + bounds.right) / 2, y: (bounds.top + bounds.bottom) / 2 };
  const scale = Math.max(camera?.scale ?? fitScale, fitScale * .5);
  const center = camera?.center ?? fitCenter;
  const middle = { x: viewport.x / 2, y: viewport.y / 2 };
  const overview = scale <= fitScale;
  const spacing = spacingScale(scale, fitScale);
  const position = (point: Point): Point => ({
    x: middle.x + (point.x - center.x) * spacing,
    y: middle.y + (point.y - center.y) * spacing,
  });
  const root = position(zero);
  const rootLabel = useMemo(() => labelText(textContext, title, 110, 3), [textContext, title]);
  const rootWidth = rootLabel.width + 20;
  const rootHeight = rootLabel.lines.length * labelLineHeight + 12;
  function local(event: MouseEvent | PointerEvent) {
    const rect = svg.current!.getBoundingClientRect();
    return { x: (event.clientX - rect.left) * viewport.x / rect.width, y: (event.clientY - rect.top) * viewport.y / rect.height };
  }
  function focusBranch(branch: Branch) {
    const area = { left: branch.point.x, top: branch.point.y, right: branch.point.x, bottom: branch.point.y };
    const queue = [branch];
    for (let i = 0; i < queue.length; i++) {
      const item = queue[i]; queue.push(...item.children);
      const r = 25 + 4 * (item.node.difficulty ?? 3);
      area.left = Math.min(area.left, item.point.x - r * 1.5); area.right = Math.max(area.right, item.point.x + r * 1.5);
      area.top = Math.min(area.top, item.point.y - r); area.bottom = Math.max(area.bottom, item.point.y + r);
    }
    const next = branch.children.length ? Math.max(fitScale, scaleToFit(area)) : Math.max(.8, scale * zoomStep);
    setCamera({ center: { x: (area.left + area.right) / 2, y: (area.top + area.bottom) / 2 }, scale: Math.min(maxScale, next) });
  }
  useLayoutEffect(() => {
    if (!focusRequest || handledFocus.current === focusRequest || !viewport.x || !viewport.y) return;
    const branch = byId.get(focusRequest.id);
    if (branch) { handledFocus.current = focusRequest; focusBranch(branch); }
  });
  function zoom(factor: number, anchor = middle) {
    setCamera(current => {
      const before = { center: current?.center ?? fitCenter,
        scale: Math.max(current?.scale ?? fitScale, fitScale * .5) };
      const next = zoomCamera(before, factor, anchor, middle, fitScale);
      if (next.scale <= before.scale) return next;
      const nextSpacing = spacingScale(next.scale, fitScale);
      const beforeSpacing = spacingScale(before.scale, fitScale);
      const points = branches.length ? branches.map(branch => branch.point) : [zero];
      const insetX = Math.min(64, middle.x / 2);
      const insetY = Math.min(32, middle.y / 2);
      if (points.some(point =>
        Math.abs(point.x - next.center.x) * nextSpacing <= middle.x - insetX &&
        Math.abs(point.y - next.center.y) * nextSpacing <= middle.y - insetY)) return next;
      const target = { x: before.center.x + (anchor.x - middle.x) / beforeSpacing,
        y: before.center.y + (anchor.y - middle.y) / beforeSpacing };
      const nearest = points.reduce((best, point) =>
        Math.hypot(point.x - target.x, point.y - target.y) <
          Math.hypot(best.x - target.x, best.y - target.y) ? point : best);
      // Move only as far as necessary to bring that node back inside the viewport.
      const limitX = (middle.x - insetX) / nextSpacing;
      const limitY = (middle.y - insetY) / nextSpacing;
      return { scale: next.scale, center: {
        x: Math.max(nearest.x - limitX, Math.min(nearest.x + limitX, next.center.x)),
        y: Math.max(nearest.y - limitY, Math.min(nearest.y + limitY, next.center.y)),
      } };
    });
  }
  useLayoutEffect(() => {
    const element = svg.current!;
    function onWheel(event: WheelEvent) {
      const rect = element.getBoundingClientRect();
      if (!rect.width || !rect.height || !event.deltaY) return;
      event.preventDefault();
      const anchor = { x: (event.clientX - rect.left) * viewport.x / rect.width,
        y: (event.clientY - rect.top) * viewport.y / rect.height };
      // D3's wheel normalization for pixel, line, and page deltas.
      const amount = -event.deltaY * (event.deltaMode === 1 ? .05 : event.deltaMode === 2 ? 1 : .002);
      zoom(2 ** (amount * (event.ctrlKey ? 10 : 1)), anchor);
    }
    element.addEventListener('wheel', onWheel, { passive: false });
    return () => element.removeEventListener('wheel', onWheel);
  });

  const visible = branches.flatMap(branch => {
    const point = position(branch.point);
    const hasChildren = branch.children.length > 0;
    const radius = Math.max((25 + 4 * (branch.node.difficulty ?? 3)) * Math.min(scale, Math.max(.85, spacing)), hasChildren ? 3.5 : 2);
    const hx = hasChildren ? radius * 1.5 : radius;
    const hy = hasChildren ? radius * .72 : radius;
    if (point.x + hx < 0 || point.x - hx > viewport.x || point.y + hy < 0 || point.y - hy > viewport.y) return [];
    return [{ branch, point, hasChildren, radius, hx, hy }];
  });
  const labelSize = Math.max(1, (scale / 3) ** .4);
  const nodeLabels = new Map<string, { lines: string[]; bounds: Bounds }>();
  if (!overview) {
    const occupied = [labelBounds(root, rootWidth + 6, rootHeight + 6)];
    const shapes = visible.map(({ branch, point, hx, hy }) => ({ id: branch.node.id, box: labelBounds(point, hx * 2, hy * 2) }));
    for (const { branch, point, hx } of [...visible].sort((a, b) => a.branch.depth - b.branch.depth)) {
      const { lines, width } = labelText(textContext, branch.node.title, 94, 3);
      const cardWidth = Math.max((width + 16) * labelSize, Math.min(hx * 2, 64 * labelSize));
      const cardHeight = (lines.length * labelLineHeight + 10) * labelSize;
      const box = labelBounds(point, cardWidth + 6, cardHeight + 6);
      if (box.left < 0 || box.top < 0 || box.right > viewport.x || box.bottom > viewport.y ||
          occupied.some(other => overlaps(box, other)) ||
          shapes.some(other => other.id !== branch.node.id && overlaps(box, other.box))) continue;
      nodeLabels.set(branch.node.id, { lines, bounds: labelBounds(point, cardWidth, cardHeight) });
      occupied.push(box);
    }
  }
  return <div className="graph-viewport">
    <svg ref={svg} className={'graph' + (overview ? ' graph-overview' : '')} viewBox={'0 0 ' + viewport.x + ' ' + viewport.y} aria-label={'知识图谱，' + nodes.length + ' 个节点'}
      onDoubleClick={event => { if (!(event.target as Element).closest('[data-node]')) zoom(zoomStep, local(event)); }}
      onPointerDown={event => {
        if (event.button !== 0 || (event.target as Element).closest('[data-node]')) return;
        event.currentTarget.setPointerCapture(event.pointerId); drag.current = { id: event.pointerId, point: local(event) };
      }}
      onPointerMove={event => {
        if (!drag.current || drag.current.id !== event.pointerId) return;
        const point = local(event); const previous = drag.current.point; drag.current.point = point;
        setCamera(current => ({ center: { x: (current?.center.x ?? fitCenter.x) - (point.x - previous.x) / spacing, y: (current?.center.y ?? fitCenter.y) - (point.y - previous.y) / spacing }, scale }));
      }} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}>
      <g aria-hidden="true">
        {branches.map(branch => { const a = position(branch.parent); const b = position(branch.point); return <path key={branch.node.id} className="knowledge-edge" d={'M' + a.x + ',' + a.y + ' Q' + (a.x + b.x) / 2 + ',' + a.y + ' ' + b.x + ',' + b.y} />; })}
        {edges.map(edge => { const a = byId.get(edge.source_node_id); const b = byId.get(edge.target_node_id); if (!a || !b) return null; const p = position(a.point); const q = position(b.point); return <line key={edge.id} className="knowledge-relation" x1={p.x} y1={p.y} x2={q.x} y2={q.y} />; })}
        {route?.node_ids.slice(1).map((id, i) => { const a = byId.get(route.node_ids[i]); const b = byId.get(id); if (!a || !b) return null; const p = position(a.point); const q = position(b.point); return <line key={i} className="route-edge" stroke={route.color} x1={p.x} y1={p.y} x2={q.x} y2={q.y} />; })}
      </g>
      {visible.map(({ branch, point, hasChildren, radius, hx, hy }) => {
        const label = nodeLabels.get(branch.node.id);
        return <g key={branch.node.id} data-node={branch.node.id} className="mindmap-node" role="button" tabIndex={0} aria-label={branch.node.title} data-selected={chosen === branch.node.id}
          style={{ fill: 'color-mix(in srgb, var(--accent) ' + (12 + branch.node.mastery * 48) + '%, var(--page))' }}
          onClick={event => { window.clearTimeout(clickTimer.current); if (event.detail === 0) select(branch.node); else if (event.detail === 1) clickTimer.current = window.setTimeout(() => select(branch.node), 250); }}
          onDoubleClick={event => { event.stopPropagation(); window.clearTimeout(clickTimer.current); focusBranch(branch); }}
          onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); select(branch.node); } }}>
          {label ? <rect className="graph-node-shape" x={label.bounds.left} y={label.bounds.top}
            width={label.bounds.right - label.bounds.left} height={label.bounds.bottom - label.bounds.top} rx={8} />
            : hasChildren ? <rect className="graph-node-shape" x={point.x - hx} y={point.y - hy} width={2 * hx} height={2 * hy} rx={Math.min(14 * scale, hy)} />
            : <circle className="graph-node-shape" cx={point.x} cy={point.y} r={radius} />}
          {label && <Text center={point} lines={label.lines} className="graph-node-text" size={labelSize} />}
        </g>;
      })}
      <g className="graph-root" role="img" aria-label={title}>
        <rect className="graph-center" x={root.x - rootWidth / 2} y={root.y - rootHeight / 2}
          width={rootWidth} height={rootHeight} rx={8} />
        <Text center={root} lines={rootLabel.lines} className="graph-root-text" />
      </g>
    </svg>
    <div className="graph-controls" role="group" aria-label="图谱缩放">
      <button onClick={() => setCamera(null)}>适应画布</button>
      <button aria-label="缩小图谱" disabled={scale <= fitScale * .5} onClick={() => zoom(1 / zoomStep)}>−</button>
      <button aria-label="放大图谱" disabled={scale >= maxScale} onClick={() => zoom(zoomStep)}>+</button>
    </div>
  </div>;
}
