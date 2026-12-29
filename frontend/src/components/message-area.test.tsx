// @vitest-environment jsdom
/* Checks message actions, replacement and the limit on long lists. */
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {stubColorScheme} from './color-scheme.test-helper';
import {MessageArea} from './message-area';
import type {Message} from './message';

beforeEach(() => {
  stubColorScheme(false);
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn<() => void>();
      disconnect = vi.fn<() => void>();
      unobserve = vi.fn<() => void>();
    },
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const dismiss = vi.fn<() => void>();
function area(message: Message<string> | undefined, id = 1) {
  return (
    <MessageArea
      id={id}
      message={message}
      onDismiss={dismiss}
      isBusy={(action) => action === 'retry'}
      fallbackRef={{current: null}}
    />
  );
}

test('keeps a busy action focusable and gives focus to its replacement', () => {
  const {rerender} = render(
    area({
      intent: 'error',
      title: 'Failed',
      actions: [{label: 'Retry', does: 'retry'}],
    }),
  );
  const retry = screen.getByRole('button', {name: 'Retry'});
  expect(retry.getAttribute('aria-disabled')).toBe('true');
  retry.focus();
  rerender(area({intent: 'success', title: 'Saved'}, 2));
  expect(screen.getByRole('group', {name: 'Saved'}).matches(':focus')).toBe(
    true,
  );
  expect(screen.getAllByRole('group')).toHaveLength(1);
});

test('lets a person close the message', async () => {
  const {rerender} = render(area({intent: 'info', title: 'Ready'}));
  fireEvent.click(screen.getByRole('button', {name: 'Dismiss'}));
  expect(dismiss).toHaveBeenCalledOnce();
  rerender(area(undefined));
  await waitFor(() => expect(screen.queryByRole('group')).toBeNull());
});

function lists(count: number) {
  render(
    area({
      intent: 'warning',
      title: 'Check',
      lists: [
        {title: 'First', items: ['A', 'B']},
        {title: 'Second', items: ['C', 'D'].slice(0, count - 2)},
      ],
    }),
  );
  expect(screen.getAllByRole('listitem')).toHaveLength(3);
}

test('shows three items without asking to expand', () => {
  lists(3);
  expect(screen.queryByRole('button', {name: /Show all/u})).toBeNull();
});

test('expands four items across two lists', () => {
  lists(4);
  fireEvent.click(screen.getByRole('button', {name: 'Show all 4 items'}));
  expect(screen.getAllByRole('listitem')).toHaveLength(4);
  expect(screen.getByRole('group').matches(':focus')).toBe(true);
});
