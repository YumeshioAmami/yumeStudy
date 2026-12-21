import { useId } from 'react';
import './drawing.css';

export const drawingType = 'application/vnd.yumestudy.drawing+json';

type Tone = 'neutral' | 'blue' | 'green' | 'orange' | 'purple' | 'red';
type Element = { tone: Tone } & (
  { kind: 'text'; x: number; y: number; text: string; size: number; align: 'start' | 'middle' | 'end' } |
  { kind: 'rect' | 'ellipse'; x: number; y: number; width: number; height: number; filled: boolean } |
  { kind: 'polyline'; points: [number, number][]; arrow: boolean; closed: boolean; dashed: boolean }
);

export type DrawingData = { title: string; width: number; height: number; elements: Element[] };

export function DrawingFigure({ data }: { data: DrawingData }) {
  const markerId = useId();
  return <figure className="study-drawing">
    <figcaption>{data.title}</figcaption>
    <svg viewBox={`0 0 ${data.width} ${data.height}`} role="img" aria-label={data.title}>
      <defs>{(['neutral', 'blue', 'green', 'orange', 'purple', 'red'] as const).map(tone =>
        <marker key={tone} id={markerId + tone} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
          <path data-tone={tone} d="M1 1L9 5 1 9" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </marker>)}</defs>
      {data.elements.map((element, i) => {
        const { kind, tone } = element;
        if (kind === 'text') return <text key={i} x={element.x} y={element.y} data-tone={tone} fontSize={element.size}
          textAnchor={element.align} xmlSpace="preserve">{element.text.split('\n').map((line, j) =>
            <tspan key={j} x={element.x} dy={j ? element.size * 1.2 : 0}>{line}</tspan>)}</text>;
        if (kind === 'polyline') {
          const points = element.points.map(([x, y]) => [x, y].join(',')).join(' ');
          return element.closed
            ? <polygon key={i} data-tone={tone} points={points} data-dashed={element.dashed || undefined} />
            : <polyline key={i} data-tone={tone} points={points} data-dashed={element.dashed || undefined}
                markerEnd={element.arrow ? `url(#${markerId + tone})` : undefined} />;
        }
        return kind === 'rect'
          ? <rect key={i} data-tone={tone} x={element.x} y={element.y} width={element.width} height={element.height}
              rx={8} data-filled={element.filled || undefined} />
          : <ellipse key={i} data-tone={tone} cx={element.x + element.width / 2} cy={element.y + element.height / 2}
              rx={element.width / 2} ry={element.height / 2} data-filled={element.filled || undefined} />;
      })}
    </svg>
  </figure>;
}
