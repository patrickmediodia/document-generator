// @vitest-environment jsdom

import {fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {later} from '@/features/templates/api-answers.test-helper';
import {hasFocus} from '@/features/templates/gallery.test-helper';

import {
  library,
  renderApp,
  resetApp,
  templateId,
  templateResponse,
  text,
} from './form.test-helper';

afterEach(resetApp);

const fields = [text('Client')];
const currentId = '6f2b7c1e-0000-4000-8000-000000000002';

function refused(code: string, sameName?: string) {
  const same = sameName === undefined ? null : {id: currentId, name: sameName};
  return Response.json({code, message: 'No.', same_name: same}, {status: 404});
}

interface Story {
  /** The template of this name that is in the gallery. */
  sameName?: string;
  /** The name that the restored template gets. */
  restoredName?: string;
  restore?: () => Response | Promise<Response>;
  /** Whether the template is in the bin when the form loads. */
  binnedAtStart?: boolean;
}

/** A form whose template goes to the recycle bin, until it is restored. */
function openStory({
  sameName,
  restoredName = 'Offer',
  restore,
  binnedAtStart = false,
}: Story = {}) {
  let isBinned = binnedAtStart;
  let name = binnedAtStart ? restoredName : 'Offer';
  const base = library(fields, () => {
    isBinned = true;
    return refused('template_in_recycle_bin', sameName);
  });
  return renderApp((request, init) => {
    if (request === `POST /api/recycle-bin/${templateId}/restore`) {
      if (restore) {
        return restore();
      }
      isBinned = false;
      name = restoredName;
      return templateResponse(fields, restoredName);
    }
    if (request === `GET /api/templates/${currentId}`) {
      return templateResponse(fields, sameName);
    }
    if (request === `GET /api/templates/${templateId}`) {
      return isBinned
        ? refused('template_in_recycle_bin', sameName)
        : templateResponse(fields, name);
    }
    return base(request, init);
  }, `/templates/${templateId}`);
}

/** As in a browser, where a button that is pressed has focus. */
function press(name: string) {
  const button = screen.getByRole('button', {name});
  button.focus();
  fireEvent.click(button);
}

function client() {
  return screen.getByRole<HTMLInputElement>('textbox', {name: 'Client'});
}

/** Fills the form, and asks for a document of a template just deleted. */
async function downloadTooLate(story: Story = {}) {
  const page = openStory(story);
  await screen.findByRole('textbox', {name: 'Client'});
  fireEvent.change(client(), {target: {value: 'Ada'}});
  press('Download Word file');
  await screen.findByText('This template is in the recycle bin.');
  return page;
}

function diskIsFull() {
  return Response.json(
    {code: 'disk_full', message: 'The disk is full.'},
    {status: 503},
  );
}

function messageText() {
  return screen.getByRole('group').textContent;
}

test('offers to restore the template, and keeps the answers', async () => {
  await downloadTooLate();
  expect(messageText()).toContain(
    "The document can't be made. Your answers are still here.",
  );
  fireEvent.change(client(), {target: {value: 'Grace'}});

  press('Restore template');

  await screen.findByText('"Offer" is back.');
  expect(messageText()).toContain('You can download your document now.');
  expect(client().value).toBe('Grace');
  await waitFor(() => expect(hasFocus(screen.getByRole('group'))).toBe(true));
});

test('puts what to do before "Dismiss" for the keyboard', async () => {
  await downloadTooLate();

  const names = within(screen.getByRole('group'))
    .getAllByRole('button')
    .map((each) => each.getAttribute('aria-label') ?? each.textContent);

  expect(names).toStrictEqual(['Restore template', 'Dismiss']);
});

test('asks for the list after a restore in the form', async () => {
  const {requests} = await downloadTooLate();
  async function lists() {
    return (await requests()).filter(({path}) => path === '/api/templates')
      .length;
  }
  const before = await lists();

  press('Restore template');

  await screen.findByText('"Offer" is back.');
  expect(await lists()).toBe(before + 1);
});

test('takes the new name of a restored template', async () => {
  await downloadTooLate({sameName: 'Offer', restoredName: 'Offer (2)'});

  press('Restore old');

  await screen.findByText('Your template is back as "Offer (2)".');
  expect(messageText()).toContain(
    'Another template is called "Offer" now. You can download your document now.',
  );
  expect(screen.getByRole('heading', {level: 1}).textContent).toBe('Offer (2)');
});

test('offers the current template first, and asks before going', async () => {
  await downloadTooLate({sameName: 'Offer'});
  expect(messageText()).toContain(
    'Another template is called "Offer" now, and may have replaced this one. Your answers are still here.',
  );
  const current = screen.getByRole('link', {name: 'Open current'});
  expect(current.getAttribute('href')).toBe(`/templates/${currentId}`);

  fireEvent.click(current);

  const dialog = await screen.findByRole('dialog', {
    name: 'Close without saving?',
  });
  expect(
    within(dialog).getByText('Your answers in "Offer" will be lost.'),
  ).toBeDefined();
});

test('says that it was deleted for good when the restore is too late', async () => {
  await downloadTooLate({restore: () => refused('template_not_found')});

  press('Restore template');

  await screen.findByText('"Offer" was deleted for good.');
  expect(messageText()).toContain(
    'If you still have the Word file, upload it again. Copy any answers you need before you leave.',
  );
  expect(screen.getByRole('link', {name: 'Back to templates'})).toBeDefined();
  expect(client().value).toBe('Ada');
  expect(screen.queryByRole('button', {name: 'Restore template'})).toBeNull();
});

test('can try a failed restore again', async () => {
  await downloadTooLate({restore: diskIsFull});

  press('Restore template');

  await screen.findByText('Couldn\'t restore "Offer".');
  expect(messageText()).toContain('The disk is full.');
  expect(screen.getByRole('button', {name: 'Try again'})).toBeDefined();
});

test('announces a failed restore ahead of other speech', async () => {
  const {announce} = await downloadTooLate({restore: diskIsFull});

  press('Restore template');

  await waitFor(() =>
    expect(announce).toHaveBeenCalledWith(
      expect.stringContaining('Couldn\'t restore "Offer".'),
      {priority: 'high'},
    ),
  );
});

test('offers to restore at the address of a template in the bin', async () => {
  openStory({binnedAtStart: true});
  await screen.findByRole('heading', {
    name: 'This template is in the recycle bin',
  });
  expect(screen.getByText('Restore it to use it.')).toBeDefined();
  expect(screen.getByRole('link', {name: 'Back to templates'})).toBeDefined();

  press('Restore template');

  await screen.findByRole('textbox', {name: 'Client'});
  expect(screen.getByText('"Offer" is back.')).toBeDefined();
});

test('offers the current template first at the address too', async () => {
  openStory({binnedAtStart: true, sameName: 'Offer'});
  await screen.findByRole('link', {name: 'Open current'});

  expect(screen.getByRole('button', {name: 'Restore old'})).toBeDefined();
  expect(
    screen.getByText(
      'Another template is called "Offer" now, and may have replaced this one.',
    ),
  ).toBeDefined();
});

test('leaves focus where the person moved during a slow restore', async () => {
  const restore = later();
  await downloadTooLate({restore: async () => restore.answer});
  press('Restore template');
  const clear = screen.getByRole('button', {name: 'Clear answers'});
  clear.focus();

  restore.send(templateResponse(fields, 'Offer'));

  await screen.findByText('"Offer" is back.');
  expect(hasFocus(clear)).toBe(true);
});

test('hears the answer to a second try while the person types', async () => {
  const second = later();
  let tries = 0;
  await downloadTooLate({
    restore: () => {
      tries += 1;
      return tries === 1 ? diskIsFull() : second.answer;
    },
  });
  press('Restore template');
  await screen.findByText('Couldn\'t restore "Offer".');
  press('Try again');

  fireEvent.change(client(), {target: {value: 'Grace'}});
  second.send(templateResponse(fields, 'Offer (2)'));

  await screen.findByText('Your template is back as "Offer (2)".');
  expect(client().value).toBe('Grace');
});

test('keeps the message of a slow restore until its answer is there', async () => {
  const restore = later();
  await downloadTooLate({restore: async () => restore.answer});
  press('Restore template');

  press('Dismiss');
  restore.send(templateResponse(fields, 'Offer (2)'));

  await screen.findByText('Your template is back as "Offer (2)".');
  expect(
    screen.getByRole('heading', {level: 1, name: 'Offer (2)'}),
  ).toBeDefined();
});

test.each([
  ['Download Word file'],
  ['Download PDF'],
  ['Clear answers', 'Clear'],
])(
  'hears the answer to a slow restore after "%s" is pressed',
  async (...names) => {
    const restore = later();
    await downloadTooLate({
      sameName: 'Offer',
      restore: async () => restore.answer,
    });
    press('Restore old');

    for (const name of names) {
      press(name);
    }
    restore.send(templateResponse(fields, 'Offer (2)'));

    await screen.findByText('Your template is back as "Offer (2)".');
    expect(
      screen.getByRole('heading', {level: 1, name: 'Offer (2)', hidden: true}),
    ).toBeDefined();
    expect(
      screen
        .getByRole('button', {name: 'Download Word file', hidden: true})
        .hasAttribute('aria-disabled'),
    ).toBe(false);
  },
);

test('says an unanswered restore is unconfirmed', async () => {
  await downloadTooLate({restore: () => Response.error()});
  press('Restore template');
  await screen.findByText('Couldn\'t confirm that "Offer" was restored.');
  expect(messageText()).toContain("The app didn't respond.");
});

test('says the same at the address of a binned template', async () => {
  openStory({binnedAtStart: true, restore: () => Response.error()});
  await screen.findByRole('button', {name: 'Restore template'});
  press('Restore template');
  expect(
    await screen.findByText(
      "Restore it to use it. Couldn't confirm that it was restored. The app didn't respond.",
    ),
  ).toBeDefined();
});
