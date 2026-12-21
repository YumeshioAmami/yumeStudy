import { useMemo, useRef, useState } from 'react';
import type { KeyboardEvent, PointerEvent } from 'react';

type Point3D = [number, number, number];
type Path3D = { label: string; points: Point3D[]; arrow: boolean };
type Face3D = { label: string; points: Point3D[]; translucent: boolean };
export type SpatialFigure = { paths: Path3D[]; faces: Face3D[]; points: [string, Point3D][] };

type Orientation = { azimuth: number; elevation: number };
const initialView = { azimuth: .55, elevation: .46 };
const viewpoints = [
  ['正视', { azimuth: 0, elevation: 0 }],
  ['侧视', { azimuth: Math.PI / 2, elevation: 0 }],
  ['俯视', { azimuth: 0, elevation: Math.PI / 2 }],
  ['复位', initialView],
] as const;
const palette = ['#2286c3', '#bf612c', '#168e77', '#9467bc', '#b85678', '#958122'];
const solidPalette = ['#639fc2', '#65a6a0', '#7393b4', '#a98abc'];
const axes = [['x', [1, 0, 0]], ['y', [0, 1, 0]], ['z', [0, 0, 1]]] as const;

function camera({ azimuth, elevation }: Orientation) {
  const c = Math.cos(azimuth), s = Math.sin(azimuth);
  const h = Math.cos(elevation), v = Math.sin(elevation);
  return ([x, y, z]: readonly [number, number, number]): Point3D => {
    const depth = s * x - c * y;
    return [c * x + s * y, v * depth - h * z, h * depth + v * z];
  };
}

function frame(figure: SpatialFigure) {
  const points = [...figure.paths.flatMap(path => path.points), ...figure.faces.flatMap(face => face.points),
    ...figure.points.map(([, point]) => point)];
  const center = ([0, 1, 2] as const).map(axis => {
    const coordinates = points.map(point => point[axis]);
    return (Math.min(...coordinates) + Math.max(...coordinates)) / 2;
  });
  const radius = Math.max(...points.map(([x, y, z]) => Math.hypot(x - center[0], y - center[1], z - center[2])));
  return { center, radius: radius || 1 };
}

const svgPoints = (points: Point3D[]) => points.map(([x, y]) => x + ',' + y).join(' ');
const clampElevation = (value: number) => Math.min(Math.PI / 2, Math.max(-Math.PI / 2, value));

export function MathSpatialView({ figure }: { figure: SpatialFigure }) {
  const [view, setView] = useState<Orientation>(initialView);
  const pointer = useRef<{ id: number; x: number; y: number } | null>(null);
  const { center, radius } = useMemo(() => frame(figure), [figure]);
  const rotate = camera(view);
  const project = ([x, y, z]: Point3D): Point3D => {
    const [u, v, depth] = rotate([(x - center[0]) / radius, (y - center[1]) / radius, (z - center[2]) / radius]);
    return [210 + u * 91, 112 + v * 91, depth];
  };
  const labels = [...new Set(figure.paths.map(path => path.label))];
  const faceLabels = [...new Set(figure.faces.map(face => face.label))];
  const color = (label: string) => palette[labels.indexOf(label) % palette.length];
  const solid = figure.faces.some(face => !face.translucent);
  const faces = figure.faces.map(face => {
    const points = face.points.map(project);
    const [a, b, c] = points;
    const normal = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    return { face, points, front: normal < 0,
      depth: points.reduce((sum, point) => sum + point[2], 0) / points.length };
  }).filter(({ face, front }) => face.translucent || front).sort((a, b) => a.depth - b.depth);

  function startDrag(event: PointerEvent<SVGSVGElement>) {
    if (pointer.current || event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    pointer.current = { id: event.pointerId, x: event.clientX, y: event.clientY };
  }
  function drag(event: PointerEvent<SVGSVGElement>) {
    const previous = pointer.current;
    if (previous?.id !== event.pointerId) return;
    turn((event.clientX - previous.x) * .012, (event.clientY - previous.y) * .012);
    pointer.current = { id: event.pointerId, x: event.clientX, y: event.clientY };
  }
  function endDrag(event: PointerEvent<SVGSVGElement>) {
    if (pointer.current?.id === event.pointerId) pointer.current = null;
  }
  function turn(azimuth: number, elevation: number) {
    setView(current => ({
      azimuth: (current.azimuth + azimuth) % (2 * Math.PI),
      elevation: clampElevation(current.elevation + elevation),
    }));
  }
  function keyRotate(event: KeyboardEvent<SVGSVGElement>) {
    switch (event.key) {
      case 'ArrowLeft': turn(-.15, 0); break;
      case 'ArrowRight': turn(.15, 0); break;
      case 'ArrowUp': turn(0, -.15); break;
      case 'ArrowDown': turn(0, .15); break;
      case 'Home': setView(initialView); break;
      default: return;
    }
    event.preventDefault();
  }

  return <div className="math-spatial">
    <svg className="math-spatial-canvas" viewBox="0 0 420 224" tabIndex={0}
      role="img" aria-label="可旋转的三维模型，使用方向键旋转"
      onPointerDown={startDrag} onPointerMove={drag} onPointerUp={endDrag} onPointerCancel={endDrag}
      onLostPointerCapture={endDrag} onKeyDown={keyRotate}>
      {faces.map(({ face, points }, i) => {
        const fill = face.translucent ? color(face.label) : solidPalette[faceLabels.indexOf(face.label) % solidPalette.length];
        return <polygon key={i} points={svgPoints(points)} fill={fill} stroke={fill}
          fillOpacity={face.translucent ? .17 : 1} strokeOpacity={face.translucent ? .25 : 1} strokeWidth=".65" />;
      })}
      {figure.paths.map((path, i) => {
        const points = path.points.map(project);
        const [bx, by] = points.at(-1)!;
        const [ax, ay] = points.at(-2)!;
        const length = Math.hypot(bx - ax, by - ay);
        const ux = length ? (bx - ax) / length : 0, uy = length ? (by - ay) / length : 0;
        const tip = Math.min(8, length * .4);
        return <g key={i} opacity={solid ? .75 : 1}>
          <title>{path.label}</title>
          <polyline points={svgPoints(points)} fill="none" stroke={color(path.label)}
            strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round" />
          {path.arrow && length > 1 && <polygon fill={color(path.label)}
            points={`${bx},${by} ${bx - tip * ux + tip * .45 * uy},${by - tip * uy - tip * .45 * ux} ${bx - tip * ux - tip * .45 * uy},${by - tip * uy + tip * .45 * ux}`} />}
        </g>;
      })}
      {figure.points.map(([label, point], i) => {
        const [x, y] = project(point);
        const offset = figure.points.slice(0, i).filter(([, other]) => {
          const [ox, oy] = project(other);
          return Math.hypot(ox - x, oy - y) < 16;
        }).length;
        return <g key={i} className="math-spatial-point">
          <circle cx={x} cy={y} r="3.5" />
          <text x={x} y={y - 8 - offset * 12} textAnchor="middle">{label}</text>
        </g>;
      })}
      <g className="math-spatial-axes" transform="translate(44 178)">
        {axes.map(([label, axis], index) => {
          const [x, y] = rotate(axis);
          if (Math.hypot(x, y) < 1e-6) return null;
          return <g key={label} fill={palette[index]} stroke={palette[index]}>
            <line x2={x * 21} y2={y * 21} />
            <text x={x * 28} y={y * 28} textAnchor="middle" dominantBaseline="central">{label}</text>
          </g>;
        })}
      </g>
    </svg>
    <div className="math-spatial-controls">
      <span>拖动旋转</span>
      <div className="physics-view-switch" aria-label="三维观察方向">
        {viewpoints.map(([label, orientation]) =>
          <button key={label} type="button" onClick={() => setView(orientation)}>{label}</button>)}
      </div>
    </div>
    <ul className="math-spatial-legend" aria-label="三维图例">
      {labels.map(label => <li key={label}><span style={{ background: color(label) }} />{label}</li>)}
    </ul>
  </div>;
}
