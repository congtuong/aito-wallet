import httpx
import pytest

from courtpay_mcp import backend
from courtpay_mcp.config import settings
from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
from tests.conftest import ACTOR, OTHER, ROOT, TENANT

pytestmark = pytest.mark.usefixtures("actor")


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(201, json={"ok": True, "data": {"id": 8}}), {"id": 8}),
        (httpx.Response(200, json={"items": [2]}), {"items": [2]}),
        (httpx.Response(204), None),
    ],
)
async def test_backend_payloads(expect, response, expected):
    expect("POST", ROOT, response, params={"active": False}, body={"id": 8})
    result = await backend.request(
        "POST", ROOT, params={"active": False, "filter": None}, json={"id": 8}
    )
    assert result == expected


@pytest.mark.parametrize("status", [200, 422])
async def test_error_envelope_retains_validation_fields(expect, status):
    fields = [{"loc": "amount", "message": "Must be positive"}]
    error = {"code": "invalid", "message": "Invalid amount", "fields": fields}
    expect("GET", ROOT, httpx.Response(status, json={"ok": False, "error": error}))
    with pytest.raises(backend.BackendError, match="Invalid amount") as exc:
        await backend.request("GET", ROOT)
    assert exc.value.status_code == status
    assert exc.value.code == "invalid"
    assert exc.value.fields == fields


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(403, json={"detail": {"message": "Access denied"}}), "Access denied"),
        (httpx.Response(502, text="Bad gateway"), "Bad gateway"),
    ],
)
async def test_unwrapped_http_errors(expect, response, message):
    expect("GET", ROOT, response)
    with pytest.raises(backend.BackendError, match=message) as exc:
        await backend.request("GET", ROOT)
    assert exc.value.status_code == response.status_code


async def test_transport_failure_is_not_a_domain_rejection(expect):
    expect("GET", ROOT, httpx.ConnectTimeout("timed out"))
    with pytest.raises(backend.BackendError, match="timed out") as exc:
        await backend.request("GET", ROOT)
    assert exc.value.code == "backend_unavailable"
    assert isinstance(exc.value.__cause__, httpx.ConnectTimeout)


async def test_missing_service_key_fails_before_sending(monkeypatch):
    monkeypatch.setattr(settings, "SERVICE_API_KEY", "")
    with pytest.raises(backend.BackendError) as exc:
        await backend.request("GET", ROOT)
    assert exc.value.code == "service_unavailable"


@pytest.mark.parametrize(
    "responses",
    [
        [{"items": [1], "pages": 2}, {"items": [2, 3], "pages": 2}],
        [{"items": [1], "total": 3}, {"items": [2, 3], "total": 3}],
        [[1, 2], [3]],
        [{"items": [1, 2]}, {"items": [3]}],
        [{"items": [1, 2], "total": 4}, {"items": [3], "total": 4}, {"items": [], "total": 4}],
    ],
    ids=["pages", "total", "bare-list", "short-page", "empty-page"],
)
async def test_pagination_preserves_filters_and_collects_in_order(expect, responses):
    for page, response in enumerate(responses, start=1):
        expect(
            "GET", ROOT, response,
            params={"q": "An", "page": page, "page_size": 2},
        )
    filters = {"q": "An"}
    assert await backend.paginate(ROOT, params=filters, page_size=2) == [1, 2, 3]
    assert filters == {"q": "An"}


async def test_explicit_scope_overrides_ambient_context(expect):
    tenant_id_var.set(OTHER)
    member_id_var.set(OTHER)
    expect("GET", ROOT, {"items": [1], "pages": 1}, params={"page": 1, "page_size": 10})
    assert await backend.paginate(
        ROOT, tenant_id=TENANT, member_id=ACTOR, page_size=10
    ) == [1]
