// Promotes a replacement only when the page under the reader is ready.
import type {openPdf} from './adapter';
import {layout} from './pages';

export function createReader(host: HTMLElement, label: (text: string) => void) {
  let zoom = 1;
  let resizeActive: (() => void) | undefined;
  function width() {
    return Math.max(1, Math.floor(host.clientWidth * zoom));
  }
  function resize() {
    resizeActive?.();
    scroll();
  }
  function magnify(factor: number) {
    zoom = factor === 0 ? 1 : Math.max(0.5, Math.min(4, zoom * factor));
    resize();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(host);
  let current: ReturnType<typeof layout> | undefined;
  let release: (() => void) | undefined;
  let follow: (() => void) | undefined;
  function scroll() {
    if (current) label(current.show(host.scrollTop, host.clientHeight));
    follow?.();
  }
  host.addEventListener('scroll', scroll);
  function dispose() {
    observer.disconnect();
    host.removeEventListener('scroll', scroll);
    release?.();
  }
  function load(
    source: Promise<typeof openPdf>,
    bytes: Uint8Array,
    notify: {ready: () => void; failure: () => void},
  ) {
    const controller = new AbortController();
    const {signal} = controller;
    let staged: ReturnType<typeof layout> | undefined;
    let target = -1;
    function stop() {
      staged?.dispose();
      controller.abort();
    }
    function fail() {
      if (signal.aborted) return;
      if (release === stop) {
        host.replaceChildren();
        current = undefined;
        resizeActive = undefined;
        label('');
      } else {
        follow = undefined;
      }
      stop();
      notify.failure();
    }
    function track(view: ReturnType<typeof layout>) {
      const position = current?.position(host.scrollTop) ?? {
        index: 0,
        offset: 0,
      };
      const index = Math.min(position.index, view.pages.length - 1);
      if (target === index) return;
      view.clear(target);
      target = index;
      view.render(index, () => {
        if (signal.aborted) return;
        const at = current?.position(host.scrollTop);
        const page = view.pages[index];
        if (
          !page ||
          Math.min(at?.index ?? 0, view.pages.length - 1) !== index
        ) {
          track(view);
          return;
        }
        follow = undefined;
        release?.();
        release = stop;
        current = view;
        resizeActive = () => {
          if (staged?.width !== width()) rebuild();
        };
        host.replaceChildren(view.root);
        host.scrollTop = page.top + (at?.offset ?? 0) * page.height;
        scroll();
        notify.ready();
      });
    }
    let rebuild: () => void;
    async function start() {
      const open = await source;
      signal.throwIfAborted();
      const pages = await open(bytes.slice(), signal, fail);
      signal.throwIfAborted();
      if (pages.length === 0) throw new Error('No pages');
      rebuild = () => {
        staged?.dispose();
        target = -1;
        const view = layout(pages, width(), fail);
        staged = view;
        if (release === stop) {
          const at = current?.position(host.scrollTop);
          current = view;
          host.replaceChildren(view.root);
          const page = view.pages[at?.index ?? 0];
          if (page) host.scrollTop = page.top + (at?.offset ?? 0) * page.height;
        } else {
          follow = () => {
            if (view.width !== width()) {
              rebuild();
            } else {
              track(view);
            }
          };
          follow();
        }
      };
      rebuild();
    }
    void start().catch(fail);
    return () => {
      if (release !== stop) {
        follow = undefined;
        stop();
      }
    };
  }
  return {dispose, load, magnify};
}
