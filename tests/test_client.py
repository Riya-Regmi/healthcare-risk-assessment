import httpx
import pytest

from src.client import ApiError, PatientApiClient

PATIENTS = [
    {"patient_id": f"P{i:02d}", "blood_pressure": "120/80", "temperature": 98.6, "age": 40}
    for i in range(1, 8)
]


def page_response(page, limit):
    start = (page - 1) * limit
    total_pages = -(-len(PATIENTS) // limit)
    return httpx.Response(200, json={
        "data": PATIENTS[start:start + limit],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": len(PATIENTS),
            "totalPages": total_pages,
            "hasNext": page < total_pages,
        },
    })


def make_client(handler, max_retries=4):
    waits = []
    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = PatientApiClient("test-key", base_url="https://fake.test/api", http=http,
                              sleep=waits.append, max_retries=max_retries)
    return client, waits


def test_sends_the_api_key():
    seen = []

    def handler(request):
        seen.append(request.headers.get("x-api-key"))
        return page_response(1, 20)

    client, _ = make_client(handler)
    client.get_page(1, limit=20)
    assert seen == ["test-key"]


def test_gets_every_page_even_with_429_and_500_errors():
    failures = {(1, 1): 429, (2, 1): 500, (2, 2): 503}
    calls = {}

    def handler(request):
        page = int(request.url.params["page"])
        limit = int(request.url.params["limit"])
        calls[page] = calls.get(page, 0) + 1
        status = failures.get((page, calls[page]))
        if status:
            return httpx.Response(status, json={"error": "simulated"})
        return page_response(page, limit)

    client, _ = make_client(handler)
    pages = list(client.iter_pages(limit=3))

    ids = [p["patient_id"] for _, batch in pages for p in batch]
    assert ids == [p["patient_id"] for p in PATIENTS]
    assert calls == {1: 2, 2: 3, 3: 1}


def test_waits_as_long_as_the_server_asks():
    responses = iter([httpx.Response(429, json={"retry_after": 7}), page_response(1, 20)])
    client, waits = make_client(lambda request: next(responses))

    client.get_page(1, limit=20)
    assert waits == [7]


def test_wait_grows_and_then_gives_up():
    client, waits = make_client(lambda request: httpx.Response(500, json={"error": "down"}))

    with pytest.raises(ApiError):
        client.get_page(1)
    assert waits == [1, 2, 4]


def test_network_error_is_retried():
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectError("connection dropped", request=request)
        return page_response(1, 20)

    client, _ = make_client(handler)
    patients, _ = client.get_page(1, limit=20)
    assert len(patients) == 7


def test_bad_api_key_is_not_retried():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(401, json={"error": "Invalid API key"})

    client, _ = make_client(handler)
    with pytest.raises(ApiError):
        client.get_page(1)
    assert len(calls) == 1


def test_other_response_shape_without_pagination():
    def handler(request):
        page = int(request.url.params["page"])
        return httpx.Response(200, json={"patients": PATIENTS[(page - 1) * 5: page * 5]})

    client, _ = make_client(handler)
    pages = list(client.iter_pages(limit=5))
    assert [len(batch) for _, batch in pages] == [5, 2]


def test_submit_does_not_retry_server_errors():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(500, json={"error": "boom"})

    client, _ = make_client(handler)
    with pytest.raises(ApiError):
        client.submit({"high_risk_patients": [], "fever_patients": [], "data_quality_issues": []})
    assert len(calls) == 1


def test_submit_retries_after_429():
    responses = iter([httpx.Response(429, json={"retry_after": 1}), httpx.Response(200, json={"ok": True})])
    client, _ = make_client(lambda request: next(responses))

    assert client.submit({"high_risk_patients": []}) == {"ok": True}

def test_remembers_the_total_the_api_reports():
    client, _ = make_client(lambda request: page_response(int(request.url.params["page"]), 3))
    list(client.iter_pages(limit=3))
    assert client.reported_total == 7


def test_total_is_none_when_the_api_does_not_say():
    client, _ = make_client(lambda request: httpx.Response(200, json={"patients": PATIENTS}))
    list(client.iter_pages(limit=20))
    assert client.reported_total is None
