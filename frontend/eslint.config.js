import js from '@eslint/js';
import comments from '@eslint-community/eslint-plugin-eslint-comments/configs';
import react from '@eslint-react/eslint-plugin';
import griffel from '@griffel/eslint-plugin';
import vitest from '@vitest/eslint-plugin';
import {defineConfig, globalIgnores} from 'eslint/config';
import jsxA11y from 'eslint-plugin-jsx-a11y';
import playwright from 'eslint-plugin-playwright';
import reactHooks from 'eslint-plugin-react-hooks';
import effects from 'eslint-plugin-react-you-might-not-need-an-effect';
import {reactRefresh} from 'eslint-plugin-react-refresh';
import testingLibrary from 'eslint-plugin-testing-library';
import tseslint from 'typescript-eslint';

const typescriptFiles = ['**/*.{ts,tsx}'];
const sourceFiles = ['src/**/*.{ts,tsx}'];
const testFiles = ['src/**/*.{test,test-helper}.{ts,tsx}'];
const browserTestFiles = ['tests/e2e/**/*.{ts,tsx}'];
const otherScriptFiles = ['**/*.{js,cjs,mjs,jsx,cts,mts}'];

const hooksPreset = reactHooks.configs.flat['recommended-latest'];

// The React team's plugin already reports these.
const duplicateReactRules = Object.fromEntries(
  Object.keys(hooksPreset.rules).map((name) => [
    name.replace('react-hooks/', '@eslint-react/'),
    'off',
  ]),
);

// Blank lines are layout, which lint leaves to Prettier and the author.
const blankLineRules = Object.fromEntries(
  Object.keys(vitest.rules)
    .filter((name) => name.startsWith('padding-around-'))
    .map((name) => [`vitest/${name}`, 'off']),
);

/* What each part of the application may import. */

const fluentOnly = {
  regex: '^@fluentui/(?!react-(components|icons)$)',
  message:
    'Import Fluent UI v9 from @fluentui/react-components or @fluentui/react-icons.',
};
const approvedPackages = {
  regex: String.raw`^(?!\.|@/|react$|react-dom(/client)?$|@fluentui/)`,
  message: 'A new package in the application needs an approved plan.',
};
const noPackages = {
  regex: String.raw`^(?!\.|@/)`,
  message: 'lib/ has no React, Fluent UI or other packages.',
};
const noStylesheets = {
  regex: String.raw`\.(css|less|sass|scss)$`,
  message: 'Style with makeStyles and tokens.',
};
const noTestCode = {
  regex: String.raw`\.test(-helper)?$`,
  message: 'Application code cannot import test code.',
};
const noApp = {
  regex: String.raw`^(@|\.\.(/\.\.)*)/(app|main)(/|$)`,
  message: 'Only main.tsx and app/ import from app/.',
};
const noFeatures = {
  regex: '(^|/)features/',
  message: 'Shared code cannot import from a feature.',
};
const noComponents = {
  regex: '(^|/)components/',
  message: 'lib/ cannot import from components/.',
};
const noOtherFeatures = {
  regex: '(^|/)features/',
  message:
    'Features do not import each other. Use a relative path inside a feature, and connect features in app/.',
};
const oneProvider = {
  name: '@fluentui/react-components',
  importNames: ['FluentProvider'],
  message: 'Keep one FluentProvider, in app/.',
};
const applicationImports = [
  fluentOnly,
  approvedPackages,
  noStylesheets,
  noTestCode,
];

function restrictImports(patterns, paths = [oneProvider]) {
  return {'no-restricted-imports': ['error', {paths, patterns}]};
}

// Only the shared `test` fails on page errors.
const noBareTest = {
  name: '@playwright/test',
  importNames: ['default', 'test'],
  message: 'Import test from ./library, which fails on page errors.',
};

/* Syntax that no other rule reports. */

const moduleSyntax = [
  {
    selector: 'ExportAllDeclaration, ExportNamedDeclaration[declaration=null]',
    message: 'Export where the code is defined. Do not re-export.',
  },
];
const stylesCall = 'CallExpression[callee.name=/^make(Reset|Static)?Styles$/]';
const colorKeyword =
  '/^(transparent|currentcolor|inherit|initial|unset|none|Canvas|CanvasText|LinkText|GrayText|Highlight|HighlightText|ButtonFace|ButtonText|ButtonBorder)$/i';
const shorthandCall = "CallExpression[callee.object.name='shorthands']";

// A hex color, and the CSS around it that tells it apart from text like '#100'.
const hex = String.raw`#([0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})(?![\w-])`;
const borderStyle = 'solid|dashed|dotted|double|groove|ridge|inset|outset';
const cssColor = [
  // The color alone.
  String.raw`^\s*${hex}(\s+!important)?\s*;?\s*$`,
  // After a border style or a length, or before one or another color.
  String.raw`(\b(${borderStyle}|thin|medium|thick)|\d(px|r?em)|(^|\s)0)\s+${hex}`,
  String.raw`^\s*${hex}\s+(\d|#|${borderStyle}|thin|medium|thick)`,
  String.raw`\b(color|background):\s*${hex}`,
  String.raw`gradient\(.*${hex}`,
].join('|');
const colorFunction = String.raw`\b(rgb|hsl|hwb|lab|lch|oklab|oklch|color|color-mix)a?\(`;
const colorMessage = 'Use a color from tokens.';

/** Matches strings and template text that fit the pattern. */
function text(pattern) {
  return `:matches(Literal[value=/${pattern}/i], TemplateElement[value.raw=/${pattern}/i])`;
}

const classMessage = 'Use makeStyles, and join classes with mergeClasses.';
const styleSyntax = [
  {
    // A link target such as href="#add" is not a color.
    selector: `${text(`${cssColor}|${colorFunction}`)}:not(JSXAttribute[name.name='href'] > Literal)`,
    message: colorMessage,
  },
  {
    // In style code, a hex color counts wherever it is in the string.
    selector: `:matches(${stylesCall}, ${shorthandCall}, JSXAttribute[name.name='style']) ${text(hex)}`,
    message: colorMessage,
  },
  {
    selector: `${stylesCall} Property[key.name=/color$/i] > Literal[value!=${colorKeyword}]`,
    message: colorMessage,
  },
  {
    selector: `${shorthandCall}[callee.property.name=/Color$/] > Literal.arguments[value!=${colorKeyword}]`,
    message: colorMessage,
  },
  {
    // The other shorthands take their color third.
    selector: `${shorthandCall}[callee.property.name=/^(border(Top|Right|Bottom|Left)?|outline|textDecoration)$/] > Literal.arguments:nth-child(3)[value!=${colorKeyword}]`,
    message: colorMessage,
  },
  {
    selector:
      ':matches(Literal[value=/var\\(--/], TemplateElement[value.raw=/var\\(--/])',
    message: 'Use tokens, not theme CSS variables.',
  },
  {
    selector: "JSXAttribute[name.name='className'] > Literal",
    message: classMessage,
  },
  {
    selector:
      "JSXAttribute[name.name='className'] > JSXExpressionContainer > :matches(BinaryExpression, Literal, TemplateLiteral)",
    message: classMessage,
  },
  {
    selector: "JSXAttribute[name.name='style'] Property > Literal.value",
    message: 'Put fixed styles in makeStyles.',
  },
];
function lacksAttribute(names) {
  return `:not(:has(> :matches(JSXSpreadAttribute, JSXAttribute[name.name=/^(${names})$/])))`;
}

const labelTooltip =
  "JSXElement:has(> JSXOpeningElement[name.name='Tooltip']:has(> JSXAttribute[name.name='relationship'][value.value='label']))";
// Fluent's own buttons. A component of the application names itself.
const fluentButton =
  '/^(Breadcrumb|Carousel|CarouselAutoplay|CarouselNav|CarouselNavImage|Compound|Info|Menu|Split|TagPicker|TeachingPopoverCarouselNav|Toggle|Toolbar|ToolbarRadio|ToolbarToggle)?Button$/';
const fluentNameSyntax = [
  {
    selector: `JSXOpeningElement[selfClosing=true][name.name=${fluentButton}]${lacksAttribute('aria-label|aria-labelledby|children')}:not(${labelTooltip} > JSXElement > JSXOpeningElement)`,
    message: 'Name an icon-only button with aria-label or a label Tooltip.',
  },
  {
    selector: `JSXOpeningElement[name.name=/^(Combobox|Dropdown|Input|SearchBox|Select|Slider|SpinButton|Textarea)$/]${lacksAttribute('aria-label|aria-labelledby|id')}:not(JSXElement[openingElement.name.name=/^(Field|Label|label)$/] JSXOpeningElement)`,
    message: 'Name this control with Field, a label or aria-label.',
  },
];
const lazyImport = {
  selector: 'ImportExpression',
  message: 'Only app/ loads code on demand.',
};

function restrictSyntax(...selectors) {
  return {'no-restricted-syntax': ['error', ...moduleSyntax, ...selectors]};
}

const applicationSyntax = [...styleSyntax, ...fluentNameSyntax];

/* Globals and properties. */

// These exist in every browser, so a forgotten variable goes unnoticed.
const confusingGlobals = [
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
const requestMessage = 'Send requests through lib/.';
const requestGlobals = [
  'EventSource',
  'WebSocket',
  'XMLHttpRequest',
  'fetch',
].map((name) => ({name, message: requestMessage}));
const requestProperties = [
  ...['globalThis', 'self', 'window'].flatMap((object) =>
    requestGlobals.map(({name}) => ({
      object,
      property: name,
      message: requestMessage,
    })),
  ),
  {object: 'navigator', property: 'sendBeacon', message: requestMessage},
];
const htmlProperties = [
  'innerHTML',
  'insertAdjacentHTML',
  'outerHTML',
  'srcdoc',
].map((property) => ({property, message: 'Render text with React.'}));

export default defineConfig(
  globalIgnores(['dist/', 'playwright-report/', 'test-results/']),
  {
    linterOptions: {
      reportUnusedDisableDirectives: 'error',
      reportUnusedInlineConfigs: 'error',
    },
  },
  {
    files: ['**/*.{js,ts,tsx}'],
    extends: [js.configs.all, comments.recommended],
    rules: {
      '@eslint-community/eslint-comments/no-use': [
        'error',
        {allow: ['eslint-disable-line', 'eslint-disable-next-line']},
      ],
      '@eslint-community/eslint-comments/require-description': 'error',
      curly: ['error', 'all'],
      eqeqeq: ['error', 'always', {null: 'ignore'}],
      'func-style': ['error', 'declaration', {allowTypeAnnotation: true}],
      'max-lines': ['error', {skipBlankLines: true, skipComments: true}],
      'max-lines-per-function': [
        'error',
        {max: 100, skipBlankLines: true, skipComments: true},
      ],
      'max-statements': ['error', 20],
      'no-console': ['error', {allow: ['error']}],
      'no-duplicate-imports': ['error', {allowSeparateTypeImports: true}],
      'no-plusplus': ['error', {allowForLoopAfterthoughts: true}],
      'no-restricted-properties': ['error', ...htmlProperties],
      'no-void': ['error', {allowAsStatement: true}],
      'one-var': ['error', 'never'],
      ...restrictSyntax(),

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
  },
  {
    files: ['eslint.config.js'],
    rules: {'max-lines': 'off'},
  },
  {
    files: typescriptFiles,
    extends: [tseslint.configs.all, tseslint.configs.strictTypeChecked],
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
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
  },
  {
    files: sourceFiles,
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
  },
  {
    files: sourceFiles,
    ignores: testFiles,
    extends: [reactRefresh.configs.vite()],
    rules: {
      'no-restricted-globals': [
        'error',
        ...confusingGlobals,
        ...requestGlobals,
      ],
      'no-restricted-properties': [
        'error',
        ...htmlProperties,
        ...requestProperties,
      ],
      ...restrictImports(applicationImports),
      ...restrictSyntax(...applicationSyntax),
    },
  },
  {
    files: ['src/app.tsx', 'src/app/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: restrictImports(applicationImports, []),
  },
  {
    files: ['src/features/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: {
      ...restrictImports([...applicationImports, noApp, noOtherFeatures]),
      ...restrictSyntax(...applicationSyntax, lazyImport),
    },
  },
  // A relative path that leaves the feature leads to another one.
  ...[1, 2, 3].map((depth) => ({
    files: [`src/features/${'*/'.repeat(depth)}*.{ts,tsx}`],
    ignores: testFiles,
    rules: restrictImports([
      ...applicationImports,
      noApp,
      noOtherFeatures,
      {regex: `^(\\.\\./){${depth}}`, message: noOtherFeatures.message},
    ]),
  })),
  {
    files: ['src/components/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: {
      ...restrictImports([...applicationImports, noApp, noFeatures]),
      ...restrictSyntax(...applicationSyntax, lazyImport),
    },
  },
  {
    files: ['src/lib/**/*.{ts,tsx}'],
    ignores: testFiles,
    rules: {
      'no-restricted-globals': ['error', ...confusingGlobals],
      'no-restricted-properties': ['error', ...htmlProperties],
      ...restrictImports([noPackages, noApp, noFeatures, noComponents]),
      ...restrictSyntax(lazyImport, {
        selector: 'JSXElement, JSXFragment',
        message: 'lib/ has no React code.',
      }),
    },
  },
  {
    // Vite and Playwright load their configuration through default exports.
    files: ['{src,tests/e2e}/**/*.{ts,tsx}'],
    rules: {
      'no-restricted-exports': [
        'error',
        {
          restrictDefaultExports: {
            direct: true,
            named: true,
            defaultFrom: true,
            namedFrom: true,
            namespaceFrom: true,
          },
        },
      ],
    },
  },
  {
    files: testFiles,
    extends: [testingLibrary.configs['flat/react'], vitest.configs.all],
    settings: {'testing-library/custom-renders': 'off'},
    rules: {
      'max-lines-per-function': 'off',
      ...restrictImports([fluentOnly], []),
      'testing-library/no-test-id-queries': 'error',
      'vitest/consistent-test-it': [
        'error',
        {fn: 'test', withinDescribe: 'test'},
      ],
      'vitest/max-expects': ['error', {max: 10}],

      // Vitest runs without globals, so cleanup must be called.
      'testing-library/no-manual-cleanup': 'off',
      'vitest/no-hooks': 'off',
      // Reports correct code.
      ...blankLineRules,
      'vitest/prefer-called-times': 'off',
      'vitest/prefer-called-with': 'off',
      'vitest/prefer-expect-assertions': 'off',
      'vitest/prefer-expect-resolves': 'off',
      'vitest/prefer-strict-boolean-matchers': 'off',
      'vitest/require-top-level-describe': 'off',
    },
  },
  {
    files: browserTestFiles,
    extends: [playwright.configs['flat/recommended']],
    rules: {
      'max-lines-per-function': 'off',
      // Browser steps run one after another.
      'no-await-in-loop': 'off',
      'no-empty-pattern': 'error',
      // Layout.
      'playwright/consistent-spacing-between-blocks': 'off',
      'playwright/expect-expect': [
        'error',
        {assertFunctionPatterns: ['^expect[A-Z]']},
      ],
      'playwright/no-commented-out-tests': 'error',
      'playwright/no-get-by-title': 'error',
      'playwright/no-nth-methods': 'error',
      'playwright/no-raw-locators': ['error', {allowed: ['body']}],
      'playwright/no-slowed-test': 'error',
      'playwright/no-test-return-statement': 'error',
      'playwright/prefer-comparison-matcher': 'error',
      'playwright/prefer-equality-matcher': 'error',
      'playwright/prefer-native-locators': 'error',
      'playwright/prefer-strict-equal': 'error',
      'playwright/prefer-to-be': 'error',
      'playwright/prefer-to-contain': 'error',
      'playwright/require-annotation-reason': 'error',
      'playwright/require-to-pass-timeout': 'error',
      'playwright/require-to-throw-message': 'error',
    },
  },
  {
    files: ['tests/e2e/**/*.spec.{ts,tsx}'],
    rules: restrictImports([], [noBareTest]),
  },
  {
    // Generated from openapi.yaml.
    files: ['src/api-types.ts'],
    rules: {
      '@typescript-eslint/consistent-indexed-object-style': 'off',
      '@typescript-eslint/naming-convention': 'off',
      'max-lines': 'off',
    },
  },
  {
    // Vitest also runs these, but only *.test files get the unit test rules.
    files: ['src/**/*.spec.{ts,tsx}'],
    linterOptions: {noInlineConfig: true},
    rules: {
      'no-restricted-syntax': [
        'error',
        {
          selector: 'Program',
          message: 'Name unit tests *.test.ts or *.test.tsx.',
        },
      ],
    },
  },
  {
    // Only TypeScript gets every rule. Last, so that nothing overrides it.
    files: otherScriptFiles,
    ignores: ['eslint.config.js'],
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
  },
);
