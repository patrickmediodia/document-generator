/*
 * Says how Hey API writes the types, client and answer checks in src/api/ from
 * openapi.yaml.
 */
import {$, defineConfig} from '@hey-api/openapi-ts';

/** The fields of a form, whose every property the API always sends. */
const fieldSchemas = [
  'TextField',
  'DateField',
  'ChoiceField',
  'CheckboxField',
] as const;

interface FieldSchema {
  properties?: Record<string, object | boolean>;
  required?: string[];
}

/*
 * The contract leaves a property with a default out of "required", because the
 * backend also reads templates that were stored without it.
 */
function requireEveryProperty(schema: FieldSchema): void {
  const properties = schema.properties ?? {};
  schema.required = Object.keys(properties);
  for (const property of Object.values(properties)) {
    if (typeof property === 'object' && 'default' in property) {
      delete property.default;
    }
  }
}

// Hey API loads its configuration from the default export.
export default defineConfig({
  // From the project's root, where generate_api.py runs.
  input: 'openapi.yaml',
  parser: {
    patch: {
      schemas: Object.fromEntries(
        fieldSchemas.map((name) => [name, requireEveryProperty]),
      ),
    },
  },
  output: {
    // generate_api.py says where, so that it can check without writing.
    path: process.env.API_CLIENT_OUTPUT ?? 'src/api',
    // Code imports from the generated files themselves.
    entryFile: false,
    header: [
      '// Generated from openapi.yaml. Do not edit.',
      // The client does not compile under exactOptionalPropertyTypes.
      '// @ts-nocheck',
    ],
  },
  plugins: [
    // The page sends to its own address, which it learns when it runs.
    {
      name: '@hey-api/client-fetch',
      baseUrl: false,
      // The client takes its other settings from there. A relative path would
      // be read from the output's folder, which a check moves.
      runtimeConfigPath: '@/lib/api-config',
    },
    '@hey-api/typescript',
    {
      name: 'valibot',
      $resolvers: {
        // A tab left open during an update must still take a code that it
        // does not know. The TypeScript types still list the codes.
        enum: (ctx) => $(ctx.plugin.imports.v).attr('string').call(),
      },
    },
    // Checks what the server answers, never what the page sends.
    {name: '@hey-api/sdk', validator: {request: false, response: 'valibot'}},
    // Keys and requests of what the page reads. Changes are written by hand,
    // because their messages need more than the request holds.
    {
      name: '@tanstack/react-query',
      infiniteQueryOptions: false,
      mutationOptions: false,
    },
  ],
});
