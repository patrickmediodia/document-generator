import {ESLint} from 'eslint';
import {expect, test} from 'vitest';

import packageJson from '../package.json?raw';

interface Fault {
  fault: string;
  file: string;
  code: string;
  rule: string;
  typed?: boolean;
  message?: string;
}

type Sample = Pick<Fault, 'code' | 'file' | 'rule'>;

const feature = 'src/features/a/a.tsx';

function fixedColor(code: string): Fault {
  return {
    fault: `a fixed color in ${code}`,
    file: feature,
    code,
    rule: 'no-restricted-syntax',
    message: 'Use a color from tokens',
  };
}

function syntax(code: string): Sample {
  return {file: feature, code, rule: 'no-restricted-syntax'};
}

// At least one planted fault for each group of rules in eslint.config.js.
const faults: Fault[] = [
  {
    fault: 'unchecked API data',
    file: 'src/main.tsx',
    typed: true,
    code: 'export const read = (data: unknown) => data as {id: string};',
    rule: '@typescript-eslint/no-unsafe-type-assertion',
  },
  {
    fault: 'a count shown as a condition',
    file: 'src/main.tsx',
    typed: true,
    code: 'export const Count = (p: {n: number}) => <p>{p.n && <br />}</p>;',
    rule: '@eslint-react/no-leaked-conditional-rendering',
  },
  {
    fault: 'a forgotten debug message',
    file: 'src/lib/a.ts',
    code: 'console.log(1);',
    rule: 'no-console',
  },
  {
    fault: 'a disable comment without a reason',
    file: 'src/lib/a.ts',
    code: '// eslint-disable-next-line no-var\nvar a = 1;',
    rule: '@eslint-community/eslint-comments/require-description',
  },
  {
    fault: 'an effect that belongs in an event handler',
    file: 'src/features/a/a.tsx',
    code: `import {useEffect, useState} from 'react';
      export function A({send}) {
        const [sent, setSent] = useState(false);
        useEffect(() => { if (sent) { send(); } }, [sent, send]);
        return <button onClick={() => setSent(true)}>Send</button>;
      }`,
    rule: 'react-you-might-not-need-an-effect/no-event-handler',
  },
  {
    fault: 'a mouse-only control',
    file: 'src/features/a/a.tsx',
    code: 'export const A = () => <div onClick={run} />;',
    rule: 'jsx-a11y/click-events-have-key-events',
  },
  {
    fault: 'an unnamed icon button',
    file: 'src/features/a/a.tsx',
    code: 'export const A = () => <Button icon={<Icon />} />;',
    rule: 'no-restricted-syntax',
    message: 'Name an icon-only button',
  },
  {
    fault: 'a fixed color',
    file: 'src/features/a/a.tsx',
    code: "export const useStyles = makeStyles({a: {color: '#fff'}});",
    rule: 'no-restricted-syntax',
    message: 'Use a color from tokens',
  },
  {
    fault: 'an import from another feature',
    file: 'src/features/a/a.ts',
    code: "import {b} from '../b/b';",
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
    fault: 'a request outside lib',
    file: 'src/features/a/a.ts',
    code: "void fetch('/api/health');",
    rule: 'no-restricted-globals',
    message: 'Send requests through lib/',
  },
  {
    fault: 'a focused unit test',
    file: 'src/a.test.ts',
    code: "import {test} from 'vitest';\ntest.only('a', () => {});",
    rule: 'vitest/no-focused-tests',
  },
  {
    fault: 'a query that throws when checking for absence',
    file: 'src/a.test.tsx',
    code: "expect(screen.getByText('a')).toBeNull();",
    rule: 'testing-library/prefer-presence-queries',
  },
  {
    fault: 'a fixed wait in a browser test',
    file: 'tests/e2e/a.spec.ts',
    code: "test('a', async ({page}) => { await page.waitForTimeout(1); });",
    rule: 'playwright/no-wait-for-timeout',
  },
  {
    fault: 'a browser test without the page error check',
    file: 'tests/e2e/a.spec.ts',
    code: "import {test} from '@playwright/test';",
    rule: 'no-restricted-imports',
  },
  {
    fault: 'a changed parameter',
    file: 'src/lib/a.ts',
    code: 'export function f(a) { a = 1; return a; }',
    rule: 'no-param-reassign',
  },
  {
    fault: 'code nested too deeply',
    file: 'src/lib/a.ts',
    code: 'if (a) { if (b) { if (c) { if (d) { if (e) { f(); } } } } }',
    rule: 'max-depth',
  },
  {
    fault: 'a default export',
    file: 'src/lib/a.ts',
    code: 'export default 1;',
    rule: 'no-restricted-exports',
  },
  {
    fault: 'a conditional hook',
    file: 'src/features/a/a.ts',
    code: 'export function useA(on) { if (on) { useState(on); } }',
    rule: 'react-hooks/rules-of-hooks',
  },
  {
    fault: 'a component file that exports other values',
    file: 'src/features/a/a.tsx',
    code: 'export const a = new Map();\nexport const A = () => <p />;',
    rule: 'react-refresh/only-export-components',
  },
  {
    fault: 'a misspelled pseudo element',
    file: 'src/features/a/a.ts',
    code: "makeStyles({a: {':before': {content: 'a'}}});",
    rule: '@griffel/pseudo-element-naming',
  },
  {
    fault: 'a feature that loads code on demand',
    file: 'src/features/a/a.ts',
    code: "void import('./b');",
    rule: 'no-restricted-syntax',
    message: 'Only app/ loads code on demand',
  },
  ...['js', 'cjs', 'mjs', 'jsx', 'cts', 'mts'].map((extension) => ({
    fault: `a .${extension} file, even one that turns lint off`,
    file: `src/a.${extension}`,
    code: '/* eslint-disable */\ntest.only();',
    rule: 'no-restricted-syntax',
    message: 'Write TypeScript',
  })),
  ...['src/a.spec.ts', 'src/features/a/a.spec.tsx'].map((file) => ({
    fault: `a unit test named ${file}, even one that turns lint off`,
    file,
    code: '/* eslint-disable */\ntest.only();',
    rule: 'no-restricted-syntax',
    message: 'Name unit tests *.test.ts or *.test.tsx',
  })),
  {
    fault: 'a fixed wait in a .tsx browser test',
    file: 'tests/e2e/a.spec.tsx',
    code: "test('a', async ({page}) => { await page.waitForTimeout(1); });",
    rule: 'playwright/no-wait-for-timeout',
  },
  {
    fault: 'an unnamed Fluent compound button',
    file: feature,
    code: 'export const A = () => <CompoundButton icon={<Icon />} />;',
    rule: 'no-restricted-syntax',
    message: 'Name an icon-only button',
  },
  ...[
    "export const a = '#fff';",
    "export const a = '#a1b2c3';",
    "export const a = '1px solid #ccc';",
    "export const a = '#ccc 1px solid';",
    "export const a = 'linear-gradient(90deg, #fff, #000)';",
    'export const a = (w: string) => w + ` solid #ccc`;',
    'export const A = () => <Icon color="#fff" />;',
    "makeStyles({a: {boxShadow: 'var(--x) #000'}});",
    "shorthands.borderColor('red');",
    "shorthands.borderColor(tokens.a, 'red');",
    "shorthands.border('1px', 'solid', 'red');",
    "shorthands.borderTop('solid', '1px', 'red');",
    "shorthands.outline('1px', 'solid', 'red');",
  ].map(fixedColor),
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

// Correct code that a rule must leave alone.
const accepted: Sample[] = [
  ...[
    'export const A = () => <UploadButton onFiles={onFiles} />;',
    "export const a = 'Invoice #100';",
    'export const A = () => <a href="#added">Added</a>;',
    'export const A = () => <a href="#add">Add</a>;',
    "shorthands.borderColor('transparent');",
    "shorthands.border('1px', 'solid', tokens.colorNeutralStroke1);",
  ].map(syntax),
  {file: 'eslint.config.js', code: 'f();', rule: 'no-restricted-syntax'},
];

/** Lints code as if it were the named file, which need not exist. */
async function lint({file, code, rule}: Sample, typed = false) {
  const eslint = new ESLint({
    ruleFilter: ({ruleId}) => ruleId === rule,
    overrideConfig: {languageOptions: {parserOptions: {projectService: typed}}},
  });
  const results = await eslint.lintText(code, {filePath: file});
  return results.flatMap(({messages}) => messages);
}

test.each(faults)(
  'lint reports $fault',
  async (fault) => {
    const messages = await lint(fault, fault.typed);
    const reported = messages
      .filter(({ruleId}) => ruleId === fault.rule)
      .map(({message}) => message);

    expect(reported).toContainEqual(
      expect.stringContaining(fault.message ?? ''),
    );
  },
  30_000,
);

test.each(accepted)(
  'lint accepts $code',
  async (sample) => {
    expect(await lint(sample)).toStrictEqual([]);
  },
  30_000,
);

test('npm run lint also runs Knip', () => {
  expect(JSON.parse(packageJson)).toHaveProperty(
    'scripts.lint',
    expect.stringMatching(/&& knip$/u),
  );
});
