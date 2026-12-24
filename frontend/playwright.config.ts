import {tmpdir} from 'node:os';
import {join} from 'node:path';

import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:15173',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
    video: 'retain-on-failure',
  },
  webServer: [
    {
      cwd: '../backend',
      command:
        'uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 18000',
      // Browser tests never touch the default data directory.
      env: {DOCGEN_DATA_DIR: join(tmpdir(), 'docgen-browser-tests')},
      port: 18000,
      timeout: 30_000,
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 15173',
      env: {DOCGEN_BROWSER_TEST: '1'},
      port: 15173,
      timeout: 30_000,
    },
  ],
});
