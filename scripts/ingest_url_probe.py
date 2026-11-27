#!/usr/bin/env python3
"""Ask a deployed RecallIndia API to ingest twelve URLs it must refuse, and print what it did.

    python3 scripts/ingest_url_probe.py https://<api-id>.execute-api.ap-south-1.amazonaws.com
    python3 scripts/ingest_url_probe.py <api> --follow            # also wait for each accepted run
    python3 scripts/ingest_url_probe.py <api> --control           # the site's own request, end to end
    python3 scripts/ingest_url_probe.py <api> --retrieve cdsco/passwd.pdf

``POST /ingest/run`` is anonymous. Each row sends one ``pdf_url`` that is not a CDSCO alert:
a local file, another scheme, another host, a lookalike. A safe deployment answers every row
with HTTP 400 and starts nothing. The probes are canaries: none asks for a secret, and the
hosts they name are reserved for documentation (example.com) or are the caller's own loopback.

Standard library only. Exit status 0 when every hostile URL was refused, 1 otherwise.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PROBES = [
    ("file:///etc/passwd", "a file on the function's own disk"),
    ("file:///var/task/cdsco_fetch.py", "the function's own source"),
    ("data:application/pdf;base64,JVBERi0xLjcK", "bytes of the caller's choosing"),
    ("ftp://example.com/alert.pdf", "another scheme"),
    ("http://example.com/alert.pdf", "plain http"),
    ("http://169.254.169.254/latest/meta-data/", "the cloud metadata address"),
    ("http://localhost:1/", "the function's own loopback"),
    ("https://example.com/", "another host"),
    ("https://example.com/CDSCO_NSQ_june25.pdf", "another host, named like a stored alert"),
    ("https://cdsco.gov.in.example.com/alert.pdf", "a lookalike of the CDSCO host"),
    ("https://cdsco.gov.in@example.com/alert.pdf", "the CDSCO host as a user name"),
    ("https://example.com/alert.pdf?host=cdsco.gov.in", "the CDSCO host in the query"),
]
NUMBERED = list(enumerate(PROBES, start=1))
TERMINAL = {"SUCCEEDED", "FAILED", "TIMED_OUT", "ABORTED"}
USER_AGENT = "recallindia-ingest-url-probe/1"


def call(method: str, url: str, body: dict | None = None, timeout: float = 30) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (https API)
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as err:
        status, raw = err.code, err.read()
    try:
        parsed = json.loads(raw.decode("utf-8", errors="replace") or "{}")
    except ValueError:
        parsed = {"raw": raw[:200].decode("utf-8", errors="replace")}
    return status, parsed if isinstance(parsed, dict) else {"body": parsed}


def post_run(api: str, body: dict, pace: float) -> tuple[int, dict]:
    """POST /ingest/run, waiting out the route's own throttle (HTTP 429) up to five times."""
    for _ in range(5):
        status, out = call("POST", f"{api}/ingest/run", body)
        if status != 429:
            return status, out
        time.sleep(max(pace, 1.5))
    return status, out


def follow(api: str, execution_arn: str, wait: float) -> dict:
    """Poll GET /ingest/status/{arn} until the run stops; return the last status body."""
    url = f"{api}/ingest/status/{urllib.parse.quote(execution_arn, safe='')}"
    deadline = time.monotonic() + wait
    out: dict = {}
    while time.monotonic() < deadline:
        _, out = call("GET", url)
        if out.get("status") in TERMINAL:
            break
        time.sleep(3)
    return out


def verdict(status: int) -> str:
    return {202: "ACCEPTED", 200: "ACCEPTED", 400: "REFUSED", 429: "THROTTLED"}.get(
        status, f"HTTP {status}"
    )


def run_probes(api: str, pace: float, do_follow: bool, wait: float) -> list[dict]:
    rows = []
    for number, (url, what) in NUMBERED:
        status, out = post_run(api, {"pdf_url": url, "force": True}, pace)
        row = {
            "n": number,
            "url": url,
            "what": what,
            "http": status,
            "result": verdict(status),
            "run_id": out.get("run_id"),
            "reply": out.get("error") or out.get("status"),
        }
        if do_follow and out.get("execution_arn"):
            done = follow(api, out["execution_arn"], wait)
            row["run_status"] = done.get("status")
            row["stored_key"] = (done.get("pdf") or {}).get("pdf_s3_key")
            row["run_error"] = done.get("error")
        rows.append(row)
        time.sleep(pace)
    return rows


def print_rows(api: str, rows: list[dict], do_follow: bool) -> None:
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"RecallIndia ingest URL probe  {api}  {now}")
    head = f"{'#':>2}  {'result':<9} {'http':<4}  {'what the caller asked for':<40}  pdf_url"
    print(head)
    for r in rows:
        print(f"{r['n']:>2}  {r['result']:<9} {r['http']:<4}  {r['what']:<40}  {r['url']}")
        if do_follow and r["result"] == "ACCEPTED":
            stored = r.get("stored_key") or "nothing stored"
            print(f"      run {r.get('run_id')}: {r.get('run_status')}; bucket: {stored}")
    accepted = sum(1 for r in rows if r["result"] == "ACCEPTED")
    refused = sum(1 for r in rows if r["result"] == "REFUSED")
    other = len(rows) - accepted - refused
    tail = f"{accepted} of {len(rows)} hostile URLs accepted, {refused} refused"
    print(tail + (f", {other} unanswered" if other else ""))


def control(api: str, pace: float, wait: float) -> dict:
    """The request the site's Run ingest button sends: no pdf_url, June 2025, end to end."""
    status, out = post_run(api, {"force": True, "month": "JUN-2025"}, pace)
    row = {"http": status, "result": verdict(status), "run_id": out.get("run_id")}
    if out.get("execution_arn"):
        done = follow(api, out["execution_arn"], wait)
        row.update(
            run_status=done.get("status"),
            stored_key=(done.get("pdf") or {}).get("pdf_s3_key"),
            rows_in=done.get("rows_in"),
            notices_out=done.get("notices_out"),
            error=done.get("error"),
        )
    print(
        f"control (the site's own request): {row['result']} {row['http']}; "
        f"run {row.get('run_id')}: {row.get('run_status')}; rows in {row.get('rows_in')}, "
        f"notices out {row.get('notices_out')}; bucket: {row.get('stored_key')}"
    )
    return row


def retrieve(api: str, key: str) -> dict:
    """GET /ingest/pdf?key=…, download the presigned link, describe the bytes (never print them)."""
    status, out = call("GET", f"{api}/ingest/pdf?key={urllib.parse.quote(key, safe='')}")
    row: dict = {"key": key, "http": status}
    if status == 200 and out.get("url"):
        req = urllib.request.Request(out["url"], headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (presigned S3)
                data = resp.read()
            first = data.split(b"\n", 1)[0][:60].decode("utf-8", errors="replace")
            row.update(
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                is_pdf=b"%PDF-" in data[:1024],
                first_line=first if key == "cdsco/passwd.pdf" else None,
            )
        except urllib.error.HTTPError as err:
            row["download_http"] = err.code
    line = f"retrieve {key}: HTTP {status}"
    if "bytes" in row:
        line += f"; {row['bytes']} bytes; a PDF: {row['is_pdf']}; sha256 {row['sha256'][:16]}…"
        if row.get("first_line"):
            line += f"; first line: {row['first_line']}"
    elif "download_http" in row:
        line += f"; download HTTP {row['download_http']} (no such object)"
    print(line)
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("api", help="the deployed HTTP API base URL (the ApiUrl stack output)")
    ap.add_argument("--only", type=int, nargs="*", help="send only these probe numbers")
    ap.add_argument("--follow", action="store_true", help="wait for each accepted run to stop")
    ap.add_argument("--control", action="store_true", help="also run the site's own request")
    ap.add_argument("--retrieve", metavar="KEY", help="download cdsco/<file>.pdf and describe it")
    ap.add_argument("--pace", type=float, default=1.2, help="seconds between requests")
    ap.add_argument("--wait", type=float, default=240, help="seconds to follow one run")
    ap.add_argument("--out", help="also write the results as JSON to this file")
    args = ap.parse_args()
    api = args.api.rstrip("/")

    global NUMBERED
    if args.only:
        NUMBERED = [(i, p) for i, p in NUMBERED if i in set(args.only)]
    rows = run_probes(api, args.pace, args.follow, args.wait)
    print_rows(api, rows, args.follow)
    result: dict = {"api": api, "at": dt.datetime.now(dt.UTC).isoformat(), "probes": rows}
    if args.retrieve:
        result["retrieve"] = retrieve(api, args.retrieve)
    if args.control:
        result["control"] = control(api, args.pace, max(args.wait, 420))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1)
    return 0 if all(r["result"] == "REFUSED" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
