"""The ingest path downloads only CDSCO's own https URLs, and stores only PDFs.

``POST /ingest/run`` is anonymous. Before this check its ``pdf_url`` reached ``urllib`` as
given, the bytes landed in the raw bucket and ``GET /ingest/pdf`` presigned them for the
caller (Well-Architected review, SEC11-BP02 and SEC05-BP02). Every hostile URL below was
accepted then; each must now be refused at the API, before a run starts, and again at the
Fetch step, before the network or the bucket is touched.
"""

from __future__ import annotations

import io
import json
import urllib.request
from email.message import Message

import pytest

from api import app, ingest_api
from common import demo_mode, notices, safe_fetch
from common.safe_fetch import ALLOWED_PDF_HOSTS, UnsafeUrl, check_pdf_url
from ingest import cdsco_extract, cdsco_fetch, cdsco_normalise

MACHINE_ARN = "arn:aws:states:ap-south-1:277025716889:stateMachine:recallindia-ingest-277025716889"
JUNE_PDF = (
    "https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadAlertsFiles/"
    "CDSCO%20NSQ%20june25.pdf"
)

# (url, what the caller is trying)
HOSTILE = [
    ("file:///etc/passwd", "a file on the function's own disk"),
    ("file:///proc/self/environ", "the function's environment, with its AWS credentials"),
    ("file:///var/task/cdsco_fetch.py", "the function's source"),
    ("data:application/pdf;base64,JVBERi0xLjcK", "bytes of the caller's choosing"),
    ("ftp://cdsco.gov.in/alert.pdf", "another scheme on the right host"),
    ("http://cdsco.gov.in/alert.pdf", "plain http on the right host"),
    ("http://169.254.169.254/latest/meta-data/", "the cloud metadata address"),
    ("http://localhost:9001/2018-06-01/runtime/invocation/next", "the Lambda runtime API"),
    ("https://127.0.0.1/alert.pdf", "loopback"),
    ("https://[::1]/alert.pdf", "loopback, IPv6"),
    ("https://example.com/CDSCO_NSQ_june25.pdf", "another host, named like a stored alert"),
    ("https://example.com/", "another host, default key name"),
    ("https://cdsco.gov.in.example.com/alert.pdf", "a lookalike suffix"),
    ("https://example.com/cdsco.gov.in/alert.pdf", "the right name in the path"),
    ("https://example.com/alert.pdf?host=cdsco.gov.in", "the right name in the query"),
    ("https://example.com/alert.pdf#@cdsco.gov.in", "the right name in the fragment"),
    ("https://cdsco.gov.in@example.com/alert.pdf", "the right name as a user name"),
    ("https://cdsco.gov.in\\@example.com/alert.pdf", "a backslash before the real host"),
    ("https://cdsco.gov.in:8443/alert.pdf", "another port"),
    ("https://cdsco.gov.in:bad/alert.pdf", "a port that is not a number"),
    (" https://cdsco.gov.in/alert.pdf", "a leading space"),
    ("https://cdsco.gov.in/alert.pdf\n", "a trailing newline"),
    ("https://cdsco.gov.in/a b.pdf", "a raw space"),
    ("//cdsco.gov.in/alert.pdf", "no scheme"),
    ("cdsco.gov.in/alert.pdf", "no scheme at all"),
    ("https://cdsco.gov.in/" + "a" * 2100 + ".pdf", "an over-long URL"),
]
HOSTILE_URLS = [url for url, _ in HOSTILE]

ALLOWED = [
    JUNE_PDF,
    "https://www.cdsco.gov.in/opencms/resources/alert.pdf",
    "https://CDSCO.GOV.IN/opencms/resources/alert.pdf",
    "https://cdsco.gov.in:443/opencms/resources/alert.pdf",
    "https://cdsco.gov.in./opencms/resources/alert.pdf",
    "https://cdscoonline.gov.in/CDSCO/alert.pdf",
    "https://cdsco.gov.in/opencms/opencms/system/modules/CDSCO.WEB/elements/download_file_division.jsp?num_id=MTI5Mjc=",
]


def _event(body: object) -> dict:
    return {
        "version": "2.0",
        "routeKey": "POST /ingest/run",
        "rawPath": "/ingest/run",
        "queryStringParameters": {},
        "requestContext": {"http": {"method": "POST", "path": "/ingest/run"}},
        "body": json.dumps(body),
    }


def _post(body: object) -> tuple[int, dict]:
    out = app.handler(_event(body), None)
    return out["statusCode"], json.loads(out["body"])


class _FakeSfn:
    def __init__(self) -> None:
        self.started: list[dict] = []

    def start_execution(self, **kw):
        self.started.append(kw)
        return {"executionArn": MACHINE_ARN.replace(":stateMachine:", ":execution:") + ":x"}


# --- the rule ---------------------------------------------------------------------------


@pytest.mark.parametrize("url", HOSTILE_URLS)
def test_check_refuses_every_hostile_url(url):
    with pytest.raises(UnsafeUrl):
        check_pdf_url(url)


@pytest.mark.parametrize("url", ALLOWED)
def test_check_passes_cdsco_https_urls_unchanged(url):
    assert check_pdf_url(url) == url


@pytest.mark.parametrize("value", [12345, True, ["https://cdsco.gov.in/a.pdf"], {"u": 1}, b"x"])
def test_check_refuses_anything_that_is_not_a_string(value):
    with pytest.raises(UnsafeUrl, match="string"):
        check_pdf_url(value)


def test_the_allowlist_is_exactly_the_cdsco_hosts():
    assert ALLOWED_PDF_HOSTS == {"cdsco.gov.in", "www.cdsco.gov.in", "cdscoonline.gov.in"}


def test_the_refusal_message_never_repeats_the_url():
    with pytest.raises(UnsafeUrl) as err:
        check_pdf_url("https://attacker.example/x.pdf")
    assert "attacker" not in str(err.value)


# --- the API: nothing starts for a bad URL ----------------------------------------------


@pytest.mark.parametrize("url", HOSTILE_URLS)
def test_run_ingest_refuses_a_hostile_pdf_url_before_starting_a_run(monkeypatch, url):
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setenv("INGEST_STATE_MACHINE_ARN", MACHINE_ARN)
    monkeypatch.setattr(ingest_api, "_sfn_client", lambda: pytest.fail("a run was started"))
    status, body = _post({"pdf_url": url, "force": True})
    assert status == 400, body
    assert body["error"].startswith("pdf_url rejected: ")
    assert body["allowed_hosts"] == sorted(ALLOWED_PDF_HOSTS)


@pytest.mark.parametrize("value", [12345, True, ["file:///etc/passwd"], {"u": "file:///x"}])
def test_run_ingest_refuses_a_pdf_url_that_is_not_a_string(monkeypatch, value):
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setenv("INGEST_STATE_MACHINE_ARN", MACHINE_ARN)
    monkeypatch.setattr(ingest_api, "_sfn_client", lambda: pytest.fail("a run was started"))
    status, body = _post({"pdf_url": value})
    assert status == 400 and "string" in body["error"]


def test_run_ingest_refuses_a_hostile_pdf_url_in_demo_mode_too(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    monkeypatch.setattr(ingest_api, "run_demo_chain", lambda payload: pytest.fail("chain ran"))
    status, body = _post({"pdf_url": "file:///etc/passwd"})
    assert status == 400 and body["error"].startswith("pdf_url rejected: ")


def test_run_ingest_still_starts_a_run_for_a_cdsco_pdf(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setenv("INGEST_STATE_MACHINE_ARN", MACHINE_ARN)
    fake = _FakeSfn()
    monkeypatch.setattr(ingest_api, "_sfn_client", lambda: fake)
    status, body = _post({"pdf_url": JUNE_PDF, "force": True})
    assert status == 202, body
    assert json.loads(fake.started[0]["input"])["pdf_url"] == JUNE_PDF


def test_run_ingest_without_a_pdf_url_is_unchanged(monkeypatch):
    # the site's own "Run ingest" button sends {force, month} and never a pdf_url
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setenv("INGEST_STATE_MACHINE_ARN", MACHINE_ARN)
    fake = _FakeSfn()
    monkeypatch.setattr(ingest_api, "_sfn_client", lambda: fake)
    status, _ = _post({"force": True, "month": "JUN-2025"})
    assert status == 202
    assert "pdf_url" not in json.loads(fake.started[0]["input"])


# --- the Fetch step: the same rule, without the API in front ----------------------------


@pytest.mark.parametrize("url", HOSTILE_URLS)
def test_download_pdf_refuses_before_the_network_or_the_bucket(monkeypatch, url):
    monkeypatch.setattr(safe_fetch, "fetch_bytes", lambda *a, **k: pytest.fail("fetched"))
    monkeypatch.setattr(cdsco_fetch.s3, "put_bytes", lambda *a, **k: pytest.fail("stored"))
    with pytest.raises(UnsafeUrl):
        cdsco_fetch.download_pdf(url, force=True)


def test_download_pdf_never_stores_bytes_that_are_not_a_pdf(monkeypatch):
    monkeypatch.setattr(safe_fetch, "fetch_bytes", lambda *a, **k: b"<html>not a pdf</html>")
    monkeypatch.setattr(cdsco_fetch.s3, "put_bytes", lambda *a, **k: pytest.fail("stored"))
    with pytest.raises(ValueError, match="did not return a PDF"):
        cdsco_fetch.download_pdf(JUNE_PDF, force=True)


def test_download_pdf_stores_a_real_cdsco_pdf(monkeypatch):
    stored: list[tuple] = []
    monkeypatch.setattr(safe_fetch, "fetch_bytes", lambda *a, **k: b"%PDF-1.7\n...")
    monkeypatch.setattr(cdsco_fetch.s3, "put_bytes", lambda *a, **k: stored.append(a))
    key, data = cdsco_fetch.download_pdf(JUNE_PDF, force=True)
    assert key == "cdsco/CDSCO_NSQ_june25.pdf" and data.startswith(b"%PDF-")
    assert stored == [("raw", key, data, "application/pdf")]


def test_the_pdf_download_asks_for_the_redirect_guard_and_the_size_cap(monkeypatch):
    seen: dict = {}

    def fake_fetch(url, **kw):
        seen.update(kw, url=url)
        return b"%PDF-1.7\n"

    monkeypatch.setattr(safe_fetch, "fetch_bytes", fake_fetch)
    safe_fetch.fetch_allowed_pdf(JUNE_PDF)
    assert seen["url"] == JUNE_PDF
    assert seen["allowed_hosts"] == ALLOWED_PDF_HOSTS
    assert seen["max_bytes"] == safe_fetch.MAX_PDF_BYTES


def test_extract_and_normalise_fallback_downloads_use_the_same_door(monkeypatch):
    monkeypatch.setattr(safe_fetch, "fetch_bytes", lambda *a, **k: pytest.fail("fetched"))
    with pytest.raises(UnsafeUrl):
        cdsco_extract._load_pdf(None, "file:///etc/passwd")
    with pytest.raises(UnsafeUrl):
        cdsco_normalise._pdf_extract_like({}, None, "http://169.254.169.254/latest/meta-data/")


def test_fetch_handler_reports_a_refused_url_without_marking_cdsco_unhealthy():
    # demo store (conftest): the listing is a fixture, so the handler reaches download_pdf
    before = notices.read_meta(cdsco_fetch.META_SOURCE)
    out = cdsco_fetch.handler({"adapter": "pdf", "pdf_url": "file:///etc/passwd"}, None)
    assert out["degraded"] is True
    assert out["error"].startswith("pdf_url rejected: ")
    assert notices.read_meta(cdsco_fetch.META_SOURCE) == before


# --- the shared fetch helper: schemes, redirects, size ----------------------------------


class _Body(io.BytesIO):
    def __init__(self, body: bytes) -> None:
        super().__init__(body)
        self.headers = Message()


@pytest.mark.parametrize(
    "url", ["file:///etc/passwd", "data:text/plain,hi", "ftp://cdsco.gov.in/a.pdf", "/etc/passwd"]
)
def test_the_fetch_helper_opens_only_http_and_https(monkeypatch, url):
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("opened"))
    with pytest.raises(demo_mode.UpstreamError, match="refusing to fetch"):
        demo_mode.fetch_bytes(url, retries=1)


def test_a_redirect_to_another_host_is_refused():
    guard = demo_mode._AllowlistRedirects(ALLOWED_PDF_HOSTS)
    req = urllib.request.Request(JUNE_PDF)
    for target in ("https://example.com/a.pdf", "http://cdsco.gov.in/a.pdf", "file:///etc/passwd"):
        with pytest.raises(demo_mode.UpstreamError, match="refusing a redirect"):
            guard.redirect_request(req, None, 302, "Found", Message(), target)


def test_a_redirect_within_cdsco_is_followed():
    guard = demo_mode._AllowlistRedirects(ALLOWED_PDF_HOSTS)
    req = urllib.request.Request(JUNE_PDF)
    new = guard.redirect_request(
        req, None, 302, "Found", Message(), "https://www.cdsco.gov.in/moved/a.pdf"
    )
    assert new.full_url == "https://www.cdsco.gov.in/moved/a.pdf"


def test_a_body_over_the_cap_is_refused(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _Body(b"x" * 11))
    with pytest.raises(demo_mode.UpstreamError, match="larger than 10 bytes"):
        demo_mode.fetch_bytes("https://cdsco.gov.in/a.pdf", retries=1, max_bytes=10)


def test_a_body_at_the_cap_is_returned(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "0")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _Body(b"x" * 10))
    assert demo_mode.fetch_bytes("https://cdsco.gov.in/a.pdf", retries=1, max_bytes=10) == b"x" * 10


# --- the download route: only PDFs are handed out ---------------------------------------


def _get_pdf(key: str) -> tuple[int, dict]:
    event = {
        "version": "2.0",
        "routeKey": "GET /ingest/pdf",
        "rawPath": "/ingest/pdf",
        "queryStringParameters": {"key": key},
        "requestContext": {"http": {"method": "GET", "path": "/ingest/pdf"}},
        "body": None,
    }
    out = app.handler(event, None)
    return out["statusCode"], json.loads(out["body"])


def test_the_download_route_refuses_stored_bytes_that_are_not_a_pdf(monkeypatch):
    # what the hole left behind before the fix: /etc/passwd stored as cdsco/passwd.pdf
    passwd = b"root:x:0:0:root:/:/sbin/nologin"
    monkeypatch.setattr(ingest_api.s3, "head_bytes", lambda kind, key: passwd)
    monkeypatch.setattr(ingest_api.s3, "presigned_url", lambda *a, **k: pytest.fail("presigned"))
    status, body = _get_pdf("cdsco/passwd.pdf")
    assert status == 404 and body == {"error": "no such PDF", "key": "cdsco/passwd.pdf"}


def test_the_download_route_answers_404_for_a_key_that_is_not_there(monkeypatch):
    def missing(kind, key):
        raise FileNotFoundError(key)

    monkeypatch.setattr(ingest_api.s3, "head_bytes", missing)
    monkeypatch.setattr(ingest_api.s3, "presigned_url", lambda *a, **k: pytest.fail("presigned"))
    status, body = _get_pdf("cdsco/never-stored.pdf")
    assert status == 404 and body["error"] == "no such PDF"


def test_the_download_route_still_presigns_a_real_pdf(monkeypatch):
    monkeypatch.setattr(ingest_api.s3, "head_bytes", lambda kind, key: b"%PDF-1.7\n%...")
    monkeypatch.setattr(ingest_api.s3, "presigned_url", lambda kind, key, ttl: f"https://s3/{key}")
    status, body = _get_pdf("cdsco/CDSCO_NSQ_june25.pdf")
    assert status == 200 and body["url"].endswith("cdsco/CDSCO_NSQ_june25.pdf")
