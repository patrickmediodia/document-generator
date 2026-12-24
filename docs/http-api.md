# HTTP API changes

Start with [openapi.yaml](../openapi.yaml), using the
[OpenAPI 3.1 standard](https://spec.openapis.org/oas/v3.1.0.html). Review the
contract diff before implementing API changes. Identify changed operations,
request and response shapes, status codes and media types. Explicitly review
breaking changes with their affected consumers, migration and rollback plans.
Use the existing planning, risk and approval gates for any change in mandate.

Regenerate the committed Pydantic models and TypeScript types using the
[documented command](development.md#api-contract). Keep references within the
contract file. Generated files must be reproduced by the locked tools, so make
changes through the specification or generation tooling. Keep route handlers
and frontend runtime validation in handwritten code, using the generated
definitions at the API boundary. Treat incoming JSON as unvalidated data.

Add or update public-interface tests for the approved contract, applying TDD
for new behavior. Compare FastAPI's independently generated OpenAPI document
with the specification, check registered operations, and exercise actual
HTTP responses and consumer behavior, including relevant failure cases. Run
both the static generation check and the required test suites before handoff.

The generated Python model file has narrow exceptions for class docstrings
and direct symbol imports. Model docstrings affect the published schema, so
model descriptions come from OpenAPI. The generator emits direct symbol
imports. Keep other style and strict type checks enabled and review these
exceptions whenever generation changes.

## Health schema migration

`GET /api/health` still returns HTTP 200 with `application/json` and exactly
`{"status":"ok"}`. The previous published response schema permitted an empty
map with optional arbitrary string keys whose values were `"ok"`. The new
`HealthResponse` schema requires `status` with literal value `"ok"`.
Regenerated clients may need to replace map-shaped types and fixtures lacking
`status` with the named response shape. The operation ID
`health_api_health_get` remains the same. There is no data migration. Revert
the contract, generated definitions, integration, tooling and documentation
together if a rollback is required.
