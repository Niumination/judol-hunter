#!/usr/bin/env python3
"""report_validate.py — shared validation for PR/Taildrop reports.

Accept only plain reports and evidence bundles. Reject secrets, oversized
files, invalid JSON/JSONL/CSV, unreadable PDFs, and unsafe archives. Read-only.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import tarfile
import zipfile
from pathlib import Path
from typing import Any

MAX_TEXT = 10 * 1024 * 1024
MAX_PDF = 25 * 1024 * 1024
MAX_ARCHIVE = 50 * 1024 * 1024
MAX_MEMBERS = 500
MAX_UNPACKED = 100 * 1024 * 1024
TEXT_EXT = {".json", ".jsonl", ".csv", ".md", ".txt"}
ARCHIVE_EXT = {".zip", ".tgz", ".tar", ".gz"}
SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"Bearer\s+[A-Za-z0-9._-]{20,}|"
    r"(?:AI_API_KEY|NETRA_API_KEY|TELEGRAM_BOT_TOKEN|URLSCAN_API_KEY)\s*=\s*\S+)"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def scan_secrets(data: bytes) -> list[str]:
    text = data.decode("utf-8", "replace")
    matches = sorted({m.group(0) for m in SECRET_RE.finditer(text)})
    # Placeholders like AI_API_KEY="sk-<API_KEY>" or empty values are not leaks.
    return [s for s in matches if not re.search(r"[<>]|\.\.\.|xxx", s, re.I)]


def _validate_json(data: bytes) -> list[str]:
    errors: list[str] = []
    try:
        obj = json.loads(data.decode("utf-8"))
    except Exception as exc:
        return [f"JSON invalid: {exc}"]
    if isinstance(obj, dict) and "claims" in obj:
        claims = obj.get("claims")
        if not isinstance(claims, list) or not (0 < len(claims) <= 40):
            errors.append("claims harus array 1..40")
        for c in claims if isinstance(claims, list) else []:
            if not isinstance(c, dict) or not c.get("item_code"):
                errors.append("item claims tanpa item_code")
                break
        if not obj.get("seed_domain"):
            errors.append("claims tanpa seed_domain")
    return errors


def _validate_jsonl(data: bytes) -> list[str]:
    errors: list[str] = []
    lines = [line for line in data.decode("utf-8", "replace").splitlines() if line.strip()]
    if not lines:
        return ["JSONL kosong"]
    for i, line in enumerate(lines, 1):
        try:
            json.loads(line)
        except Exception as exc:
            errors.append(f"baris {i}: JSON invalid ({exc})")
            if len(errors) >= 5:
                break
    return errors


def _validate_csv(data: bytes) -> list[str]:
    try:
        rows = list(csv.reader(io.StringIO(data.decode("utf-8", "replace"))))
    except Exception as exc:
        return [f"CSV invalid: {exc}"]
    if not rows or not any(rows[0]):
        return ["CSV tanpa header"]
    return []


def _validate_pdf(data: bytes, name: str) -> list[str]:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        pages = len(reader.pages)
        text_chars = 0
        for page in reader.pages:
            text_chars += len((page.extract_text() or "").strip())
        errors = []
        if pages == 0:
            errors.append("PDF tanpa halaman")
        if "dossier" in name.lower() and text_chars < 30:
            errors.append("dossier PDF tanpa text layer yang cukup")
        return errors
    except Exception as exc:
        return [f"PDF tidak terbaca: {exc}"]


def _safe_members(names: list[str]) -> list[str]:
    errors = []
    for name in names:
        p = Path(name)
        if p.is_absolute() or ".." in p.parts:
            errors.append(f"path tidak aman: {name}")
    return errors


def _validate_archive(path: Path, data: bytes) -> tuple[list[str], list[dict]]:
    errors: list[str] = []
    members: list[dict] = []
    try:
        if zipfile.is_zipfile(io.BytesIO(data)):
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                infos = zf.infolist()
                names = [i.filename for i in infos]
                total = sum(i.file_size for i in infos)
                if len(infos) > MAX_MEMBERS:
                    errors.append(f"archive >{MAX_MEMBERS} member")
                if total > MAX_UNPACKED:
                    errors.append(f"archive unpacked >{MAX_UNPACKED // (1024*1024)} MB")
                errors.extend(_safe_members(names))
                for info in infos[:MAX_MEMBERS]:
                    members.append({"name": info.filename, "size": info.file_size})
                    if info.filename.lower().endswith(tuple(TEXT_EXT)):
                        raw = zf.read(info)
                        errors.extend(f"{info.filename}: {e}" for e in scan_secrets(raw))
        elif tarfile.is_tarfile(io.BytesIO(data)):
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
                infos = tf.getmembers()
                names = [i.name for i in infos if i.isfile()]
                total = sum(i.size for i in infos if i.isfile())
                if len(names) > MAX_MEMBERS:
                    errors.append(f"archive >{MAX_MEMBERS} member")
                if total > MAX_UNPACKED:
                    errors.append(f"archive unpacked >{MAX_UNPACKED // (1024*1024)} MB")
                errors.extend(_safe_members(names))
                for info in infos[:MAX_MEMBERS]:
                    if not info.isfile():
                        continue
                    members.append({"name": info.name, "size": info.size})
                    if info.name.lower().endswith(tuple(TEXT_EXT)):
                        fh = tf.extractfile(info)
                        if fh:
                            errors.extend(f"{info.name}: {e}" for e in scan_secrets(fh.read()))
        else:
            errors.append("archive tidak dikenali")
    except Exception as exc:
        errors.append(f"archive gagal dibaca: {exc}")
    return errors, members


def validate_report(path: Path) -> dict[str, Any]:
    name = path.name
    lower = name.lower()
    size = path.stat().st_size if path.exists() else 0
    errors: list[str] = []
    warnings: list[str] = []
    kind = "unknown"
    members: list[dict] = []

    if not path.is_file():
        return {"ok": False, "name": name, "size": 0, "kind": "missing", "errors": ["file tidak ada"], "warnings": [], "sha256": "", "members": []}

    data = path.read_bytes()
    digest = sha256_bytes(data)
    if lower.endswith(tuple(TEXT_EXT)):
        kind = "text"
        if size > MAX_TEXT:
            errors.append(f"file >{MAX_TEXT // (1024*1024)} MB")
        errors.extend(f"secret: {s}" for s in scan_secrets(data))
        if lower.endswith(".json"):
            errors.extend(_validate_json(data))
        elif lower.endswith(".jsonl"):
            errors.extend(_validate_jsonl(data))
        elif lower.endswith(".csv"):
            errors.extend(_validate_csv(data))
        elif not data.strip():
            errors.append("file kosong")
        if "receipt" in lower and lower.endswith(".jsonl"):
            for line in data.decode("utf-8", "replace").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if not obj.get("unit_id") or not obj.get("seed"):
                    warnings.append("receipt tanpa unit_id/seed")
                    break
    elif lower.endswith(".pdf"):
        kind = "pdf"
        if size > MAX_PDF:
            errors.append(f"PDF >{MAX_PDF // (1024*1024)} MB")
        errors.extend(_validate_pdf(data, name))
        errors.extend(f"secret: {s}" for s in scan_secrets(data[:200_000]))
    elif lower.endswith(tuple(ARCHIVE_EXT)) or lower.endswith(".tar.gz"):
        kind = "archive"
        if size > MAX_ARCHIVE:
            errors.append(f"archive >{MAX_ARCHIVE // (1024*1024)} MB")
        aerr, members = _validate_archive(path, data)
        errors.extend(aerr)
    else:
        errors.append(f"ekstensi tidak didukung: {name}")

    return {
        "ok": not errors,
        "name": name,
        "size": size,
        "kind": kind,
        "errors": sorted(set(errors))[:20],
        "warnings": sorted(set(warnings))[:10],
        "sha256": digest,
        "members": members[:50],
    }
