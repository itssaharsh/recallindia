"""Check every stored ingest file against the fingerprint of what was written.

The Fetch and Extract functions must write to the raw bucket (``cdsco/``): Fetch stores the
alert PDF it downloaded, Extract stores the rows it read. Their keys can therefore write files
there, and before 29 Nov 2026 the next step read whatever was at the key. Anyone holding those
keys could plant a file for a later step to read.

So each step now passes on the SHA-256 of what it wrote, inside the Step Functions state (which
neither function's keys can change), and the next step refuses a stored file that does not
match it. Textract, which can only read from S3, gets a private copy of the checked bytes at a
random key nobody else knows, so the object cannot be swapped while the job runs. Notices keep
the PDF's fingerprint, and sealing evidence checks a stored PDF against it.
"""

from __future__ import annotations

import hashlib
import uuid

from common import s3

__all__ = [
    "SCRATCH_PREFIX",
    "StoredFileChanged",
    "check",
    "drop_scratch",
    "read_checked",
    "scratch_copy",
    "sha256_hex",
]

SCRATCH_PREFIX = "cdsco/textract/"


class StoredFileChanged(RuntimeError):
    """A stored file's bytes are not the bytes the step that wrote it recorded."""


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(data: bytes, want: str | None, what: str) -> bytes:
    """``data`` when its SHA-256 is ``want``; ``StoredFileChanged`` otherwise (and when no
    fingerprint was recorded: an unchecked read is the thing this module exists to stop)."""
    if not want:
        raise StoredFileChanged(f"{what}: no fingerprint was recorded, so it is not read")
    got = sha256_hex(data)
    if got != want:
        raise StoredFileChanged(
            f"{what} does not match the fingerprint recorded when it was written "
            f"(sha256 {got[:12]}..., expected {want[:12]}...)"
        )
    return data


def read_checked(key: str, want: str | None, what: str) -> bytes:
    """Read ``key`` from the raw bucket and :func:`check` it."""
    return check(s3.get_bytes("raw", key), want, what)


def scratch_copy(data: bytes) -> str:
    """Write checked bytes to ``cdsco/textract/<random>.pdf`` and return the key.

    The key is 128 random bits and is never written to a run record or a task result, and
    neither function's role may list the bucket, so no other holder of those keys can name it.
    """
    key = f"{SCRATCH_PREFIX}{uuid.uuid4().hex}.pdf"
    s3.put_bytes("raw", key, data, "application/pdf")
    return key


def drop_scratch(key: str) -> None:
    """Best effort: a scratch copy left behind is harmless, so a failed delete is ignored."""
    try:
        s3.delete("raw", key)
    except Exception:  # noqa: BLE001 - cleanup must never fail the step
        pass
