// @vitest-environment jsdom
import {afterEach, beforeEach, expect, onTestFinished, test, vi} from 'vitest';

import {client} from '@/api/client.gen';
import * as api from '@/api/sdk.gen';
import {sentRequests, serveApi} from '@/lib/api-server.test-helper';
import {ended} from '@/lib/ended.test-helper';

import {later} from '@/lib/api-answers.test-helper';
import {readTemplate} from './template-answers';
import {uploadTemplate as sendUpload} from './templates-api';

/* The requests as the page's queries and changes send them. */
function callFor(id: string, signal: AbortSignal) {
  return {path: {template_id: id}, signal, throwOnError: true} as const;
}

async function uploadTemplate(...asked: Parameters<typeof sendUpload>) {
  return ended(sendUpload(...asked));
}

async function listTemplates(signal: AbortSignal) {
  return ended(
    api
      .listTemplates({signal, throwOnError: true})
      .then(({data}) => data.templates),
  );
}

async function getTemplate(id: string, signal: AbortSignal) {
  return ended(
    api.getTemplate(callFor(id, signal)).then(({data}) => readTemplate(data)),
  );
}

async function deleteTemplate(id: string, signal: AbortSignal) {
  return ended(api.deleteTemplate(callFor(id, signal)).then(() => null));
}

async function restoreTemplate(id: string, signal: AbortSignal) {
  return ended(api.restoreTemplate(callFor(id, signal)));
}

async function purgeTemplate(id: string, signal: AbortSignal) {
  return ended(api.deleteForGood(callFor(id, signal)));
}

const summary = {
  id: '6f2b7c1e-0000-4000-8000-000000000001',
  name: 'Invoice',
  may_delete: true,
  uploaded_by: null,
  uploaded_at: '2026-12-20T10:00:00Z',
  sha256: 'b832002d'.repeat(8),
  field_count: 2,
};
const created = {
  id: summary.id,
  name: summary.name,
  may_delete: true,
  uploaded_by: null,
  uploaded_at: summary.uploaded_at,
  sha256: summary.sha256,
  fields: [
    {id: 'name:a', label: 'A', occurrences: 1, type: 'text', start: ''},
    {id: 'name:b', label: 'B', occurrences: 1, type: 'text', start: ''},
  ],
  notices: [{code: 'locked_content', message: 'Terms is locked.'}],
};
const contentType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
/** The start of a ZIP file, as a Word file is. No text holds these bytes. */
const wordBytes = new Uint8Array([0x50, 0x4b, 3, 4, 0xff, 0xfe, 0, 0x80]);

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

/** Answers only when told to. */
function answerLater() {
  const late = later();
  serveApi(async () => late.answer);
  return late.send;
}

function invoiceUpload() {
  return {
    file: new File([wordBytes], 'Invoice & co.docx', {type: ''}),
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
  serveApi(request.success);

  await expect(request.send(neverAborted())).resolves.toStrictEqual({
    kind: 'ok',
    data: request.data,
  });
});

test.each([
  {
    name: 'list',
    send: listTemplates,
    body: {templates: [summary]},
    status: 201,
  },
  {
    name: 'restore',
    send: (signal: AbortSignal) => restoreTemplate(summary.id, signal),
    body: created,
    status: 201,
  },
])('rejects status $status for $name', async ({send, body, status}) => {
  serveApi(() => Response.json(body, {status}));

  await expect(send(neverAborted())).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test('sends the file unchanged, with its name and content type', async () => {
  serveApi(() => Response.json(created, {status: 201}));
  const upload = invoiceUpload();

  await uploadTemplate(upload, neverAborted());

  const [sent] = await sentRequests();
  expect(sent?.path).toBe('/api/templates?filename=Invoice+%26+co.docx');
  expect(sent?.method).toBe('POST');
  await expect(sent?.bytes()).resolves.toStrictEqual(wordBytes);
  expect(Object.fromEntries(sent?.headers ?? [])).toStrictEqual({
    'content-type': contentType,
  });
});

const addressBreakingId = 'a/b c?d#e';
const encoded = 'a%2Fb%20c%3Fd%23e';

test.each([
  {send: getTemplate, sent: `GET /api/templates/${encoded}`},
  {send: deleteTemplate, sent: `DELETE /api/templates/${encoded}`},
  {send: restoreTemplate, sent: `POST /api/recycle-bin/${encoded}/restore`},
  {send: purgeTemplate, sent: `DELETE /api/recycle-bin/${encoded}`},
])('encodes the ID in $sent', async ({send, sent}) => {
  serveApi(() => Response.error());

  await send(addressBreakingId, neverAborted());

  expect(
    (await sentRequests()).map(({method, path}) => `${method} ${path}`),
  ).toStrictEqual([sent]);
});

test('tells a stored file from a new one by the status', async () => {
  serveApi(() => Response.json(created, {status: 200}));

  await expect(
    uploadTemplate(invoiceUpload(), neverAborted()),
  ).resolves.toMatchObject({kind: 'ok', data: {wasStored: true}});
});

test('drops an upload that is left while its answer is checked', async () => {
  serveApi(() => Response.json(created, {status: 201}));
  const leaving = new AbortController();
  // After the answer has arrived, and before it has been checked.
  const interceptor = client.interceptors.response.use((response) => {
    leaving.abort();
    return response;
  });
  onTestFinished(() => client.interceptors.response.eject(interceptor));

  await expect(
    uploadTemplate(invoiceUpload(), leaving.signal),
  ).resolves.toStrictEqual({kind: 'cancelled'});
});

test('reads when a stored template was deleted', async () => {
  const deleted = {...created, deleted_at: '2026-12-24T12:00:00Z'};
  serveApi(() => Response.json(deleted, {status: 200}));

  await expect(
    uploadTemplate(invoiceUpload(), neverAborted()),
  ).resolves.toMatchObject({
    kind: 'ok',
    data: {wasStored: true, deletedAt: '2026-12-24T12:00:00Z'},
  });
});

test.each([
  {status: 200, deletedAt: 'yesterday'},
  {status: 200, deletedAt: '2026-01-01T12:00:00+01'},
  {status: 201, deletedAt: '2026-01-01T12:00:00+01'},
])(
  'rejects the deletion time $deletedAt on a $status upload',
  async ({deletedAt, status}) => {
    const wrong = {...created, deleted_at: deletedAt};
    serveApi(() => Response.json(wrong, {status}));

    await expect(
      uploadTemplate(invoiceUpload(), neverAborted()),
    ).resolves.toStrictEqual({kind: 'unanswered'});
  },
);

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
  serveApi(() => Response.json({code, message: 'Do this.'}, {status}));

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
    respond: () => Response.error(),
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
  serveApi(item.respond);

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
  serveApi(() => Response.json(body));

  await expect(listTemplates(neverAborted())).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test.each(requests)('waits $limit ms for $name', async (request) => {
  const answer = answerLater();
  const result = request.send(neverAborted());

  await vi.advanceTimersByTimeAsync(request.limit - 1);
  answer(request.success());

  await expect(result).resolves.toMatchObject({kind: 'ok'});
});

test.each(requests)('gives up on $name at its time limit', async (request) => {
  answerLater();
  const result = request.send(neverAborted());

  await vi.advanceTimersByTimeAsync(request.limit);

  await expect(result).resolves.toStrictEqual({kind: 'unanswered'});
  expect(
    (await sentRequests()).map(({signal}) => signal.aborted),
  ).toStrictEqual([true]);
});

test.each(requests)(
  'reports a left $name request as cancelled',
  async (request) => {
    const answer = answerLater();
    const controller = new AbortController();
    const result = request.send(controller.signal);
    const sent = await sentRequests();

    controller.abort();
    answer(request.success());

    await expect(result).resolves.toStrictEqual({kind: 'cancelled'});
    expect(sent.map(({signal}) => signal.aborted)).toStrictEqual([true]);
  },
);
