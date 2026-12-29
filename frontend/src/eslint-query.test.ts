// Plants faults for the rules in eslint/query.js.
import {expect, test} from 'vitest';

import {type Fault, lintTimeout, reportsFor} from './eslint.test-helper';

const fault: Fault = {
  fault: 'a query whose key and function are passed separately',
  file: 'src/features/a/a.ts',
  code: [
    "import {useQuery} from '@tanstack/react-query';",
    'export function useA() {',
    "  return useQuery({queryKey: ['a'], queryFn: async () => 1});",
    '}',
  ].join('\n'),
  rule: '@tanstack/query/prefer-query-options',
};

test(
  `lint reports ${fault.fault}`,
  async () => {
    expect(await reportsFor(fault)).toContainEqual(
      expect.stringContaining('queryOptions'),
    );
  },
  lintTimeout,
);
