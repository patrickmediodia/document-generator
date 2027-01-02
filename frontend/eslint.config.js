// Says which files get which lint rules. The rules are in eslint/, by topic.
import {defineConfig, globalIgnores} from 'eslint/config';

import {styleSyntax, styleSyntaxAllowing} from './eslint/colors.js';
import {fluentNameSyntax, htmlProperties} from './eslint/components.js';
import {
  applicationImports,
  dataImports,
  featureImports,
  fluentOnly,
  formOnly,
  lazyImport,
  moduleSyntax,
  noApp,
  noComponents,
  noDefaultExports,
  noFeatures,
  noOtherFeatures,
  noPackages,
  noReactCode,
  oneMessageArea,
  oneProvider,
  pdfAdapterImports,
  restrictImports,
} from './eslint/imports.js';
import {
  confusingGlobals,
  everyFile,
  linterOptions,
} from './eslint/javascript.js';
import {routes} from './eslint/router.js';
import {queries} from './eslint/query.js';
import {components, fastRefresh} from './eslint/react.js';
import {requestGlobals, requestProperties} from './eslint/requests.js';
import {specNamedUnitTests, unitTests} from './eslint/tests.js';
import {notTypeScript, typedCode} from './eslint/typescript.js';

const typescriptFiles = ['**/*.{ts,tsx}'];
const sourceFiles = ['{src,eslint}/**/*.{ts,tsx}'];
const testFiles = ['{src,eslint}/**/*.{test,test-helper}.{ts,tsx}'];
const otherScriptFiles = ['**/*.{js,cjs,mjs,jsx,cts,mts}'];
const lintFiles = ['eslint.config.js', 'eslint/*.js'];
const ownerApprovedNavy = '#13233b';

function restrictSyntax(...selectors) {
  return {'no-restricted-syntax': ['error', ...moduleSyntax, ...selectors]};
}

const applicationSyntax = [...styleSyntax, ...fluentNameSyntax];

export default defineConfig(
  // src/api/ is generated from openapi.yaml.
  globalIgnores(['dist/', 'src/api/', 'src/routeTree.gen.ts']),
  {linterOptions},
  {
    files: ['**/*.{js,ts,tsx}'],
    ...everyFile,
    rules: {
      ...everyFile.rules,
      'no-restricted-properties': ['error', ...htmlProperties],
      ...restrictSyntax(),
    },
  },
  {
    files: typescriptFiles,
    ...typedCode,
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  {
    files: ['**/*.{js,ts,tsx}'],
    ignores: sourceFiles,
    rules: restrictImports([formOnly], []),
  },
  {files: sourceFiles, ...components},
  {files: sourceFiles, ...queries},
  {files: sourceFiles, ...routes},
  {
    files: sourceFiles,
    ignores: testFiles,
    extends: [fastRefresh],
    rules: {
      'no-restricted-globals': [
        'error',
        ...confusingGlobals,
        ...requestGlobals,
      ],
      'no-restricted-properties': [
        'error',
        ...htmlProperties,
        ...requestProperties,
      ],
      ...restrictImports(applicationImports),
      ...restrictSyntax(...applicationSyntax),
    },
  },
  {
    files: ['src/{app,routes}/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: restrictImports(dataImports, [oneMessageArea]),
  },
  ...['*', 'form'].flatMap((feature) => {
    const root = `src/features/${feature}/`;
    const patterns = [...featureImports, noApp, noOtherFeatures];
    if (feature !== 'form') {
      patterns.push(formOnly);
    }
    return [
      {
        files: [`${root}**/*.{ts,tsx}`],
        ignores: testFiles,
        rules: {
          ...restrictImports(patterns),
          ...restrictSyntax(...applicationSyntax, lazyImport),
        },
      },
      // A relative path that leaves the feature leads to another one.
      ...[1, 2, 3].map((depth) => ({
        files: [`${root}${'*/'.repeat(depth - 1)}*.{ts,tsx}`],
        ignores: testFiles,
        rules: restrictImports([
          ...patterns,
          {regex: `^(\\.\\./){${depth}}`, message: noOtherFeatures.message},
        ]),
      })),
    ];
  }),
  {
    files: ['src/features/session/sign-in-card.tsx'],
    rules: restrictSyntax(
      ...styleSyntaxAllowing(ownerApprovedNavy),
      ...fluentNameSyntax,
      lazyImport,
    ),
  },
  {
    files: ['src/components/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: {
      ...restrictImports([...dataImports, noApp, noFeatures]),
      ...restrictSyntax(...applicationSyntax, lazyImport),
    },
  },
  {
    files: ['src/components/pdf-viewer/adapter.ts'],
    rules: restrictImports(pdfAdapterImports),
  },
  {
    files: ['src/components/pdf-viewer/pdf-viewer.tsx'],
    rules: restrictSyntax(...applicationSyntax, {
      selector: 'ImportExpression:not([source.value="./adapter"])',
      message: 'Load only the PDF.js adapter here.',
    }),
  },
  {
    files: ['src/components/message-area.tsx'],
    rules: restrictImports([...dataImports, noApp, noFeatures], [oneProvider]),
  },
  {
    files: ['src/lib/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: {
      'no-restricted-globals': ['error', ...confusingGlobals],
      'no-restricted-properties': ['error', ...htmlProperties],
      ...restrictImports([noPackages, noApp, noFeatures, noComponents]),
      ...restrictSyntax(lazyImport, noReactCode),
    },
  },
  {
    // Vite loads its configuration through a default export.
    files: sourceFiles,
    ...noDefaultExports,
  },
  {
    files: testFiles,
    ...unitTests,
    rules: {...unitTests.rules, ...restrictImports([fluentOnly], [])},
  },
  {
    files: testFiles,
    ignores: ['src/features/form/**'],
    rules: restrictImports([fluentOnly, formOnly], []),
  },
  {files: ['{src,eslint}/**/*.spec.{ts,tsx}'], ...specNamedUnitTests},
  {
    // Only TypeScript gets every rule. Last, so that nothing overrides it.
    files: otherScriptFiles,
    ignores: lintFiles,
    ...notTypeScript,
  },
);
