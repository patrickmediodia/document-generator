# HTTP API changes

Start with [openapi.yaml](../openapi.yaml), using the
[OpenAPI 3.1 standard](https://spec.openapis.org/oas/v3.1.0.html). Review the
contract diff before implementing API changes. Identify changed operations,
request and response shapes, status codes and media types. Explicitly review
breaking changes with their affected consumers, migration and rollback plans.
Use the existing planning, risk and approval gates for any change in mandate.

Regenerate the committed Pydantic models and TypeScript types using the
[documented command](../README.md#api-contract). Keep references within the
contract file. Generated files must be reproduced by the locked tools, so make
changes through the specification or generation tooling. Keep route handlers
and frontend runtime validation in handwritten code, using the generated
definitions at the API boundary. Treat incoming JSON as unvalidated data.

Add or update public-interface tests for the approved contract, applying TDD
for new behavior. Compare FastAPI's independently generated OpenAPI document
with the specification, check registered operations, and exercise actual
HTTP responses and consumer behavior, including relevant failure cases. Run
both the static generation check and the required test suites before handoff.

## Compatible changes

These changes keep existing clients working.

- A new operation.
- A new optional request parameter or property.
- A new response property.
- A new error code or notice code on an existing status.

Removing or renaming anything, changing a type or a status code, making an
optional input required or a response property optional, and narrowing what a
request may hold are breaking changes. So is a new field type, because clients
must know how to ask for its value.

Clients must cope with error codes and notice codes they do not know. Show the
response's `message`, and decide by the status code when the code is unknown.

## Generated models

The generated Python model file has narrow exceptions for class docstrings
and direct symbol imports. Model docstrings affect the published schema, so
model descriptions come from OpenAPI. The generator emits direct symbol
imports. Keep other style and strict type checks enabled and review these
exceptions whenever generation changes.
