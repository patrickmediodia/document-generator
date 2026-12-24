/* Fails a browser test on a page error that it does not expect. */
import {test as base, expect} from '@playwright/test';
import type {BrowserContext} from '@playwright/test';

interface PageErrorFixtures {
  /** Every error must match one of these, and each one must appear. */
  expectedErrors: RegExp[];
  checksPageErrors: undefined;
}

/** For `test.use`, to name the errors that tests cause on purpose. */
export function causesErrors(...patterns: RegExp[]): {
  expectedErrors: [RegExp[], {scope: 'test'}];
} {
  // Playwright reads a bare list of two as a value and its settings.
  return {expectedErrors: [patterns, {scope: 'test'}]};
}

/** What the browser logs when the server answers with an error status. */
export function errorStatus(status: number): RegExp {
  return new RegExp(`the server responded with a status of ${status} `, 'u');
}

/** What the browser logs when a request gets no answer. */
export const noAnswer = /net::ERR_FAILED/u;

/** Collects console errors and uncaught errors from every page. */
function collectErrors(context: BrowserContext) {
  const errors: string[] = [];
  context.on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(message.text());
    }
  });
  context.on('weberror', (webError) => {
    errors.push(webError.error().message);
  });
  return errors;
}

export const test = base.extend<PageErrorFixtures>({
  expectedErrors: [[], {option: true}],
  checksPageErrors: [
    async ({context, expectedErrors}, use) => {
      const errors = collectErrors(context);
      await use(undefined);
      const unexpected = errors.filter(
        (error) => !expectedErrors.some((pattern) => pattern.test(error)),
      );
      const missing = expectedErrors.filter(
        (pattern) => !errors.some((error) => pattern.test(error)),
      );
      expect({unexpected, missing}).toStrictEqual({
        unexpected: [],
        missing: [],
      });
    },
    {auto: true},
  ],
});
