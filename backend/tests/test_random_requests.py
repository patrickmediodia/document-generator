"""Sends requests made from the API contract and checks answers against it."""

from collections.abc import Sequence
import uuid

import contract
import documents
from fastapi import testclient
import httpx2
import hypothesis
import pytest
import schemathesis
from schemathesis.specs.openapi import checks
from schemathesis.specs.openapi.adapter import parameters
from schemathesis.specs.openapi.adapter import responses
from schemathesis.specs.openapi.adapter import security
import yaml

from app import api_models

_BASE_URL = "http://localhost"
_Case = schemathesis.Case[
    schemathesis.APIOperation[
        parameters.OpenApiParameter,
        responses.OpenApiResponses,
        security.OpenApiSecurityParameters,
        schemathesis.BaseSchema,
    ]
]


def _load_contract() -> schemathesis.BaseSchema:
    # Methods that the contract does not name are answered outside of it.
    config = schemathesis.Config.from_dict(
        {"phases": {"coverage": {"unexpected-methods": []}}}
    )
    loaded: object = yaml.safe_load(contract.PATH.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return schemathesis.openapi.from_dict(loaded, config=config)


_SCHEMA = _load_contract()
# A fixed set: the same requests on every run, and no memory of earlier runs.
_SETTINGS = hypothesis.settings(
    database=None,
    deadline=None,
    derandomize=True,
    max_examples=50,
    suppress_health_check=[
        # One application answers all the requests of one operation.
        hypothesis.HealthCheck.function_scoped_fixture,
        hypothesis.HealthCheck.too_slow,
    ],
)


@schemathesis.serializer(
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
)
def _serialize_word_file(
    context: schemathesis.SerializationContext, value: object
) -> bytes:
    del context  # Every file is sent as it was drawn.
    return value if isinstance(value, bytes) else str(value).encode()


@pytest.fixture(name="stored_template")
def _stored_template(client: testclient.TestClient) -> api_models.Template:
    body = "".join(
        documents.control(kind, tag=tag)
        for tag, kind in (
            ("name", documents.TEXT),
            ("day", documents.DATE),
            ("tick", documents.CHECKBOX),
            ("list", documents.choices("dropDownList", ("One", "1"))),
        )
    )
    response = client.post(
        "/api/templates",
        params={"filename": "stored.docx"},
        content=documents.docx(f"<w:p>{body}</w:p>"),
        headers={"content-type": f"{documents.WORD}document"},
    )
    assert response.status_code == 201, response.text
    return api_models.Template.model_validate_json(response.content)


def _send(client: testclient.TestClient, case: _Case) -> httpx2.Response:
    request = case.as_transport_kwargs(base_url=_BASE_URL)
    return client.request(
        request["method"],
        request["url"],
        params=request.get("params"),
        headers=request.get("headers"),
        content=request.get("data"),
        json=request.get("json"),
    )


def _is_server_error(response: httpx2.Response) -> bool:
    if response.status_code < 500:
        return False
    # No converter is connected here, so a PDF is refused.
    refusal = api_models.ErrorCode.CONVERTER_UNAVAILABLE
    return not (
        response.status_code == 503
        and response.json().get("code") == refusal.value
    )


def _check(client: testclient.TestClient, case: _Case) -> None:
    response = _send(client, case)
    assert not _is_server_error(response), (
        f"{response.status_code} {response.text}\n{case.as_curl_command()}"
    )
    case.validate_response(
        response,
        checks=[
            checks.status_code_conformance,
            checks.content_type_conformance,
            checks.response_schema_conformance,
        ],
    )


def _name_answers(body: object, names: Sequence[str]) -> None:
    """Gives the first drawn answers the names of the template's fields."""
    if not isinstance(body, dict):
        return
    answers = body.get("answers")
    if not isinstance(answers, dict):
        return
    drawn = list(answers.items())
    named = dict(zip(names, (value for _, value in drawn), strict=False))
    body["answers"] = named | dict(drawn[len(named) :])


@_SCHEMA.parametrize()
@_SETTINGS
@pytest.mark.usefixtures("stored_template")
def test_random_request(case: _Case, client: testclient.TestClient) -> None:
    """Sends a request as it was drawn."""
    _check(client, case)


@_SCHEMA.include(path_regex=r"\{template_id\}").parametrize()
@_SETTINGS
def test_random_request_about_a_stored_template(
    case: _Case,
    client: testclient.TestClient,
    stored_template: api_models.Template,
) -> None:
    """Sends a drawn request with a real template ID and field names."""
    try:
        uuid.UUID(str(case.path_parameters["template_id"]))
    except ValueError:
        pass  # A malformed ID stays, to be refused.
    else:
        case.path_parameters["template_id"] = str(stored_template.id)
    names = [field.root.id for field in stored_template.fields]
    _name_answers(case.body, names)
    _check(client, case)
