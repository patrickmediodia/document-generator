// Plants faults for the official TanStack Router lint rules.
import {expect, test} from 'vitest';

import {type Fault, lintTimeout, reportsFor} from './eslint.test-helper';

const faults: Fault[] = [
  {
    fault: 'a route whose loader comes before beforeLoad',
    file: 'src/routes/a.tsx',
    code: [
      "import {createFileRoute} from '@tanstack/react-router';",
      "export const Route=createFileRoute('/a')({loader:()=>1,beforeLoad:()=>({})});",
    ].join('\n'),
    rule: '@tanstack/router/create-route-property-order',
    message: 'Invalid order',
  },
  {
    fault: 'a component watching every router update',
    file: 'src/app/a.tsx',
    code: [
      "import {useRouterState} from '@tanstack/react-router';",
      'export function useA(){return useRouterState();}',
    ].join('\n'),
    rule: '@tanstack/router/no-unselected-router-state',
    message: 'select',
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
