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

interface Summary {
  id: string;
  name: string;
  uploaded_at: string;
  field_count: number;
}

export function summary(name: string, fieldCount = 2): Summary {
  return {
    id: `id of ${name}`,
    name,
    uploaded_at: '2026-12-20T12:00:00Z',
    field_count: fieldCount,
  };
}

export function listOf(...templates: Summary[]): Response {
  return Response.json({templates});
}

export function refusal(
  status: number,
  message: string,
  code = 'some_code',
): Response {
  return Response.json({code, message}, {status});
}

export function createdTemplate(
  name: string,
  fieldCount: number,
  notices: string[] = [],
): Response {
  const {id, uploaded_at: uploadedAt} = summary(name);
  return Response.json(
    {
      id,
      name,
      uploaded_at: uploadedAt,
      fields: Array.from({length: fieldCount}, () => ({})),
      notices: notices.map((message) => ({message})),
    },
    {status: 201},
  );
}

/** A file as a browser might give it, without a type. */
export function wordFile(name: string, size = 4): File {
  return new File([new Uint8Array(size)], name);
}

export function chooseFiles(...files: File[]): void {
  fireEvent.change(screen.getByLabelText('Word file'), {target: {files}});
}

/** A request that no answer arrives for. It ends when it is aborted. */
export async function noAnswer(init: RequestInit): Promise<Response> {
  return new Promise((_resolve, reject) => {
    init.signal?.addEventListener('abort', () =>
      reject(new DOMException('Aborted', 'AbortError')),
    );
  });
}

export function hasFocus(element: Element): boolean {
  return element.matches(':focus');
}

interface Gallery {
  /** What a screen reader was told to say. */
  announce: Mock<(message: string) => void>;
  fetch: Mock<(url: string, init: RequestInit) => Promise<Response>>;
  unmount: () => void;
}

export function renderGallery(api: Api): Gallery {
  stubColorScheme(false);
  const announce = vi.fn<(message: string) => void>();
  Object.assign(document, {ariaNotify: announce});
  vi.stubGlobal('scrollTo', vi.fn());
  const fetch = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(
    async (url, init) => api(`${init.method ?? 'GET'} ${url}`, init),
  );
  vi.stubGlobal('fetch', fetch);

  const view = render(
    <FluentProvider theme={webLightTheme}>
      <AriaLiveAnnouncer>
        <GalleryPage />
      </AriaLiveAnnouncer>
    </FluentProvider>,
  );
  return {announce, fetch, unmount: view.unmount};
}

export function resetPage(): void {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
}
