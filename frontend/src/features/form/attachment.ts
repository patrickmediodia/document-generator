/* Hands a signed-in result to the browser through its native file request. */
import type {GetAttachmentData} from '@/api/types.gen';

const path: GetAttachmentData['url'] = '/api/downloads/{request_id}';

function navigate(id: string) {
  const frame = document.createElement('iframe');
  frame.title = 'Document download';
  frame.hidden = true;
  frame.tabIndex = -1;
  frame.setAttribute('sandbox', 'allow-downloads');
  frame.src = path.replace('{request_id}', id);
  document.body.append(frame);
  return frame;
}

async function readLine(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  length: number,
  first = reader.read(),
): Promise<string> {
  const {value, done} = await first;
  if (done || value.length === 0 || value.length > length) {
    throw new Error('Invalid download status');
  }
  const chunk = String.fromCharCode(...value);
  if (chunk.length === length) {
    return chunk;
  }
  return chunk + (await readLine(reader, length - chunk.length));
}

async function readReady(reader: ReadableStreamDefaultReader<Uint8Array>) {
  const line = await readLine(reader, 43);
  const match =
    /^ready (?<id>[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12})\n$/u.exec(
      line,
    );
  if (match?.groups?.id === undefined) {
    throw new Error('Expected a ready file');
  }
  return match.groups.id;
}

function readStatus(response: Response, active: AbortSignal) {
  const type = response.headers.get('content-type') ?? '';
  if (
    !/^text\/plain(?:;\s*charset=(?:utf-8|us-ascii))?$/iu.test(type) ||
    !response.body
  ) {
    throw new Error('Expected a download status');
  }
  active.throwIfAborted();
  const reader = response.body.getReader();
  active.addEventListener(
    'abort',
    () => {
      void reader.cancel().catch(() => undefined);
    },
    {once: true},
  );
  return reader;
}

interface Handoff {
  signal: AbortSignal;
  verify: (signal: AbortSignal) => Promise<boolean>;
}

async function claim(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  id: string,
  {signal, active, verify}: Handoff & {active: AbortSignal},
) {
  // A terminal status before navigation cannot confirm this request.
  const first = reader.read();
  if (!(await Promise.race([first.then(() => false), verify(active)]))) {
    throw new Error('Download not ready');
  }
  active.throwIfAborted();
  const frame = navigate(id);
  try {
    if (
      (await readLine(reader, 9, first)) !== 'released\n' ||
      !(await reader.read()).done
    ) {
      throw new Error('Unconfirmed download');
    }
    active.throwIfAborted();
    // Authorization can precede the browser receiving the attachment headers.
    signal.addEventListener('abort', () => frame.remove(), {once: true});
  } catch (error) {
    frame.remove();
    throw error;
  }
}

export async function requestAttachment(
  post: (signal: AbortSignal) => Promise<Response>,
  {signal, verify}: Handoff,
  prepare: number,
): Promise<void> {
  const limit = new AbortController();
  const active = AbortSignal.any([signal, limit.signal]);
  function expire() {
    limit.abort();
  }
  let timer = setTimeout(expire, prepare);
  try {
    const reader = readStatus(await post(active), active);
    const id = await readReady(reader);
    clearTimeout(timer);
    timer = setTimeout(expire, 15_000);
    active.throwIfAborted();
    await claim(reader, id, {signal, active, verify});
  } catch (error) {
    if (limit.signal.aborted) {
      throw new Error('Download timed out', {cause: error});
    }
    throw error;
  } finally {
    clearTimeout(timer);
    limit.abort();
  }
}
