#!/usr/bin/env python3
"""Can one household take over another household's item? Ask a deployed RecallIndia API.

    python3 scripts/item_takeover_probe.py https://<api-id>.execute-api.ap-south-1.amazonaws.com

Two test households, both made up for this probe: A registers an item under a fresh id, B sends
an item with the same id. A safe deployment answers B with HTTP 409 and A keeps its item. The
probe touches nothing but the one item it creates. Standard library only. Exit status 0 when B
was refused and A still owns the item, 1 otherwise.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import urllib.error
import urllib.request

A, B = "hh_ownra234", "hh_takeb234"


def call(api: str, method: str, path: str, household: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "X-Household": household}
    req = urllib.request.Request(api + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (https API)
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    api = sys.argv[1].rstrip("/")
    now = dt.datetime.now(dt.UTC)
    item = "probe-" + now.strftime("%H%M%S")
    print("item takeover probe ", api, now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    first = {"name": "Paracetamol Tablets IP 650mg", "batch": "FT5427", "item_id": item}
    status, _ = call(api, "POST", "/items", A, first)
    print(f"household A creates {item}:          HTTP {status}")
    status_b, body = call(api, "POST", "/items", B, {"name": "renamed by B", "item_id": item})
    print(f"household B sends the same item_id:  HTTP {status_b}  {body.get('error', '')}")
    status_a, mine = call(api, "GET", f"/items/{item}", A)
    print(
        f"household A reads its item:          HTTP {status_a}  "
        f"name={mine.get('name')!r} household={mine.get('household_id')}"
    )
    status, theirs = call(api, "GET", f"/items/{item}", B)
    print(
        f"household B reads it:                HTTP {status}  "
        f"name={theirs.get('name')!r} household={theirs.get('household_id')}"
    )
    return 0 if status_b == 409 and status_a == 200 and mine.get("household_id") == A else 1


if __name__ == "__main__":
    sys.exit(main())
