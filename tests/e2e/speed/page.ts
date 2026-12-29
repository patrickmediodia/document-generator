/*
 * Times the built page in Chromium with made-up answers of growing size, on
 * this computer and with a processor slowed down as a phone's.
 *
 * Playwright gives the page and the answers, so neither a server nor a network
 * is in these times.
 */
import {join} from 'node:path';
import {stdout} from 'node:process';

import {chromium} from '@playwright/test';
import type {Browser, Page, Route} from '@playwright/test';

import {fieldsOf, templateId, templatesOf} from './answers.ts';

const build = join(import.meta.dirname, '../../../frontend/dist');
// Nothing listens there. A browser trusts it as it does the real app.
const address = 'http://localhost:18609';
/** A phone, as Lighthouse imitates one. */
const phoneSlowdown = 4;
const rounds = 3;
const keys = 'lea';
const wheelTurns = 20;

/** One opened page, and what was measured on it, in milliseconds. */
interface Times {
  opened: number;
  slowestKey: number;
  longestPause: number;
}

/** What is opened, and where a person types in it. */
interface Subject {
  name: string;
  count: number;
  path: string;
  /** Matches one element for each of what is counted. */
  item: string;
  box: string;
}

async function answer(route: Route, count: number) {
  const {pathname} = new URL(route.request().url());
  if (pathname === '/api/templates') {
    await route.fulfill({json: {templates: templatesOf(count)}});
  } else if (pathname.startsWith('/api/templates/')) {
    await route.fulfill({
      json: {
        id: templateId(0),
        name: 'Lease',
        may_delete: true,
        uploaded_by: null,
        uploaded_at: '2026-12-25T01:00:00Z',
        sha256: '0'.repeat(64),
        fields: fieldsOf(count),
        notices: [],
      },
    });
  } else {
    const file = route.request().isNavigationRequest()
      ? '/index.html'
      : pathname;
    await route.fulfill({
      path: join(build, file),
      // The page's own policy does not matter for its speed.
      ...(file === '/index.html' && {contentType: 'text/html'}),
    });
  }
}

/** Waits until everything is drawn, and gives the time since the start. */
async function timeOpening(page: Page, {path, item, count}: Subject) {
  await page.goto(`${address}${path}`);
  await page.waitForFunction(
    ([selector, expected]) =>
      document.querySelectorAll(selector).length >= expected,
    [item, count] as const,
  );
  return await page.evaluate(
    async () =>
      new Promise<number>((resolve) => {
        // The second frame starts after the first is drawn.
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            resolve(performance.now());
          });
        });
      }),
  );
}

/** Types, and gives the slowest key's time until the page shows it. */
async function timeTyping(page: Page, box: string) {
  const keyTimes = await page.evaluateHandle(() => {
    const times: number[] = [];
    const everyEvent = {type: 'event', durationThreshold: 16};
    new PerformanceObserver((list) => {
      times.push(...list.getEntries().map(({duration}) => duration));
    }).observe(everyEvent);
    return times;
  });
  await page.locator(box).first().pressSequentially(keys, {delay: 300});
  // The browser tells of an event a while after it was shown.
  await page.waitForTimeout(1000);
  return await keyTimes.evaluate((times) => Math.max(0, ...times));
}

/** Turns the wheel, and gives the longest time without a new frame. */
async function timeScrolling(page: Page, item: string) {
  await page.locator(item).first().hover();
  const pause = await page.evaluateHandle(() => {
    const seen = {longest: 0};
    let last = performance.now();
    function note(now: number) {
      seen.longest = Math.max(seen.longest, now - last);
      last = now;
      requestAnimationFrame(note);
    }
    requestAnimationFrame(note);
    return seen;
  });
  for (let turn = 0; turn < wheelTurns; turn += 1) {
    await page.mouse.wheel(0, 400);
    await page.waitForTimeout(50);
  }
  return await pause.evaluate(({longest}) => longest);
}

async function measure(browser: Browser, subject: Subject, slowdown: number) {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.route('**/*', async (route) => answer(route, subject.count));
  const devtools = await context.newCDPSession(page);
  await devtools.send('Emulation.setCPUThrottlingRate', {rate: slowdown});
  const opened = await timeOpening(page, subject);
  const longestPause = await timeScrolling(page, subject.item);
  const slowestKey = await timeTyping(page, subject.box);
  await context.close();
  return {opened, slowestKey, longestPause};
}

function middle(times: Times[], key: keyof Times) {
  const sorted = times.map((time) => time[key]).sort((a, b) => a - b);
  return `${Math.round(sorted[Math.floor(sorted.length / 2)] ?? 0)} ms`;
}

const subjects = [
  ...[10, 100, 1000].map((count) => ({
    name: `gallery, ${count} templates`,
    count,
    path: '/',
    item: 'main ul > li',
    box: 'input[type=search], input[role=searchbox]',
  })),
  ...[10, 100, 500].map((count) => ({
    name: `form, ${count} fields`,
    count,
    path: `/templates/${templateId(0)}`,
    item: 'form :is(textarea, input[type=date], input[type=checkbox], button[role=combobox])',
    box: 'form textarea',
  })),
];

const browser = await chromium.launch();
for (const slowdown of [1, phoneSlowdown]) {
  stdout.write(`\nProcessor slowed down ${slowdown} times\n`);
  for (const subject of subjects) {
    const times: Times[] = [];
    for (let round = 0; round < rounds; round += 1) {
      times.push(await measure(browser, subject, slowdown));
    }
    stdout.write(
      `  ${subject.name.padEnd(26)} opened ${middle(times, 'opened')}, ` +
        `slowest key ${middle(times, 'slowestKey')}, ` +
        `longest pause while scrolling ${middle(times, 'longestPause')}\n`,
    );
  }
}
await browser.close();
