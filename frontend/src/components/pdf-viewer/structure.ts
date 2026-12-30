// Places tagged text in its PDF reading order without adding keyboard stops.
export function connectText(page: HTMLElement): void {
  const text = page.querySelector('.textLayer');
  text?.removeAttribute('tabindex');
  const tree = page.querySelector('.structTree');
  if (!text || !tree) {
    return;
  }
  // Some browsers expose empty headings when the canvas uses aria-owns across layers.
  const content = new Map(
    Array.from(text.querySelectorAll('.markedContent[id]'), (node) => [
      node.id,
      node,
    ]),
  );
  tree.classList.add('markedContent');
  for (const node of tree.querySelectorAll('span')) {
    node.classList.add('markedContent');
    const id = node.getAttribute('aria-owns');
    if (id === null) {
      continue;
    }
    node.removeAttribute('aria-owns');
    const target = content.get(id);
    if (target) {
      node.append(target);
      content.delete(id);
    }
  }
  text.prepend(tree);
}
