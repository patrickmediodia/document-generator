/*
 * The stand-in converter of the browser tests, and the folder it connects in.
 * A test that uses it gets it from here, so that it is stopped however the test
 * ends.
 */
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {test as base} from './library';
import {previewPdf} from './preview-pdf';

/** Shared by the app and the stand-in, as the two share a volume. */
export const converterFolder = join(
  tmpdir(),
  // The sign-in tests have their own, so that both suites can run at once.
  process.env.DOCGEN_TEST_SIGN_IN === '1'
    ? 'docgen-sign-in-converter'
    : 'docgen-browser-converter',
);

/** Makes the stand-ins keep their PDFs until the returned call. */
export function holdConversions(): () => void {
  const held = join(converterFolder, 'hold');
  writeFileSync(held, '');
  return () => rmSync(held, {force: true});
}

interface Converter {
  /** Waits until it has written this line. */
  says: (line: 'connected' | 'received' | 'stopped') => Promise<void>;
  stop: () => Promise<void>;
}

type Mode = 'convert' | 'fail' | 'hold' | 'pictures';

/** Starts a converter's process, which is not yet connected. */
export function spawnConverter(mode: Mode, page: Page): Converter {
  const process = spawn(
    'uv',
    [
      'run',
      '--locked',
      'python',
      'tests/helpers/server/browser_converter.py',
      converterFolder,
      mode,
    ],
    {
      cwd: join(import.meta.dirname, '../../../backend/api'),
      stdio: ['pipe', 'pipe', 'inherit'],
    },
  );
  process.stdin.end(previewPdf);
  function terminate() {
    process.kill();
  }
  page.once('close', terminate);
  let written = '';
  process.stdout.setEncoding('utf8');
  process.stdout.on('data', (text: string) => {
    written += text;
  });
  return {
    async says(line) {
      await expect.poll(() => written.split('\n')).toContain(line);
    },
    async stop() {
      page.off('close', terminate);
      // One that has ended by itself sends no second "exit".
      if (process.exitCode === null && process.signalCode === null) {
        const ended = once(process, 'exit');
        terminate();
        await ended;
      }
    },
  };
}

interface ConverterFixtures {
  /** Starts a converter, and returns once the app holds its connection. */
  startConverter: (mode: Mode) => Promise<Converter>;
}

export const test = base.extend<ConverterFixtures>({
  startConverter: async ({page}, use) => {
    const started: Converter[] = [];
    await use(async (mode) => {
      const converter = spawnConverter(mode, page);
      // Before the wait, so that one that never connects is stopped too.
      started.push(converter);
      await converter.says('connected');
      return converter;
    });
    await Promise.all(started.map(async (converter) => converter.stop()));
  },
});
