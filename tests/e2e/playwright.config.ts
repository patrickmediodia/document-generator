/* Which servers, browsers and specs the browser tests run. */
import {mkdirSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

import {defineConfig} from '@playwright/test';

import {converterFolder} from './helpers/converter';

/**
 * An app that already runs, such as a container's, to test instead of starting
 * one. The tests delete every template in it.
 */
const runningApp = process.env.DOCGEN_TEST_URL;

// The app makes its socket there as it starts.
mkdirSync(converterFolder, {recursive: true});

const servers = [
  {
    cwd: '../../backend/api',
    command:
      'uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 18000',
    // Browser tests never touch the default data directory.
    env: {
      DOCGEN_DATA_DIR: join(tmpdir(), 'docgen-browser-tests'),
      DOCGEN_FRONTEND_DIR: join(import.meta.dirname, '../../frontend/dist'),
      DOCGEN_CONVERTER_FOLDERS: converterFolder,
    },
    port: 18000,
    timeout: 30_000,
  },
  {
    cwd: '../../frontend',
    command: 'npm run dev -- --host 127.0.0.1 --port 15173',
    env: {DOCGEN_BROWSER_TEST: '1'},
    port: 15173,
    timeout: 30_000,
  },
];

const browserTests = defineConfig({
  testIgnore: '**/sign-in/**',
  testDir: '.',
  workers: 1,
  // Rendering differs between computers, so only CI compares screenshots, and
  // it also makes the references.
  ignoreSnapshots: (process.env.CI ?? '') === '',
  snapshotPathTemplate: '{testDir}/screenshots/{arg}{ext}',
  // CI's computers round some colors differently. This lets a color be off by 1
  // of 255, and blue by up to 3, which is the hardest to see. Playwright's own
  // limit would let visible changes through.
  expect: {toHaveScreenshot: {threshold: 0.004}},
  use: {
    baseURL: runningApp ?? 'http://127.0.0.1:18000',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    // The API serves the built frontend, as the app is meant to run.
    {name: 'chromium'},
    {
      name: 'development',
      // The journey covers the development proxy, and only the development
      // server has its own setting against other origins.
      testMatch: ['journey.spec.ts', 'origins.spec.ts'],
      use: {baseURL: 'http://127.0.0.1:15173'},
    },
    // The journey is enough to find where browser engines differ, apart from
    // closing, where Firefox keeps the history in its own way, a refusal that
    // comes while the file is still being sent, the events that decide whether
    // a shown page stays, and a thumbnail that the page stops reading, which
    // Firefox reports in its own way.
    {
      // Firefox doesn't report HTTP error statuses in the console.
      name: 'firefox',
      grepInvert: /@chromium-only|@no-firefox/u,
      testMatch: [
        'journey.spec.ts',
        'closing.spec.ts',
        'early-refusal.spec.ts',
        'staying.spec.ts',
        'thumbnail-stop.spec.ts',
      ],
      use: {browserName: 'firefox'},
    },
    {
      // Firefox loses an early answer that the development proxy does not
      // take the rest of the file for.
      name: 'development-firefox',
      grepInvert: /@chromium-only|@no-firefox/u,
      testMatch: 'early-refusal.spec.ts',
      use: {browserName: 'firefox', baseURL: 'http://127.0.0.1:15173'},
    },
    {
      name: 'webkit',
      grepInvert: /@chromium-only/u,
      testMatch: 'journey.spec.ts',
      use: {browserName: 'webkit'},
    },
  ],
  webServer: runningApp === undefined ? servers : [],
});

export default process.env.DOCGEN_TEST_SIGN_IN === '1'
  ? defineConfig({
      testDir: 'sign-in',
      // Firefox can take over 30 seconds for two full sign-ins under load.
      timeout: 60_000,
      workers: 1,
      use: {baseURL: process.env.DOCGEN_PUBLIC_ADDRESS ?? ''},
      projects: [
        {name: 'chromium'},
        {name: 'firefox', use: {browserName: 'firefox'}},
      ],
      webServer: {
        cwd: '../../backend/api',
        command:
          'uv run --locked uvicorn app.main:app --no-access-log --host 127.0.0.1 --port 18557',
        env: {DOCGEN_CONVERTER_FOLDERS: converterFolder},
        port: 18557,
      },
    })
  : browserTests;
