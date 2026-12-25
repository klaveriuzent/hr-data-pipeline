"""Step 1: read every record from the API and the CSV file, without changing anything."""

import csv
import logging
import time
from collections.abc import Callable
from pathlib import Path

import httpx

from pipeline.models import RawRecord

log = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}


class ExtractError(Exception):
    pass


def get_with_retry(
    client: httpx.Client,
    url: str,
    params: dict,
    attempts: int = 4,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """Retry temporary failures (waiting 0.5s, 1s, 2s). Other errors, such as 404, fail at once."""
    for attempt in range(1, attempts + 1):
        try:
            response = client.get(url, params=params)
            if response.status_code not in RETRY_STATUSES:
                response.raise_for_status()
                return response.json()
            problem = f"HTTP {response.status_code}"
        except httpx.TransportError as error:
            problem = type(error).__name__
        except httpx.HTTPStatusError as error:
            raise ExtractError(f"{url} {params}: HTTP {error.response.status_code}") from error

        if attempt < attempts:
            delay = 0.5 * 2 ** (attempt - 1)
            log.warning("%s %s: %s, retrying in %.1fs", url, params, problem, delay)
            sleep(delay)
    raise ExtractError(f"{url} {params}: {problem} after {attempts} attempts")


def extract_api(
    client: httpx.Client, page_size: int = 50, sleep: Callable[[float], None] = time.sleep
) -> list[RawRecord]:
    records: list[RawRecord] = []
    page = 1
    while True:
        params = {"page": page, "page_size": page_size}
        body = get_with_retry(client, "/employees", params, sleep=sleep)
        for position, item in enumerate(body["items"], start=1):
            records.append(RawRecord("api", f"page {page}, item {position}", item))
        if len(records) >= body["total"] or not body["items"]:
            break
        page += 1

    # A missing page must stop the run instead of quietly losing employees.
    if len(records) != body["total"]:
        raise ExtractError(f"API reported {body['total']} records but returned {len(records)}")
    return records


def extract_csv(path: Path) -> list[RawRecord]:
    with path.open(newline="", encoding="utf-8") as file:
        # Line 1 is the header, so the first record is on line 2.
        return [RawRecord("csv", f"line {n}", row) for n, row in enumerate(csv.DictReader(file), 2)]
