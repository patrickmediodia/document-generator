import {
  AriaLiveAnnouncer,
  FluentProvider,
  webLightTheme,
} from '@fluentui/react-components';
import {cleanup, fireEvent, render, screen} from '@testing-library/react';
import {vi} from 'vitest';
import type {Mock} from 'vitest';

import {stubColorScheme} from '@/components/color-scheme.test-helper';

import {GalleryPage} from './gallery-page';

/** Answers a request, named like "GET /api/templates". */
type Api = (request: string, init: RequestInit) => Response | Promise<Response>;

/** A file as a browser might give it, without a type. */
export function wordFile(name: string, size = 4): File {
  return new File([new Uint8Array(size)], name);
}

export function chooseFiles(...files: File[]): void {
  fireEvent.change(screen.getByLabelText('Word file'), {target: {files}});
}

/*
 * Not `matches(':focus')`: jsdom keeps its answer until the DOM changes, so a
 * check made before the page moved focus would say no for good.
 */
export function hasFocus(element: Element): boolean {
  return element.ownerDocument.activeElement === element;
}

interface Gallery {
  /** What a screen reader was told to say. */
  announce: Mock<(message: string) => void>;
  fetch: Mock<(url: string, init: RequestInit) => Promise<Response>>;
  unmount: () => void;
  /** Shows the gallery once more, as on the way back from a form. */
  comeBack: () => void;
}

export function renderGallery(api: Api): Gallery {
  stubColorScheme(false);
  const announce = vi.fn<(message: string) => void>();
  Object.assign(document, {ariaNotify: announce});
  vi.stubGlobal('scrollTo', vi.fn());
  Object.assign(Element.prototype, {
    scrollIntoView: vi.fn<Element['scrollIntoView']>(),
  });
  const fetch = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(
    async (url, init) => api(`${init.method ?? 'GET'} ${url}`, init),
  );
  vi.stubGlobal('fetch', fetch);
  const onRemoved = vi.fn<(templateId: string) => void>();

  function page(visit: number) {
    return (
      <FluentProvider theme={webLightTheme}>
        <AriaLiveAnnouncer>
          <GalleryPage
            unfinished={new Set()}
            returnedFrom={undefined}
            isShown
            visit={visit}
            onRemoved={onRemoved}
          />
        </AriaLiveAnnouncer>
      </FluentProvider>
    );
  }
  const view = render(page(1));
  return {
    announce,
    fetch,
    unmount: view.unmount,
    comeBack: () => view.rerender(page(2)),
  };
}

export function resetPage(): void {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
}
