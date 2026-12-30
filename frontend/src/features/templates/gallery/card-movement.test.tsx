// @vitest-environment jsdom

import {fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  idOf,
  listOf,
  noContent,
  restoredAnswer,
  summary,
} from '@/lib/api-answers.test-helper';
import {
  galleryMessage,
  hasFocus,
  renderGallery,
  resetPage,
} from '../gallery.test-helper';

afterEach(async () => {
  await resetPage();
  vi.restoreAllMocks();
  Reflect.deleteProperty(Element.prototype, 'animate');
});

const names = ['Invoice', 'Lease', 'Offer'];
const templates = names.map((name) => summary(name));

/**
 * jsdom lays nothing out, so this stands in for a gallery with this many
 * columns of cards.
 */
function layOut(columns: number) {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(
    function place(this: Element) {
      if (this.tagName !== 'LI') {
        return new DOMRect(0, 0, 800, 600);
      }
      const index = screen
        .getAllByRole('listitem', {hidden: true})
        .findIndex((item) => item === this);
      const column = index % columns;
      const row = Math.floor(index / columns);
      return new DOMRect(column * 200, row * 200, 180, 180);
    },
  );
}

/** Movements that never end, so that nothing here can wait for one. */
function recordMovements() {
  const movements: {
    element: Element;
    frames: unknown[];
    cancel: ReturnType<typeof vi.fn<() => void>>;
  }[] = [];
  // jsdom has no `animate` of its own.
  Object.assign(Element.prototype, {
    animate(this: Element, frames: unknown[]) {
      const movement = {element: this, frames, cancel: vi.fn<() => void>()};
      movements.push(movement);
      return movement;
    },
  });
  return movements;
}

async function openGallery({columns = 3, reducedMotion = false} = {}) {
  const binned = new Set<string>();
  renderGallery((request) => {
    if (request.startsWith('DELETE')) {
      binned.add(request.slice(request.lastIndexOf('/') + 1));
      return noContent();
    }
    if (request.startsWith('POST')) {
      binned.delete(idOf('Invoice'));
      return restoredAnswer(summary('Invoice'));
    }
    return listOf(...templates.filter(({id}) => !binned.has(id)));
  });
  if (reducedMotion) {
    vi.stubGlobal('matchMedia', () => ({
      matches: true,
      addEventListener: vi.fn<() => void>(),
      removeEventListener: vi.fn<() => void>(),
    }));
  }
  layOut(columns);
  const movements = recordMovements();
  await screen.findByRole('button', {name: 'Delete Invoice'});
  return movements;
}

function press(name: string) {
  const button = screen.getByRole('button', {name});
  button.focus();
  fireEvent.click(button, {detail: 1});
}

async function remove(name: string) {
  press(`Delete ${name}`);
  await screen.findByText(`"${name}" is in the recycle bin.`);
}

type Movements = Awaited<ReturnType<typeof openGallery>>;

/** The pictures that cards have left behind to fade. */
function pictures(movements: Movements) {
  return movements
    .map(({element}) => element)
    .filter((element) => element.getAttribute('aria-hidden') === 'true');
}

/** What the movements of the card with this name start from. */
function startsOf(movements: Movements, name: string) {
  return movements
    .filter(
      ({element}) =>
        element.tagName === 'LI' && element.textContent.includes(name),
    )
    .map(({frames}) => frames[0]);
}

test('fades a picture of the card, out of reach, and waits for nothing', async () => {
  const movements = await openGallery();

  await remove('Invoice');

  const [picture] = pictures(movements);
  expect(picture?.isConnected).toBe(true);
  expect(picture?.hasAttribute('inert')).toBe(true);
  expect(picture?.textContent).toContain('Invoice');
  expect(screen.queryByRole('link', {name: 'Invoice'})).toBeNull();
  await waitFor(() => expect(hasFocus(galleryMessage())).toBe(true));
});

test('uses the layout when deletion succeeds and stops on unmount', async () => {
  let listed = templates;
  const gallery = renderGallery((request) => {
    if (request.startsWith('DELETE')) {
      layOut(1);
      listed = templates.slice(1);
      return noContent();
    }
    return listOf(...listed);
  });
  layOut(3);
  const movements = recordMovements();
  await screen.findByRole('button', {name: 'Delete Invoice'});

  await remove('Invoice');

  expect(startsOf(movements, 'Lease')).toStrictEqual([
    {transform: 'translate(0px, 200px)', zIndex: 1},
  ]);
  gallery.unmount();
  expect(movements.every(({cancel}) => cancel.mock.calls.length > 0)).toBe(
    true,
  );
  expect(pictures(movements)[0]?.isConnected).toBe(false);
});

test('slides the cards that stay in their row', async () => {
  const movements = await openGallery({columns: 3});

  await remove('Invoice');

  expect(startsOf(movements, 'Lease')).toStrictEqual([
    {transform: 'translate(200px, 0px)', zIndex: 1},
  ]);
});

test('fades in a card that changes rows, so that it crosses no other', async () => {
  const movements = await openGallery({columns: 2});

  await remove('Invoice');

  expect(startsOf(movements, 'Offer')).toStrictEqual([
    {opacity: 0, pointerEvents: 'none'},
  ]);
});

test('slides the cards up in one column, where they cross no other', async () => {
  const movements = await openGallery({columns: 1});

  await remove('Invoice');

  expect(startsOf(movements, 'Offer')).toStrictEqual([
    {transform: 'translate(0px, 200px)', zIndex: 1},
  ]);
});

test('ends the last movement when the next template is deleted', async () => {
  const movements = await openGallery();
  await remove('Invoice');
  const first = [...movements];
  const [picture] = pictures(movements);

  await remove('Lease');

  expect(picture?.isConnected).toBe(false);
  expect(first.every(({cancel}) => cancel.mock.calls.length > 0)).toBe(true);
  expect(pictures(movements).filter((left) => left.isConnected)).toHaveLength(
    1,
  );
});

test('brings the card back at once while its picture still fades', async () => {
  const movements = await openGallery();
  await remove('Invoice');
  const [picture] = pictures(movements);

  press('Undo');

  await screen.findByText('"Invoice" is back.');
  expect(picture?.isConnected).toBe(false);
  expect(startsOf(movements, 'Invoice').at(-1)).toStrictEqual({
    opacity: 0,
    pointerEvents: 'none',
    transform: 'scale(0.92)',
  });
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('link', {name: 'Invoice'}))).toBe(true),
  );
});

test('fades in the card that comes back, also before it is in view', async () => {
  const movements = await openGallery();
  await remove('Invoice');
  // Every card is now below the window.
  vi.stubGlobal('innerHeight', -1);

  press('Undo');

  await screen.findByText('"Invoice" is back.');
  expect(startsOf(movements, 'Invoice')).toHaveLength(1);
});

test('moves nothing when the person asks for less motion', async () => {
  const movements = await openGallery({reducedMotion: true});

  await remove('Invoice');
  press('Undo');

  await screen.findByText('"Invoice" is back.');
  expect(movements).toStrictEqual([]);
});

test('moves nothing for a search', async () => {
  const movements = await openGallery();

  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'Lease'}});

  expect(screen.queryByRole('link', {name: 'Invoice'})).toBeNull();
  expect(movements).toStrictEqual([]);
});

function watchRedraws(message: string) {
  const redraws: {isTold: boolean; isThere: boolean}[] = [];
  const observer = new MutationObserver(() => {
    redraws.push({
      isTold: screen.queryByText(message) !== null,
      isThere: screen.queryByRole('button', {name: 'Delete Invoice'}) !== null,
    });
  });
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  return redraws;
}

test('takes the card away in the redraw that says so', async () => {
  await openGallery();
  const redraws = watchRedraws('"Invoice" is in the recycle bin.');

  await remove('Invoice');

  expect(redraws.filter((now) => now.isTold === now.isThere)).toStrictEqual([]);
});

test('brings the card back in the redraw that says so', async () => {
  await openGallery();
  await remove('Invoice');
  const redraws = watchRedraws('"Invoice" is back.');

  press('Undo');
  await screen.findByText('"Invoice" is back.');

  expect(redraws.filter((now) => now.isTold !== now.isThere)).toStrictEqual([]);
});

test('respects focus moved to Search before Undo completes', async () => {
  await openGallery();
  await remove('Invoice');
  press('Undo');
  const search = screen.getByRole('searchbox');
  search.focus();

  await screen.findByText('"Invoice" is back.');
  expect(hasFocus(search)).toBe(true);
});
