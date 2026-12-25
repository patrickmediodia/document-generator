"""Sends requests made from the API contract and checks answers against it."""

import collections
from collections.abc import Iterator, Mapping
import copy
import pathlib
import time
import uuid

import apps
import contract
import converter_stand_in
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


def _wait_for_converter(client: testclient.TestClient) -> None:
    """Returns once the app has noticed the converter."""
    path = f"/api/templates/{uuid.UUID(int=0)}/pdfs"
    deadline = time.monotonic() + 5
    while client.post(path, json={"answers": {}}).status_code == 503:
        assert time.monotonic() < deadline, "No converter is connected."
        time.sleep(0.01)


@pytest.fixture(name="client")
def _client(data_directory: pathlib.Path) -> Iterator[testclient.TestClient]:
    with converter_stand_in.Folders(1) as folders:
        application = apps.create(
            data_directory, converter_folders=folders.paths
        )
        with (
            testclient.TestClient(application, base_url=_BASE_URL) as client,
            converter_stand_in.converting(folders.paths[0]),
        ):
            _wait_for_converter(client)
            yield client


@pytest.fixture(name="statuses")
def _statuses() -> Iterator[list[int]]:
    """Collects the statuses of one operation's requests.

    Yields:
        The list to add to. The test fails if none of them is a success, as
        the requests then no longer reach the app's code.
    """
    statuses: list[int] = []
    yield statuses
    assert any(200 <= status < 300 for status in statuses), (
        f"No request succeeded: {collections.Counter(statuses)}"
    )


def _starts(template: api_models.Template) -> Mapping[str, str | bool]:
    """Answers every field with what it starts with, as the page does.

    Returns:
        The answers of the fields that are not checkboxes, by field ID.
    """
    return {
        field.root.id: field.root.start
        for field in template.fields
        if not isinstance(field.root, api_models.CheckboxField)
    }


@pytest.fixture(name="stored_template")
def _stored_template(client: testclient.TestClient) -> api_models.Template:
    date = (
        '<w:date w:fullDate="2026-01-05T00:00:00Z">'
        '<w:dateFormat w:val="d MMMM yyyy"/><w:lid w:val="en-GB"/></w:date>'
    )
    body = "".join(
        documents.control(kind, documents.paragraph_run(shown), tag=tag)
        for tag, kind, shown in (
            ("name", documents.TEXT, "Ada"),
            ("day", date, "5 January 2026"),
            ("tick", documents.CHECKBOX, "\u2610"),
            ("list", documents.choices("dropDownList", ("One", "1")), "One"),
        )
    )
    response = client.post(
        "/api/templates",
        params={"filename": "stored.docx"},
        content=documents.docx(f"<w:p>{body}</w:p>"),
        headers={"content-type": f"{documents.WORD}document"},
    )
    assert response.status_code == 201, response.text
    template = api_models.Template.model_validate_json(response.content)
    assert all(_starts(template).values()), "A field starts empty."
    return template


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


def _check(client: testclient.TestClient, case: _Case) -> int:
    """Sends a request and compares the answer with the contract.

    Returns:
        The answer's status.
    """
    response = _send(client, case)
    assert response.status_code < 500, (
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
    return response.status_code


def _fill_answers(body: object, template: api_models.Template) -> None:
    """Makes drawn answers speak of the template's fields.

    The first drawn answers get the names of the fields. A request without any
    answer sends back what the fields start with instead.
    """
    if not isinstance(body, dict):
        return
    answers = body.get("answers")
    if not isinstance(answers, dict):
        return
    if not answers:
        body["answers"] = dict(_starts(template))
        return
    names = [field.root.id for field in template.fields]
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
    statuses: list[int],
) -> None:
    """Sends a drawn request with a real template ID and field names."""
    # Drawn cases share their parts, so each one is changed on a copy.
    case.path_parameters = copy.deepcopy(case.path_parameters)
    case.body = copy.deepcopy(case.body)
    try:
        uuid.UUID(str(case.path_parameters["template_id"]))
    except ValueError:
        pass  # A malformed ID stays, to be refused.
    else:
        case.path_parameters["template_id"] = str(stored_template.id)
    _fill_answers(case.body, stored_template)
    statuses.append(_check(client, case))
