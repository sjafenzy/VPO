import csv
import sys
import time

from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = "http://127.0.0.1:8000/"
COUNT = 24
OUTPUT = (
    Path(__file__).resolve().parents[1]
    / "reports"
    / "recovery-smoke.csv"
)

rows = []

for number in range(1, COUNT + 1):
    started = time.perf_counter()
    status = ""
    result = ""

    try:
        request = Request(
            URL,
            headers={"User-Agent": "L5-Recovery-Smoke/1.0"},
        )
        with urlopen(request, timeout=15) as response:
            status = response.status
            response.read()

        result = "OK" if status == 200 else "UNEXPECTED_STATUS"

    except HTTPError as exc:
        status = exc.code
        result = f"HTTP_ERROR: {exc.reason}"

    except (URLError, TimeoutError, OSError) as exc:
        result = f"CONNECTION_ERROR: {exc}"

    elapsed_ms = (time.perf_counter() - started) * 1000

    rows.append(
        {
            "request": number,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "method": "GET",
            "url": URL,
            "status_code": status,
            "response_time_ms": round(elapsed_ms, 2),
            "result": result,
        }
    )

    print(
        f"{number:02}/{COUNT} | "
        f"HTTP {status or 'ERROR'} | "
        f"{elapsed_ms:.2f} ms | {result}"
    )

    if number < COUNT:
        time.sleep(0.25)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT.open("w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

successful = sum(row["status_code"] == 200 for row in rows)
times = [row["response_time_ms"] for row in rows]

print("\n=== RECOVERY SUMMARY ===")
print(f"Requests: {len(rows)}")
print(f"HTTP 200: {successful}")
print(f"Other responses: {len(rows) - successful}")
print(f"Average response: {sum(times) / len(times):.2f} ms")
print(f"Min response: {min(times):.2f} ms")
print(f"Max response: {max(times):.2f} ms")
print(f"CSV: {OUTPUT}")

if successful != COUNT:
    sys.exit(1)
