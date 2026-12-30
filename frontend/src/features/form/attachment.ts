/* Hands a signed-in result to the browser through its native file request. */
import type {GetAttachmentData} from '@/api/types.gen';

const path: GetAttachmentData['url'] = '/api/downloads/{request_id}';

function navigate(id: string) {
  const frame = document.createElement('iframe');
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
) {
  let line = '';
  while (line.length < length) {
    const {value, done} = await reader.read();
    if (done || value.length > length - line.length) {
      throw new Error('Invalid download status');
    }
    line += String.fromCharCode(...value);
  }
  return line;
}

async function readReady(reader: ReadableStreamDefaultReader<Uint8Array>) {
  const line = await readLine(reader, 43);
  const match =
    /^ready ([a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12})\n$/u.exec(
      line,
    );
  if (!match?.[1]) {
    throw new Error('Expected a ready file');
  }
  return match[1];
}

function readStatus(response: Response) {
  const type = response.headers.get('content-type') ?? '';
  if (
    !/^text\/plain(?:;\s*charset=(?:utf-8|us-ascii))?$/iu.test(type) ||
    !response.body
  ) {
    throw new Error('Expected a download status');
  }
  return response.body.getReader();
}

export async function requestAttachment(
  post: (signal: AbortSignal) => Promise<Response>,
  verify: (signal: AbortSignal) => Promise<boolean>,
  signal: AbortSignal,
  prepare: number,
): Promise<void> {
  const limit = new AbortController();
  const active = AbortSignal.any([signal, limit.signal]);
  const expire = () => limit.abort();
  let timer = setTimeout(expire, prepare);
  let frame: HTMLIFrameElement | undefined;
  try {
    const reader = readStatus(await post(active));
    const id = await readReady(reader);
    clearTimeout(timer);
    timer = setTimeout(expire, 15_000);
    active.throwIfAborted();
    if (!(await verify(active))) {
      throw new Error('Session not verified');
    }
    active.throwIfAborted();
    frame = navigate(id);
    if (
      (await readLine(reader, 9)) !== 'released\n' ||
      !(await reader.read()).done
    ) {
      throw new Error('Unconfirmed download');
    }
    active.throwIfAborted();
    // Authorization can precede the browser receiving the attachment headers.
    const released = frame;
    signal.addEventListener('abort', () => released.remove(), {once: true});
  } catch (error) {
    frame?.remove();
    throw error;
  } finally {
    clearTimeout(timer);
    limit.abort();
  }
}
