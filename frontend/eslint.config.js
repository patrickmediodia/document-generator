// Says which files get which lint rules. The rules are in eslint/, by topic.
import {defineConfig, globalIgnores} from 'eslint/config';

import {styleSyntax} from './eslint/colors.js';
import {fluentNameSyntax, htmlProperties} from './eslint/components.js';
import {
  applicationImports,
  fluentOnly,
  lazyImport,
  moduleSyntax,
  noApp,
  noComponents,
  noDefaultExports,
  noFeatures,
  noOtherFeatures,
  noPackages,
  noReactCode,
  restrictImports,
} from './eslint/imports.js';
import {confusingGlobals, everyFile} from './eslint/javascript.js';
import {components, fastRefresh} from './eslint/react.js';
import {requestGlobals, requestProperties} from './eslint/requests.js';
import {
  browserTests,
  noBareTest,
  specNamedUnitTests,
  unitTests,
} from './eslint/tests.js';
import {generatedTypes, notTypeScript, typedCode} from './eslint/typescript.js';

const typescriptFiles = ['**/*.{ts,tsx}'];
const sourceFiles = ['src/**/*.{ts,tsx}'];
const testFiles = ['src/**/*.{test,test-helper}.{ts,tsx}'];
const browserTestFiles = ['tests/e2e/**/*.{ts,tsx}'];
const otherScriptFiles = ['**/*.{js,cjs,mjs,jsx,cts,mts}'];
const lintFiles = ['eslint.config.js', 'eslint/*.js'];

function restrictSyntax(...selectors) {
  return {'no-restricted-syntax': ['error', ...moduleSyntax, ...selectors]};
}

const applicationSyntax = [...styleSyntax, ...fluentNameSyntax];

export default defineConfig(
  globalIgnores(['dist/', 'playwright-report/', 'test-results/']),
  {
    linterOptions: {
      reportUnusedDisableDirectives: 'error',
      reportUnusedInlineConfigs: 'error',
    },
  },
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
  {files: sourceFiles, ...components},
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
    files: ['src/app.tsx', 'src/app/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: restrictImports(applicationImports, []),
  },
  {
    files: ['src/features/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: {
      ...restrictImports([...applicationImports, noApp, noOtherFeatures]),
      ...restrictSyntax(...applicationSyntax, lazyImport),
    },
  },
  // A relative path that leaves the feature leads to another one.
  ...[1, 2, 3].map((depth) => ({
    files: [`src/features/${'*/'.repeat(depth)}*.{ts,tsx}`],
    ignores: testFiles,
    rules: restrictImports([
      ...applicationImports,
      noApp,
      noOtherFeatures,
      {regex: `^(\\.\\./){${depth}}`, message: noOtherFeatures.message},
    ]),
  })),
  {
    files: ['src/components/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: {
      ...restrictImports([...applicationImports, noApp, noFeatures]),
      ...restrictSyntax(...applicationSyntax, lazyImport),
    },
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
    // Vite and Playwright load their configuration through default exports.
    files: ['{src,tests}/**/*.{ts,tsx}'],
    ...noDefaultExports,
  },
  {
    files: testFiles,
    ...unitTests,
    rules: {...unitTests.rules, ...restrictImports([fluentOnly], [])},
  },
  {files: browserTestFiles, ...browserTests},
  {
    // One thing is timed after another.
    files: ['tests/speed/*.ts'],
    rules: {'no-await-in-loop': 'off'},
  },
  {
    files: ['tests/e2e/**/*.spec.{ts,tsx}'],
    rules: restrictImports([], [noBareTest]),
  },
  {
    // Generated from openapi.yaml.
    files: ['src/api-types.ts'],
    ...generatedTypes,
  },
  {files: ['src/**/*.spec.{ts,tsx}'], ...specNamedUnitTests},
  {
    // Only TypeScript gets every rule. Last, so that nothing overrides it.
    files: otherScriptFiles,
    ignores: lintFiles,
    ...notTypeScript,
  },
);
