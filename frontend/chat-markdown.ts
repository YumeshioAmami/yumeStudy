import type { Root } from 'hast';

export function imageParagraph(node?: Root['children'][number]) {
  if (node?.type !== 'element' || node.tagName !== 'p' || node.children.length !== 1) return;
  const image = node.children[0];
  if (image.type === 'element' && image.tagName === 'img' && typeof image.properties.src === 'string') {
    return image.properties.src;
  }
}

export function restoreTableRows(markdown: string) {
  let fence: string | undefined;
  return markdown.split('\n').map(line => {
    const marker = line.match(/^\s*(\x60{3,}|~{3,})/)?.[1];
    if (marker) {
      if (!fence) fence = marker;
      else if (marker[0] === fence[0] && marker.length >= fence.length) fence = undefined;
      return line;
    }
    if (fence || !line.startsWith('|') || !line.trimEnd().endsWith('|')) return line;
    const rows = line.trim().slice(1, -1).split(/(?<!\\)\|\s*\|/u);
    if (rows.length < 3) return line;
    const cells = (row: string) => row.split(/(?<!\\)\|/u);
    const columns = cells(rows[0]).length;
    if (columns < 2 || !cells(rows[1]).every(cell => /^\s*:?-{3,}:?\s*$/u.test(cell)) ||
        rows.some(row => cells(row).length !== columns)) return line;
    return rows.map(row => '|' + row + '|').join('\n');
  }).join('\n');
}


export function chatMarkdown(markdown: string) {
  // Leave code examples alone, and normalize LaTeX delimiters before Markdown consumes the backslashes.
  const protectedCode = /(^[ \t]{0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:^[ \t]{0,3}\2[ \t]*(?=\n|$)|(?![\s\S])))|(`+)[^\n]*?\3(?!`)/gm;
  const delimiters = /(?<!\\)(?:\\\[([\s\S]+?)(?<!\\)\\\]|\\\(([^\n]+?)(?<!\\)\\\)|\$\$([^$\n]+)\$\$)/gu;
  return restoreTableRows(markdown).replace(
    new RegExp(protectedCode.source + '|' + delimiters.source, 'gmu'),
    (match, fence, marker, ticks, display, inline, dollars) => {
      if (fence || ticks) return match;
      if (inline !== undefined) return '$' + inline.trim() + '$';
      return '\n\n$$\n' + (display ?? dollars).trim() + '\n$$\n\n';
    },
  );
}
