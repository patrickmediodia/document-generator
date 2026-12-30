// Reserves space in reading order but draws only the visible pages and their neighbors.
import type {openPdf} from './adapter';

type Sources = Awaited<ReturnType<typeof openPdf>>;

export function layout(sources: Sources, width: number, fail: () => void) {
  const root = document.createElement('div');
  let top = 0;
  const pages = sources.map((source) => {
    const element = document.createElement('div');
    element.className = 'pdfViewer removePageBorders';
    const height = Math.ceil(width * source.ratio) + 10;
    element.style.height = `${height}px`;
    element.style.width = `${width}px`;
    element.style.marginInline = 'auto';
    root.append(element);
    const page = {element, source, top, height};
    top += height;
    return page;
  });
  const active = new Map<number, AbortController>();
  function clear(index: number) {
    active.get(index)?.abort();
    active.delete(index);
    pages[index]?.element.replaceChildren();
  }
  function dispose() {
    for (const index of active.keys()) clear(index);
  }
  function position(scrollTop: number) {
    const index = Math.max(
      0,
      pages.filter((page) => page.top <= scrollTop).length - 1,
    );
    const page = pages[index];
    return {index, offset: page ? (scrollTop - page.top) / page.height : 0};
  }
  function render(index: number, ready: () => void) {
    const page = pages[index];
    if (!page || active.has(index)) return;
    const controller = new AbortController();
    active.set(index, controller);
    const {signal} = controller;
    void page.source
      .draw(page.element, width, signal)
      .then(() => {
        if (!signal.aborted) ready();
      })
      .catch(() => {
        if (!signal.aborted) fail();
      });
  }
  function show(scrollTop: number, height: number) {
    const first = position(scrollTop).index;
    const last = position(scrollTop + height).index;
    for (const index of active.keys()) {
      if (index < first - 1 || index > last + 1) clear(index);
    }
    for (let index = first - 1; index <= last + 1; index++) {
      render(index, () => {});
    }
    return `Page ${first + 1} of ${pages.length}`;
  }
  return {root, pages, show, position, render, dispose, clear, width};
}
