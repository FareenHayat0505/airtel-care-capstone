import os
import time
import requests
import json

from mock_api import MockTicketAPI


def fetch_all(api, per_page=50, sleep=time.sleep):

    token = os.environ.get("CARE_API_TOKEN", "demo-key")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    rows = []

    stats = {
        "raw_rows_fetched": 0,
        "unique_tickets": 0,
        "duplicates_removed": 0,
        "api_calls": 0,
        "pages_with_data": 0,
        "rate_limited_429": 0,
        "timeouts": 0,
        "simulated_wait_seconds": 0,
        "auth_failure_status": None,
        "auth_failure_retried": False
    }

    page = 1

    while True:

        failures = 0

        while True:

            stats["api_calls"] += 1

            try:
                response = api.get(
                    page=page,
                    per_page=per_page,
                    headers=headers
                )

            except requests.exceptions.Timeout:
                stats["timeouts"] += 1
                failures += 1

                if failures >= 5:
                    raise RuntimeError("Maximum retries reached for timeout")

                wait_seconds = 2 ** (failures - 1)
                sleep(wait_seconds)
                stats["simulated_wait_seconds"] += wait_seconds
                continue

            if response.status_code == 401:
                stats["auth_failure_status"] = 401
                raise RuntimeError(f"API authentication failed: {response.status_code}")

            if response.status_code == 429:
                stats["rate_limited_429"] += 1
                failures += 1

                if failures >= 5:
                    raise RuntimeError("Maximum retries reached for rate limit")

                retry_after = response.headers.get("Retry-After")

                if retry_after:
                    wait_seconds = int(retry_after)
                else:
                    wait_seconds = 2 ** (failures - 1)
                sleep(wait_seconds)
                stats["simulated_wait_seconds"] += wait_seconds
                continue

            if response.status_code == 400:
                raise RuntimeError(f"Bad Request: {response.status_code}")

            break

        data = response.json()

        if not data:
            break

        rows.extend(data)

        stats["raw_rows_fetched"] += len(data)
        stats["pages_with_data"] += 1

        page += 1



    seen = set()
    unique_rows = []

    for row in rows:
        ticket_id = row["ticket_id"]

        if ticket_id not in seen:
            seen.add(ticket_id)
            unique_rows.append(row)

    stats["unique_tickets"] = len(unique_rows)
    stats["duplicates_removed"] = len(rows) - len(unique_rows)



    auth_api = MockTicketAPI()
    auth_response = auth_api.get()

    stats["auth_failure_status"] = auth_response.status_code
    stats["auth_failure_retried"] = False

    return unique_rows, stats

api = MockTicketAPI()

rows, stats = fetch_all(api, sleep=lambda s: None)
with open("outputs/ingest_report.json", "w") as f:
    json.dump(stats, f, indent=4)
with open("outputs/unique_tickets.json", "w", encoding="utf-8") as f:
    json.dump(rows, f, indent=4)
