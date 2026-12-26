// Plants faults for the rules in eslint/requests.js.
import {expect, test} from 'vitest';

import {type Fault, lintTimeout, reportsFor} from './eslint.test-helper';

const faults: Fault[] = [
  {
    fault: 'a request outside lib',
    file: 'src/features/a/a.ts',
    code: "void fetch('/api/health');",
    rule: 'no-restricted-globals',
    message: 'Send requests through lib/',
  },
  ...[
    'self.fetch("/a");',
    'new self.EventSource("/a");',
    'new window.XMLHttpRequest();',
    'new window.WebSocket("/a");',
    'new globalThis.WebSocket("/a");',
  ].map((code) => ({
    fault: `a request through ${code}`,
    file: 'src/features/a/a.ts',
    code,
    rule: 'no-restricted-properties',
    message: 'Send requests through lib/',
  })),
  ...['navigator', 'window.navigator', 'globalThis.navigator'].map(
    (object) => ({
      fault: `a request through ${object}.sendBeacon`,
      file: 'src/features/a/a.ts',
      code: `${object}.sendBeacon('/a');`,
      rule: 'no-restricted-properties',
      message: 'Send requests through lib/',
    }),
  ),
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
