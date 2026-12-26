/* Says which lint rules the files in tests/e2e/ get. */
import {defineConfig, globalIgnores} from 'eslint/config';

import {htmlProperties} from './components.js';
import {moduleSyntax, noDefaultExports, restrictImports} from './imports.js';
import {everyFile} from './javascript.js';
import {browserTests, noBareTest} from './tests.js';
import {notTypeScript, typedCode} from './typescript.js';

const typescriptFiles = ['**/*.{ts,tsx}'];
// Playwright loads it through a default export, and it holds no test.
const playwrightConfig = 'playwright.config.ts';
// The measurements of the page's speed, which are not tests.
const speedFiles = ['speed/**/*.{ts,tsx}'];

/** The rules for the folder, which has its own tsconfig.json. */
export function browserTestConfig(folder) {
  return defineConfig(
    globalIgnores(['playwright-report/', 'test-results/']),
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
        'no-restricted-syntax': ['error', ...moduleSyntax],
      },
    },
    {
      files: typescriptFiles,
      ...typedCode,
      languageOptions: {
        parserOptions: {projectService: true, tsconfigRootDir: folder},
      },
    },
    {files: typescriptFiles, ignores: [playwrightConfig], ...noDefaultExports},
    {
      files: typescriptFiles,
      ignores: [playwrightConfig, ...speedFiles],
      ...browserTests,
    },
    {
      // One thing is timed after another.
      files: speedFiles,
      rules: {'no-await-in-loop': 'off'},
    },
    {
      files: ['**/*.spec.{ts,tsx}'],
      rules: restrictImports([], [noBareTest]),
    },
    {
      // Only TypeScript gets every rule. Last, so that nothing overrides it.
      files: ['**/*.{js,cjs,mjs,jsx,cts,mts}'],
      ignores: ['eslint.config.js'],
      ...notTypeScript,
    },
  );
}
