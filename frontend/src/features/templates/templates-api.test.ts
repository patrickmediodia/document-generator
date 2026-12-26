import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {
  deleteTemplate,
  getTemplate,
  listTemplates,
  uploadTemplate,
} from './templates-api';

const summary = {
  id: '6f2b7c1e-0000-4000-8000-000000000001',
  name: 'Invoice',
  uploaded_at: '2026-12-20T10:00:00Z',
  sha256: 'b832002d'.repeat(8),
  field_count: 2,
};
const created = {
  id: summary.id,
  name: summary.name,
  uploaded_at: summary.uploaded_at,
  sha256: summary.sha256,
  fields: [{}, {}],
  notices: [{code: 'locked_content', message: 'Terms is locked.'}],
};
const contentType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function answerWith(respond: () => Response) {
  const fetch = vi.fn<typeof globalThis.fetch>(() =>
    Promise.resolve().then(respond),
  );
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

function deferredResponse() {
  let resolve!: (response: Response) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<Response>((onResolve, onReject) => {
    resolve = onResolve;
    reject = onReject;
  });
  return {promise, resolve, reject};
}

/** Answers only when told to, and honors an abort as fetch does. */
function answerLater({heedsAbort = true} = {}) {
  const held = deferredResponse();
  const signals: AbortSignal[] = [];
  vi.stubGlobal('fetch', (_url: string, init: RequestInit) => {
    const {signal} = init;
    if (signal) {
      signals.push(signal);
      if (heedsAbort) {
        signal.addEventListener('abort', () => held.reject(signal.reason));
      }
    }
    return held.promise;
  });
  return {answer: held.resolve, signals};
}

function invoiceUpload() {
  return {
    file: new File(['word'], 'Invoice & co.docx', {type: ''}),
    contentType,
  } as const;
}

function neverAborted() {
  return new AbortController().signal;
}

const requests = [
  {
    name: 'list',
    send: listTemplates,
    limit: 10_000,
    success: () => Response.json({templates: [summary]}),
    data: [summary],
  },
  {
    name: 'upload',
    send: (signal: AbortSignal) => uploadTemplate(invoiceUpload(), signal),
    limit: 60_000,
    success: () => Response.json(created, {status: 201}),
    data: {
      summary,
      notices: [{message: 'Terms is locked.', isToCheck: false}],
      wasStored: false,
    },
  },
  {
    name: 'get',
    send: (signal: AbortSignal) => getTemplate(summary.id, signal),
    limit: 10_000,
    success: () => Response.json(created),
    data: {summary, notices: [{message: 'Terms is locked.', isToCheck: false}]},
  },
  {
    name: 'delete',
    send: (signal: AbortSignal) => deleteTemplate(summary.id, signal),
    limit: 10_000,
    success: () => new Response(null, {status: 204}),
    data: null,
  },
];

test.each(requests)('reads the answer to $name', async (request) => {
  answerWith(request.success);

  await expect(request.send(neverAborted())).resolves.toStrictEqual({
    kind: 'ok',
    data: request.data,
  });
});

test('sends the file unchanged, with its name and content type', async () => {
  const fetch = answerWith(() => Response.json(created, {status: 201}));
  const upload = invoiceUpload();

  await uploadTemplate(upload, neverAborted());

  const [url, init] = fetch.mock.calls[0] ?? [];
  expect(url).toBe('/api/templates?filename=Invoice+%26+co.docx');
  expect(init?.method).toBe('POST');
  expect(init?.body).toBe(upload.file);
  expect(init?.headers).toStrictEqual({'content-type': contentType});
});

test('tells a stored file from a new one by the status', async () => {
  answerWith(() => Response.json(created, {status: 200}));

  await expect(
    uploadTemplate(invoiceUpload(), neverAborted()),
  ).resolves.toMatchObject({kind: 'ok', data: {wasStored: true}});
});

test('reads when a stored template was deleted', async () => {
  const deleted = {...created, deleted_at: '2026-12-24T12:00:00Z'};
  answerWith(() => Response.json(deleted, {status: 200}));

  await expect(
    uploadTemplate(invoiceUpload(), neverAborted()),
  ).resolves.toMatchObject({
    kind: 'ok',
    data: {wasStored: true, deletedAt: '2026-12-24T12:00:00Z'},
  });
});

test('does not use an answer whose time of deletion is no time', async () => {
  const wrong = {...created, deleted_at: 'yesterday'};
  answerWith(() => Response.json(wrong, {status: 200}));

  await expect(
    uploadTemplate(invoiceUpload(), neverAborted()),
  ).resolves.toStrictEqual({kind: 'unanswered'});
});

test.each([
  {status: 403, code: 'request_not_allowed'},
  {status: 404, code: 'template_not_found'},
  {status: 413, code: 'file_too_large'},
  {status: 415, code: 'unsupported_media_type'},
  {status: 422, code: 'invalid_request'},
  {status: 422, code: 'not_word_document'},
  {status: 422, code: 'damaged_file'},
  {status: 422, code: 'contents_too_large'},
  {status: 422, code: 'contains_macros'},
  {status: 422, code: 'unsafe_content'},
  {status: 422, code: 'no_fields'},
  {status: 422, code: 'field_conflict'},
  {status: 422, code: 'check_failed'},
  {status: 503, code: 'server_busy'},
  {status: 503, code: 'storage_unavailable'},
])('passes on the $status refusal $code', async ({status, code}) => {
  answerWith(() => Response.json({code, message: 'Do this.'}, {status}));

  await expect(
    uploadTemplate(invoiceUpload(), neverAborted()),
  ).resolves.toStrictEqual({
    kind: 'refused',
    status,
    code,
    message: 'Do this.',
  });
});

const unusable = [
  {
    answer: 'a lost connection',
    respond: () => {
      throw new TypeError('Failed to fetch');
    },
  },
  {answer: 'an empty 500', respond: () => new Response(null, {status: 500})},
  {
    answer: 'an error without a message',
    respond: () => Response.json({code: 'x'}, {status: 500}),
  },
  {answer: 'malformed JSON', respond: () => new Response('{', {status: 201})},
  {
    answer: 'an unexpected status',
    respond: () => Response.json(created, {status: 202}),
  },
  ...[
    null,
    {...created, id: 7},
    {...created, name: null},
    {...created, uploaded_at: 'soon'},
    {...created, sha256: undefined},
    {...created, sha256: 'b832002d'},
    {...created, sha256: 'B832002D'.repeat(8)},
    {...created, sha256: `${summary.sha256}0`},
    {...created, fields: 2},
    {...created, notices: [{}]},
  ].map((body) => ({
    answer: `the wrong shape ${JSON.stringify(body)}`,
    respond: () => Response.json(body, {status: 201}),
  })),
];

test.each(unusable)('has no usable answer after $answer', async (item) => {
  answerWith(item.respond);

  await expect(
    uploadTemplate(invoiceUpload(), neverAborted()),
  ).resolves.toStrictEqual({kind: 'unanswered'});
});

test.each([
  {},
  {templates: {}},
  {templates: [null]},
  {templates: [{...summary, field_count: -1}]},
  {templates: [{...summary, field_count: '2'}]},
  {templates: [{...summary, sha256: 7}]},
])('has no usable list in %j', async (body) => {
  answerWith(() => Response.json(body));

  await expect(listTemplates(neverAborted())).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test.each(requests)('waits $limit ms for $name', async (request) => {
  const server = answerLater();
  const result = request.send(neverAborted());

  await vi.advanceTimersByTimeAsync(request.limit - 1);
  server.answer(request.success());

  await expect(result).resolves.toMatchObject({kind: 'ok'});
});

test.each(requests)('gives up on $name at its time limit', async (request) => {
  const server = answerLater();
  const result = request.send(neverAborted());

  await vi.advanceTimersByTimeAsync(request.limit);

  await expect(result).resolves.toStrictEqual({kind: 'unanswered'});
  expect(server.signals.map((signal) => signal.aborted)).toStrictEqual([true]);
});

test.each(requests)('ignores a late answer to $name', async (request) => {
  const server = answerLater({heedsAbort: false});
  const controller = new AbortController();
  const result = request.send(controller.signal);

  controller.abort();
  server.answer(request.success());

  await expect(result).resolves.toStrictEqual({kind: 'cancelled'});
  expect(server.signals.map((signal) => signal.aborted)).toStrictEqual([true]);
});
