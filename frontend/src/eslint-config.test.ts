// Plants faults for the rules in eslint/javascript.js, typescript.js and react.js.
import {expect, test} from 'vitest';

import packageJson from '../package.json?raw';
import {
  type Fault,
  lintTimeout,
  reportsFor,
  lint,
  type Sample,
} from './eslint.test-helper';

/** A function that has this many paths through it. */
function functionWithPaths(paths: number): string {
  const branches = 'if (a) { b(); }\n'.repeat(paths - 1);
  return `export function f(a, b) {\n${branches}}`;
}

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
    fault: 'a function with too many paths',
    file: 'src/lib/a.ts',
    code: functionWithPaths(9),
    rule: 'complexity',
    message: 'Maximum allowed is 8',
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
  ...['js', 'cjs', 'mjs', 'jsx', 'cts', 'mts'].map((extension) => ({
    fault: `a .${extension} file, even one that turns lint off`,
    file: `src/a.${extension}`,
    code: '/* eslint-disable */\ntest.only();',
    rule: 'no-restricted-syntax',
    message: 'Write TypeScript',
  })),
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

const accepted: Sample[] = [
  {file: 'eslint.config.js', code: 'f();', rule: 'no-restricted-syntax'},
  {file: 'eslint/colors.js', code: 'f();', rule: 'no-restricted-syntax'},
];

test.each(accepted)(
  'lint accepts $code in $file',
  async (sample) => {
    expect(await lint(sample)).toStrictEqual([]);
  },
  lintTimeout,
);

test.each([
  {
    allowed: 'a function with 8 paths',
    code: functionWithPaths(8),
    rule: 'complexity',
  },
  {allowed: 'a long file', code: 'f();\n'.repeat(400), rule: 'max-lines'},
])(
  'lint accepts $allowed',
  async ({code, rule}) => {
    expect(await lint({file: 'src/lib/a.ts', code, rule})).toStrictEqual([]);
  },
  lintTimeout,
);

test('npm run lint also runs Knip', () => {
  expect(JSON.parse(packageJson)).toHaveProperty(
    'scripts.lint',
    expect.stringMatching(/&& knip$/u),
  );
});
