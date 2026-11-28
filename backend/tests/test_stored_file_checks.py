"""A file planted in the raw bucket never reaches a notice or a claim.

The Fetch and Extract functions must write under ``cdsco/`` (the alert PDF, the rows read from
it), so their keys can write files there. Before 29 Nov 2026 the next step read whatever was at
the key, so anyone holding those keys could plant a file for a later step to read. Each step now
records the SHA-256 of what it wrote in the Step Functions state, and the next step refuses a
stored file that does not match (``common.stored_files``). These tests plant files between the
steps, exactly where a holder of those keys could, and check that every reader refuses them.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from common import dynamo, s3
from common.notices import is_meta, read_meta, write_meta
from common.stored_files import SCRATCH_PREFIX, StoredFileChanged, check
from ingest import cdsco_extract, cdsco_fetch, cdsco_normalise
from matcher import evidence

ARN = "arn:aws:states:ap-south-1:1:execution:recallindia-ingest-1:run-stored"
PDF_KEY = "cdsco/CDSCO_NSQ_june25.pdf"
JUNE_PDF = (
    "https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadAlertsFiles/"
    "CDSCO%20NSQ%20june25.pdf"
)
PLANTED = b"%PDF-1.4\n% a different alert, planted at the same key\n"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _state() -> dict:
    return {"adapter": "pdf", "force": True, "run": {"execution_arn": ARN}}


def _fetched() -> dict:
    state = _state()
    state["fetch"] = cdsco_fetch.handler(state, None)
    assert not state["fetch"]["degraded"], state["fetch"]
    return state


def _extracted() -> dict:
    state = _fetched()
    state["extract"] = cdsco_extract.handler(state, None)
    assert not state["extract"]["degraded"], state["extract"]
    return state


def _notices() -> list[dict]:
    return [n for n in dynamo.scan_all("notices", limit=10_000) if not is_meta(n)]


# --------------------------------------------------------------------------- the helper
def test_check_refuses_a_changed_file_and_a_missing_fingerprint():
    assert check(b"abc", _sha(b"abc"), "x") == b"abc"
    with pytest.raises(StoredFileChanged, match="does not match"):
        check(b"abd", _sha(b"abc"), "x")
    with pytest.raises(StoredFileChanged, match="no fingerprint"):
        check(b"abc", None, "x")


# --------------------------------------------------------------------------- Fetch
def test_fetch_records_the_fingerprint_of_the_bytes_it_stored():
    out = _fetched()["fetch"]
    assert out["pdf_s3_key"] == PDF_KEY
    assert out["pdf_sha256"] == _sha(s3.get_bytes("raw", PDF_KEY))
    assert read_meta("cdsco_pdf")["last_fetch"]["pdf_sha256"] == out["pdf_sha256"]


def test_fetch_downloads_again_instead_of_reusing_a_stored_object():
    first = _fetched()["fetch"]
    previous = read_meta("cdsco_pdf")
    write_meta(  # the alert is already recorded as ingested, and the stored copy is replaced
        "cdsco_pdf",
        ok=True,
        extra={
            "listing": previous["listing"],
            "ingested": [
                {"num_id": first["num_id"], "pdf_url": first["pdf_url"], "pdf_s3_key": PDF_KEY}
            ],
        },
    )
    s3.put_bytes("raw", PDF_KEY, PLANTED, "application/pdf")
    again = cdsco_fetch.handler({"month": "JUN-2025", "run": {"execution_arn": ARN}}, None)
    assert not again["degraded"] and again["is_new"] is False
    assert again["bytes"] == first["bytes"] and again["counts"]["downloaded"] == 1
    assert again["pdf_sha256"] == first["pdf_sha256"]
    assert s3.get_bytes("raw", PDF_KEY) != PLANTED  # the planted copy was overwritten


# --------------------------------------------------------------------------- Extract
def test_extract_refuses_a_pdf_replaced_after_fetch():
    state = _fetched()
    s3.put_bytes("raw", PDF_KEY, PLANTED, "application/pdf")
    out = cdsco_extract.handler(state, None)
    assert out["degraded"] is True
    assert "does not match the fingerprint" in out["error"]
    assert "rows" not in out and not out.get("rows_s3_key")


def test_extract_refuses_a_stored_pdf_without_a_fingerprint():
    state = _fetched()
    state["fetch"] = {k: v for k, v in state["fetch"].items() if k != "pdf_sha256"}
    out = cdsco_extract.handler(state, None)
    assert out["degraded"] is True and "no fingerprint" in out["error"]


def test_extract_ignores_a_fingerprint_offered_outside_fetch():
    """Inside the state machine only $.fetch counts: a top-level value cannot override it."""
    state = _fetched()
    s3.put_bytes("raw", PDF_KEY, PLANTED, "application/pdf")
    state["pdf_sha256"] = _sha(PLANTED)
    out = cdsco_extract.handler(state, None)
    assert out["degraded"] is True and "does not match the fingerprint" in out["error"]


def test_extract_records_the_fingerprints_of_both_rows_files():
    out = _extracted()["extract"]
    assert out["rows_sha256"] == _sha(s3.get_bytes("raw", out["rows_s3_key"]))
    assert out["run_rows_sha256"] == _sha(s3.get_bytes("raw", out["run_rows_s3_key"]))


def test_textract_reads_a_private_copy_of_the_checked_bytes(monkeypatch):
    pdf = s3.get_bytes("raw", _fetched()["fetch"]["pdf_s3_key"])
    seen: dict = {}

    def fake_textract(key, on_progress=None):
        seen["key"] = key
        seen["bytes"] = s3.get_bytes("raw", key)
        raise RuntimeError("no Textract in tests")  # falls back to pdfplumber

    monkeypatch.setattr(cdsco_extract, "is_demo", lambda: False)
    monkeypatch.setenv("RAW_BUCKET", "recallindia-raw")
    monkeypatch.setattr(cdsco_extract, "_call_textract", fake_textract)
    result = cdsco_extract.extract_rows(pdf, s3_key=PDF_KEY)
    assert seen["key"].startswith(SCRATCH_PREFIX) and seen["key"] != PDF_KEY
    assert seen["bytes"] == pdf
    assert result["method"] == "pdfplumber" and result["fallback_used"] is True
    with pytest.raises(FileNotFoundError):
        s3.get_bytes("raw", seen["key"])  # removed afterwards


# --------------------------------------------------------------------------- Normalise
def _without_inline_rows(state: dict) -> dict:
    """As for a PDF whose rows exceed the inline limit: Normalise must read the rows file."""
    state["extract"] = {k: v for k, v in state["extract"].items() if k != "rows"}
    return state


def test_normalise_reads_a_rows_file_that_matches():
    state = _without_inline_rows(_extracted())
    out = cdsco_normalise.handler(state, None)
    assert not out["degraded"], out
    assert out["notices_out"] == 55


def test_normalise_refuses_a_rows_file_replaced_after_extract():
    state = _without_inline_rows(_extracted())
    key = state["extract"]["rows_s3_key"]
    stored = json.loads(s3.get_bytes("raw", key))
    stored["rows"] = stored["rows"][:1]
    stored["rows"][0]["cells"][1] = "A medicine that never failed a test"
    s3.put_bytes("raw", key, json.dumps(stored).encode(), "application/json")
    out = cdsco_normalise.handler(state, None)
    assert out["degraded"] is True and "does not match the fingerprint" in out["error"]
    assert _notices() == []


def test_normalise_refuses_a_replaced_pdf_when_it_extracts_again():
    state = _fetched()  # no $.extract rows at all: Normalise extracts from the stored PDF
    s3.put_bytes("raw", PDF_KEY, PLANTED, "application/pdf")
    out = cdsco_normalise.handler(state, None)
    assert out["degraded"] is True and "does not match the fingerprint" in out["error"]
    assert _notices() == []


def test_notices_carry_the_fingerprint_of_their_pdf():
    state = _extracted()
    out = cdsco_normalise.handler(state, None)
    assert not out["degraded"], out
    notices = _notices()
    assert len(notices) == 55
    assert {n["pdf_sha256"] for n in notices} == {state["fetch"]["pdf_sha256"]}


# --------------------------------------------------------------------------- evidence
def _pdf_notice(**extra) -> dict:
    return {
        "source": "cdsco_nsq",
        "adapter": "cdsco_pdf",
        "notice_id": "JUN-2025-cdsco_pdf-1",
        "pdf_s3_key": PDF_KEY,
        "url": JUNE_PDF,
        **extra,
    }


def test_evidence_uses_the_stored_pdf_when_it_matches():
    pdf = s3.get_bytes("raw", _fetched()["fetch"]["pdf_s3_key"])
    data, ctype, kind, _url, reason = evidence.snapshot(_pdf_notice(pdf_sha256=_sha(pdf)), "t")
    assert (data, ctype, kind, reason) == (pdf, "application/pdf", "pdf", None)


def test_evidence_never_seals_a_replaced_pdf():
    pdf = s3.get_bytes("raw", _fetched()["fetch"]["pdf_s3_key"])
    s3.put_bytes("raw", PDF_KEY, PLANTED, "application/pdf")
    data, _ctype, kind, _url, reason = evidence.snapshot(_pdf_notice(pdf_sha256=_sha(pdf)), "t")
    assert kind == "pdf" and data == pdf  # the regulator's copy, which matches
    assert "does not match" in reason and "regulator's copy was used" in reason


def test_evidence_falls_back_to_the_notice_when_no_copy_matches():
    _fetched()
    notice = _pdf_notice(pdf_sha256=_sha(b"what was ingested"))
    data, ctype, kind, _url, reason = evidence.snapshot(notice, "t")
    assert kind == "stored_notice" and ctype == "application/json"
    assert "regulator's copy" in reason
    assert PLANTED not in data


def test_evidence_for_a_notice_without_a_fingerprint_uses_the_regulator_copy():
    pdf = s3.get_bytes("raw", _fetched()["fetch"]["pdf_s3_key"])
    s3.put_bytes("raw", PDF_KEY, PLANTED, "application/pdf")
    data, _ctype, kind, _url, reason = evidence.snapshot(_pdf_notice(), "t")
    assert kind == "pdf" and data == pdf and reason is None
