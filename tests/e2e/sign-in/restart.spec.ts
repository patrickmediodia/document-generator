/* Checks that a restarted server ends the work of every open tab. */
import {spawn} from 'node:child_process';
import type {ChildProcess} from 'node:child_process';
import {randomBytes} from 'node:crypto';
import {once} from 'node:events';
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {chooseFile, wordUpload} from '../helpers/files';
import {errorStatus, test} from '../helpers/page-errors';
import {login, person} from '../helpers/sign-in';
import {field, openForm} from '../helpers/signed-in-form';

/** Dex knows this address too, as it does the one that the other specs use. */
const address = 'http://localhost:18579';

/** A server of its own, which a test can stop and start. */
class Server {
  readonly folder = mkdtempSync(join(tmpdir(), 'docgen-restart-'));
  written = '';
  private process: ChildProcess | undefined;

  async start(accountKey = process.env.DOCGEN_ACCOUNT_KEY_FILE ?? '') {
    const started = spawn(
      'uv',
      [
        'run',
        '--locked',
        'uvicorn',
        'app.main:app',
        '--no-access-log',
        '--host',
        '127.0.0.1',
        '--port',
        '18579',
      ],
      {
        cwd: join(import.meta.dirname, '../../../backend/api'),
        env: {
          ...process.env,
          DOCGEN_PUBLIC_ADDRESS: address,
          DOCGEN_DATA_DIR: join(this.folder, 'library'),
          DOCGEN_ACCOUNT_KEY_FILE: accountKey,
        },
        // Its own process group, so that stopping it leaves nothing behind.
        detached: true,
        stdio: ['ignore', 'pipe', 'pipe'],
      },
    );
    for (const stream of [started.stdout, started.stderr]) {
      stream.setEncoding('utf8');
      stream.on('data', (text: string) => {
        this.written += text;
      });
    }
    this.process = started;
    await expect
      .poll(
        async () =>
          fetch(`${address}/api/health`).then(
            (response) => response.ok,
            () => false,
          ),
        {timeout: 30_000},
      )
      .toBe(true);
  }

  async stop() {
    const running = this.process;
    this.process = undefined;
    if (running?.pid !== undefined && running.exitCode === null) {
      const exited = once(running, 'exit');
      process.kill(-running.pid);
      await exited;
    }
  }

  newKey() {
    const path = join(this.folder, 'key');
    writeFileSync(path, randomBytes(32));
    return path;
  }

  async remove() {
    await this.stop();
    rmSync(this.folder, {recursive: true, force: true});
  }
}

const server = new Server();

test.use({baseURL: address});

test.beforeEach(async ({page, context}) => {
  await server.start();
  await context.route(
    /\/api\/templates\/[^/]+\/(?:preview|thumbnail)$/u,
    () => undefined,
  );
  await page.goto('/');
});

// An open tab would log a refused session check once the server is gone.
test.afterEach(async ({context}) => {
  await Promise.all(context.pages().map(async (tab) => tab.close()));
  await server.stop();
});

test.afterAll(async () => server.remove());

async function startForm(page: Page, name: string) {
  await login(page, 'member');
  await chooseFile(page, wordUpload(`${name}.docx`, `${name} {{Client}}`));
  await openForm(page, name);
  await field(page).fill('Unsent');
}

async function signInAgain(page: Page) {
  await expect(page.getByRole('alert')).toContainText(
    'Unsaved answers were lost',
  );
  await expect(field(page)).toHaveCount(0);
  await page.context().clearCookies({domain: '127.0.0.1'});
  await login(page, 'member');
  await expect(page).toHaveURL('/');
  await expect(page.getByRole('heading', {name: 'Templates'})).toBeVisible();
  await expect(field(page)).toHaveCount(0);
}

const moments = [
  {
    moment: 'a download',
    submitted: 1,
    status: errorStatus(401),
    find: async (page: Page) =>
      page.getByRole('button', {name: 'Download Word file'}).click(),
  },
  {
    moment: 'a return',
    submitted: 0,
    // The session check says that nobody is signed in, and refuses nothing.
    status: undefined,
    find: async (page: Page) =>
      page.evaluate(() => window.dispatchEvent(new Event('focus'))),
  },
];

for (const {moment, submitted, status, find} of moments) {
  test.describe(`a restart found by ${moment}`, () => {
    test.use({
      expectedErrors: async ({browserName}, use) => {
        await use(
          browserName === 'chromium' && status !== undefined ? [status] : [],
        );
      },
    });

    test('sends nothing again', async ({page, browserName}) => {
      await startForm(page, `Restart ${moment} ${browserName}`);
      const tag = (await person(page))?.tag ?? '';
      const started = await page.evaluate(() => performance.timeOrigin);
      let submissions = 0;
      page.on('request', (request) => {
        if (new URL(request.url()).pathname.endsWith('/documents')) {
          submissions += 1;
        }
      });
      await server.stop();
      await server.start();
      await find(page);
      await signInAgain(page);
      expect(await page.evaluate(() => performance.timeOrigin)).toBe(started);
      const sameAccount = (await person(page))?.tag === tag;
      expect(sameAccount).toBe(true);
      expect(submissions).toBe(submitted);
      // The server's own output names nobody and holds no answer.
      const secrets = [tag, 'Unsent', 'Sam', 'example.org'];
      expect(secrets.some((text) => server.written.includes(text))).toBe(false);
    });
  });
}

test('a changed account key discards the work of an open tab', async ({
  page,
  context,
  browserName,
}) => {
  await startForm(page, `Key ${browserName}`);
  const tag = (await person(page))?.tag ?? '';
  await server.stop();
  await server.start(server.newKey());
  await context.clearCookies({domain: '127.0.0.1'});
  const tab = await context.newPage();
  await tab.goto('/');
  await login(tab, 'member');
  const changed = (await person(tab))?.tag !== tag;
  expect(changed).toBe(true);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(field(page)).toHaveValue('');
});
