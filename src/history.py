"""Read all prior Markdown articles to prevent topic and source repetition.

链接去重池由所有线路共享：任何 URL 在全仓库范围内最多使用一次。
标题去重按线路分开（应用线可以换角度写资讯线写过的旧事件），但同一天内
各条线不得撞同一话题（见 ``load_cross_edition_titles``）。
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
from pathlib import Path

from .editions import EDITIONS
from .renderer import unescape_markdown_text
from .safety import clean_plain_text, normalize_url_for_dedupe

log = logging.getLogger(__name__)
_MARKDOWN_LINK_RE = re.compile(r"\[原文(?:链接)?\]\((?:<([^>]+)>|([^)]+))\)")
_MARKDOWN_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
# 新格式把当日来源链接放在不可见的 HTML 注释里，既保持正文干净又保留全历史去重。
_SOURCE_COMMENT_RE = re.compile(r"<!--\s*ai-daily-sources:(.*?)-->", re.DOTALL)


def _included_day(
    name: str,
    current_day: str,
    history_days: int | None,
    include_current_day: bool = False,
) -> bool:
    try:
        today = dt.date.fromisoformat(current_day)
        edition_day = dt.date.fromisoformat(name)
    except ValueError:
        return False
    age = (today - edition_day).days
    if age < 0 or (age == 0 and not include_current_day):
        return False
    return history_days is None or age <= history_days


def _edition_markdown_paths(day_dir: Path, edition: str) -> list[Path]:
    """Keep archived numbered slots in history even after the daily quota changes."""
    base = Path(EDITIONS[edition]["filename"])
    paths = [day_dir / base]
    paths.extend(
        path for path in sorted(day_dir.glob(f"{base.stem}-*.md"))
        if path.stem.removeprefix(f"{base.stem}-").isdigit()
    )
    if edition == "news":
        paths.extend(sorted(day_dir.glob("article-*/article.md")))
    return [p for p in paths if not p.parent.is_symlink() and not p.is_symlink() and p.is_file()]


def _article_markdown_paths(day_dir: Path) -> list[Path]:
    paths = [p for edition in EDITIONS for p in _edition_markdown_paths(day_dir, edition)]
    digest = day_dir / "digest.md"
    if digest.is_file() and not digest.is_symlink():
        paths.append(digest)
    return paths


def _read_title(path: Path) -> str:
    try:
        with path.open(encoding="utf-8") as article:
            for line in article:
                if match := _MARKDOWN_TITLE_RE.match(line):
                    return clean_plain_text(unescape_markdown_text(match.group(1)), 120)
    except (OSError, UnicodeError) as err:
        log.warning("历史标题读取失败: %s (%s)", path, err)
    return ""


def load_day_links(day_dir: Path, *, exclude: str | None = None) -> set[str]:
    """Read Markdown sources from one day. Preview reruns can exclude their own slot."""
    if day_dir.is_symlink() or not day_dir.is_dir():
        return set()
    links = set()
    for path in _article_markdown_paths(day_dir):
        if path.name == exclude:
            continue
        try:
            markdown = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as err:
            log.warning("历史 Markdown 读取失败: %s (%s)", path, err)
            continue
        urls = [m[1] or m[2] for m in _MARKDOWN_LINK_RE.finditer(markdown)]
        for match in _SOURCE_COMMENT_RE.finditer(markdown):
            urls.extend(match[1].split())
        links.update(key for url in urls if (key := normalize_url_for_dedupe(url)))
    return links


def load_recent_links(
    out_root: str | Path,
    current_day: str,
    history_days: int | None = None,
    include_current_day: bool = False,
) -> set[str]:
    """Load links from all prior editions; ``None`` means the complete repository history.

    ``include_current_day`` 用于同日第二篇：把当天已写文章的来源也纳入去重池。
    """
    if history_days is not None and history_days <= 0:
        return set()
    root = Path(out_root)
    if not root.is_dir():
        return set()

    links: set[str] = set()
    for day_dir in sorted(root.iterdir(), reverse=True):
        if day_dir.is_symlink() or not day_dir.is_dir() or not _included_day(
            day_dir.name, current_day, history_days, include_current_day
        ):
            continue

        links.update(load_day_links(day_dir))

        # Backward compatibility keeps old JSON editions in the no-repeat history.
        for json_path in (day_dir / "digest.json", *day_dir.glob("article-*/article.json")):
            if json_path.parent.is_symlink() or json_path.is_symlink() or not json_path.is_file():
                continue
            try:
                payload = json.loads(json_path.read_text(encoding="utf-8"))
                sources = payload.get("picks", []) if json_path.name == "digest.json" else (
                    payload.get("topic", {}).get("evidence", [])
                )
                for source in sources:
                    raw_url = source.get("link") or source.get("url") if isinstance(source, dict) else ""
                    key = normalize_url_for_dedupe(raw_url)
                    if key:
                        links.add(key)
            except (OSError, ValueError, TypeError, AttributeError) as err:
                log.warning("历史 JSON 读取失败: %s (%s)", json_path, err)
    return links


def load_recent_topic_titles(
    out_root: str | Path,
    current_day: str,
    history_days: int | None = None,
    edition: str = "news",
    include_current_day: bool = False,
) -> list[str]:
    """Load the edition's prior final titles (legacy JSON artifacts are news history)."""
    if history_days is not None and history_days <= 0:
        return []
    root = Path(out_root)
    if not root.is_dir():
        return []

    titles: list[str] = []
    seen = set()

    def add(value: object) -> None:
        title = clean_plain_text(value, 120)
        if title and title not in seen:
            seen.add(title)
            titles.append(title)

    for day_dir in sorted(root.iterdir(), reverse=True):
        if day_dir.is_symlink() or not day_dir.is_dir() or not _included_day(
            day_dir.name, current_day, history_days, include_current_day
        ):
            continue
        for markdown_path in _edition_markdown_paths(day_dir, edition):
            add(_read_title(markdown_path))
        if edition == "news":
            for article_path in day_dir.glob("article-*/article.json"):
                if article_path.parent.is_symlink() or article_path.is_symlink():
                    continue
                try:
                    bundle = json.loads(article_path.read_text(encoding="utf-8"))
                    add(bundle.get("topic", {}).get("working_title"))
                    add(bundle.get("article", {}).get("selected_title"))
                except (OSError, ValueError, TypeError, AttributeError) as err:
                    log.warning("旧版文章标题读取失败: %s (%s)", article_path, err)
    return titles


def load_cross_edition_titles(
    out_root: str | Path,
    current_day: str,
    edition: str,
) -> list[str]:
    """Include every other edition published on the same day, even retired slots."""
    day_dir = Path(out_root) / current_day
    if day_dir.is_symlink() or not day_dir.is_dir():
        return []
    titles = []
    for name in EDITIONS:
        if name == edition:
            continue
        for path in _edition_markdown_paths(day_dir, name):
            title = _read_title(path)
            if title and title not in titles:
                titles.append(title)
    return titles
