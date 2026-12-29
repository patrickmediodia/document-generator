/*
 * Rules from plugins for React: hooks, effects, accessible markup and styles.
 *
 * Forbids misused hooks and effects, markup that keyboard and screen reader
 * users cannot use, and Griffel styles that do not do what they say. Forbids
 * component files that Vite cannot reload in place.
 */
import react from '@eslint-react/eslint-plugin';
import griffel from '@griffel/eslint-plugin';
import jsxA11y from 'eslint-plugin-jsx-a11y';
import reactHooks from 'eslint-plugin-react-hooks';
import effects from 'eslint-plugin-react-you-might-not-need-an-effect';
import {reactRefresh} from 'eslint-plugin-react-refresh';

const hooksPreset = reactHooks.configs.flat['recommended-latest'];

// The React team's plugin already reports these.
const duplicateReactRules = Object.fromEntries(
  Object.keys(hooksPreset.rules).map((name) => [
    name.replace('react-hooks/', '@eslint-react/'),
    'off',
  ]),
);

export const components = {
  extends: [
    react.configs['strict-type-checked'],
    hooksPreset,
    effects.configs.strict,
    jsxA11y.flatConfigs.strict,
    griffel.configs.recommended,
  ],
  rules: {
    ...duplicateReactRules,
    // Styles stay beside the component that uses them.
    '@griffel/styles-file': 'off',
    // Safari drops list semantics from unstyled lists without the role.
    'jsx-a11y/no-redundant-roles': [
      'error',
      {nav: ['navigation'], ul: ['list']},
    ],
  },
};

export const fastRefresh = reactRefresh.configs.vite({
  allowExportNames: ['Route'],
  extraHOCs: ['createLink'],
});
