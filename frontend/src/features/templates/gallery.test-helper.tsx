/* Draws the gallery for a test, and acts on it as a person does. */
import {
  AriaLiveAnnouncer,
  FluentProvider,
  webLightTheme,
} from '@fluentui/react-components';
import {
  RouterContextProvider,
  createRouter,
  createMemoryHistory,
  createRootRoute,
} from '@tanstack/react-router';
import {QueryClientProvider} from '@tanstack/react-query';
import type {QueryClient} from '@tanstack/react-query';
import {act, cleanup, fireEvent, render, screen} from '@testing-library/react';
import {vi} from 'vitest';
import type {Mock} from 'vitest';
import type {ReactElement} from 'react';

import {createQueryClient} from '@/app/query-client';
import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {
  sentRequests,
  serveApi,
  unmountPage,
} from '@/lib/api-server.test-helper';
import type {Api} from '@/lib/api-server.test-helper';

import {GallerySession} from './gallery-session';
import {GalleryPage} from './gallery/gallery-page';
import {galleryQuery} from './template-lists';

/** A file as a browser might give it, without a type. */
export function wordFile(name: string, size = 4): File {
  return new File([new Uint8Array(size)], name);
}

export function chooseTable(): void {
  fireEvent.click(screen.getByRole('button', {name: 'View, Gallery'}));
  fireEvent.click(
    screen.getByRole('menuitemradio', {name: 'Table', checked: false}),
  );
}

export function galleryMessage(): HTMLElement {
  return screen.getByRole('group');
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
  /** Does to the list what the way back from a form does. */
  comeBack: () => void;
}

/** Renders one page of the feature against a fake API. */
export function renderPage(
  api: Api,
  element: ReactElement,
): RenderedPage & {client: QueryClient} {
  stubColorScheme(false);
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn<() => void>();
      unobserve = vi.fn<() => void>();
      disconnect = vi.fn<() => void>();
    },
  );
  const announce = vi.fn<(message: string) => void>();
  Object.assign(document, {ariaNotify: announce});
  vi.stubGlobal('scrollTo', vi.fn());
  Object.assign(Element.prototype, {
    scrollIntoView: vi.fn<Element['scrollIntoView']>(),
  });
  serveApi(api);

  const client = createQueryClient();
  const router = createRouter({
    routeTree: createRootRoute(),
    history: createMemoryHistory(),
  });
  const view = render(
    <FluentProvider theme={webLightTheme}>
      <AriaLiveAnnouncer>
        <QueryClientProvider client={client}>
          <RouterContextProvider router={router}>
            {element}
          </RouterContextProvider>
        </QueryClientProvider>
      </AriaLiveAnnouncer>
    </FluentProvider>,
  );
  return {announce, requests: sentRequests, unmount: view.unmount, client};
}

/** jsdom moves nothing, so this stands in for the start of a movement. */
export function standInForMovements(): void {
  Object.assign(Element.prototype, {
    animate() {
      const animation = {
        cancel: () => undefined,
        onfinish: null as (() => void) | null,
      };
      queueMicrotask(() => animation.onfinish?.());
      return animation;
    },
  });
}

export function renderGallery(api: Api): Gallery {
  standInForMovements();
  const {client, ...page} = renderPage(
    api,
    <GallerySession inBin={false}>
      <GalleryPage returnedFrom={undefined} isShown />
    </GallerySession>,
  );
  return {
    ...page,
    comeBack: () => {
      act(() => {
        void client.invalidateQueries({queryKey: galleryQuery.queryKey});
      });
    },
  };
}

export async function resetPage(): Promise<void> {
  await unmountPage(cleanup);
  Reflect.deleteProperty(Element.prototype, 'animate');
  vi.useRealTimers();
  vi.unstubAllGlobals();
}
