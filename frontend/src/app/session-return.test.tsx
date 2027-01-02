// @vitest-environment jsdom
/* Checks what a person sees and can do while a return to the tab is checked. */
import {fireEvent, screen, within} from '@testing-library/react';
import {afterEach, describe, expect, test, vi} from 'vitest';

import {
  chooseFiles,
  hasFocus,
  wordFile,
} from '@/features/templates/gallery.test-helper';
import {
  goTo,
  listResponse,
  renderApp,
  resetApp,
  templateId,
  documentResponse,
  templateResponse,
  text,
} from '@/features/form/form.test-helper';
import {later, refusal} from '@/lib/api-answers.test-helper';
import {appName} from '@/app-name.json';
import {person, signedIn} from '@/lib/session.test-helper';

afterEach(async () => {
  await resetApp();
  vi.restoreAllMocks();
});

const fields = [text('Name')];
const form = `/templates/${templateId}`;

function sessionOf(account: typeof person | null) {
  return Response.json({sign_in: true, person: account});
}

function binned() {
  const listed = {
    id: templateId,
    name: 'Offer',
    may_delete: true,
    uploaded_by: null,
    uploaded_at: '2026-12-20T12:00:00Z',
    deleted_at: '2026-12-20T12:00:00Z',
    days_left: 7,
    sha256: 'ab'.repeat(32),
    size: 500,
    field_count: 1,
  };
  return Response.json({templates: [listed]});
}

function open(
  address: string,
  template: () => Response | Promise<Response> = () => templateResponse(fields),
) {
  let session: () => Response | Promise<Response> = signedIn;
  const {requests} = renderApp(
    (request) => {
      if (request === 'GET /api/templates') {
        return listResponse(fields);
      }
      return request === 'GET /api/recycle-bin' ? binned() : template();
    },
    address,
    () => session(),
  );
  function holdNextCheck() {
    const check = later();
    session = () => {
      session = signedIn;
      return check.answer;
    };
    return check.send;
  }
  function answerNextCheck(answer: Response) {
    holdNextCheck()(answer);
  }
  function leaveAndReturn() {
    const answer = holdNextCheck();
    fireEvent.blur(window);
    fireEvent.focus(window);
    return answer;
  }
  async function writes() {
    return (await requests()).filter(({method}) => method !== 'GET');
  }
  return {requests, writes, holdNextCheck, answerNextCheck, leaveAndReturn};
}

async function nameField() {
  return screen.findByRole<HTMLTextAreaElement>('textbox', {name: 'Name'});
}

async function typeName() {
  const field = await nameField();
  fireEvent.change(field, {target: {value: 'Ada'}});
  field.focus();
  return field;
}

test('keeps the form, its answer and focus in view until the check passes', async () => {
  const {leaveAndReturn} = open(form);
  const field = await typeName();

  fireEvent.blur(window);
  expect(screen.getByRole('textbox', {name: 'Name'})).toBe(field);
  const answer = leaveAndReturn();
  expect(screen.getByRole('textbox', {name: 'Name'})).toBe(field);
  expect(screen.queryByText(`Opening ${appName}…`)).toBeNull();
  expect(document.title).toBe(`Offer - ${appName}`);
  answer(signedIn());

  await expect.poll(() => hasFocus(field)).toBe(true);
  expect(field.value).toBe('Ada');
});

async function press(name: string) {
  fireEvent.click(await screen.findByRole('button', {name}));
}

const actions = {
  download: {
    address: form,
    ready: typeName,
    write: async () => press('Download Word file'),
  },
  upload: {
    address: '/',
    ready: async () => screen.findByRole('link', {name: 'Offer'}),
    write: async () => {
      await Promise.resolve();
      chooseFiles(wordFile('New.docx'));
    },
  },
  delete: {
    address: '/',
    ready: async () => screen.findByRole('link', {name: 'Offer'}),
    write: async () => press('Delete Offer'),
  },
  restore: {
    address: '/recycle-bin',
    ready: async () => screen.findByRole('button', {name: 'Restore Offer'}),
    write: async () => press('Restore Offer'),
  },
  'restore from the form': {
    address: form,
    ready: async () => screen.findByRole('button', {name: 'Restore template'}),
    write: async () => press('Restore template'),
  },
  'deletion for good': {
    address: '/recycle-bin',
    ready: async () => press('Delete for good: Offer'),
    write: async () => {
      const dialog = await screen.findByRole('alertdialog');
      fireEvent.click(
        within(dialog).getByRole('button', {name: 'Delete for good'}),
      );
    },
  },
};

function deletedTemplateFor(name: string) {
  return name === 'restore from the form'
    ? () => refusal(409, 'Deleted.', 'template_in_recycle_bin')
    : undefined;
}

async function signOutElsewhere() {
  const sibling = new BroadcastChannel('document-session');
  sibling.postMessage('leaving');
  sibling.close();
  await screen.findByText('Signing out…');
}

const endings = {
  'another account of the same name': () =>
    sessionOf({...person, account_tag: 'b'.repeat(64)}),
  'no session': () => sessionOf(null),
  'a failed check': () => Response.error(),
};

test.each(Object.entries(actions))(
  'sends a %s pressed during the check once, after it passes',
  async (name, {address, ready, write}) => {
    const page = open(address, deletedTemplateFor(name));
    await ready();
    const answer = page.leaveAndReturn();

    await write();
    expect(await page.writes()).toHaveLength(0);
    answer(signedIn());

    await expect.poll(async () => (await page.writes()).length).toBe(1);
  },
);

test('sends one request for two presses during the check', async () => {
  const page = open('/');
  await screen.findByRole('link', {name: 'Offer'});
  const answer = page.leaveAndReturn();

  await press('Delete Offer');
  await press('Delete Offer');
  answer(signedIn());

  await expect.poll(async () => (await page.writes()).length).toBe(1);
});

describe.each(Object.entries(actions))(
  'a %s pressed during the check',
  (name, {address, ready, write}) => {
    async function pressed() {
      const page = open(address, deletedTemplateFor(name));
      await ready();
      const answer = page.leaveAndReturn();
      await write();
      return {...page, answer};
    }

    test.each(Object.entries(endings))(
      'is never sent after %s',
      async (_ending, respond) => {
        const page = await pressed();

        page.answer(respond());

        await page.requests();
        expect(await page.writes()).toHaveLength(0);
      },
    );

    test('is never sent after a sign-out elsewhere', async () => {
      const page = await pressed();

      await signOutElsewhere();
      page.answer(signedIn());

      expect(await page.writes()).toHaveLength(0);
    });
  },
);

test.each([
  {
    answer: 'another account of the same name',
    respond: () => sessionOf({...person, account_tag: 'b'.repeat(64)}),
  },
  {answer: 'no session', respond: () => sessionOf(null)},
  {answer: 'a failure', respond: () => Response.error()},
])('clears or hides the answer on $answer', async ({respond}) => {
  const {leaveAndReturn} = open(form);
  const field = await typeName();

  leaveAndReturn()(respond());

  await expect
    .poll(() => screen.queryByRole('textbox', {name: 'Name'}) === field)
    .toBe(false);
});

test('keeps the question about a template that another member restored meanwhile', async () => {
  let isBinned = true;
  const {requests} = renderApp(
    () => (isBinned ? binned() : Response.json({templates: []})),
    '/recycle-bin',
    signedIn,
  );
  await press('Delete for good: Offer');
  const dialog = await screen.findByRole('alertdialog');
  isBinned = false;

  fireEvent.blur(window);
  fireEvent.focus(window);

  await expect.poll(async () => (await requests()).length).toBe(2);
  await requests();
  expect(dialog.isConnected).toBe(true);
});

function leaving() {
  const event = new Event('beforeunload', {cancelable: true});
  window.dispatchEvent(event);
  return event.defaultPrevented;
}

async function failedCheck(page: ReturnType<typeof open>) {
  page.leaveAndReturn()(Response.error());
  return screen.findByRole('button', {name: 'Check again'});
}

test('asks before leaving, and says answers are kept, while a failed check hides a form', async () => {
  const page = open(form);
  await typeName();

  await failedCheck(page);

  expect(leaving()).toBe(true);
  expect(screen.getByRole('alert').textContent).toContain(
    'Your answers are still here. Don’t reload or close this tab.',
  );
});

test('keeps the answers at risk when a second check fails too', async () => {
  const page = open(form);
  await typeName();
  const again = await failedCheck(page);
  page.answerNextCheck(Response.error());

  fireEvent.click(again);
  await page.requests();

  await screen.findByRole('button', {name: 'Check again'});
  expect(leaving()).toBe(true);
  expect(screen.getByRole('alert').textContent).toContain(
    'Your answers are still here.',
  );
});

async function downloadCutOff() {
  const made = later();
  let reads = 0;
  const page = open(form, () => {
    reads += 1;
    return reads === 1 ? templateResponse(fields) : made.answer;
  });
  await typeName();
  await press('Download Word file');
  await expect.poll(async () => (await page.writes()).length).toBe(1);
  const again = await failedCheck(page);
  return {page, again, arrive: made.send};
}

test('lets a download go on under a failed check', async () => {
  const {again, arrive} = await downloadCutOff();

  fireEvent.click(again);
  await nameField();
  arrive(refusal(503, 'The app is busy.', 'busy'));

  expect(await screen.findByText(/The app is busy/u)).toBeDefined();
});

test('says that a download arriving under a failed check is unconfirmed', async () => {
  const {page, again, arrive} = await downloadCutOff();

  arrive(documentResponse());
  await page.requests();
  fireEvent.click(again);

  expect(
    await screen.findByText(/download may not have worked/u),
  ).toBeDefined();
});

test('lets an untouched form be left while a failed check hides it', async () => {
  const page = open(form);
  await nameField();

  await failedCheck(page);

  expect(leaving()).toBe(false);
});

test.each(['delete', 'restore', 'deletion for good'] as const)(
  'shows no failure for a %s dropped by a failed check',
  async (name) => {
    const {address, ready, write} = actions[name];
    const page = open(address);
    await ready();
    const answer = page.leaveAndReturn();
    await write();
    answer(Response.error());

    fireEvent.click(await screen.findByRole('button', {name: 'Check again'}));

    await expect
      .poll(() => screen.queryByRole('button', {name: 'Check again'}))
      .toBeNull();
    await page.requests();
    expect(screen.queryByText(/confirm|respond/iu)).toBeNull();
    expect(await page.writes()).toHaveLength(0);
  },
);

test('sends a file dropped on a window without focus', async () => {
  const page = open('/');
  await screen.findByRole('link', {name: 'Offer'});
  fireEvent.blur(window);

  fireEvent.drop(window, {
    dataTransfer: {types: ['Files'], files: [wordFile('New.docx')]},
  });

  await expect.poll(async () => (await page.writes()).length).toBe(1);
});

const changedNotice =
  'You’re signed in with a different account, so your answers were cleared.';
const other = {
  name: 'Alex',
  account_tag: 'b'.repeat(64),
  is_administrator: false,
};

async function returnAs(page: ReturnType<typeof open>) {
  page.leaveAndReturn()(Response.json({sign_in: true, person: other}));
  expect(await screen.findByText('Alex')).toBeDefined();
  return nameField();
}

test('says why answers were cleared when another account returns', async () => {
  const page = open(form);
  await typeName();

  const field = await returnAs(page);

  expect(field.value).toBe('');
  expect(await screen.findByText(changedNotice)).toBeDefined();
});

test('says nothing of another account when no answers were cleared', async () => {
  const page = open(form);
  await nameField();

  await returnAs(page);

  expect(screen.queryByText(changedNotice)).toBeNull();
});

test('says why answers were cleared when the server finds another account', async () => {
  let reads = 0;
  open(form, () => {
    reads += 1;
    return reads === 2
      ? refusal(403, 'Account changed.', 'account_changed')
      : templateResponse(fields);
  });
  await typeName();

  await press('Download Word file');

  expect(await screen.findByText(changedNotice)).toBeDefined();
});

test.each([
  {
    by: 'a visible document',
    fire: () => fireEvent(document, new Event('visibilitychange')),
  },
  {
    by: 'a page shown again',
    fire: () =>
      fireEvent(window, new PageTransitionEvent('pageshow', {persisted: true})),
  },
])('checks the session on a return by $by', async ({fire}) => {
  const page = open(form);
  await nameField();
  const answer = page.holdNextCheck();

  fire();
  answer(sessionOf(null));

  expect(await screen.findByRole('link', {name: /^Sign in/u})).toBeDefined();
});

test.each([
  {
    after: 'the page is hidden',
    leave: () => {
      fireEvent(window, new PageTransitionEvent('pagehide'));
    },
  },
  {
    after: 'the document is hidden',
    leave: () => {
      vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
      fireEvent(document, new Event('visibilitychange'));
    },
  },
])('holds a request until a return after $after', async ({leave}) => {
  const page = open(form);
  await typeName();

  leave();
  await actions.download.write();
  expect(await page.writes()).toHaveLength(0);
  fireEvent.focus(window);

  await expect.poll(async () => (await page.writes()).length).toBe(1);
});

test('stays locked when the check on return is answered to a tab left again', async () => {
  const page = open(form);
  await typeName();
  const answer = page.leaveAndReturn();
  await actions.download.write();

  fireEvent.blur(window);
  answer(signedIn());
  await page.requests();

  expect(await page.writes()).toHaveLength(0);
});

async function hearFromAnotherTab(message: string) {
  const sender = new BroadcastChannel('document-session');
  const listener = new BroadcastChannel('document-session');
  await new Promise((resolve) => {
    listener.onmessage = resolve;
    sender.postMessage(message);
  });
  sender.close();
  listener.close();
}

test('stays locked when another tab signs in while this one is away', async () => {
  const page = open(form);
  await typeName();
  fireEvent.blur(window);

  await hearFromAnotherTab('changed');
  await page.requests();
  await actions.download.write();
  await page.requests();

  expect(await page.writes()).toHaveLength(0);
});

test('keeps an answer through a check that stays failed for longer than unused data is kept', async () => {
  vi.useFakeTimers({shouldAdvanceTime: true});
  const page = open(form);
  const field = await typeName();
  const again = await failedCheck(page);

  await vi.advanceTimersByTimeAsync(6 * 60_000);
  fireEvent.click(again);

  function named() {
    return screen.queryByRole('textbox', {name: 'Name'});
  }
  await expect.poll(named).toBe(field);
  expect(field.value).toBe('Ada');
});

async function discardThenOpenALoadingForm() {
  const loading = later();
  let reads = 0;
  const page = open(form, () => {
    reads += 1;
    return reads === 1 ? templateResponse(fields) : loading.answer;
  });
  fireEvent.change(await nameField(), {target: {value: 'Ada'}});
  await goTo('/');
  await press('Discard answers');
  await expect
    .poll(() => screen.queryByRole('textbox', {name: 'Name', hidden: true}))
    .toBeNull();
  await goTo(`/templates/${templateId.replace(/.$/u, '2')}`);
  await screen.findByText('Loading template…');
  return {page, arrive: () => loading.send(templateResponse(fields))};
}

test('claims no answers after they were discarded', async () => {
  const {page} = await discardThenOpenALoadingForm();

  await failedCheck(page);

  expect(leaving()).toBe(false);
  expect(screen.getByRole('alert').textContent).not.toContain('answers');
});

test('reports nothing cleared for another account after answers were discarded', async () => {
  const {page, arrive} = await discardThenOpenALoadingForm();

  page.leaveAndReturn()(sessionOf(other));
  await screen.findByText('Alex');
  arrive();

  await nameField();
  expect(screen.queryByText(changedNotice)).toBeNull();
});

async function signInElsewhereWhileAway(account: typeof person) {
  const page = open(form);
  const field = await typeName();
  fireEvent.blur(window);
  page.answerNextCheck(sessionOf(account));
  await hearFromAnotherTab('changed');
  return {page, field};
}

test('clears a window left behind and opens it for another account that signed in elsewhere', async () => {
  const {field} = await signInElsewhereWhileAway(other);

  await screen.findByText('Alex');
  expect(field.isConnected).toBe(false);
  expect((await nameField()).value).toBe('');
  const {name} = person;
  expect(screen.queryByText(name, {exact: false})).toBeNull();
});

test('keeps a window left behind as it was when the same account signs in elsewhere', async () => {
  const {page, field} = await signInElsewhereWhileAway(person);
  await page.requests();

  expect(screen.getByRole('textbox', {name: 'Name'})).toBe(field);
  expect(field.value).toBe('Ada');
  expect(hasFocus(field)).toBe(true);
  await actions.download.write();
  await page.requests();
  expect(await page.writes()).toHaveLength(0);
});
