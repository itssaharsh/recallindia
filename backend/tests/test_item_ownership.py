"""POST /items never writes over another household's item (Well-Architected review, SEC08-BP04).

An ``item_id`` is global (``pk = user#<item_id>``). Before this check, a household that sent
another household's ``item_id`` replaced that row and took it over, and the demo item ids are
public. PATCH, DELETE and check already required ownership; POST now does too.
"""

from __future__ import annotations

import json

import pytest

from api import app
from common import dynamo
from common.schemas import DEMO_HOUSEHOLD, Item

OWNER = "hh_owner234"
OTHER = "hh_other234"


def _post(body, household: str):
    event = {
        "version": "2.0",
        "routeKey": "POST /items",
        "rawPath": "/items",
        "queryStringParameters": {},
        "requestContext": {"http": {"method": "POST", "path": "/items"}},
        "headers": {"x-household": household},
        "body": json.dumps(body),
    }
    out = app.handler(event, None)
    return out["statusCode"], json.loads(out["body"])


def _row(item_id: str) -> dict:
    return dynamo.get("items", Item.make_pk(item_id))


def test_another_household_cannot_take_over_an_item():
    assert _post({"name": "Dolo 650", "item_id": "shared-1"}, OWNER)[0] == 201
    status, body = _post({"name": "something else", "item_id": "shared-1"}, OTHER)
    assert status == 409
    assert body == {
        "error": "item_id belongs to another household",
        "field": "item_id",
        "item_id": "shared-1",
    }
    row = _row("shared-1")
    assert row["household_id"] == OWNER and row["name"] == "Dolo 650"


def test_a_demo_item_cannot_be_taken_over():
    dynamo.put("items", {"pk": Item.make_pk("demo-alert"), "item_id": "demo-alert", "name": "seed"})
    status, _ = _post({"name": "mine now", "item_id": "demo-alert"}, OTHER)
    assert status == 409
    assert _row("demo-alert")["name"] == "seed"


def test_a_refused_request_writes_none_of_its_items():
    _post({"name": "held", "item_id": "held-1"}, OWNER)
    batch = {"items": [{"name": "new", "item_id": "new-1"}, {"name": "x", "item_id": "held-1"}]}
    status, _ = _post(batch, OTHER)
    assert status == 409
    assert _row("new-1") is None
    assert _row("held-1")["household_id"] == OWNER


def test_a_household_may_resend_its_own_item():
    _post({"name": "Dolo 650", "item_id": "own-1"}, OWNER)
    status, body = _post({"name": "Dolo 650 (15 tablets)", "item_id": "own-1"}, OWNER)
    assert status == 201 and body["items"][0]["name"] == "Dolo 650 (15 tablets)"
    assert _row("own-1")["name"] == "Dolo 650 (15 tablets)"


def test_items_without_an_id_still_get_a_fresh_one():
    status, body = _post({"name": "no id given"}, OTHER)
    assert status == 201 and body["items"][0]["item_id"].startswith("item-")


def test_put_owned_refuses_in_the_store_itself():
    mine = {"pk": "user#x", "household_id": OWNER}
    theirs = {"pk": "user#x", "household_id": OTHER}
    dynamo.put_owned("items", mine, OWNER, unowned_as=DEMO_HOUSEHOLD)
    with pytest.raises(dynamo.NotOwner):
        dynamo.put_owned("items", theirs, OTHER, unowned_as=DEMO_HOUSEHOLD)


def test_put_owned_sends_a_condition_to_dynamodb(monkeypatch):
    sent: dict = {}

    class _Errors:
        class ConditionalCheckFailedException(Exception):
            pass

    class _Table:
        class meta:  # noqa: N801 (boto3's attribute name)
            class client:  # noqa: N801
                exceptions = _Errors

        def put_item(self, **kw):
            sent.update(kw)

    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setattr(dynamo, "_table", lambda kind: _Table())
    item = {"pk": "user#y", "household_id": OWNER}
    dynamo.put_owned("items", item, OWNER, unowned_as=DEMO_HOUSEHOLD)
    assert sent["ConditionExpression"] == "attribute_not_exists(pk) OR household_id = :owner"
    assert sent["ExpressionAttributeValues"] == {":owner": OWNER}
