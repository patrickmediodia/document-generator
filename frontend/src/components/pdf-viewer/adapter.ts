// Renders PDF.js pages from private bytes without document actions or remote assets.
import {
  AnnotationMode,
  getDocument,
  PDFWorker,
  PixelsPerInch,
  VerbosityLevel,
} from 'pdfjs-dist';
import type {PDFPageProxy} from 'pdfjs-dist';
import {
  EventBus,
  PDFPageView,
  StructTreeLayerBuilder,
} from 'pdfjs-dist/web/pdf_viewer.mjs';
import workerUrl from 'pdfjs-dist/build/pdf.worker.mjs?url';
import stylesheetUrl from 'pdfjs-dist/web/pdf_viewer.css?url';
import {connectText} from './structure';

// Vite remembers failed CSS preloads and skips them on the next import.
let stylesheet: Promise<void> | undefined;

async function loadStylesheet(): Promise<void> {
  return new Promise((resolve, reject) => {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = stylesheetUrl;
    link.onload = () => resolve();
    link.onerror = () => {
      link.remove();
      stylesheet = undefined;
      reject(new Error('Viewer stylesheet failed to load'));
    };
    document.head.append(link);
  });
}

function pageSource(page: PDFPageProxy) {
  const viewport = page.getViewport({scale: PixelsPerInch.PDF_TO_CSS_UNITS});
  return {
    ratio: viewport.height / viewport.width,
    async draw(container: HTMLDivElement, width: number, signal: AbortSignal) {
      const eventBus = new EventBus();
      const view = new PDFPageView({
        container,
        eventBus,
        id: page.pageNumber,
        scale: width / viewport.width,
        defaultViewport: viewport,
        abortSignal: signal,
        annotationMode: AnnotationMode.DISABLE,
        enableAutoLinking: false,
        enableSelectionRendering: false,
        enableDetailCanvas: false,
        maxCanvasPixels: 8_388_608,
        imagesRightClickMinSize: -1,
      });
      signal.addEventListener('abort', () => view.destroy(), {once: true});
      view.setPdfPage(page);
      const text = new Promise<void>((resolve, reject) => {
        eventBus.on(
          'textlayerrendered',
          ({error}: {error: unknown}) => {
            if (error === null) {
              resolve();
            } else {
              reject(new Error('Text rendering failed'));
            }
          },
          {once: true, signal},
        );
      });
      await Promise.all([text, view.draw()]);
      const structure: unknown = view.structTreeLayer;
      if (structure instanceof StructTreeLayerBuilder) {
        await structure.render();
      }
      signal.throwIfAborted();
      connectText(view.div);
    },
  };
}
export type PageSource = ReturnType<typeof pageSource>;

export async function openPdf(
  bytes: Uint8Array,
  signal: AbortSignal,
  fail: () => void,
): Promise<PageSource[]> {
  stylesheet ??= loadStylesheet();
  await stylesheet;
  signal.throwIfAborted();
  const port = new Worker(workerUrl, {type: 'module'});
  port.addEventListener('error', fail, {signal});
  port.addEventListener('messageerror', fail, {signal});
  const worker = PDFWorker.create({port, verbosity: VerbosityLevel.ERRORS});
  function close() {
    worker.destroy();
    port.terminate();
  }
  function start() {
    try {
      return getDocument({
        data: bytes,
        worker,
        verbosity: VerbosityLevel.ERRORS,
        enableXfa: false,
        useWasm: false,
        useWorkerFetch: false,
        disableWorkerRendering: true,
        stopAtErrors: true,
      });
    } catch (error) {
      close();
      throw error;
    }
  }
  const task = start();
  signal.addEventListener(
    'abort',
    () => {
      // PDF.js releases fonts after the worker acknowledges termination. A failed worker may never reply.
      const timeout = setTimeout(close, 500);
      function finish() {
        clearTimeout(timeout);
        if (!worker.destroyed) {
          close();
        }
      }
      void task.destroy().then(finish, finish);
    },
    {once: true},
  );
  const pdf = await task.promise;
  const pages: PageSource[] = [];
  async function loadBatch(): Promise<PageSource[]> {
    signal.throwIfAborted();
    const remaining = pdf.numPages - pages.length;
    if (remaining === 0) {
      return pages;
    }
    const batch = Array.from({length: Math.min(16, remaining)}, (_, index) =>
      pdf.getPage(pages.length + index + 1),
    );
    pages.push(...(await Promise.all(batch)).map(pageSource));
    return loadBatch();
  }
  return loadBatch();
}
