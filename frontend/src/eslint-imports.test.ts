// Plants faults for the rules in eslint/imports.js.
import {expect, test} from 'vitest';

import {type Fault, lintTimeout, reportsFor} from './eslint.test-helper';

const feature = 'src/features/a/a.tsx';

const faults: Fault[] = [
  {
    fault: 'an import from another feature',
    file: 'src/features/a/a.ts',
    code: "import {b} from '../b/b';",
    rule: 'no-restricted-imports',
    message: 'Features do not import each other',
  },
  {
    fault: 'a nested folder that leaves its feature',
    file: 'src/features/a/group/a.ts',
    code: "import {b} from '../../b/b';",
    rule: 'no-restricted-imports',
    message: 'Features do not import each other',
  },
  {
    fault: 'a shared component that imports a feature',
    file: 'src/components/a.ts',
    code: "import {b} from '@/features/b/b';",
    rule: 'no-restricted-imports',
    message: 'Shared code cannot import from a feature',
  },
  {
    fault: 'React in lib',
    file: 'src/lib/a.ts',
    code: "import {useState} from 'react';",
    rule: 'no-restricted-imports',
    message: 'lib/ has no React',
  },
  {
    fault: 'a second FluentProvider',
    file: 'src/features/a/a.tsx',
    code: "import {FluentProvider} from '@fluentui/react-components';",
    rule: 'no-restricted-imports',
    message: 'Keep one FluentProvider',
  },
  {
    fault: 'a default export',
    file: 'src/lib/a.ts',
    code: 'export default 1;',
    rule: 'no-restricted-exports',
  },
  {
    fault: 'a feature that loads code on demand',
    file: 'src/features/a/a.ts',
    code: "void import('./b');",
    rule: 'no-restricted-syntax',
    message: 'Only app/ loads code on demand',
  },
  {
    fault: 'another Fluent package',
    file: feature,
    code: "import {a} from '@fluentui/react-calendar-compat';",
    rule: 'no-restricted-imports',
    message: 'Import Fluent UI v9',
  },
  {
    fault: 'a new package',
    file: feature,
    code: "import {a} from 'lodash';",
    rule: 'no-restricted-imports',
    message: 'A new package',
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
