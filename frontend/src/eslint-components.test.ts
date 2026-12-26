// Plants faults for the rules in eslint/components.js.
import {expect, test} from 'vitest';

import {
  type Fault,
  lintTimeout,
  reportsFor,
  lint,
  type Sample,
} from './eslint.test-helper';

const feature = 'src/features/a/a.tsx';

const faults: Fault[] = [
  {
    fault: 'an unnamed icon button',
    file: 'src/features/a/a.tsx',
    code: 'export const A = () => <Button icon={<Icon />} />;',
    rule: 'no-restricted-syntax',
    message: 'Name an icon-only button',
  },
  {
    fault: 'an unnamed Fluent compound button',
    file: feature,
    code: 'export const A = () => <CompoundButton icon={<Icon />} />;',
    rule: 'no-restricted-syntax',
    message: 'Name an icon-only button',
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

const accepted: Sample[] = [
  {
    file: feature,
    code: 'export const A = () => <UploadButton onFiles={onFiles} />;',
    rule: 'no-restricted-syntax',
  },
];

test.each(accepted)(
  'lint accepts $code',
  async (sample) => {
    expect(await lint(sample)).toStrictEqual([]);
  },
  lintTimeout,
);
