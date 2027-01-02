/* Fails a browser test on an unexpected page error or anything blocked. */
import {test as base, expect} from '@playwright/test';
import type {BrowserContext} from '@playwright/test';

declare global {
  interface Window {
    reportViolation: (violation: string) => Promise<void>;
  }
}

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

function privateMessage(message: string) {
  return message.includes('/api/downloads/')
    ? 'Browser error on a private document request'
    : message;
}

/** Collects console errors and uncaught errors from every page. */
function collectErrors(context: BrowserContext) {
  const errors: string[] = [];
  context.on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(privateMessage(message.text()));
    }
  });
  context.on('weberror', (webError) => {
    errors.push(privateMessage(webError.error().message));
  });
  return errors;
}

/** Collects what the content security policy blocks in any page. */
async function collectViolations(context: BrowserContext) {
  const violations: string[] = [];
  await context.exposeFunction('reportViolation', (violation: string) => {
    violations.push(privateMessage(violation));
  });
  await context.addInitScript(() => {
    document.addEventListener('securitypolicyviolation', (event) => {
      void window.reportViolation(
        `${event.violatedDirective} blocked ${event.blockedURI}`,
      );
    });
  });
  return violations;
}

export const test = base.extend<PageErrorFixtures>({
  expectedErrors: [[], {option: true}],
  checksPageErrors: [
    async ({context, expectedErrors}, use) => {
      const errors = collectErrors(context);
      const violations = await collectViolations(context);
      await use(undefined);
      const unexpected = errors.filter(
        (error) => !expectedErrors.some((pattern) => pattern.test(error)),
      );
      const missing = expectedErrors.filter(
        (pattern) => !errors.some((error) => pattern.test(error)),
      );
      expect({violations, unexpected, missing}).toStrictEqual({
        violations: [],
        unexpected: [],
        missing: [],
      });
    },
    {auto: true},
  ],
});
