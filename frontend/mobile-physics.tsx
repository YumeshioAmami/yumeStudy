import { createRoot } from 'react-dom/client';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import type { Root } from 'hast';
import 'katex/dist/katex.min.css';
import { imageParagraph, chatMarkdown } from './chat-markdown';
import { Kinematics, kinematicsType } from './kinematics';
import { PhysicsResult, type PhysicsData } from './physics';
import { Exam408Figure, exam408Type, type Exam408Data } from './exam-408';
import { DrawingFigure, drawingType, type DrawingData } from './drawing';

type Figure = { id: string; name: string; mime_type: string; data: unknown };
type Payload = { markdown: string; figures?: Figure[] };

function renderFigure(figure: Figure) {
  if (!figure.data) return <p className="missing-figure">{figure.name}</p>;
  if (figure.mime_type === drawingType) return <DrawingFigure data={figure.data as DrawingData} />;
  if (figure.mime_type === exam408Type) return <Exam408Figure data={figure.data as Exam408Data} />;
  return figure.mime_type === kinematicsType
    ? <Kinematics file={figure} inlineData={figure.data} />
    : <PhysicsResult data={figure.data as PhysicsData} />;
}

function placeFigures(byUrl: Map<string, Figure>) {
  return (tree: Root) => {
    const placed = new Set<string>();
    tree.children = tree.children.filter(node => {
      const url = imageParagraph(node);
      if (!url || !byUrl.has(url)) return true;
      if (placed.has(url)) return false;
      placed.add(url);
      return true;
    });
    for (const [url, figure] of byUrl) {
      if (!placed.has(url)) tree.children.push({
        type: 'element', tagName: 'p', properties: {}, children: [
          { type: 'element', tagName: 'img', properties: { src: url, alt: figure.name }, children: [] },
        ],
      });
    }
  };
}

const container = document.getElementById('figure')!;
const root = createRoot(container);
function renderMessage({ markdown, figures = [] }: Payload) {
  const byUrl = new Map(figures.map(figure => ['/api/v1/files/' + figure.id + '/content', figure]));
  root.render(
  <Markdown skipHtml remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[rehypeKatex, () => placeFigures(byUrl)]} components={{
    p({ node, children }) {
      const figure = byUrl.get(imageParagraph(node) ?? '');
      return figure ? renderFigure(figure) : <p>{children}</p>;
    },
    table({ children }) {
      return <div className="markdown-table" tabIndex={0} aria-label="表格"><table>{children}</table></div>;
    },
    img({ alt }) { return alt || null; },
    a({ children }) { return <span>{children}</span>; },
  }}>{chatMarkdown(markdown)}</Markdown>,
);
}
Object.assign(window, { renderStudyMessage: renderMessage });
renderMessage(JSON.parse(document.getElementById('physics-data')!.textContent!));
new ResizeObserver(() => {
  document.title = String(Math.ceil(container.getBoundingClientRect().height));
}).observe(container);
