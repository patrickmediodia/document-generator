/*
 * Rules for unit tests and browser tests.
 *
 * Forbids tests that can pass without testing: focused tests, fixed waits,
 * queries that depend on markup, and browser tests that ignore page errors.
 * Forbids unit tests named *.spec.*, which would miss these rules.
 */
import vitest from '@vitest/eslint-plugin';
import playwright from 'eslint-plugin-playwright';
import testingLibrary from 'eslint-plugin-testing-library';

// Blank lines are layout, which lint leaves to Prettier and the author.
const blankLineRules = Object.fromEntries(
  Object.keys(vitest.rules)
    .filter((name) => name.startsWith('padding-around-'))
    .map((name) => [`vitest/${name}`, 'off']),
);

// Only the shared `test` fails on page errors.
export const noBareTest = {
  name: '@playwright/test',
  importNames: ['default', 'test'],
  message: 'Import test from helpers/library, which fails on page errors.',
};

export const unitTests = {
  extends: [testingLibrary.configs['flat/react'], vitest.configs.all],
  settings: {'testing-library/custom-renders': 'off'},
  rules: {
    'max-lines-per-function': 'off',
    'testing-library/no-test-id-queries': 'error',
    'vitest/consistent-test-it': [
      'error',
      {fn: 'test', withinDescribe: 'test'},
    ],
    'vitest/max-expects': ['error', {max: 10}],

    // Vitest runs without globals, so cleanup must be called.
    'testing-library/no-manual-cleanup': 'off',
    'vitest/no-hooks': 'off',
    // Reports correct code.
    ...blankLineRules,
    'vitest/prefer-called-times': 'off',
    'vitest/prefer-called-with': 'off',
    'vitest/prefer-expect-assertions': 'off',
    'vitest/prefer-expect-resolves': 'off',
    'vitest/prefer-strict-boolean-matchers': 'off',
    'vitest/require-top-level-describe': 'off',
  },
};

export const browserTests = {
  extends: [playwright.configs['flat/recommended']],
  rules: {
    'max-lines-per-function': 'off',
    // Browser steps run one after another.
    'no-await-in-loop': 'off',
    'no-empty-pattern': 'error',
    // Layout.
    'playwright/consistent-spacing-between-blocks': 'off',
    'playwright/expect-expect': [
      'error',
      {assertFunctionPatterns: ['^expect[A-Z]']},
    ],
    'playwright/no-commented-out-tests': 'error',
    'playwright/no-get-by-title': 'error',
    'playwright/no-nth-methods': 'error',
    'playwright/no-raw-locators': ['error', {allowed: ['body']}],
    'playwright/no-slowed-test': 'error',
    'playwright/no-test-return-statement': 'error',
    'playwright/prefer-comparison-matcher': 'error',
    'playwright/prefer-equality-matcher': 'error',
    'playwright/prefer-native-locators': 'error',
    'playwright/prefer-strict-equal': 'error',
    'playwright/prefer-to-be': 'error',
    'playwright/prefer-to-contain': 'error',
    'playwright/require-annotation-reason': 'error',
    'playwright/require-to-pass-timeout': 'error',
    'playwright/require-to-throw-message': 'error',
  },
};

/** Vitest also runs *.spec.* files, which get no unit test rules. */
export const specNamedUnitTests = {
  linterOptions: {noInlineConfig: true},
  rules: {
    'no-restricted-syntax': [
      'error',
      {
        selector: 'Program',
        message: 'Name unit tests *.test.ts or *.test.tsx.',
      },
    ],
  },
};
