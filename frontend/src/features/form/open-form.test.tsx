// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor} from '@testing-library/react';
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
  return screen.findByRole('heading', {level: 1, name});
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

  const top = await screen.findByRole('heading', {level: 1});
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
  expect(fetch).not.toHaveBeenCalled();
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

test('shows that it loads, then why it failed, and tries again', async () => {
  let answer = Response.json(
    {code: 'storage_unavailable', message: 'The store is busy.'},
    {status: 503},
  );
  const {announce} = renderApp(() => answer, address);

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
    (_request, init) =>
      new Promise((_resolve, reject) => {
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
