/* Replays edits beside uploads and explicit downloads in an isolated app. */
import {argv, stdout} from 'node:process';
import {setTimeout as sleep} from 'node:timers/promises';

import type {APIRequestContext} from '@playwright/test';
import {chromium, request} from '@playwright/test';

import {download, template, upload} from './agreements.ts';
import {edits, interval} from './cadence.ts';
import type {Editor} from './editor.ts';
import {openEditor} from './editor.ts';
import {receipts} from './receipts.ts';

function times(values: number[]) {
  const sorted = values.sort((a, b) => a - b);
  return {
    count: values.length,
    median:
      values.length === 0
        ? null
        : ((sorted[Math.floor((values.length - 1) / 2)] ?? 0) +
            (sorted[Math.floor(values.length / 2)] ?? 0)) /
          2,
    p95: sorted[Math.ceil(values.length * 0.95) - 1],
    max: sorted.at(-1),
  };
}

async function alongside(
  start: number,
  action: (i: number) => Promise<unknown>,
  done: Promise<unknown>,
) {
  const waits = [];
  for (let i = 0; ; i++) {
    const due = start + i * interval;
    if (
      await Promise.race([
        done.then(() => true),
        sleep(Math.max(0, due - performance.now()), false),
      ])
    ) {
      break;
    }
    waits.push(
      action(i).then(
        () => performance.now() - due,
        () => -1,
      ),
    );
  }
  const results = await Promise.all(waits);
  const successful = results.filter((value) => value >= 0);
  return {...times(successful), failed: results.length - successful.length};
}

function summarize({
  name,
  editors,
  reports,
  uploads,
  downloads,
}: {
  name: string;
  editors: Editor[];
  reports: Awaited<ReturnType<Editor['play']>>[];
  uploads: Awaited<ReturnType<typeof alongside>>;
  downloads: Awaited<ReturnType<typeof alongside>>;
}) {
  const samples = reports.flatMap((report) => report.samples);
  const success = samples.filter((sample) => sample.result === 'pdf');
  const count = editors.length;
  const result = receipts(samples, count * edits(count, 0).length);
  stdout.write(
    `${JSON.stringify({
      name,
      mode: argv[3],
      opened: times(editors.map((editor) => editor.opened)),
      lag: times(reports.flatMap((report) => report.lag)),
      key: times(samples.map((sample) => sample.key)),
      service: times(success.map((sample) => sample.service)),
      elapsed: times(success.map((sample) => sample.elapsed)),
      ...result,
      retries: 0,
      lastResponse: times(
        reports.flatMap((item) =>
          item.samples.slice(-1).map((sample) => sample.elapsed),
        ),
      ),
      uploads,
      downloads,
    })}\n`,
  );
  if (uploads.failed + downloads.failed > 0) {
    throw Error('Concurrent transfer failed');
  }
  if (result.missing !== 0) {
    throw Error('Lost input');
  }
  if (count === 20 && argv[3] !== 'diagnostic' && result.within < 95) {
    throw Error('Even before rendering, fewer than 95 PDFs arrived in time');
  }
}

async function prepare(sender: APIRequestContext, count: number, name: string) {
  const leases = [];
  for (let i = 0; i < count; i++) {
    leases.push(await template(sender, `${name}-${i}`));
  }
  const [first] = leases;
  if (first === undefined) {
    throw Error('Missing template');
  }
  return {first, leases};
}

async function runScenario(baseURL: string, count: number, mix: string) {
  const browser = await chromium.launch();
  const sender = await request.newContext({baseURL});
  const receiver = await request.newContext({baseURL});
  const name = `${count}-${mix}`;
  try {
    const {first, leases} = await prepare(sender, count, name);
    const cold = performance.now();
    await download(receiver, first, 0);
    const coldPdf = performance.now() - cold;
    const editors = [];
    for (const [index, lease] of leases.entries()) {
      editors.push(
        await openEditor(browser, mix === 'shared' ? first : lease, {
          baseURL,
          index,
        }),
      );
    }
    stdout.write(
      `${name} Chromium ${browser.version()} cold PDF ${coldPdf} ms\n`,
    );
    const zero = performance.now() + 500;
    const play = Promise.all(editors.map((editor) => editor.play(count, zero)));
    const [reports, uploads, downloads] = await Promise.all([
      play,
      alongside(zero, (i) => upload(sender, `Extra${name}-${i}`), play),
      alongside(zero, (i) => download(receiver, first, i + 1), play),
    ]);
    summarize({name, editors, reports, uploads, downloads});
  } finally {
    await Promise.all([sender.dispose(), receiver.dispose(), browser.close()]);
  }
}

const baseURL = `http://127.0.0.1:${Number(argv[2])}`;
await runScenario(baseURL, Number(argv[4]), argv[5] ?? '');
