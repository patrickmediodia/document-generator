// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {hasFocus} from '../templates/gallery.test-helper';
import {
  goTo,
  library,
  listResponse,
  renderApp,
  resetApp,
  templateId,
  templateResponse,
  text,
} from './form.test-helper';

const address = `#/templates/${templateId}`;

afterEach(resetApp);

async function heading(name: string) {
  return screen.findByText(name, {selector: 'h1'});
}

test('a card links to its form, which takes focus and names the tab', async () => {
  renderApp(library([text('Name')]));
  const link = await screen.findByRole('link', {name: 'Offer'});
  expect(link.getAttribute('href')).toBe(address);

  await goTo(address);

  const title = await heading('Offer');
  // Effects focus the heading and name the tab, just after it appears.
  await waitFor(() => expect(hasFocus(title)).toBe(true));
  expect(document.title).toBe('Offer - Documents Generator');
});

test('going back focuses the card, and restores the title', async () => {
  renderApp(library([text('Name')]));
  await screen.findByRole('link', {name: 'Offer'});
  const {title} = document;
  await goTo(address);
  await heading('Offer');

  await goTo('#/');

  const link = await screen.findByRole('link', {name: 'Offer'});
  await waitFor(() => expect(hasFocus(link)).toBe(true));
  expect(document.title).toBe(title);
});

test('going back to a card that is gone focuses the heading', async () => {
  let templates = listResponse([text('Name')]);
  renderApp(
    (request) =>
      request === 'GET /api/templates'
        ? templates
        : templateResponse([text('Name')]),
    address,
  );
  await heading('Offer');
  templates = Response.json({templates: []});

  await goTo('#/');

  const top = await screen.findByRole('heading', {name: 'Templates'});
  await waitFor(() => expect(hasFocus(top)).toBe(true));
});

test.each(['', '#/', '#/templates', '#/templates/a/b', '#elsewhere'])(
  'the address "%s" shows the gallery',
  async (other) => {
    renderApp(library([text('Name')]), other);

    await expect(
      screen.findByRole('link', {name: 'Offer'}),
    ).resolves.toBeDefined();
  },
);

test('an address with an invalid ID is not found, without a request', async () => {
  const {fetch} = renderApp(library([]), '#/templates/nothing');

  await expect(
    screen.findByRole('heading', {name: 'Template not found'}),
  ).resolves.toBeDefined();
  expect(screen.getByText('It may have been deleted.')).toBeDefined();
  expect(screen.getByRole('link', {name: 'Back to templates'})).toBeDefined();
  expect(fetch.mock.calls.map(([url]) => url)).toStrictEqual([
    '/api/templates',
  ]);
});

test('a deleted template is not found', async () => {
  renderApp(
    () =>
      Response.json(
        {code: 'template_not_found', message: 'Gone.'},
        {status: 404},
      ),
    address,
  );

  await expect(
    screen.findByRole('heading', {name: 'Template not found'}),
  ).resolves.toBeDefined();
});

test('a template in the recycle bin is not found', async () => {
  renderApp(
    () =>
      Response.json(
        {code: 'template_in_recycle_bin', message: 'Binned.'},
        {status: 404},
      ),
    address,
  );

  await expect(
    screen.findByRole('heading', {name: 'Template not found'}),
  ).resolves.toBeDefined();
});

test('shows that it loads, then why it failed, and tries again', async () => {
  let answer = Response.json(
    {code: 'storage_unavailable', message: 'The store is busy.'},
    {status: 503},
  );
  const {announce} = renderApp(
    (request) =>
      request === 'GET /api/templates'
        ? listResponse([text('Name')])
        : answer.clone(),
    address,
  );

  await expect(screen.findByText('Loading template…')).resolves.toBeDefined();
  await screen.findByRole('heading', {name: "Couldn't load this template"});
  expect(screen.getByText('The store is busy.')).toBeDefined();
  expect(announce).toHaveBeenCalledWith('Loading template…', expect.anything());

  answer = templateResponse([text('Name')]);
  fireEvent.click(screen.getByRole('button', {name: 'Try again'}));

  await expect(heading('Offer')).resolves.toBeDefined();
});

test('gives up on loading after 10 seconds', async () => {
  vi.useFakeTimers();
  renderApp(
    (request, init) =>
      request === 'GET /api/templates'
        ? listResponse([text('Name')])
        : new Promise((_resolve, reject) => {
            init.signal?.addEventListener('abort', () =>
              reject(new DOMException('Aborted', 'AbortError')),
            );
          }),
    address,
  );
  // Lets the form's code arrive.
  await vi.dynamicImportSettled();

  await act(() => vi.advanceTimersByTimeAsync(10_000));

  expect(
    screen.getByText('Check that the app is running, then try again.'),
  ).toBeDefined();
});

function close() {
  // Role queries are slow with two layers on the page.
  return screen.getByLabelText('Close');
}

/** Waits until the address is the gallery's and the form's drawer is gone. */
async function expectClosed() {
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(window.location.hash).toBe('#/');
}

test('opens in a drawer over the gallery, named by the template', async () => {
  renderApp(library([text('Name')]), address);

  const drawer = await screen.findByRole('dialog', {name: 'Offer'});

  within(drawer).getByRole('textbox', {name: 'Name'});
  await expect(
    screen.findByRole('link', {name: 'Offer', hidden: true}),
  ).resolves.toBeDefined();
});

test('the Close button goes back to the gallery that the form was opened from', async () => {
  renderApp(library([text('Name')]));
  await screen.findByRole('link', {name: 'Offer'});
  await goTo(address);
  await screen.findByLabelText('Close');
  const back = vi.spyOn(window.history, 'back');

  // The second press comes before the address has changed.
  const button = close();
  fireEvent.click(button);
  fireEvent.click(button);

  await waitFor(() => expect(window.location.hash).toBe(''));
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  const link = screen.getByText('Offer', {selector: 'a'});
  await waitFor(() => expect(hasFocus(link)).toBe(true));
  expect(back).toHaveBeenCalledOnce();
  back.mockRestore();
});

test('closing replaces the address of a form that was opened directly', async () => {
  renderApp(library([text('Name')]), address);
  await heading('Offer');
  const entries = window.history.length;

  fireEvent.click(close());

  await expectClosed();
  expect(window.history).toHaveLength(entries);
});

test.each([
  {
    state: 'loading',
    title: 'Template',
    of: async () =>
      new Promise<Response>(() => {
        // Never answers.
      }),
  },
  {
    state: 'failed',
    title: "Couldn't load this template",
    of: () => Response.error(),
  },
])('can be closed while the template is $state', async ({title, of}) => {
  renderApp(
    (request) =>
      request === 'GET /api/templates' ? listResponse([text('Name')]) : of(),
    address,
  );
  await screen.findByRole('dialog', {name: title});

  fireEvent.click(close());

  await expectClosed();
  expect(window.location.hash).toBe('#/');
});

test('a delete dialog that a form covered does not come back', async () => {
  renderApp(library([text('Name')]));
  fireEvent.click(await screen.findByRole('button', {name: 'Delete Offer'}));
  await screen.findByRole('alertdialog');
  await goTo(address);
  await heading('Offer');

  await goTo('#/');

  await expectClosed();
  expect(screen.queryByRole('alertdialog', {hidden: true})).toBeNull();
});
