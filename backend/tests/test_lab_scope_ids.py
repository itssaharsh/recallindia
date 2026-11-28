"""One CDSCO list never overwrites another.

CDSCO publishes a central-labs list and a state-labs list for the same month, each numbered from
row 1. Notice ids used only the month and the row, so an anonymous POST /ingest/run with
{"lab_scope": "state"} published the state list over the central one (shown on the copy on
28 Nov 2026: row 1 Dextrose Injection became Lorazepam Tablets). A PDF notice's id now names its
list unless it is the central one, whose ids stay exactly as they were.
"""

from __future__ import annotations

from common import dynamo
from common.cdsco import rows_to_notices
from common.notices import is_meta
from ingest import cdsco_extract, cdsco_fetch, cdsco_normalise

ARN = "arn:aws:states:ap-south-1:1:execution:recallindia-ingest-1:"
ROWS = [
    [
        "1",
        "Dextrose Injection I.P. 5%w/v (D5)",
        "1-3098",
        "Jan-2025",
        "Dec-2026",
        "Tam-Bran Pharmaceuticals Pvt. Ltd.",
        "Assay",
        "CDL, Kolkata",
    ],
]


def _notices() -> list[dict]:
    return [n for n in dynamo.scan_all("notices", limit=10_000) if not is_meta(n)]


def test_the_central_list_keeps_its_ids():
    for scope in (None, "", "cdsco", "CDSCO"):
        [n] = rows_to_notices(ROWS, adapter="pdf", month="JUN-2025", lab_scope=scope)
        assert n["notice_id"] == "JUN-2025-cdsco_pdf-1"
        assert n["title"].endswith("failed CDSCO quality test, JUN-2025 alert, row 1")


def test_another_list_of_the_same_month_gets_its_own_ids():
    [n] = rows_to_notices(ROWS, adapter="pdf", month="JUN-2025", lab_scope="state")
    assert n["notice_id"] == "JUN-2025-cdsco_pdf-state-1"
    assert n["pk"] == "cdsco_nsq#JUN-2025-cdsco_pdf-state-1"
    assert "JUN-2025 state labs alert, row 1" in n["title"]


def test_portal_ids_are_unchanged_by_scope():
    portal = [{"product": "Paracetamol Tablets IP 650mg", "batch": "FT5427", "brand": "Forgo"}]
    a = rows_to_notices(portal, adapter="portal", month="JUL-2026")
    b = rows_to_notices(portal, adapter="portal", month="JUL-2026", lab_scope="state")
    assert a[0]["notice_id"] == b[0]["notice_id"]


def _chain(**start) -> dict:
    state = {"adapter": "pdf", "force": True, **start}
    state["fetch"] = cdsco_fetch.handler(state, None)
    assert not state["fetch"]["degraded"], state["fetch"]
    state["extract"] = cdsco_extract.handler(state, None)
    state["normalise"] = cdsco_normalise.handler(state, None)
    assert not state["normalise"]["degraded"], state["normalise"]
    return state


def test_a_state_run_leaves_the_central_notices_of_that_month_alone():
    central = _chain(month="JUN-2025", run={"execution_arn": ARN + "central"})
    before = {n["pk"]: n for n in _notices()}
    assert central["fetch"]["lab_scope"] == "cdsco" and len(before) == 55

    state = _chain(month="JUN-2025", lab_scope="state", run={"execution_arn": ARN + "state"})
    assert state["fetch"]["lab_scope"] == "state"
    assert state["normalise"]["counts"]["updated"] == 0
    after = {n["pk"]: n for n in _notices()}
    for pk, notice in before.items():
        assert after[pk] == notice  # every central notice exactly as it was
    new = [pk for pk in after if pk not in before]
    assert new and all("-cdsco_pdf-state-" in pk for pk in new)


def test_the_scope_comes_from_fetch_not_from_the_caller():
    """$.fetch.lab_scope (what CDSCO's listing says the PDF is) decides the ids."""
    central = _chain(month="JUN-2025", run={"execution_arn": ARN + "c2"})
    central["lab_scope"] = "state"  # a top-level value cannot relabel Fetch's central PDF
    out = cdsco_normalise.handler(central, None)
    assert not out["degraded"]
    assert all("-state-" not in n["pk"] for n in _notices())
