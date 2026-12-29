/* Draws the gallery for a test, and acts on it as a person does. */
import {
  AriaLiveAnnouncer,
  FluentProvider,
  webLightTheme,
} from '@fluentui/react-components';
import {cleanup, fireEvent, render, screen} from '@testing-library/react';
import {vi} from 'vitest';
import type {Mock} from 'vitest';
import type {ReactElement} from 'react';

import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {
  sentRequests,
  serveApi,
  unmountPage,
} from '@/lib/api-server.test-helper';
import type {Api} from '@/lib/api-server.test-helper';

import {GalleryPage} from './gallery-page';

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

/** The names on the cards that a message points to. */
export function markedCards(): string[] {
  return screen
    .getAllByRole('heading', {level: 2})
    .filter((heading) => heading.closest('[data-marked]') !== null)
    .map((heading) => heading.textContent);
}

interface RenderedPage {
  /** What a screen reader was told to say. */
  announce: Mock<(message: string) => void>;
  requests: typeof sentRequests;
  unmount: () => void;
}

interface Gallery extends RenderedPage {
  /** Shows the gallery once more, as on the way back from a form. */
  comeBack: () => void;
}

/** Renders one page of the feature against a fake API. */
export function renderPage(
  api: Api,
  element: ReactElement,
): RenderedPage & {draw: (element: ReactElement) => void} {
  stubColorScheme(false);
  const announce = vi.fn<(message: string) => void>();
  Object.assign(document, {ariaNotify: announce});
  vi.stubGlobal('scrollTo', vi.fn());
  Object.assign(Element.prototype, {
    scrollIntoView: vi.fn<Element['scrollIntoView']>(),
  });
  serveApi(api);

  function inProvider(page: ReactElement) {
    return (
      <FluentProvider theme={webLightTheme}>
        <AriaLiveAnnouncer>{page}</AriaLiveAnnouncer>
      </FluentProvider>
    );
  }
  const view = render(inProvider(element));
  return {
    announce,
    requests: sentRequests,
    unmount: view.unmount,
    draw: (next) => view.rerender(inProvider(next)),
  };
}

/** jsdom moves nothing, so this stands in for the start of a movement. */
export function standInForMovements(): void {
  Object.assign(Element.prototype, {
    animate: () => ({cancel: () => undefined}),
  });
}

export function renderGallery(api: Api): Gallery {
  standInForMovements();
  function gallery(visit: number) {
    return <GalleryPage returnedFrom={undefined} isShown visit={visit} />;
  }
  const {draw, ...page} = renderPage(api, gallery(1));
  return {...page, comeBack: () => draw(gallery(2))};
}

export async function resetPage(): Promise<void> {
  await unmountPage(cleanup);
  Reflect.deleteProperty(Element.prototype, 'animate');
  vi.useRealTimers();
  vi.unstubAllGlobals();
}
