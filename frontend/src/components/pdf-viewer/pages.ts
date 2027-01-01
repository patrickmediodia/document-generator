// Reserves space in reading order but draws only the visible pages and their neighbors.
import type {PageSource} from './adapter';
import {whileActive} from './wait';

interface Position {
  index: number;
  offset: number;
}

export interface Layout {
  root: HTMLDivElement;
  width: number;
  position: (top: number, height: number) => Position;
  top: (position: Position) => number;
  clamp: (index: number) => number;
  show: (top: number, height: number) => string;
  render: (index: number, ready?: () => void) => void;
  dispose: () => void;
  clear: (index: number) => void;
}

function reserve(root: HTMLElement, sources: PageSource[], width: number) {
  let top = 0;
  return sources.map((source) => {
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
}

export function layout(
  sources: PageSource[],
  width: number,
  fail: () => void,
): Layout {
  const root = document.createElement('div');
  const pages = reserve(root, sources, width);
  const active = new Map<number, AbortController>();
  function clear(index: number) {
    active.get(index)?.abort();
    active.delete(index);
    pages[index]?.element.replaceChildren();
  }
  function dispose() {
    for (const index of active.keys()) {
      clear(index);
    }
  }
  function position(scrollTop: number, height = 0) {
    let index = 0;
    let largest = Number.NEGATIVE_INFINITY;
    for (const [i, candidate] of pages.entries()) {
      if (candidate.top > scrollTop + height) {
        break;
      }
      const visible =
        Math.min(candidate.top + candidate.height, scrollTop + height) -
        Math.max(candidate.top, scrollTop);
      if (visible > largest) {
        index = i;
        largest = visible;
      }
    }
    const page = pages[index];
    return {index, offset: page ? (scrollTop - page.top) / page.height : 0};
  }
  function render(index: number, ready?: () => void) {
    const page = pages[index];
    if (!page || active.has(index)) {
      return;
    }
    const controller = new AbortController();
    active.set(index, controller);
    const {signal} = controller;
    const drawing = page.source.draw(page.element, width, signal);
    void whileActive(drawing, signal)
      .then(() => {
        if (!signal.aborted) {
          ready?.();
        }
      })
      .catch(() => {
        if (!signal.aborted) {
          fail();
        }
      });
  }
  function show(scrollTop: number, height: number) {
    const first = position(scrollTop).index;
    const last = position(scrollTop + height).index;
    for (const index of active.keys()) {
      if (index < first - 1 || index > last + 1) {
        clear(index);
      }
    }
    for (let index = first - 1; index <= last + 1; index++) {
      render(index);
    }
    return `Page ${position(scrollTop, height).index + 1} of ${pages.length}`;
  }
  function clamp(index: number) {
    return Math.min(index, pages.length - 1);
  }
  function topFor(at: Position) {
    const page = pages[clamp(at.index)];
    return page ? page.top + at.offset * page.height : 0;
  }
  return {
    root,
    top: topFor,
    clamp,
    show,
    position,
    render,
    dispose,
    clear,
    width,
  };
}
