import {expect, test} from 'vitest';

import {isolated} from './isolate-name';

test('leaves a name that reads from left to right as it is', () => {
  expect(isolated('Invoice (2) für Müller')).toBe('Invoice (2) für Müller');
});

test.each([
  ['a right-to-left override', 'Invoice\u202Eexe'],
  ['right-to-left letters', 'עברית'],
])('isolates a name with %s', (_what, name) => {
  expect(isolated(name)).toBe(`\u2068${name}\u2069`);
});

test('does not let a name end its own isolation', () => {
  expect(isolated('a\u2069\u202Eb\u2067')).toBe('\u2068a\u202Eb\u2069');
});
