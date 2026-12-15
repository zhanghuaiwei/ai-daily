"""Untrusted-content normalization shared by fetching, curation and rendering."""

from __future__ import annotations

import html
import re
import unicodedata
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TAG_RE = re.compile(r"</?[A-Za-z][\w:-]*(?:\s+[^<>]*)?/?>|<!--.*?-->", re.DOTALL)
_TRACKING_QUERY_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def clean_plain_text(value: object, limit: int) -> str:
    """Return single-line plain text with HTML and control characters removed."""
    if not isinstance(value, str) or limit <= 0:
        return ""
    # NFC keeps Chinese full-width punctuation, which reads better in public-account articles.
    text = unicodedata.normalize("NFC", html.unescape(value))
    text = _CONTROL_RE.sub("", text)
    text = _TAG_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def safe_http_url(value: object) -> str:
    """Allow only absolute HTTP(S) URLs suitable for HTML/Markdown links."""
    if not isinstance(value, str):
        return ""
    url = value.strip()
    if not url or _CONTROL_RE.search(url) or any(ch.isspace() or ch in "\\<>\"'" for ch in url):
        return ""
    try:
        parts = urlsplit(url)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            return ""
        if parts.username is not None or parts.password is not None:
            return ""
        hostname = parts.hostname.encode("idna").decode("ascii").lower()
        port = parts.port
    except (UnicodeError, ValueError):
        return ""

    host = f"[{hostname}]" if ":" in hostname else hostname
    default_port = (parts.scheme.lower() == "http" and port == 80) or (
        parts.scheme.lower() == "https" and port == 443
    )
    netloc = host if port is None or default_port else f"{host}:{port}"
    result = urlunsplit((parts.scheme.lower(), netloc, parts.path, parts.query, parts.fragment))
    if result.isascii():
        return result
    try:
        return quote(result, safe=":/?#[]@!$&()*+,;=%")
    except UnicodeError:
        return ""


def normalize_url_for_dedupe(value: object) -> str:
    """Normalize a safe URL and remove common tracking parameters."""
    url = safe_http_url(value)
    if not url:
        return ""
    parts = urlsplit(url)
    query = [
        (key, val)
        for key, val in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in _TRACKING_QUERY_KEYS
    ]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme, parts.netloc, path, urlencode(query, doseq=True), ""))
