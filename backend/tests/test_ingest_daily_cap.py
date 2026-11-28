"""POST /ingest/run starts at most INGEST_RUNS_PER_DAY runs per UTC day, all callers together.

The route is anonymous and each PDF run is a Textract job. API Gateway limits the rate (one a
second), which still allows tens of thousands of runs a day; this limits the total. Requests the
URL rule refuses never count.
"""

from __future__ import annotations

import json

import pytest

from api import app, ingest_api
from common import dynamo
from common.dynamo import count_under_cap as real_count_under_cap

MACHINE_ARN = "arn:aws:states:ap-south-1:1:stateMachine:recallindia-ingest-1"


def _post(body: object) -> tuple[int, dict]:
    event = {
        "version": "2.0",
        "routeKey": "POST /ingest/run",
        "rawPath": "/ingest/run",
        "queryStringParameters": {},
        "requestContext": {"http": {"method": "POST", "path": "/ingest/run"}},
        "body": json.dumps(body),
    }
    out = app.handler(event, None)
    return out["statusCode"], json.loads(out["body"])


class _FakeSfn:
    def __init__(self) -> None:
        self.started: list[dict] = []

    def start_execution(self, **kw):
        self.started.append(kw)
        return {"executionArn": MACHINE_ARN.replace(":stateMachine:", ":execution:") + ":x"}


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setenv("INGEST_STATE_MACHINE_ARN", MACHINE_ARN)
    fake = _FakeSfn()
    monkeypatch.setattr(ingest_api, "_sfn_client", lambda: fake)
    return fake


def test_the_cap_refuses_the_run_after_the_limit(monkeypatch, live):
    monkeypatch.setenv("INGEST_RUNS_PER_DAY", "2")
    assert _post({"force": True})[0] == 202
    assert _post({"adapter": "portal"})[0] == 202
    status, body = _post({"force": True})
    assert status == 429 and body["limit_per_day"] == 2
    assert "limit is reached" in body["error"]
    assert len(live.started) == 2  # the third never reached Step Functions


def test_refused_urls_do_not_use_up_the_cap(monkeypatch, live):
    monkeypatch.setenv("INGEST_RUNS_PER_DAY", "1")
    for _ in range(5):
        assert _post({"pdf_url": "file:///etc/passwd"})[0] == 400
    assert _post({"force": True})[0] == 202
    assert _post({"force": True})[0] == 429


def test_the_default_is_fifty_and_a_bad_setting_falls_back(monkeypatch):
    monkeypatch.delenv("INGEST_RUNS_PER_DAY", raising=False)
    assert ingest_api.ingest_runs_per_day() == 50
    monkeypatch.setenv("INGEST_RUNS_PER_DAY", "lots")
    assert ingest_api.ingest_runs_per_day() == 50


def test_count_under_cap_stops_at_the_cap():
    assert [real_count_under_cap("notices", "meta#q", 2) for _ in range(3)] == [1, 2, None]
    assert dynamo.get("notices", "meta#q")["count"] == 2


class _CondFailed(Exception):
    pass


class _FakeTable:
    def __init__(self, count: int) -> None:
        self.count = count
        self.calls: list[dict] = []
        exceptions = type("E", (), {"ConditionalCheckFailedException": _CondFailed})
        self.meta = type("M", (), {"client": type("C", (), {"exceptions": exceptions})})

    def update_item(self, **kw):
        self.calls.append(kw)
        if self.count >= kw["ExpressionAttributeValues"][":cap"]:
            raise _CondFailed()
        self.count += 1
        return {"Attributes": {"count": self.count}}


def test_count_under_cap_is_one_conditional_update_in_dynamodb(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "0")
    table = _FakeTable(count=49)
    monkeypatch.setattr(dynamo, "_table", lambda kind: table)
    assert real_count_under_cap("notices", "meta#ingest_quota#2026-11-28", 50) == 50
    assert real_count_under_cap("notices", "meta#ingest_quota#2026-11-28", 50) is None
    call = table.calls[0]
    assert call["ConditionExpression"] == "attribute_not_exists(#c) OR #c < :cap"
    assert call["UpdateExpression"] == "ADD #c :one"
