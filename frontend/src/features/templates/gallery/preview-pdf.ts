/* Fetches a full stored preview and checks its pinned version before display. */
import {getPreview} from '@/api/sdk.gen';
import {fetchWithin} from '@/lib/api-config';

async function request(id: string, signal: AbortSignal, check?: string) {
  return getPreview({
    path: {template_id: id},
    headers: {
      'X-Preview': '1',
      ...(check === undefined ? {} : {'X-Preview-Check': check}),
    },
    signal,
    cache: 'no-store',
    redirect: 'error',
    parseAs: 'blob',
    fetch: fetchWithin(60_000, check === undefined ? [200] : [204]),
    throwOnError: true,
  });
}

interface PreviewPdf {
  bytes: Uint8Array;
  signal: AbortSignal;
  check: () => Promise<void>;
}

function fullPdf(headers: Headers, size: number) {
  return (
    headers.get('content-type') === 'application/pdf' &&
    headers.get('content-length') === String(size) &&
    size <= 25 * 1024 * 1024 &&
    !headers.has('content-disposition') &&
    !headers.has('content-range')
  );
}

export async function previewPdf(
  id: string,
  signal: AbortSignal,
): Promise<PreviewPdf> {
  // Strict Mode can unmount the dialog before the first request starts.
  await Promise.resolve();
  signal.throwIfAborted();
  const {data, response} = await request(id, signal);
  const {headers} = response;
  const tag = headers.get('etag');
  if (
    !data ||
    tag === null ||
    !/^"[a-zA-Z0-9_-]+"$/u.test(tag) ||
    !fullPdf(headers, data.size)
  ) {
    throw new Error('Invalid preview response');
  }
  const bytes = new Uint8Array(await data.arrayBuffer());
  if (new TextDecoder().decode(bytes.subarray(0, 5)) !== '%PDF-') {
    throw new Error('Invalid PDF signature');
  }
  return {
    bytes,
    signal,
    check: async () => {
      await request(id, signal, tag);
    },
  };
}
