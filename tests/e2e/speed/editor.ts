/* Times typing and equivalent PDF requests in the original form. */
import {setTimeout as sleep} from 'node:timers/promises';

import type {Browser} from '@playwright/test';

import type {Lease} from './agreements.ts';
import {edits} from './cadence.ts';

// Playwright serializes this function into each tab.
function watch(lease: Lease) {
  let visible = document.visibilityState === 'visible';
  document.addEventListener('visibilitychange', () => {
    visible = false;
  });
  const box = document.querySelector('form textarea');
  if (!(box instanceof HTMLTextAreaElement)) {
    throw Error('Missing first field');
  }
  const pending: Promise<Sample>[] = [];
  let current = new AbortController();
  function valid(response: Response, bytes: ArrayBuffer) {
    return (
      response.ok &&
      response.headers.get('content-type') === 'application/pdf' &&
      new TextDecoder().decode(bytes.slice(0, 5)) === '%PDF-'
    );
  }
  async function measure(marker: string, signal: AbortSignal) {
    const start = performance.now();
    await new Promise<void>((resolve) => {
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          resolve();
        });
      });
    });
    const key = performance.now() - start;
    await new Promise<void>((resolve) => {
      setTimeout(resolve, Math.max(0, 1000 - key));
    });
    const sent = performance.now();
    let result = 'cancelled';
    if (!signal.aborted && document.visibilityState === 'visible') {
      try {
        const response = await fetch(lease.path, {
          method: 'POST',
          headers: {'content-type': 'application/json'},
          body: JSON.stringify({answers: {[lease.field]: marker}}),
          signal: AbortSignal.any([signal, AbortSignal.timeout(60000)]),
        });
        const bytes = await response.arrayBuffer();
        result = valid(response, bytes) ? 'pdf' : `rejected-${response.status}`;
      } catch (error) {
        result =
          error instanceof DOMException && error.name === 'AbortError'
            ? 'cancelled'
            : 'failed';
      }
    }
    return {
      key,
      service: performance.now() - sent,
      elapsed: performance.now() - start,
      result,
    };
  }
  box.addEventListener('input', () => {
    current.abort();
    current = new AbortController();
    pending.push(measure(box.value, current.signal));
  });
  return async () => ({samples: await Promise.all(pending), visible});
}

interface Sample {
  key: number;
  service: number;
  elapsed: number;
  result: string;
}
export interface Editor {
  opened: number;
  play: (
    count: number,
    zero: number,
  ) => Promise<{samples: Sample[]; lag: number[]; visible: boolean}>;
}

export async function openEditor(
  browser: Browser,
  lease: Lease,
  {baseURL, index}: {baseURL: string; index: number},
): Promise<Editor> {
  const start = performance.now();
  const page = await browser.newPage({baseURL});
  await page.goto(`/templates/${lease.id}`);
  const box = page.locator('form textarea').first();
  await box.fill(`Editor${index}`);
  const opened = performance.now() - start;
  const finish = await page.evaluateHandle(watch, lease);
  return {
    opened,
    async play(count: number, zero: number) {
      const lag = [];
      for (const offset of edits(count, index)) {
        const due = zero + offset;
        await sleep(Math.max(0, due - performance.now()));
        lag.push(performance.now() - due);
        await page.keyboard.press('a');
      }
      const report = await finish.evaluate(async (collect) => collect());
      if (!report.visible) {
        throw Error('Hidden tab');
      }
      return {...report, lag};
    },
  };
}
