/*
 * Rules for every JavaScript and TypeScript file.
 *
 * Forbids code that is hard to read or easy to get wrong: long functions,
 * functions with more than 8 paths through them, deep nesting, forgotten console
 * messages and lint turned off without a reason. Tests may have long functions.
 *
 * Also lists browser globals, such as name, that only application code must not
 * use, because a forgotten variable would silently become one of them.
 */
import js from '@eslint/js';
import comments from '@eslint-community/eslint-plugin-eslint-comments/configs';

export const confusingGlobals = [
  'close',
  'event',
  'find',
  'length',
  'name',
  'open',
  'origin',
  'parent',
  'status',
  'stop',
  'top',
].map((name) => ({name, message: 'Declare a variable, or write window.'}));

export const everyFile = {
  extends: [js.configs.all, comments.recommended],
  rules: {
    '@eslint-community/eslint-comments/no-use': [
      'error',
      {allow: ['eslint-disable-line', 'eslint-disable-next-line']},
    ],
    '@eslint-community/eslint-comments/require-description': 'error',
    complexity: ['error', 8],
    curly: ['error', 'all'],
    eqeqeq: ['error', 'always', {null: 'ignore'}],
    'func-style': ['error', 'declaration', {allowTypeAnnotation: true}],
    // A file has one job, which review checks. A line count does not.
    'max-lines': 'off',
    'max-lines-per-function': [
      'error',
      {max: 100, skipBlankLines: true, skipComments: true},
    ],
    'max-statements': ['error', 20],
    'no-console': ['error', {allow: ['error']}],
    'no-duplicate-imports': ['error', {allowSeparateTypeImports: true}],
    'no-plusplus': ['error', {allowForLoopAfterthoughts: true}],
    'no-void': ['error', {allowAsStatement: true}],
    'one-var': ['error', 'never'],

    // Conflicts with another rule or the style guide.
    camelcase: 'off',
    'default-case': 'off',
    'no-continue': 'off',
    'no-eq-null': 'off',
    // Reports correct code.
    'capitalized-comments': 'off',
    'id-length': 'off',
    'no-inline-comments': 'off',
    'no-magic-numbers': 'off',
    'no-ternary': 'off',
    'no-undefined': 'off',
    'sort-imports': 'off',
    'sort-keys': 'off',
  },
};
