// Plants faults for the rules in eslint/tests.js.
import {expect, test} from 'vitest';

import {type Fault, lintTimeout, reportsFor} from './eslint.test-helper';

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
    file: 'tests/e2e/a.spec.ts',
    code: "test('a', async ({page}) => { await page.waitForTimeout(1); });",
    rule: 'playwright/no-wait-for-timeout',
  },
  {
    fault: 'a browser test without the page error check',
    file: 'tests/e2e/a.spec.ts',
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
    file: 'tests/e2e/a.spec.tsx',
    code: "test('a', async ({page}) => { await page.waitForTimeout(1); });",
    rule: 'playwright/no-wait-for-timeout',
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
