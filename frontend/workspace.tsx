import { useRef, useState } from 'react';
import type { ReactNode } from 'react';

export const panelNames = ['对话', '图谱', '笔记', '知识库'] as const;
export type PanelName = typeof panelNames[number];

type Drag = { pointerId: number; axis: 'column' | 'row' };
type PanelDrag = { name: PanelName; x: number; y: number; moved: boolean };
type DragVisual = PanelDrag & { target?: PanelName; phase: 'drag' | 'drop' };

type Props = {
  visible: PanelName[];
  onChange: (panels: PanelName[]) => void;
  children: Record<PanelName, ReactNode>;
  splits: { column: number; row: number };
  onResize: (axis: 'column' | 'row', value: number) => void;
};

export function WorkspacePanels({ visible, onChange, children, splits, onResize }: Props) {
  const grid = useRef<HTMLDivElement>(null);
  const drag = useRef<Drag | undefined>(undefined);
  const draggedPanel = useRef<PanelDrag | undefined>(undefined);
  const [dragVisual, setDragVisual] = useState<DragVisual>();
  const { column, row } = splits;
  const count = visible.length;
  const ordered = visible;

  function hide(name: PanelName) {
    if (count > 1) onChange(visible.filter(item => item !== name));
  }

  function movePanel(target: PanelName) {
    const source = draggedPanel.current?.name;
    draggedPanel.current = undefined;
    if (!source || source === target) return false;
    const next = [...visible];
    const sourceIndex = next.indexOf(source);
    const targetIndex = next.indexOf(target);
    if (sourceIndex < 0 || targetIndex < 0) return false;
    next.splice(sourceIndex, 1);
    next.splice(targetIndex, 0, source);
    onChange(next);
    return true;
  }

  function divider(axis: 'column' | 'row') {
    const value = axis === 'column' ? column : row;
    const setValue = (next: number) => onResize(axis, next);
    const clamp = (next: number) => Math.max(25, Math.min(75, next));
    return <div className={'pane-divider ' + axis} role="separator" tabIndex={0}
      aria-label={axis === 'column' ? '调整面板宽度' : '调整面板高度'}
      aria-orientation={axis === 'column' ? 'vertical' : 'horizontal'}
      aria-valuemin={25} aria-valuemax={75} aria-valuenow={value}
      style={axis === 'column'
        ? { gridColumn: 2, gridRow: '1 / -1' }
        : { gridColumn: count === 3 ? 3 : '1 / -1', gridRow: 2 }}
      onPointerDown={event => {
        if (event.button !== 0) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        drag.current = { pointerId: event.pointerId, axis };
      }}
      onPointerUp={event => {
        if (drag.current?.pointerId !== event.pointerId) return;
        drag.current = undefined;
        if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId);
      }}
      onPointerCancel={event => {
        if (drag.current?.pointerId === event.pointerId) drag.current = undefined;
      }}
      onLostPointerCapture={event => {
        if (drag.current?.pointerId === event.pointerId) drag.current = undefined;
      }}
      onKeyDown={event => {
        const back = axis === 'column' ? 'ArrowLeft' : 'ArrowUp';
        const forward = axis === 'column' ? 'ArrowRight' : 'ArrowDown';
        if (event.key !== back && event.key !== forward) return;
        event.preventDefault();
        setValue(clamp(value + (event.key === back ? -5 : 5)));
      }} />;
  }

  return <>
    <nav className="workspace-toolbar" aria-label="显示面板">
      {panelNames.map(name => <button key={name} aria-pressed={visible.includes(name)}
        aria-controls={'workspace-' + name} onClick={() => {
          if (visible.includes(name)) hide(name);
          else onChange([...visible, name]);
        }}>{name}</button>)}
      <button className="show-all" onClick={() => onChange([...panelNames])}>全部显示</button>
    </nav>
    <div ref={grid} className="workspace-grid"
      onMouseMove={event => {
        if (draggedPanel.current) {
          const panelDrag = draggedPanel.current;
          if (Math.hypot(event.clientX - panelDrag.x, event.clientY - panelDrag.y) > 6) {
            panelDrag.moved = true;
            const target = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLElement>('.workspace-pane')?.id.replace('workspace-', '') as PanelName | undefined;
            setDragVisual({ ...panelDrag, x: event.clientX, y: event.clientY, target, phase: 'drag' });
          }
        }
      }}
      onMouseUp={event => {
        const panelDrag = draggedPanel.current;
        if (!panelDrag) return;
        if (panelDrag.moved) {
          const target = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLElement>('.workspace-pane')?.id.replace('workspace-', '') as PanelName | undefined;
          if (target && movePanel(target)) {
            setDragVisual({ ...panelDrag, x: event.clientX, y: event.clientY, target, phase: 'drop' });
            window.setTimeout(() => setDragVisual(undefined), 260);
          } else setDragVisual(undefined);
        }
        draggedPanel.current = undefined;
      }}
      onPointerMove={event => {
        if (drag.current?.pointerId === event.pointerId && grid.current) {
          const bounds = grid.current.getBoundingClientRect();
          const fraction = drag.current.axis === 'column'
            ? (event.clientX - bounds.left) / bounds.width
            : (event.clientY - bounds.top) / bounds.height;
          onResize(drag.current.axis, Math.max(25, Math.min(75, fraction * 100)));
        }
      }}
      onPointerCancel={() => { drag.current = undefined; draggedPanel.current = undefined; setDragVisual(undefined); }}
      style={{
      gridTemplateColumns: count > 1 ? `minmax(0, ${column}fr) 6px minmax(0, ${100 - column}fr)` : 'minmax(0, 1fr)',
      gridTemplateRows: count > 2 ? `minmax(0, ${row}fr) 6px minmax(0, ${100 - row}fr)` : 'minmax(0, 1fr)',
    }}>
      {panelNames.map(name => {
        const index = ordered.indexOf(name);
        const gridColumn = count === 1 ? 1 : count === 3 ? (index === 0 ? 1 : 3) : (index % 2 === 0 ? 1 : 3);
        const gridRow = count === 3 ? (index === 0 ? '1 / -1' : index === 1 ? 1 : 3) : (index < 2 ? 1 : 3);
        return <section key={name} id={'workspace-' + name} className={'workspace-pane' + (dragVisual?.name === name ? ' is-dragging' : '') + (dragVisual?.target === name ? (dragVisual.phase === 'drop' ? ' drop-complete' : ' drop-target') : '')} hidden={index === -1}
          aria-label={name + '面板'} style={{ gridColumn, gridRow }}>
          <header className="pane-heading">
            <h2 className={count > 1 ? 'pane-title-draggable' : undefined} onMouseDown={event => {
              if (count > 1 && event.button === 0) draggedPanel.current = {
                name, x: event.clientX, y: event.clientY, moved: false,
              };
            }} title={count > 1 ? '拖动到其他面板以交换位置' : '面板'}>{name}</h2><div>
            <button aria-label={'关闭' + name + '面板'} title="关闭面板" disabled={count === 1} onClick={() => hide(name)}>×</button>
          </div></header>
          <div className="pane-content">{children[name]}</div>
        </section>;
      })}
      {count > 1 && divider('column')}
      {count > 2 && divider('row')}
    </div>
    {dragVisual?.phase === 'drag' && <div className="panel-drag-preview" style={{ left: dragVisual.x + 14, top: dragVisual.y + 14 }} aria-hidden="true">{dragVisual.name}</div>}
  </>;
}
