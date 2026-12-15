"""Render one daily WeChat-ready Markdown article."""

from __future__ import annotations

import datetime as dt
import html
import logging
import re
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from zoneinfo import ZoneInfo

from .safety import safe_http_url

log = logging.getLogger(__name__)
BEIJING_TZ = ZoneInfo("Asia/Shanghai")
PREVIEW_MARKER = "<!-- ai-daily-preview -->"
_MARKDOWN_ESCAPE_RE = re.compile(r"([\\`*_[\]{}()#+.!|>\-])")
_LEGACY_ARTICLE_DIR_RE = re.compile(r"^article-\d{2}$")
_LEGACY_FILES = ("digest.md", "digest_wechat.html", "digest.json", "articles.json")
_SENTENCE_RE = re.compile(r'“[^”]*”|「[^」]*」|"[^"]*"|【[^】]*】|（[^）]*）|(?P<end>[。！？]+)')


def _today_str(now: dt.datetime | None = None) -> str:
    if now is None:
        now = dt.datetime.now(BEIJING_TZ)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=BEIJING_TZ)
    else:
        now = now.astimezone(BEIJING_TZ)
    return now.strftime("%Y-%m-%d")


def _markdown_text(value: object) -> str:
    text = value if isinstance(value, str) else ""
    escaped_html = html.escape(text, quote=False)
    return _MARKDOWN_ESCAPE_RE.sub(r"\\\1", escaped_html)


def unescape_markdown_text(text: str) -> str:
    """Undo our Markdown escapes for plain-text notification fields."""
    return re.sub(r"\\" + _MARKDOWN_ESCAPE_RE.pattern, r"\1", text)


def _mobile_paragraphs(text: str) -> Iterator[str]:
    """Keep intentional breaks. Give an unusually dense paragraph room at a sentence end."""
    start = 0
    if len(text) > 140:
        for match in _SENTENCE_RE.finditer(text):
            end = match.end()
            if match["end"] and end - start >= 60 and len(text) - end >= 25:
                yield text[start:end].strip()
                start = end
                if len(text) - start <= 110:
                    break
    if text[start:].strip():
        yield text[start:].strip()


def render_article_markdown(bundle: dict) -> str:
    """Create one clean WeChat-ready Markdown article without template scaffolding."""
    article = bundle["article"]
    evidence = bundle["topic"].get("evidence", [])
    lines = [f"# {_markdown_text(article['selected_title'])}", ""]

    def add_paragraph(text: str) -> None:
        for part in _mobile_paragraphs(text):
            lines.extend([_markdown_text(part), ""])

    add_paragraph(article["lead"])
    for section in article["sections"]:
        if heading := section.get("heading"):
            lines.extend([f"## {_markdown_text(heading)}", ""])
        for paragraph in section["paragraphs"]:
            add_paragraph(paragraph)

    add_paragraph(article.get("conclusion", ""))
    # Hidden source list keeps repository-wide link dedupe working without visible references.
    if bundle.get("delivery_ready") is False:
        lines.extend([PREVIEW_MARKER, ""])
    links = [url for source in evidence if (url := safe_http_url(source.get("url")))]
    if links:
        lines.append("<!-- ai-daily-sources:")
        lines.extend(f"  {link}" for link in links)
        lines.append("-->")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_article_output(
    bundle: dict,
    out_root: str | Path = "output",
    date: str | None = None,
    filename: str = "article.md",
) -> Path:
    """Atomically write one edition's only artifact: ``<day_dir>/<filename>``."""
    edition_date = date or _today_str()
    if Path(edition_date).name != edition_date or edition_date == "..":
        raise ValueError("不合法的日期目录")
    if Path(filename).name != filename or not filename.endswith(".md"):
        raise ValueError("不合法的文章文件名")
    day_dir = Path(out_root) / edition_date
    if day_dir.is_symlink():
        raise OSError("不允许通过符号链接写入当日目录")
    day_dir.mkdir(parents=True, exist_ok=True)
    destination = day_dir / filename
    markdown = render_article_markdown(bundle)
    stream = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=day_dir, prefix=f".{filename}.", delete=False
    )
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(markdown)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    # A same-day migration/rerun must leave one Markdown artifact, never the old multi-file set.
    for filename in _LEGACY_FILES:
        (day_dir / filename).unlink(missing_ok=True)
    for child in day_dir.iterdir():
        if not _LEGACY_ARTICLE_DIR_RE.fullmatch(child.name):
            continue
        if child.is_symlink():
            child.unlink()
        elif child.is_dir():
            shutil.rmtree(child)
    log.info("Markdown 文章已写入: %s", destination)
    return destination
