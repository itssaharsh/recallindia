"""The one door every ingest PDF download goes through.

``POST /ingest/run`` takes an optional ``pdf_url`` from an unauthenticated caller. The Fetch
step used to hand it straight to ``urllib``, store the bytes under ``cdsco/<basename>.pdf`` in
the raw bucket, and ``GET /ingest/pdf`` then presigned that key for anyone. So a stranger could
make the function read its own filesystem (``file:///...``), fetch any host from inside AWS, or
overwrite a stored alert PDF, and download the result. A Well-Architected review found the
chain (SEC11-BP02, SEC05-BP02); this module closes it.

CDSCO publishes alert PDFs on its own hosts and nowhere else, so the rule is an allowlist:
``https`` only, a host from ``ALLOWED_PDF_HOSTS``, the default port, no credentials in the URL.
The same check runs at the API (nothing is started for a bad URL) and again here, at the last
moment before the network, because a state machine can be started without the API. Redirects
are followed only to allowlisted hosts, the body is capped, and bytes that are not a PDF are
never stored.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from common.demo_mode import fetch_bytes

__all__ = [
    "ALLOWED_PDF_HOSTS",
    "MAX_PDF_BYTES",
    "UnsafeUrl",
    "check_pdf_url",
    "fetch_allowed_pdf",
    "looks_like_pdf",
]

# cdsco.gov.in serves the Alerts archive; cdscoonline.gov.in is the Sugam portal. Exact names:
# a suffix match would let cdsco.gov.in.example.com through.
ALLOWED_PDF_HOSTS = frozenset({"cdsco.gov.in", "www.cdsco.gov.in", "cdscoonline.gov.in"})
MAX_URL_LENGTH = 2048
# The largest monthly alert so far is under 2 MB; the cap only has to stop a runaway body.
MAX_PDF_BYTES = 40 * 1024 * 1024
_PDF_MAGIC = b"%PDF-"
_PDF_TIMEOUT = 20
_PDF_RETRIES = 3


class UnsafeUrl(ValueError):
    """``pdf_url`` is not an https URL on a CDSCO host. The message is safe to return."""


def check_pdf_url(url: object) -> str:
    """Return ``url`` unchanged when the ingest path may fetch it; raise ``UnsafeUrl`` if not."""
    if not isinstance(url, str):
        raise UnsafeUrl("it must be a string")
    if not url or len(url) > MAX_URL_LENGTH:
        raise UnsafeUrl(f"it must be 1 to {MAX_URL_LENGTH} characters")
    if any(ch <= " " or ch in "\\\x7f" for ch in url):
        raise UnsafeUrl("it contains whitespace, a control character or a backslash")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise UnsafeUrl("it does not parse as a URL") from exc
    if parts.scheme.lower() != "https":
        raise UnsafeUrl("the scheme must be https")
    if parts.username is not None or parts.password is not None:
        raise UnsafeUrl("it must not carry a user name or password")
    host = (parts.hostname or "").rstrip(".").lower()
    if host not in ALLOWED_PDF_HOSTS:
        raise UnsafeUrl("the host is not a CDSCO host")
    if port not in (None, 443):
        raise UnsafeUrl("the port must be 443")
    return url


def looks_like_pdf(data: bytes) -> bool:
    """True when the PDF header sits where readers look for it (the first 1024 bytes)."""
    return _PDF_MAGIC in data[:1024]


def fetch_allowed_pdf(url: str) -> bytes:
    """Download a CDSCO alert PDF, or raise. Never returns bytes that are not a PDF."""
    checked = check_pdf_url(url)
    data = fetch_bytes(
        checked,
        timeout=_PDF_TIMEOUT,
        retries=_PDF_RETRIES,
        allowed_hosts=ALLOWED_PDF_HOSTS,
        max_bytes=MAX_PDF_BYTES,
    )
    if not data:
        raise ValueError(f"empty response for {checked}")
    if not looks_like_pdf(data):
        raise ValueError(f"{checked} did not return a PDF ({len(data)} bytes)")
    return data
