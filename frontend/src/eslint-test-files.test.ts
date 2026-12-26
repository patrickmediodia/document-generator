// Plants faults for the rules in eslint/tests.js and eslint/browser-tests.js.
import {join} from 'node:path';

import {expect, test} from 'vitest';

import packageJson from '../../tests/e2e/package.json?raw';
import {
  type Fault,
  lint,
  lintTimeout,
  reportsFor,
  type Sample,
} from './eslint.test-helper';

const browserTests = join(import.meta.dirname, '../../tests/e2e');

const faults: Fault[] = [
  {
    fault: 'a focused unit test',
    file: 'src/a.test.ts',
    code: "import {test} from 'vitest';\ntest.only('a', () => {});",
    rule: 'vitest/no-focused-tests',
  },
  {
    fault: 'a query that throws when checking for absence',
    file: 'src/a.test.tsx',
    code: "expect(screen.getByText('a')).toBeNull();",
    rule: 'testing-library/prefer-presence-queries',
  },
  {
    fault: 'a fixed wait in a browser test',
    file: 'a.spec.ts',
    folder: browserTests,
    code: "test('a', async ({page}) => { await page.waitForTimeout(1); });",
    rule: 'playwright/no-wait-for-timeout',
  },
  {
    fault: 'a browser test without the page error check',
    file: 'a.spec.ts',
    folder: browserTests,
    code: "import {test} from '@playwright/test';",
    rule: 'no-restricted-imports',
  },
  ...['src/a.spec.ts', 'src/features/a/a.spec.tsx'].map((file) => ({
    fault: `a unit test named ${file}, even one that turns lint off`,
    file,
    code: '/* eslint-disable */\ntest.only();',
    rule: 'no-restricted-syntax',
    message: 'Name unit tests *.test.ts or *.test.tsx',
  })),
  {
    fault: 'a fixed wait in a .tsx browser test',
    file: 'a.spec.tsx',
    folder: browserTests,
    code: "test('a', async ({page}) => { await page.waitForTimeout(1); });",
    rule: 'playwright/no-wait-for-timeout',
  },
  {
    fault: 'a default export among the browser tests',
    file: 'helpers/a.ts',
    folder: browserTests,
    code: 'export default 1;',
    rule: 'no-restricted-exports',
  },
  {
    fault: 'a .js file among the browser tests',
    file: 'helpers/a.js',
    folder: browserTests,
    code: '/* eslint-disable */\ntest.only();',
    rule: 'no-restricted-syntax',
    message: 'Write TypeScript',
  },
];

test.each(faults)(
  'lint reports $fault',
  async (fault) => {
    expect(await reportsFor(fault)).toContainEqual(
      expect.stringContaining(fault.message ?? ''),
    );
  },
  lintTimeout,
);

const accepted: Sample[] = [
  {
    // The speed measurements are not tests.
    file: 'speed/page.ts',
    folder: browserTests,
    code: 'await page.waitForTimeout(1);',
    rule: 'playwright/no-wait-for-timeout',
  },
  {
    file: 'playwright.config.ts',
    folder: browserTests,
    code: 'export default 1;',
    rule: 'no-restricted-exports',
  },
];

test.each(accepted)(
  'lint accepts $code in $file',
  async (sample) => {
    expect(await lint(sample)).toStrictEqual([]);
  },
  lintTimeout,
);

test("the browser tests' npm run lint also runs Knip", () => {
  expect(JSON.parse(packageJson)).toHaveProperty(
    'scripts.lint',
    expect.stringMatching(/\/knip$/u),
  );
});
