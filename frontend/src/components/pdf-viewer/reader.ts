// Keeps the last readable PDF until the replacement has drawn the current page and text.
import type {openPdf, PageSource} from './adapter';
import {layout} from './pages';
import type {Layout} from './pages';
import {whileActive} from './wait';

interface Callbacks {
  ready: () => void;
  failure: () => void;
}

interface Attempt {
  controller: AbortController;
  callbacks: Callbacks;
  pages: PageSource[];
  view?: Layout;
  target: number;
}

function discard(attempt: Attempt | undefined) {
  attempt?.view?.dispose();
  attempt?.controller.abort();
}

function pixels(length: string) {
  return Number(length.replace('px', ''));
}

export class Reader {
  private readonly host: HTMLElement;
  private readonly label: (text: string) => void;
  private readonly observer: ResizeObserver;
  private current: Attempt | undefined;
  private pending: Attempt | undefined;
  private zoom = 1;
  private above = 0;

  constructor(host: HTMLElement, label: (text: string) => void) {
    this.host = host;
    this.label = label;
    this.observer = new ResizeObserver(this.refresh);
    this.observer.observe(host);
    host.addEventListener('scroll', this.refresh);
  }

  dispose(): void {
    this.observer.disconnect();
    this.host.removeEventListener('scroll', this.refresh);
    discard(this.pending);
    discard(this.current);
  }

  load(
    source: Promise<typeof openPdf>,
    bytes: Uint8Array,
    callbacks: Callbacks,
  ): () => void {
    const next: Attempt = {
      controller: new AbortController(),
      callbacks,
      pages: [],
      target: -1,
    };
    discard(this.pending);
    this.pending = next;
    void this.prepare(next, source, bytes).catch(() => this.fail(next));
    return () => {
      if (this.pending === next) {
        this.pending = undefined;
        discard(next);
      }
    };
  }

  magnify(factor: number): void {
    this.zoom =
      factor === 0 ? 1 : Math.max(0.5, Math.min(4, this.zoom * factor));
    this.refresh();
  }

  private async prepare(
    next: Attempt,
    source: Promise<typeof openPdf>,
    bytes: Uint8Array,
  ) {
    const {signal} = next.controller;
    const open = await whileActive(source, signal);
    signal.throwIfAborted();
    const opening = open(bytes.slice(), signal, () => this.fail(next));
    const pages = await whileActive(opening, signal);
    next.controller.signal.throwIfAborted();
    if (pages.length === 0) {
      throw new Error('No pages');
    }
    next.pages = pages;
    this.refresh();
  }

  private fail(attempt: Attempt) {
    if (attempt.controller.signal.aborted) {
      return;
    }
    if (this.current === attempt) {
      this.current = undefined;
      this.host.replaceChildren();
      this.label('');
    } else {
      this.pending = undefined;
    }
    discard(attempt);
    if (!this.pending) {
      attempt.callbacks.failure();
    }
  }

  private position() {
    const {scrollTop, clientHeight} = this.host;
    // The space above the first page does not zoom, but a narrow window has
    // less of it, so the part scrolled past is kept as a share of it.
    const share = Math.min(scrollTop / Math.max(this.above, 1), 1);
    const found = this.current?.view?.position(
      scrollTop - share * this.above,
      clientHeight,
    );
    return {...(found ?? {index: 0, offset: 0}), share};
  }

  private size(attempt: Attempt) {
    const {paddingLeft, paddingRight, paddingTop} = getComputedStyle(this.host);
    const space =
      this.host.clientWidth - pixels(paddingLeft) - pixels(paddingRight);
    const width = Math.max(1, Math.floor(space * this.zoom));
    if (attempt.view?.width !== width) {
      attempt.view?.dispose();
      attempt.target = -1;
      this.above = pixels(paddingTop);
      attempt.view = layout(attempt.pages, width, () => this.fail(attempt));
      attempt.view.root.toggleAttribute('data-wide', width > space);
    }
    return attempt.view;
  }

  private display(view: Layout, at: ReturnType<Reader['position']>) {
    this.host.replaceChildren(view.root);
    this.host.scrollTop = view.top(at) + at.share * this.above;
  }

  private follow(next: Attempt) {
    const view = this.size(next);
    const index = view.clamp(this.position().index);
    if (next.target === index) {
      return;
    }
    view.clear(next.target);
    next.target = index;
    view.render(index, () => {
      const position = this.position();
      if (view.clamp(position.index) !== index) {
        this.follow(next);
        return;
      }
      discard(this.current);
      this.current = next;
      this.pending = undefined;
      this.display(view, position);
      this.refresh();
      next.callbacks.ready();
    });
  }

  private readonly refresh = () => {
    if (this.current) {
      const position = this.position();
      const previous = this.current.view;
      const view = this.size(this.current);
      if (previous !== view) {
        this.display(view, position);
      }
      const top = this.host.scrollTop - this.above;
      this.label(view.show(top, this.host.clientHeight));
    }
    if (this.pending && this.pending.pages.length > 0) {
      this.follow(this.pending);
    }
  };
}
