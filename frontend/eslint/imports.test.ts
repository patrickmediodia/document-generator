// Plants faults for the rules in eslint/imports.js.
import {expect, test} from 'vitest';

import {type Fault, lintTimeout, reportsFor} from './lint.test-helper';

const feature = 'src/features/a/a.tsx';

const adapter = 'src/components/pdf-viewer/adapter.ts';
const viewer = 'src/components/pdf-viewer/pdf-viewer.tsx';

const faults: Fault[] = [
  {
    fault: 'a PDF.js dynamic import from app',
    file: 'src/app/a.tsx',
    code: "void import('pdfjs-dist');",
    rule: 'no-restricted-syntax',
    message: 'PDF.js',
  },
  {
    fault: 'a PDF.js import outside the adapter',
    file: viewer,
    code: "import 'pdfjs-dist/web/pdf_viewer.css';",
    rule: 'no-restricted-imports',
  },
  {
    fault: 'a PDF.js stylesheet import without a retryable URL',
    file: adapter,
    code: "import 'pdfjs-dist/web/pdf_viewer.css';",
    rule: 'no-restricted-imports',
  },
  {
    fault: 'a different PDF.js entry in the adapter',
    file: adapter,
    code: "import 'pdfjs-dist/build/pdf.worker.mjs';",
    rule: 'no-restricted-imports',
  },
  {
    fault: 'a local CSS file in the adapter',
    file: adapter,
    code: "import './wrong.CsS';",
    rule: 'no-restricted-imports',
  },
  {
    fault: 'another lazy entry in the viewer',
    file: viewer,
    code: "void import('./other');",
    rule: 'no-restricted-syntax',
  },
  {
    fault: 'React Hook Form in another feature',
    file: feature,
    code: "import {useForm} from 'react-hook-form';",
    rule: 'no-restricted-imports',
    message: 'Only features/form/',
  },
  {
    fault: 'the form developer tools in a form',
    file: 'src/features/form/fields/a.tsx',
    code: "import {DevTool} from 'react-hook-form/devtools';",
    rule: 'no-restricted-syntax',
    message: 'developer tools',
  },
  {
    fault: 'the form developer tools loaded on demand',
    file: 'src/app/a.tsx',
    code: "void import('react-hook-form/devtools');",
    rule: 'no-restricted-syntax',
    message: 'developer tools',
  },
  {
    fault: 'React Hook Form in the build configuration',
    file: 'vite.config.ts',
    code: "import {useForm} from 'react-hook-form';",
    rule: 'no-restricted-imports',
    message: 'Only features/form/',
  },
  {
    fault: 'React Hook Form loaded with a template literal',
    file: 'src/app/a.tsx',
    code: 'void import(`react-hook-form`);',
    rule: 'no-restricted-syntax',
    message: 'Import React Hook Form directly',
  },
  {
    fault: 'the form developer tools loaded in a form test',
    file: 'src/features/form/a.test.tsx',
    code: 'void import(`react-hook-form/devtools`);',
    rule: 'no-restricted-syntax',
    message: 'developer tools',
  },
  {
    fault: 'a message bar in a feature',
    file: feature,
    code: "import {MessageBar as Bar} from '@fluentui/react-components';",
    rule: 'no-restricted-imports',
    message: 'Use MessageArea',
  },
  {
    fault: 'a message group in app',
    file: 'src/app/a.tsx',
    code: "import {MessageBarGroup} from '@fluentui/react-components';",
    rule: 'no-restricted-imports',
    message: 'Use MessageArea',
  },
  {
    fault: 'a second message bar in shared code',
    file: 'src/components/a.tsx',
    code: "import {MessageBar} from '@fluentui/react-components';",
    rule: 'no-restricted-imports',
    message: 'Use MessageArea',
  },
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
    message: 'Only app/ and routes/ load code on demand',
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
  {
    fault: 'checks written by hand',
    file: feature,
    code: "import * as v from 'valibot';",
    rule: 'no-restricted-imports',
    message: 'A new package',
  },
  {
    fault: 'the router inside a feature',
    file: feature,
    code: "import {useRouter} from '@tanstack/react-router';",
    rule: 'no-restricted-imports',
    message: 'Only routes/, app/ and components/',
  },
  {
    fault: 'another TanStack package',
    file: 'src/app/a.tsx',
    code: "import {a} from '@tanstack/react-table';",
    rule: 'no-restricted-imports',
    message: 'A new package',
  },
  {
    fault: 'server data loaded in lib',
    file: 'src/lib/a.ts',
    code: "import {useQuery} from '@tanstack/react-query';",
    rule: 'no-restricted-imports',
    message: 'lib/ has no React',
  },
  {
    fault: 'a feature that sets up the generated client',
    file: 'src/features/a/a.ts',
    code: "import {createClient} from '@/api/client';",
    rule: 'no-restricted-imports',
    message: 'Only lib/ sets up the generated client',
  },
  {
    fault: 'the app that sends a request',
    file: 'src/app/a.ts',
    code: "import {listTemplates} from '@/api/sdk.gen';",
    rule: 'no-restricted-imports',
    message: 'Ask the server from a feature',
  },
  {
    fault: 'shared code that asks the server',
    file: 'src/components/a.ts',
    code: "import {listTemplatesOptions} from '@/api/@tanstack/react-query.gen';",
    rule: 'no-restricted-imports',
    message: 'Ask the server from a feature',
  },
  {
    fault: 'the app that sets up the generated client',
    file: 'src/app/a.ts',
    code: "import {client} from '../api/client.gen';",
    rule: 'no-restricted-imports',
    message: 'Only lib/ sets up the generated client',
  },
];

test(
  'lint lets a feature ask the server',
  async () => {
    const code = [
      "import {listTemplatesOptions} from '@/api/@tanstack/react-query.gen';",
      "import {listTemplates} from '@/api/sdk.gen';",
    ].join('\n');
    const rule = 'no-restricted-imports';
    expect(
      await reportsFor({fault: '', file: feature, code, rule}),
    ).toStrictEqual([]);
  },
  lintTimeout,
);

test.each(['src/app/a.tsx', 'src/components/a.tsx', feature])(
  'lint lets %s load server data, and read the generated types',
  async (file) => {
    const code = [
      "import {useQuery} from '@tanstack/react-query';",
      "import type {Template} from '@/api/types.gen';",
    ].join('\n');
    const rule = 'no-restricted-imports';
    expect(await reportsFor({fault: '', file, code, rule})).toStrictEqual([]);
  },
  lintTimeout,
);

test.each(['src/app/a.tsx', 'src/routes/a.tsx', 'src/components/a.tsx'])(
  'lint lets %s use the router',
  async (file) => {
    const code = "import {useRouter} from '@tanstack/react-router';";
    const rule = 'no-restricted-imports';
    expect(await reportsFor({fault: '', file, code, rule})).toStrictEqual([]);
  },
  lintTimeout,
);

test(
  'lint lets the form control its fields',
  async () => {
    const file = 'src/features/form/fields/a.tsx';
    const code = "import {useController} from 'react-hook-form';";
    const rule = 'no-restricted-imports';
    expect(await reportsFor({fault: '', file, code, rule})).toStrictEqual([]);
  },
  lintTimeout,
);

test(
  'lint lets the app load a local module with a template literal',
  async () => {
    const file = 'src/app/a.tsx';
    const code = 'void import(`./form`);';
    const rule = 'no-restricted-syntax';
    expect(await reportsFor({fault: '', file, code, rule})).toStrictEqual([]);
  },
  lintTimeout,
);

test.each(faults)(
  'lint reports $fault',
  async (fault) => {
    expect(await reportsFor(fault)).toContainEqual(
      expect.stringContaining(fault.message ?? ''),
    );
  },
  lintTimeout,
);
test(
  'permits the reader to load just the PDF.js adapter',
  async () => {
    expect(
      await reportsFor({
        fault: '',
        file: viewer,
        code: "void import('./adapter');",
        rule: 'no-restricted-syntax',
      }),
    ).toStrictEqual([]);
    const code = `
  import 'pdfjs-dist';
  import 'pdfjs-dist/web/pdf_viewer.mjs';
  import 'pdfjs-dist/web/pdf_viewer.css?url';
  import 'pdfjs-dist/build/pdf.worker.mjs?url';
  `;
    expect(
      await reportsFor({
        fault: '',
        file: adapter,
        code,
        rule: 'no-restricted-imports',
      }),
    ).toStrictEqual([]);
  },
  lintTimeout,
);
