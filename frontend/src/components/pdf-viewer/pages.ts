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

/** The width of the pages, and the space above the first. */
interface Size {
  width: number;
  above: number;
}

function reserve(
  root: HTMLElement,
  sources: PageSource[],
  {width, above}: Size,
) {
  let top = above;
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
  size: Size,
  fail: () => void,
): Layout {
  const {width, above} = size;
  const root = document.createElement('div');
  const pages = reserve(root, sources, size);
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
  // Above the first page is the space above it, which keeps its size in a zoom.
  function span(index: number, offset: number) {
    return index === 0 && offset < 0 ? above : (pages[index]?.height ?? 0);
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
    const distance = page ? scrollTop - page.top : 0;
    return {index, offset: page ? distance / span(index, distance) : 0};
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
    const index = clamp(at.index);
    const page = pages[index];
    return page ? page.top + at.offset * span(index, at.offset) : 0;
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
