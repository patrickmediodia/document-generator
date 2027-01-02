// @vitest-environment jsdom
import {afterEach, beforeEach, expect, onTestFinished, test, vi} from 'vitest';

import {client} from '@/api/client.gen';
import {getTemplate} from '@/api/sdk.gen';
import {later} from '@/lib/api-answers.test-helper';
import {sentRequests, serveApi} from '@/lib/api-server.test-helper';
import {ended} from '@/lib/ended.test-helper';

import * as formApi from './form-api';
import {readFormTemplate} from './form-template';

async function createDocument(
  target: Parameters<typeof formApi.createDocument>[0],
  answers: Parameters<typeof formApi.createDocument>[1],
  signal: AbortSignal,
) {
  return ended(
    formApi.createDocument(target, answers, {signal, verify: undefined}),
  );
}

async function loadFormTemplate(id: string, signal: AbortSignal) {
  return ended(
    getTemplate({path: {template_id: id}, signal, throwOnError: true}).then(
      ({data}) => readFormTemplate(data),
    ),
  );
}

const id = '6f2b7c1e-0000-4000-8000-000000000001';
const wordType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

const fields = [
  {id: 'name:a', label: 'A', occurrences: 2, type: 'text', start: 'Acme'},
  {
    id: 'name:b',
    label: 'B',
    occurrences: 1,
    type: 'date',
    date_format: null,
    start: '2026-09-15',
  },
  {
    id: 'name:c',
    label: 'C',
    occurrences: 1,
    type: 'choice',
    allows_other: true,
    options: [{label: 'Leeds', value: 'LDS'}],
    start: 'Leeds',
  },
  {
    id: 'name:d',
    label: 'D',
    occurrences: 1,
    type: 'checkbox',
    checked: true,
    differs: false,
  },
];
const template = {
  id,
  name: 'Invoice',
  may_delete: true,
  uploaded_by: null,
  uploaded_at: '2026-12-20T10:00:00Z',
  sha256: 'b832002d'.repeat(8),
  fields,
  notices: [],
};

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

/** Answers only when told to. */
function answerLate() {
  const late = later();
  serveApi(async () => late.answer);
  return late.send;
}

function documentResponse(body = 'bytes', type = wordType) {
  return new Response(body, {headers: {'content-type': type}});
}

function neverAborted() {
  return new AbortController().signal;
}

const requests = [
  {
    name: 'load',
    send: (signal: AbortSignal) => loadFormTemplate(id, signal),
    limit: 10_000,
    success: () => Response.json(template),
  },
  {
    name: 'document',
    send: (signal: AbortSignal) =>
      createDocument({id, format: 'word'}, {}, signal),
    limit: 60_000,
    success: () => documentResponse(),
  },
];

test('reads a template with every kind of field, in its order', async () => {
  serveApi(() => Response.json(template));

  await expect(loadFormTemplate(id, neverAborted())).resolves.toStrictEqual({
    kind: 'ok',
    data: {
      name: 'Invoice',
      fields: [
        {
          id: 'name:a',
          name: 'f0',
          label: 'A',
          occurrences: 2,
          type: 'text',
          start: 'Acme',
        },
        {
          id: 'name:b',
          name: 'f1',
          label: 'B',
          occurrences: 1,
          type: 'date',
          start: '2026-09-15',
        },
        {
          id: 'name:c',
          name: 'f2',
          label: 'C',
          occurrences: 1,
          type: 'choice',
          allowsOther: true,
          options: ['Leeds'],
          start: 'Leeds',
        },
        {
          id: 'name:d',
          name: 'f3',
          label: 'D',
          occurrences: 1,
          type: 'checkbox',
          start: true,
          differs: false,
        },
      ],
    },
  });
  expect(
    (await sentRequests()).map(({method, path}) => [method, path]),
  ).toStrictEqual([['GET', `/api/templates/${id}`]]);
});

const addressBreakingId = 'a/b c?d#e';
const encoded = 'a%2Fb%20c%3Fd%23e';

test.each([
  {
    send: (signal: AbortSignal) => loadFormTemplate(addressBreakingId, signal),
    sent: `GET /api/templates/${encoded}`,
  },
  {
    send: (signal: AbortSignal) =>
      createDocument({id: addressBreakingId, format: 'word'}, {}, signal),
    sent: `POST /api/templates/${encoded}/documents`,
  },
  {
    send: (signal: AbortSignal) =>
      createDocument({id: addressBreakingId, format: 'pdf'}, {}, signal),
    sent: `POST /api/templates/${encoded}/documents`,
  },
])('encodes the ID in $sent', async ({send, sent}) => {
  serveApi(() => Response.error());

  await send(neverAborted());

  expect(
    (await sentRequests()).map(({method, path}) => `${method} ${path}`),
  ).toStrictEqual([sent]);
});

test.each([
  ['no name', {...template, name: 1}],
  ['no list of fields', {...template, fields: {}}],
  ['a field that is not one', {...template, fields: [null]}],
  ['an unknown kind', {...template, fields: [{...fields[0], type: 'image'}]}],
  ['no label', {...template, fields: [{...fields[0], label: 2}]}],
  ['no id', {...template, fields: [{...fields[0], id: undefined}]}],
  ['no count', {...template, fields: [{...fields[0], occurrences: -1}]}],
  ['no options', {...template, fields: [{...fields[2], options: undefined}]}],
  [
    'no word on a tick',
    {...template, fields: [{...fields[3], checked: undefined}]},
  ],
  [
    'no word on whether boxes differ',
    {...template, fields: [{...fields[3], differs: undefined}]},
  ],
  [
    'no starting text',
    {...template, fields: [{...fields[0], start: undefined}]},
  ],
  ['no starting date', {...template, fields: [{...fields[1], start: 20}]}],
  ['no starting choice', {...template, fields: [{...fields[2], start: null}]}],
  [
    'an option without a label',
    {...template, fields: [{...fields[2], options: [{value: 'x'}]}]},
  ],
  [
    'no word on other text',
    {...template, fields: [{...fields[2], allows_other: 'yes'}]},
  ],
])('does not use a template with %s', async (_name, body) => {
  serveApi(() => Response.json(body));

  await expect(loadFormTemplate(id, neverAborted())).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test('sends the answers and gives the bytes that came', async () => {
  serveApi(() => documentResponse('PK bytes'));
  const answers = {'name:a': 'Ada', 'name:d': true};

  const result = await createDocument(
    {id, format: 'word'},
    answers,
    neverAborted(),
  );

  expect(result.kind).toBe('ok');
  const file = result.kind === 'ok' ? result.data : undefined;
  await expect(file?.text()).resolves.toBe('PK bytes');
  const sent = (await sentRequests()).at(-1);
  expect(sent?.path).toBe(`/api/templates/${id}/documents`);
  expect(sent?.method).toBe('POST');
  expect(Object.fromEntries(sent?.headers ?? [])).toStrictEqual({
    'content-type': 'application/json',
  });
  expect(JSON.parse(String(await sent?.text()))).toStrictEqual({
    format: 'word',
    answers,
  });
});

test.each([
  ['another content type', () => documentResponse('<html>', 'text/html')],
  ['an empty body', () => documentResponse('')],
])('does not take %s for a document', async (_name, respond) => {
  serveApi(respond);

  await expect(
    createDocument({id, format: 'word'}, {}, neverAborted()),
  ).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test.each([
  ['word', wordType],
  ['pdf', 'application/pdf'],
] as const)('rejects partial %s files', async (format, type) => {
  serveApi(
    () => new Response('part', {status: 206, headers: {'content-type': type}}),
  );

  await expect(
    createDocument({id, format}, {}, neverAborted()),
  ).resolves.toStrictEqual({kind: 'unanswered'});
});

test('drops a document that is left while its answer is read', async () => {
  serveApi(() => documentResponse());
  const leaving = new AbortController();
  const interceptor = client.interceptors.response.use((response) => {
    leaving.abort();
    return response;
  });
  onTestFinished(() => client.interceptors.response.eject(interceptor));

  await expect(
    createDocument({id, format: 'word'}, {}, leaving.signal),
  ).resolves.toStrictEqual({kind: 'cancelled'});
});

const refusals = [
  [404, 'template_not_found'],
  [413, 'answers_too_large'],
  [422, 'invalid_answers'],
  [503, 'server_busy'],
  [418, 'a_code_from_the_future'],
] as const;

test.each(
  requests.flatMap((request) =>
    refusals.map(([status, code]) => ({...request, status, code})),
  ),
)(
  '$name: reports the refusal $status $code with its message',
  async ({send, status, code}) => {
    serveApi(() => Response.json({code, message: 'Why.'}, {status}));

    await expect(send(neverAborted())).resolves.toStrictEqual({
      kind: 'refused',
      status,
      code,
      message: 'Why.',
    });
  },
);

test.each(requests)('$name: a lost connection is no answer', async ({send}) => {
  serveApi(() => Response.error());

  await expect(send(neverAborted())).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test.each(requests)(
  '$name: an answer just before the limit counts',
  async ({send, limit, success}) => {
    const answer = answerLate();
    const result = send(neverAborted());

    await vi.advanceTimersByTimeAsync(limit - 1);
    answer(success());

    await expect(result).resolves.toMatchObject({kind: 'ok'});
  },
);

test.each(requests)(
  '$name: an answer at the limit does not count',
  async ({send, limit, success}) => {
    const answer = answerLate();
    const result = send(neverAborted());

    await vi.advanceTimersByTimeAsync(limit);
    answer(success());

    await expect(result).resolves.toStrictEqual({kind: 'unanswered'});
  },
);

test.each(requests)(
  '$name: a request that is left is reported as cancelled',
  async ({send, success}) => {
    const answer = answerLate();
    const leaving = new AbortController();
    const result = send(leaving.signal);
    await sentRequests();

    leaving.abort();
    answer(success());

    await expect(result).resolves.toStrictEqual({kind: 'cancelled'});
  },
);
