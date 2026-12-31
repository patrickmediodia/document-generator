/* How Hey API writes src/api/ from openapi.yaml. */
import {$, defineConfig} from '@hey-api/openapi-ts';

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
 * The API always sends every property of a form's field. The contract leaves one
 * with a default out of "required", because the backend also reads templates
 * that were stored without it.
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
      // A relative path would be read from the output's folder, which a check
      // moves.
      runtimeConfigPath: '@/lib/api-config',
    },
    '@hey-api/typescript',
    {
      name: 'valibot',
      $resolvers: {
        string(ctx) {
          if (ctx.schema.format !== 'date-time') {
            return undefined;
          }
          return [
            $(ctx.plugin.imports.v).attr('string').call(),
            $(ctx.plugin.imports.v).attr('isoTimestamp').call(),
            $(ctx.plugin.imports.v)
              .attr('check')
              .call('(value) => Number.isFinite(Date.parse(value))'),
          ];
        },
        // A tab left open during an update must still take a code that it
        // does not know. The TypeScript types still list the codes.
        enum: (ctx) => $(ctx.plugin.imports.v).attr('string').call(),
      },
    },
    // A check of what the page sends would drop all answers in a form.
    {name: '@hey-api/sdk', validator: {request: false, response: 'valibot'}},
    // Changes are written by hand, because their messages need more than the
    // request holds.
    {
      name: '@tanstack/react-query',
      infiniteQueryOptions: false,
      mutationOptions: false,
    },
  ],
});
