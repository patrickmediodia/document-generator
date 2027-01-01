/* Fetches page one and rechecks permission after decoding. */
import {getThumbnail} from '@/api/sdk.gen';
import {failureOf} from '@/lib/api-failure';
import {fetchWithin} from '@/lib/api-config';

import {retryWhenBusy} from './retry-when-busy';

async function request(id: string, signal: AbortSignal, check?: string) {
  const timeoutMs = 10_000;
  const maxBytes = 128 * 1024;
  signal.throwIfAborted();
  return getThumbnail({
    path: {template_id: id},
    headers: {
      'X-Thumbnail': '1',
      ...(check === undefined ? {} : {'X-Preview-Check': check}),
    },
    signal,
    parseAs: 'blob',
    fetch: fetchWithin(timeoutMs, {
      statuses: check === undefined ? [200] : [204],
      maxBytes,
    }),
    throwOnError: true,
  });
}

function fullPng(headers: Headers, size: number) {
  return (
    headers.get('content-type') === 'image/png' &&
    headers.get('content-length') === String(size) &&
    !headers.has('content-range') &&
    !headers.has('content-encoding') &&
    !headers.has('content-disposition')
  );
}

async function decode(file: Blob) {
  const maxSidePx = 512;
  const prefix = [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82];
  const header = new DataView(await file.slice(0, 24).arrayBuffer());
  const width = header.getUint32(16);
  const height = header.getUint32(20);
  if (
    !prefix.every((byte, offset) => header.getUint8(offset) === byte) ||
    width === 0 ||
    height === 0 ||
    width > maxSidePx ||
    height > maxSidePx
  ) {
    throw new Error('Invalid thumbnail header');
  }
  const bitmap = await createImageBitmap(file);
  if (bitmap.width !== width || bitmap.height !== height) {
    bitmap.close();
    throw new Error('Invalid thumbnail dimensions');
  }
  return bitmap;
}

function pendingOrThrow(error: unknown): 'pending' {
  const reason = failureOf(error);
  if (
    reason.kind === 'refused' &&
    reason.status === 409 &&
    reason.code === 'preview_pending'
  ) {
    return 'pending';
  }
  throw error;
}

async function loadOnce(
  id: string,
  signal: AbortSignal,
  checkDistance: () => void,
): Promise<ImageBitmap | 'pending'> {
  const answer = await request(id, signal).catch(pendingOrThrow);
  if (answer === 'pending') {
    return answer;
  }
  const {data, response} = answer;
  const tag = response.headers.get('etag');
  if (
    !data ||
    tag === null ||
    !/^"[a-zA-Z0-9_-]+"$/u.test(tag) ||
    !fullPng(response.headers, data.size)
  ) {
    throw new Error('Invalid thumbnail');
  }
  const bitmap = await decode(data);
  try {
    checkDistance();
    await request(id, signal, tag);
    signal.throwIfAborted();
    return bitmap;
  } catch (error) {
    bitmap.close();
    return pendingOrThrow(error);
  }
}

export async function loadThumbnail(
  id: string,
  signal: AbortSignal,
  checkDistance: () => void,
): Promise<ImageBitmap | 'pending'> {
  return retryWhenBusy(() => loadOnce(id, signal, checkDistance), signal);
}
