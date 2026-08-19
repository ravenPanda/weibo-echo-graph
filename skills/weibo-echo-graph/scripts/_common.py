from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

POLITICAL = re.compile(
    r"(?:政治|政党|选举|竞选|政府|议会|总统|总理|首相|部长|王室|国家元首|制裁|战争|"
    r"共产党|民主党|共和党|工党|保守党|特朗普|拜登|普京|泽连斯基|赖清德|金正恩|高市早苗|"
    r"election|campaign|political|politics|government|parliament|president|prime\s+minister|"
    r"minister|sanction|war|trump|biden|putin|zelensky)",
    re.IGNORECASE,
)
CONTACT = re.compile(
    r"(?:[\w.+-]+\s*(?:@|\[at\])\s*[\w.-]+\.[A-Za-z]{2,}|"
    r"(?<!\d)(?:\+?86[- .\/]*)?1[3-9](?:[- .\/]?\d){9}(?!\d)|"
    r"(?<!\d)0\d{2,3}[- .\/]?\d{7,8}(?!\d)|"
    r"https?://(?:wa\.me|t\.me|signal\.me|discord\.gg)/\S+|"
    r"(?:微信|wechat|wx|vx)\s*[:：=]?\s*[A-Za-z][A-Za-z0-9_-]{4,})",
    re.IGNORECASE,
)
SECRET = re.compile(
    r"(?:authorization\s*[:=]|api[-_ ]?key\s*[:=]|password\s*[:=]|secret\s*[:=]|token\s*[:=]|"
    r"bearer\s+[A-Za-z0-9._~-]+|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"x-amz-(?:credential|signature)=|data:[^;,]+;base64,)",
    re.IGNORECASE,
)


def load_object(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    if SECRET.search(json.dumps(data, ensure_ascii=False)):
        raise ValueError(f"Secret-shaped value rejected: {path}")
    return data


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    """Return the cross-runtime JSON form used by Python and browser receipts."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_json(value: Any) -> str:
    return sha256_text(canonical_json(value))


def require_sha256(value: Any, field: str) -> str:
    text = str(value or "").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", text):
        raise ValueError(f"{field} must be a SHA-256 hex digest")
    return text


def reject_political(text: str) -> None:
    if POLITICAL.search(text):
        raise ValueError("Political watch scopes are blocked")


def redact(text: str) -> str:
    value = CONTACT.sub("[redacted-contact]", text)
    value = SECRET.sub("[redacted-secret]", value)
    return value


def alias(value: str, salt: str) -> str:
    if len(salt) < 16 or len(set(salt)) < 8:
        raise ValueError("author_salt must be at least 16 characters and non-trivial")
    return "author-" + hashlib.sha256(f"{salt}:{value}".encode("utf-8")).hexdigest()[:12]


def ensure_safe_output(path: Path) -> None:
    resolved = path.resolve(strict=False)
    for parent in [resolved.parent, *resolved.parents]:
        if parent.exists() and parent.is_symlink():
            raise ValueError(f"Symlink output path rejected: {parent}")
    if resolved.exists() and (resolved.is_symlink() or resolved.stat().st_nlink != 1):
        raise ValueError(f"Unsafe output target: {resolved}")


def atomic_write_json(path: Path, value: Any) -> None:
    ensure_safe_output(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def atomic_write_text(path: Path, value: str) -> None:
    ensure_safe_output(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(value)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
