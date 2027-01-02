// @vitest-environment jsdom
/* Checks signed-in downloads from the form through the browser handoff. */
import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {idOf, later} from '@/lib/api-answers.test-helper';
import {
  goTo,
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '../form.test-helper';

const person = {
  name: 'Sam',
  account_tag: 'a'.repeat(64),
  is_administrator: false,
};
function signedIn() {
  return Response.json({sign_in: true, person});
}
const ready = `ready ${idOf('output')}\n`;
const requested = 'Download requested. Check your browser’s downloads.';

afterEach(resetApp);

async function open(
  response: Response,
  session: () => Response | Promise<Response> = signedIn,
) {
  const read = library([text('Client')]);
  const page = renderApp(
    (name, request) =>
      request.method === 'POST' ? response : read(name, request),
    `/templates/${templateId}`,
    session,
  );
  const field = await screen.findByRole('textbox', {name: 'Client'});
  fireEvent.change(field, {target: {value: 'Example'}});
  return {...page, field};
}

function stream() {
  let send!: (value: string) => void;
  let end!: () => void;
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      send = (value) => controller.enqueue(new TextEncoder().encode(value));
      end = () => controller.close();
    },
  });
  return {
    send,
    end,
    response: new Response(body, {
      headers: {'Content-Type': 'text/plain; charset=utf-8'},
    }),
  };
}

async function start(format: string) {
  const check = vi.fn<typeof signedIn>(signedIn);
  const {send, end, response} = stream();
  const {requests, field} = await open(response, check);
  fireEvent.click(screen.getByRole('button', {name: `Download ${format}`}));
  await requests();
  const initial = check.mock.calls.length;
  send(ready.slice(0, -1));
  await requests();
  expect(check).toHaveBeenCalledTimes(initial);
  send('\n');
  const frame =
    await screen.findByTitle<HTMLIFrameElement>('Document download');
  expect(check).toHaveBeenCalledTimes(initial + 1);
  expect(frame.hidden).toBe(true);
  expect(frame.tabIndex).toBe(-1);
  expect(frame.getAttribute('sandbox')).toBe('allow-downloads');
  const correctPath =
    frame.getAttribute('src') === `/api/downloads/${idOf('output')}`;
  expect(correctPath).toBe(true);
  expect(screen.queryByText(requested)).toBeNull();
  return {
    field,
    release: async () => {
      send('rel');
      send('eased\n');
      end();
      await screen.findByText(requested);
      expect(
        (await requests()).filter((r) => r.method === 'POST'),
      ).toHaveLength(1);
    },
  };
}

test('requests Word only after verification and keeps the unsaved warning', async () => {
  const {release} = await start('Word file');
  await release();
  const leaving = new Event('beforeunload', {cancelable: true});
  window.dispatchEvent(leaving);
  expect(leaving.defaultPrevented).toBe(true);
  expect(screen.queryByText(/latest changes/u)).toBeNull();
});

test('warns about layout and later changes after requesting a PDF', async () => {
  const {field, release} = await start('PDF');
  fireEvent.change(field, {target: {value: 'Later'}});
  await release();
  expect(screen.getByText(/Lines and pages.*latest changes/u)).toBeDefined();
});

const uncertain =
  'We couldn’t confirm the download. Check your browser’s downloads before trying again.';

test.each([
  ['unexpected file', 'application/pdf', '%PDF'],
  ['wrong version', 'text/plain', ready.replace('-4', '-1')],
  ['wrong order', 'text/plain', 'released\n'],
  ['buffering', 'text/plain', `${ready}expired\n`],
  ['broken connection', 'text/plain', ready.slice(0, 20)],
])(
  'rechecks after %s before offering manual retry',
  async (_name, type, body) => {
    const check = vi.fn<typeof signedIn>(signedIn);
    const {requests} = await open(
      new Response(body, {headers: {'Content-Type': type}}),
      check,
    );
    const initial = check.mock.calls.length;
    fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
    await waitFor(() => expect(check).toHaveBeenCalledTimes(initial + 1), {
      timeout: 5000,
    });
    await screen.findByText(uncertain);
    expect(screen.getByRole('button', {name: 'Try again'})).toBeDefined();
    expect(screen.queryByTitle('Document download')).toBeNull();
    expect((await requests()).filter((r) => r.method === 'POST')).toHaveLength(
      1,
    );
  },
);

function triggerExpiryCheck(phase: string, send: (value: string) => void) {
  if (phase === 'return') {
    fireEvent.blur(window);
    fireEvent.focus(window);
  } else {
    fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
    send(ready);
  }
}

test.each(['return', 'download'])(
  'discards answers when the %s check confirms expiry',
  async (phase) => {
    const {send, response} = stream();
    const check = vi.fn<typeof signedIn>(signedIn);
    const {requests, field} = await open(response, check);
    check.mockImplementation(() =>
      Response.json({sign_in: true, person: null}),
    );
    triggerExpiryCheck(phase, send);
    await screen.findByRole('link', {name: /Sign in/u});
    expect(field.isConnected).toBe(false);
    expect(screen.queryByTitle('Document download')).toBeNull();
    expect(window.location.pathname).toBe('/');
    fireEvent.focus(window);
    expect((await screen.findByRole('alert')).textContent).toContain(
      'Unsaved answers were lost',
    );
    await goTo('/recycle-bin');
    check.mockImplementation(signedIn);
    fireEvent.click(screen.getByRole('button', {name: 'Check again'}));
    await screen.findByRole('link', {name: 'Offer'});
    expect(screen.queryByRole('textbox')).toBeNull();
    const sent = await requests();
    expect(sent.filter((r) => r.path.endsWith(templateId))).toHaveLength(1);
    expect(sent.filter((r) => r.method === 'POST')).toHaveLength(
      Number(phase === 'download'),
    );
  },
);

test('keeps an expired request covered on failed verification and resumes without replay', async () => {
  const {send, end, response} = stream();
  const check = vi.fn<typeof signedIn>(signedIn);
  const {requests} = await open(response, check);
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  send(ready);
  await screen.findByTitle('Document download');
  check.mockImplementationOnce(() => new Response(null, {status: 503}));
  send('expired\n');
  end();
  const retry = await screen.findByRole(
    'button',
    {name: 'Check again'},
    {timeout: 5000},
  );
  expect(screen.queryByRole('textbox')).toBeNull();
  expect(screen.queryByTitle('Document download')).toBeNull();
  fireEvent.click(retry);
  await screen.findByText(uncertain);
  expect(
    screen.getByRole<HTMLTextAreaElement>('textbox', {name: 'Client'}).value,
  ).toBe('Example');
  expect((await requests()).filter((r) => r.method === 'POST')).toHaveLength(1);
});

test.each(['preparation', 'claim'])('limits the %s wait', async (phase) => {
  const {send, response} = stream();
  const {requests} = await open(response);
  vi.useFakeTimers({toFake: ['setTimeout', 'clearTimeout']});
  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  await requests();
  const claim = phase === 'claim';
  send(claim ? ready : ready.slice(0, 10));
  await requests();
  expect(screen.queryAllByTitle('Document download')).toHaveLength(
    Number(claim),
  );
  await act(async () => vi.advanceTimersByTimeAsync(claim ? 15_000 : 60_000));
  vi.useRealTimers();
  await screen.findByText(uncertain, {}, {timeout: 5000});
  expect(screen.queryByTitle('Document download')).toBeNull();
});

test('gives up on a claim that the lock outlasts', async () => {
  const {send, response} = stream();
  const {requests} = await open(response);
  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  await requests();
  fireEvent.blur(window);
  vi.useFakeTimers({toFake: ['setTimeout', 'clearTimeout']});
  send(ready);
  await requests();
  await act(async () => vi.advanceTimersByTimeAsync(15_000));
  vi.useRealTimers();

  await screen.findByText(uncertain, {}, {timeout: 5000});
  expect(screen.queryByTitle('Document download')).toBeNull();
});

test('offers manual recovery after a failed check at readiness', async () => {
  const {send, response} = stream();
  const check = vi.fn<typeof signedIn>(signedIn);
  const {requests} = await open(response, check);
  check.mockImplementationOnce(() => new Response(null, {status: 503}));
  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  send(ready);
  const retry = await screen.findByRole('button', {name: 'Check again'});
  expect(screen.queryByRole('textbox')).toBeNull();
  expect(screen.queryByTitle('Document download')).toBeNull();
  fireEvent.click(retry);
  await screen.findByText(uncertain, {}, {timeout: 10000});
  expect((await requests()).filter((r) => r.method === 'POST')).toHaveLength(1);
});

test('rejects a release that arrives before the readiness check finishes', async () => {
  const {send, end, response} = stream();
  const check = vi.fn<() => Response | Promise<Response>>(signedIn);
  const {requests} = await open(response, check);
  const pending = later();
  check.mockImplementationOnce(() => pending.answer);
  const initial = check.mock.calls.length;
  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  send(ready);
  await waitFor(() => expect(check).toHaveBeenCalledTimes(initial + 1));
  send('released\n');
  end();
  await requests();
  pending.send(signedIn());
  await screen.findByText(uncertain, {}, {timeout: 10000});
  expect(screen.queryByText(requested)).toBeNull();
  expect(screen.queryByTitle('Document download')).toBeNull();
});

/** A PDF asked for, then ready only after the tab was left. */
async function readyWhileAway() {
  const {send, end, response} = stream();
  const check = vi.fn<() => Response | Promise<Response>>(signedIn);
  const {requests} = await open(response, check);
  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  await requests();
  const initial = check.mock.calls.length;
  fireEvent.blur(window);
  send(ready);
  await requests();
  // Not even verified before the tab's own check.
  expect(check).toHaveBeenCalledTimes(initial);
  async function posts() {
    return (await requests()).filter((r) => r.method === 'POST');
  }
  return {send, end, check, posts};
}

test('claims a download once, when the check on return passes', async () => {
  const {send, end, check, posts} = await readyWhileAway();
  const pending = later();
  check.mockImplementationOnce(() => pending.answer);
  fireEvent.focus(window);
  await posts();
  expect(screen.queryByTitle('Document download')).toBeNull();

  pending.send(signedIn());
  await screen.findByTitle('Document download');
  send('released\n');
  end();

  await screen.findByText(requested);
  expect(await posts()).toHaveLength(1);
});

test('claims nothing if the tab is left during the verification', async () => {
  const {send, response} = stream();
  const check = vi.fn<() => Response | Promise<Response>>(signedIn);
  const {requests} = await open(response, check);
  const pending = later();
  check.mockImplementationOnce(() => pending.answer);
  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  send(ready);
  await requests();

  fireEvent.blur(window);
  pending.send(signedIn());
  await requests();

  expect(screen.queryByTitle('Document download')).toBeNull();
});

function takenOver() {
  const other = {...person, account_tag: 'b'.repeat(64)};
  return Response.json({sign_in: true, person: other});
}

test('claims nothing when the final check names another account', async () => {
  const {send, response} = stream();
  const check = vi.fn<() => Response>(signedIn);
  const {requests} = await open(response, check);
  check.mockImplementation(takenOver);

  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  send(ready);
  await requests();

  expect(screen.queryByTitle('Document download')).toBeNull();
});

test('claims nothing for an account that took the session over', async () => {
  const {check, posts} = await readyWhileAway();
  check.mockImplementation(takenOver);

  fireEvent.focus(window);

  await posts();
  expect(screen.queryByTitle('Document download')).toBeNull();
  expect(screen.queryByText(requested)).toBeNull();
  expect(await posts()).toHaveLength(1);
});

test('discards on account_changed even when rechecking fails', async () => {
  const check = vi.fn<typeof signedIn>(signedIn);
  const {requests} = await open(
    Response.json(
      {code: 'account_changed', message: 'Account changed.'},
      {status: 403},
    ),
    check,
  );
  check.mockImplementationOnce(() => new Response(null, {status: 503}));
  fireEvent.click(screen.getByRole('button', {name: 'Download PDF'}));
  const retry = await screen.findByRole('button', {name: 'Check again'});
  expect(screen.queryByRole('textbox')).toBeNull();
  fireEvent.click(retry);
  const field = await screen.findByRole<HTMLTextAreaElement>('textbox', {
    name: 'Client',
  });
  expect(field.value).toBe('');
  expect(screen.queryByTitle('Document download')).toBeNull();
  expect((await requests()).filter((r) => r.method === 'POST')).toHaveLength(1);
});
