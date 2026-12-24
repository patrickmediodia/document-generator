// Plants faults for the rules in eslint/colors.js and color-patterns.js.
import {expect, test} from 'vitest';

import {
  type Fault,
  lintTimeout,
  reportsFor,
  lint,
  type Sample,
} from './eslint.test-helper';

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

const faults: Fault[] = [
  {
    fault: 'a fixed color',
    file: 'src/features/a/a.tsx',
    code: "export const useStyles = makeStyles({a: {color: '#fff'}});",
    rule: 'no-restricted-syntax',
    message: 'Use a color from tokens',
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
  "export const a = 'Invoice #100';",
  'export const A = () => <a href="#added">Added</a>;',
  'export const A = () => <a href="#add">Add</a>;',
  "shorthands.borderColor('transparent');",
  "shorthands.border('1px', 'solid', tokens.colorNeutralStroke1);",
].map(syntax);

test.each(accepted)(
  'lint accepts $code',
  async (sample) => {
    expect(await lint(sample)).toStrictEqual([]);
  },
  lintTimeout,
);
