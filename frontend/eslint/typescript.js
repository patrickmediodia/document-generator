/*
 * Rules for TypeScript, and against writing anything else.
 *
 * Forbids unchecked types, such as casts and `!`, because they hide the errors
 * that the compiler would find. Forbids .js, .jsx and similar files, except the
 * lint configuration itself, because only TypeScript gets every rule.
 */
import tseslint from 'typescript-eslint';

export const typedCode = {
  extends: [tseslint.configs.all, tseslint.configs.strictTypeChecked],
  rules: {
    '@typescript-eslint/class-methods-use-this': [
      'error',
      {exceptMethods: ['componentDidCatch']},
    ],
    '@typescript-eslint/explicit-member-accessibility': [
      'error',
      {accessibility: 'no-public'},
    ],
    '@typescript-eslint/naming-convention': [
      'error',
      {selector: 'typeLike', format: ['PascalCase']},
      {
        selector: 'variableLike',
        format: ['camelCase', 'PascalCase', 'UPPER_CASE'],
        leadingUnderscore: 'allow',
      },
    ],
    '@typescript-eslint/no-confusing-void-expression': [
      'error',
      {ignoreArrowShorthand: true},
    ],
    '@typescript-eslint/no-non-null-assertion': 'error',
    '@typescript-eslint/prefer-destructuring': [
      'error',
      {VariableDeclarator: {object: true, array: false}},
    ],
    '@typescript-eslint/promise-function-async': [
      'error',
      {checkArrowFunctions: false},
    ],
    '@typescript-eslint/restrict-template-expressions': [
      'error',
      {
        allowAny: false,
        allowBoolean: false,
        allowNever: false,
        allowNullish: false,
        allowNumber: true,
        allowRegExp: false,
      },
    ],
    '@typescript-eslint/strict-boolean-expressions': [
      'error',
      {allowNumber: false, allowString: false},
    ],
    '@typescript-eslint/switch-exhaustiveness-check': [
      'error',
      {
        allowDefaultCaseForExhaustiveSwitch: false,
        requireDefaultForNonUnion: true,
      },
    ],

    // Reports correct code.
    '@typescript-eslint/explicit-function-return-type': 'off',
    '@typescript-eslint/init-declarations': 'off',
    '@typescript-eslint/no-magic-numbers': 'off',
    '@typescript-eslint/prefer-readonly-parameter-types': 'off',
  },
};

/** Lets the types generated from openapi.yaml keep its names. */
export const generatedTypes = {
  rules: {
    '@typescript-eslint/consistent-indexed-object-style': 'off',
    '@typescript-eslint/naming-convention': 'off',
  },
};

export const notTypeScript = {
  languageOptions: {parser: tseslint.parser},
  linterOptions: {noInlineConfig: true},
  rules: {
    'no-restricted-syntax': [
      'error',
      {
        selector: 'Program',
        message: 'Write TypeScript in a .ts or .tsx file.',
      },
    ],
  },
};
