// Check that neither lint configuration lets a comment change the rules.
import {join} from 'node:path';

import {describe, expect, test} from 'vitest';

import {lint, lintTimeout} from './lint.test-helper';

const projects = [
  {folder: join(import.meta.dirname, '..'), file: 'src/lib/a.ts'},
  {folder: join(import.meta.dirname, '../../tests/e2e'), file: 'a.spec.ts'},
];

const directives = [
  'var a = 1; // eslint-disable-line no-var -- example',
  '// eslint-disable-next-line no-var\nvar a = 1;',
  '/* eslint-disable */\nvar a = 1;',
  '/* eslint-disable\n no-var */\nvar a = 1;\n/* eslint-enable no-var */',
  '/* eslint-enable */\nvar a = 1;',
  '/* eslint no-var: "off" */\nvar a = 1;',
  '/* eslint-disable @eslint-community/eslint-comments/no-use */\nvar a = 1;',
  '/* global a */\nvar a = 1;',
  '/* exported a */\nvar a = 1;',
];

describe.each(projects)('$file', (project) => {
  test.each(directives)(
    'rejects %s and reports no-var',
    async (code) => {
      const messages = await lint({...project, code, rule: 'no-var'});
      expect(
        messages
          .filter(({ruleId}) => ruleId === null)
          .map(({message}) => message),
      ).toContainEqual(expect.stringContaining('noInlineConfig'));
      expect(messages).toContainEqual(
        expect.objectContaining({ruleId: 'no-var'}),
      );
    },
    lintTimeout,
  );

  test(
    'reports even an unused directive',
    async () => {
      const messages = await lint({
        ...project,
        code: '// eslint-disable-next-line no-var\nconst a = 1;',
        rule: 'no-var',
      });
      expect(
        messages
          .filter(({ruleId}) => ruleId === null)
          .map(({message}) => message),
      ).toContainEqual(expect.stringContaining('noInlineConfig'));
    },
    lintTimeout,
  );
});
