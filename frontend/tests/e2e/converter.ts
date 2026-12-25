/* The stand-in converter of the browser tests, and the folder it connects in. */
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

import {expect} from '@playwright/test';

/** Shared by the app and the stand-in, as the two share a volume. */
export const converterFolder = join(tmpdir(), 'docgen-browser-converter');

interface Converter {
  /** Waits until it has written this line. */
  says: (line: 'received' | 'stopped') => Promise<void>;
  stop: () => Promise<void>;
}

/** Starts a converter, and returns once the app holds its connection. */
export async function startConverter(
  mode: 'convert' | 'fail' | 'hold',
): Promise<Converter> {
  const process = spawn(
    'uv',
    [
      'run',
      '--locked',
      'python',
      'tests/browser_converter.py',
      converterFolder,
      mode,
    ],
    {
      cwd: join(import.meta.dirname, '../../../backend'),
      stdio: ['ignore', 'pipe', 'inherit'],
    },
  );
  let written = '';
  process.stdout.setEncoding('utf8');
  process.stdout.on('data', (text: string) => {
    written += text;
  });
  async function says(line: string) {
    await expect.poll(() => written.split('\n')).toContain(line);
  }
  await says('connected');
  return {
    says,
    async stop() {
      const ended = once(process, 'exit');
      process.kill();
      await ended;
    },
  };
}
