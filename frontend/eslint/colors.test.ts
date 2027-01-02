// Plants faults for the rules in eslint/colors.js and color-patterns.js.
import {expect, test} from 'vitest';

import {
  type Fault,
  lintTimeout,
  reportsFor,
  lint,
  type Sample,
} from './lint.test-helper';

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

const signInCard = 'src/features/session/sign-in-card.tsx';
const navy = "export const a = '#13233b';";

const faults: Fault[] = [
  {
    fault: 'the navy of the sign-in card in another file',
    file: feature,
    code: navy,
    rule: 'no-restricted-syntax',
    message: 'Use a color from tokens',
  },
  {
    fault: 'another fixed color in the sign-in card',
    file: signInCard,
    code: "export const a = '#13233c';",
    rule: 'no-restricted-syntax',
    message: 'Use a color from tokens',
  },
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
  // One sample for each way that eslint/color-patterns.js knows.
  ...[
    "export const a = '#fff !important';",
    "export const a = '#fff;';",
    "export const a = 'solid #abc';",
    "export const a = 'dashed #abc';",
    "export const a = 'dotted #abc';",
    "export const a = 'double #abc';",
    "export const a = 'groove #abc';",
    "export const a = 'ridge #abc';",
    "export const a = 'inset #abc';",
    "export const a = 'outset #abc';",
    "export const a = 'thin #abc';",
    "export const a = 'medium #abc';",
    "export const a = 'thick #abc';",
    "export const a = '2px #abc';",
    "export const a = '1em #abc';",
    "export const a = '1rem #abc';",
    "export const a = '0 #abc';",
    "export const a = '#abc solid';",
    "export const a = '#abc thin';",
    "export const a = '#abc #def';",
    "export const a = 'color: #fff';",
    "export const a = 'background: #fff';",
    "export const a = 'rgb(0, 0, 0)';",
    "export const a = 'rgba(0, 0, 0, 0.5)';",
    "export const a = 'hsl(0 0% 0%)';",
    "export const a = 'hwb(0 0% 0%)';",
    "export const a = 'lab(0 0 0)';",
    "export const a = 'lch(0 0 0)';",
    "export const a = 'oklab(0 0 0)';",
    "export const a = 'oklch(0 0 0)';",
    "export const a = 'color(srgb 0 0 0)';",
    "export const a = 'color-mix(in srgb, red, blue)';",
  ].map(fixedColor),
  // A hex color counts anywhere in style code.
  ...[
    "makeStyles({a: {boxShadow: 'a #abc'}});",
    "makeResetStyles({boxShadow: 'a #abc'});",
    "makeStaticStyles({a: {boxShadow: 'a #abc'}});",
    "shorthands.gap('a #abc');",
    "export const A = () => <p style={{boxShadow: 'a #abc'}} />;",
  ].map(fixedColor),
  // Named colors.
  ...[
    "makeStyles({a: {color: 'red'}});",
    "makeStyles({a: {backgroundColor: 'red'}});",
    "shorthands.borderRight('1px', 'solid', 'red');",
    "shorthands.borderBottom('1px', 'solid', 'red');",
    "shorthands.borderLeft('1px', 'solid', 'red');",
    "shorthands.textDecoration('underline', 'solid', 'red');",
  ].map(fixedColor),
  ...[
    {
      code: "makeStyles({a: {margin: 'var(--space)'}});",
      message: 'not theme CSS variables',
    },
    {
      code: 'export const A = () => <p className="a" />;',
      message: 'join classes with mergeClasses',
    },
    {
      code: "export const A = () => <p className={'a ' + b} />;",
      message: 'join classes with mergeClasses',
    },
    {
      code: 'export const A = () => <p style={{margin: 0}} />;',
      message: 'Put fixed styles in makeStyles',
    },
  ].map(({code, message}) => ({
    fault: `styling written as ${code}`,
    file: feature,
    code,
    rule: 'no-restricted-syntax',
    message,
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
  "export const a = 'Invoice #100';",
  'export const A = () => <a href="#added">Added</a>;',
  'export const A = () => <a href="#add">Add</a>;',
  "shorthands.borderColor('transparent');",
  "shorthands.border('1px', 'solid', tokens.colorNeutralStroke1);",
]
  .map(syntax)
  .concat({file: signInCard, code: navy, rule: 'no-restricted-syntax'});

test.each(accepted)(
  'lint accepts $code',
  async (sample) => {
    expect(await lint(sample)).toStrictEqual([]);
  },
  lintTimeout,
);
