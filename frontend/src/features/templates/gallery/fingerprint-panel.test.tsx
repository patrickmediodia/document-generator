/* Checks the shared fingerprint panel and clipboard feedback. */
// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {summary} from '@/lib/api-answers.test-helper';
import {hasFocus, renderPage, resetPage} from '../gallery.test-helper';
import {FingerprintPanel} from './fingerprint-panel';
import {useFingerprint} from './use-fingerprint';
import type {ReactElement} from 'react';

afterEach(resetPage);

const invoice = summary('Invoice');

function Example(): ReactElement {
  return <FingerprintPanel template={invoice} panel={useFingerprint()} />;
}

function button(name: string) {
  return screen.getByRole('button', {name});
}

function openCard(writeText?: (text: string) => Promise<void>) {
  renderPage(() => Response.error(), <Example />);
  vi.stubGlobal('navigator', {clipboard: writeText && {writeText}});
  fireEvent.click(button('Fingerprint'));
}

test('shows the selected upload without naming the algorithm', () => {
  openCard();
  const card = screen.getByRole('group', {name: 'Fingerprint'});
  expect(screen.getByRole('code').textContent).toBe(invoice.sha256);
  expect(card.textContent).not.toMatch(/sha/iu);
  expect(screen.getByRole('heading', {name: 'Fingerprint'})).toBeDefined();
  expect(card.textContent).not.toContain('Uploaded');
  expect(button('Copy fingerprint').textContent).toBe('');
  expect(screen.getByRole('status').textContent).toBe('');
});

test('confirms only the latest write and clears feedback between attempts', async () => {
  let finish!: () => void;
  let finishStale!: () => void;
  const pending = new Promise<void>((resolve) => {
    finish = resolve;
  });
  const stale = new Promise<void>((resolve) => {
    finishStale = resolve;
  });
  const write = vi
    .fn<() => Promise<void>>()
    .mockResolvedValueOnce()
    .mockReturnValueOnce(stale)
    .mockReturnValueOnce(pending);
  openCard(write);
  const copy = button('Copy fingerprint');
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(copy);
  await screen.findByText('Copied');
  expect(write.mock.calls).toStrictEqual([[invoice.sha256]]);
  fireEvent.click(copy);
  expect(screen.getByRole('status').textContent).toBe('');
  fireEvent.click(copy);
  await act(async () => {
    finishStale();
    await stale;
  });
  expect(screen.getByRole('status').textContent).toBe('');
  fireEvent.click(button('Hide fingerprint'));
  fireEvent.click(button('Fingerprint'));
  await act(async () => {
    finish();
    await pending;
  });
  expect(screen.getByRole('status').textContent).toBe('');
});

test.each([
  {browser: 'refuses', write: () => Promise.reject(new Error('Denied'))},
  {browser: 'has no clipboard', write: undefined},
])('offers manual copying when the browser $browser', async ({write}) => {
  openCard(write);
  fireEvent.click(button('Copy fingerprint'));
  await screen.findByText('Select the fingerprint to copy it manually.');
  expect(screen.getByRole('code').textContent).toBe(invoice.sha256);
});

test('lets the pointer reach the card without moving focus and pins on click', async () => {
  openCard();
  const trigger = button('Fingerprint');
  fireEvent.click(trigger);
  fireEvent.pointerOver(trigger, {pointerType: 'mouse'});
  const copy = button('Copy fingerprint');
  expect(hasFocus(copy)).toBe(false);
  fireEvent.pointerOut(trigger, {relatedTarget: copy});
  expect(copy.isConnected).toBe(true);
  fireEvent.pointerOut(copy);
  await waitFor(() => expect(screen.queryByRole('code')).toBeNull());
  fireEvent.pointerOver(trigger, {pointerType: 'mouse'});
  fireEvent.click(trigger);
  fireEvent.pointerOut(trigger);
  expect(screen.getByRole('code').textContent).toBe(invoice.sha256);
  fireEvent.pointerDown(document.body);
  expect(screen.queryByRole('code')).toBeNull();
});

test('returns focus on Escape and Hide, dismisses on focus leaving', () => {
  openCard();
  const trigger = button('Fingerprint');
  button('Copy fingerprint').focus();
  fireEvent.keyDown(button('Copy fingerprint'), {key: 'Escape'});
  expect(hasFocus(trigger)).toBe(true);
  expect(screen.queryByRole('code')).toBeNull();
  fireEvent.click(trigger);
  const hide = button('Hide fingerprint');
  hide.focus();
  fireEvent.click(hide);
  expect(hasFocus(trigger)).toBe(true);
  fireEvent.click(trigger);
  fireEvent.blur(trigger, {relatedTarget: document.body});
  expect(screen.queryByRole('code')).toBeNull();
});

test('reveals on focus and stays open until both focus and pointer leave', async () => {
  renderPage(() => Response.error(), <Example />);
  const trigger = button('Fingerprint');
  fireEvent.focus(trigger);
  expect(screen.getByRole('code').textContent).toBe(invoice.sha256);
  fireEvent.pointerOver(trigger, {pointerType: 'mouse'});
  fireEvent.blur(trigger, {relatedTarget: document.body});
  expect(screen.getByRole('code').textContent).toBe(invoice.sha256);
  fireEvent.pointerOut(trigger);
  await waitFor(() => expect(screen.queryByRole('code')).toBeNull());
});
