/*
 * Rules for what each folder may hold, import and export.
 *
 * Forbids imports that tie folders together: a feature importing another one,
 * shared code importing a feature, or application code importing test code.
 * Forbids new packages, stylesheets, a second FluentProvider, and loading code
 * on demand in features/, components/ and lib/. Keeps React and packages out of
 * lib/. Forbids re-exports and default exports, so a name is found where it is
 * defined.
 */

export const fluentOnly = {
  regex: '^@fluentui/(?!react-(components|icons)$)',
  message:
    'Import Fluent UI v9 from @fluentui/react-components or @fluentui/react-icons.',
};
function approvedPackages(more = '') {
  return {
    regex: String.raw`^(?!\.|@/|react$|react-dom(/client)?$|@fluentui/${more})`,
    message: 'A new package in the application needs an approved plan.',
  };
}
const noApiClient = {
  regex: '(^|/)api/(client|core)',
  message:
    'Only lib/ sets up the generated client. Call the functions in api/sdk.gen.',
};
const noRequests = {
  regex: String.raw`(^|/)api/(sdk\.gen|@tanstack/)`,
  message: 'Ask the server from a feature.',
};
export const noPackages = {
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
export const noApp = {
  regex: String.raw`^(@|\.\.(/\.\.)*)/(app|main)(/|$)`,
  message: 'Only main.tsx, routes/ and app/ import from app/.',
};
export const noFeatures = {
  regex: '(^|/)features/',
  message: 'Shared code cannot import from a feature.',
};
export const noComponents = {
  regex: '(^|/)components/',
  message: 'lib/ cannot import from components/.',
};
export const noOtherFeatures = {
  regex: '(^|/)features/',
  message:
    'Features do not import each other. Use a relative path inside a feature, and connect features in app/.',
};
export const oneMessageArea = {
  name: '@fluentui/react-components',
  importNames: ['MessageBar', 'MessageBarGroup'],
  message: 'Use MessageArea from components/message-area.',
};
export const oneProvider = {
  name: '@fluentui/react-components',
  importNames: ['FluentProvider'],
  message: 'Keep one FluentProvider, in app/.',
};
const everywhere = [fluentOnly, noStylesheets, noTestCode, noApiClient];
export const applicationImports = [
  ...everywhere,
  noRequests,
  approvedPackages(),
];
const dataPackages = approvedPackages(
  String.raw`|@tanstack/react-(query|router)$`,
);
export const formOnly = {
  regex: '^react-hook-form$',
  message: 'Only features/form/ uses React Hook Form.',
};
export const featureImports = [
  ...everywhere,
  approvedPackages(
    String.raw`|@tanstack/react-(query|router)$|react-hook-form$`,
  ),
  {
    regex: '^@tanstack/react-router$',
    message: 'Only routes/, app/ and components/ use the router.',
  },
];
export const dataImports = [...everywhere, dataPackages, noRequests];

export function restrictImports(
  patterns,
  paths = [oneProvider, oneMessageArea],
) {
  return {'no-restricted-imports': ['error', {paths, patterns}]};
}

function dynamicImport(name) {
  return `ImportExpression[source.value="${name}"], ImportExpression > TemplateLiteral[expressions.length=0] > TemplateElement[value.cooked="${name}"]`;
}

export const pdfAdapterImports = [
  fluentOnly,
  noTestCode,
  noApiClient,
  noRequests,
  noApp,
  noFeatures,
  {
    ...noStylesheets,
    caseSensitive: true,
    regex: String.raw`^(?!pdfjs-dist/web/pdf_viewer\.css$).*\.(css|less|sass|scss)$`,
  },
  {
    ...approvedPackages(
      String.raw`|pdfjs-dist(/web/pdf_viewer\.(mjs|css)|/build/pdf\.worker\.mjs\?url)?$`,
    ),
    caseSensitive: true,
  },
];

export const moduleSyntax = [
  {
    selector:
      'ImportExpression[source.value=/^pdfjs-dist/], ImportExpression > TemplateLiteral > TemplateElement[value.cooked=/^pdfjs-dist/]',
    message: 'Use PDF.js only through the preview adapter.',
  },
  {
    selector: `ImportDeclaration[source.value="react-hook-form/devtools"], ${dynamicImport('react-hook-form/devtools')}`,
    message: 'Keep the form developer tools out of the app.',
  },
  {
    selector: dynamicImport('react-hook-form'),
    message: 'Import React Hook Form directly in features/form/.',
  },
  {
    selector: 'ExportAllDeclaration, ExportNamedDeclaration[declaration=null]',
    message: 'Export where the code is defined. Do not re-export.',
  },
];

export const lazyImport = {
  selector: 'ImportExpression',
  message: 'Only app/ and routes/ load code on demand.',
};

export const noReactCode = {
  selector: 'JSXElement, JSXFragment',
  message: 'lib/ has no React code.',
};

export const noDefaultExports = {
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
};
