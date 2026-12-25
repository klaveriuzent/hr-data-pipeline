import httpx
import pytest

from pipeline.extract import ExtractError, extract_api, extract_csv


def client_for(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), base_url="http://source")


def paged(total: int, reported_total: int | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        page, size = int(request.url.params["page"]), int(request.url.params["page_size"])
        items = [{"n": n} for n in range(total)][(page - 1) * size : page * size]
        return httpx.Response(200, json={"total": reported_total or total, "items": items})

    return handler


def test_reads_every_page():
    records = extract_api(client_for(paged(5)), page_size=2)
    assert [r.payload["n"] for r in records] == [0, 1, 2, 3, 4]
    assert records[-1].reference == "page 3, item 1"


def test_stops_when_the_api_returns_fewer_records_than_it_reported():
    with pytest.raises(ExtractError, match="reported 6 records but returned 5"):
        extract_api(client_for(paged(5, reported_total=6)), page_size=2)


@pytest.mark.parametrize("failure", [httpx.Response(503), httpx.ConnectError("down")])
def test_retries_temporary_failures(failure):
    answers = [failure, failure, httpx.Response(200, json={"total": 1, "items": [{"n": 1}]})]
    waits = []

    def handler(request):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert len(extract_api(client_for(handler), sleep=waits.append)) == 1
    assert waits == [0.5, 1.0]


def test_gives_up_after_four_attempts():
    waits = []
    with pytest.raises(ExtractError, match="HTTP 503 after 4 attempts"):
        extract_api(client_for(lambda request: httpx.Response(503)), sleep=waits.append)
    assert len(waits) == 3


def test_does_not_retry_permanent_errors():
    waits = []
    with pytest.raises(ExtractError, match="HTTP 404"):
        extract_api(client_for(lambda request: httpx.Response(404)), sleep=waits.append)
    assert waits == []


def test_csv_reference_is_the_line_in_the_file(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text("NIK,Nama\nE00001,Adi\nE00002,Bella\n", encoding="utf-8")
    records = extract_csv(path)
    assert [(r.reference, r.payload["NIK"]) for r in records] == [
        ("line 2", "E00001"),
        ("line 3", "E00002"),
    ]
