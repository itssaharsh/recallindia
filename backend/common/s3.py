"""S3 access for the raw / evidence / claims buckets.

Demo mode stores objects as files under ``DEMO_STORE_DIR/s3/<bucket>/<key>`` and returns
``file://`` URLs instead of presigned ones; live mode uses a lazily created boto3 client.
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
from typing import Any, Literal

from common.demo_mode import demo_store_dir, is_demo

BucketKind = Literal["raw", "evidence", "claims"]


def bucket_name(kind: BucketKind) -> str:
    """Bucket from ``RAW_BUCKET`` / ``EVIDENCE_BUCKET`` / ``CLAIMS_BUCKET``."""
    return os.environ.get(f"{kind.upper()}_BUCKET") or f"recallindia-{kind}"


def _local_path(kind: BucketKind, key: str) -> Path:
    return demo_store_dir() / "s3" / bucket_name(kind) / key.lstrip("/")


def _client() -> Any:
    import boto3  # lazy: demo mode must not need boto3 credentials

    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "ap-south-1"
    return boto3.client("s3", region_name=region)


def put_bytes(
    kind: BucketKind, key: str, data: bytes, content_type: str = "application/octet-stream"
) -> str:
    """Write ``data`` at ``key`` and return the key."""
    if is_demo():
        path = _local_path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key
    _client().put_object(Bucket=bucket_name(kind), Key=key, Body=data, ContentType=content_type)
    return key


def get_bytes(kind: BucketKind, key: str, version_id: str | None = None) -> bytes:
    """Read the object at ``key`` (a specific ``version_id`` in a versioned bucket)."""
    if is_demo():
        return _local_path(kind, key).read_bytes()
    extra = {"VersionId": version_id} if version_id else {}
    return _client().get_object(Bucket=bucket_name(kind), Key=key, **extra)["Body"].read()


def delete(kind: BucketKind, key: str) -> None:
    """Remove the object at ``key``; a missing object is not an error."""
    if is_demo():
        _local_path(kind, key).unlink(missing_ok=True)
        return
    _client().delete_object(Bucket=bucket_name(kind), Key=key)


def head_bytes(kind: BucketKind, key: str, count: int = 1024) -> bytes:
    """The first ``count`` bytes of the object at ``key``; ``FileNotFoundError`` when absent."""
    if is_demo():
        with _local_path(kind, key).open("rb") as fh:
            return fh.read(count)
    client = _client()
    try:
        resp = client.get_object(Bucket=bucket_name(kind), Key=key, Range=f"bytes=0-{count - 1}")
    except client.exceptions.NoSuchKey as exc:
        raise FileNotFoundError(key) from exc
    return resp["Body"].read()


def put_locked(
    kind: BucketKind,
    key: str,
    data: bytes,
    content_type: str,
    retain_until: dt.datetime,
    mode: str = "GOVERNANCE",
) -> str | None:
    """Write ``data`` under S3 Object Lock (``mode`` until ``retain_until``); returns the version.

    Object Lock PUTs need a content checksum: SHA256 is sent explicitly, whatever the botocore
    default. Demo mode writes the file plus a ``.retention.json`` sidecar with the same fields
    ``get-object-retention`` would report (the local store cannot enforce it).
    """
    until = retain_until.astimezone(dt.UTC)
    if is_demo():
        path = _local_path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        sidecar = path.with_name(path.name + ".retention.json")
        sidecar.write_text(
            json.dumps({"Mode": mode, "RetainUntilDate": until.strftime("%Y-%m-%dT%H:%M:%SZ")}),
            encoding="utf-8",
        )
        return None
    resp = _client().put_object(
        Bucket=bucket_name(kind),
        Key=key,
        Body=data,
        ContentType=content_type,
        ObjectLockMode=mode,
        ObjectLockRetainUntilDate=until,
        ChecksumAlgorithm="SHA256",
    )
    return resp.get("VersionId")


def head_lock(kind: BucketKind, key: str, version_id: str | None = None) -> dict:
    """What S3 itself says about an object's lock: ``{mode, retain_until, version_id, bytes}``.

    The retention on the certificate is read back from S3 rather than computed here, so it is
    the bucket's answer (the default rule may hold it longer than the PUT asked for).
    """
    if is_demo():
        path = _local_path(kind, key)
        sidecar = path.with_name(path.name + ".retention.json")
        held = json.loads(sidecar.read_text()) if sidecar.exists() else {}
        return {
            "mode": held.get("Mode"),
            "retain_until": held.get("RetainUntilDate"),
            "version_id": version_id,
            "bytes": path.stat().st_size if path.exists() else 0,
        }
    kwargs: dict[str, Any] = {"Bucket": bucket_name(kind), "Key": key}
    if version_id:
        kwargs["VersionId"] = version_id
    resp = _client().head_object(**kwargs)
    until = resp.get("ObjectLockRetainUntilDate")
    return {
        "mode": resp.get("ObjectLockMode"),
        "retain_until": until.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ") if until else None,
        "version_id": resp.get("VersionId") or version_id,
        "bytes": int(resp.get("ContentLength") or 0),
    }


def presigned_url(
    kind: BucketKind, key: str, expires: int = 900, params: dict | None = None
) -> str:
    """Time-limited GET URL for ``key`` (``file://<abs path>`` in demo mode).

    ``params`` adds response overrides, e.g. ``ResponseContentDisposition=attachment`` for the
    claim letter's Download button.
    """
    if is_demo():
        return _local_path(kind, key).resolve().as_uri()
    return _client().generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket_name(kind), "Key": key, **(params or {})},
        ExpiresIn=expires,
    )


def presigned_put_url(kind: BucketKind, key: str, content_type: str, expires: int = 300) -> str:
    """Time-limited PUT URL a browser uploads ``key`` to directly (``Content-Type`` is signed,
    so the upload must send exactly ``content_type``). Demo: the local ``file://`` path, which
    a browser cannot PUT to -- demo mode reads the recorded Textract response instead."""
    if is_demo():
        return _local_path(kind, key).resolve().as_uri()
    return _client().generate_presigned_url(
        "put_object",
        Params={"Bucket": bucket_name(kind), "Key": key, "ContentType": content_type},
        ExpiresIn=expires,
    )
