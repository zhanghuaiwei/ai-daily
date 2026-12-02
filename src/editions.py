"""每日线路注册表：资讯线与应用线共用全部约束，只差来源、产物名和推送标题前缀。

每条线路每天产出 ``ARTICLES_PER_EDITION`` 篇：第一篇用 ``filename``，其余用
``<stem>-<slot>.md``（如 article.md、article-2.md）。pipeline / renderer / delivery /
history 都按这里的命名取默认值；两条线的已用链接去重池是共享的（见
history.load_recent_links）。
"""

from __future__ import annotations

ARTICLES_PER_EDITION = 2

EDITIONS: dict[str, dict[str, str]] = {
    "news": {
        "sources": "config/sources.yaml",
        "filename": "article.md",
        "title_prefix": "",
    },
    "application": {
        "sources": "config/sources-application.yaml",
        "filename": "application.md",
        "title_prefix": "AI应用|",
    },
}
DEFAULT_EDITION = "news"


def edition_filenames(edition: str) -> list[str]:
    """All of one edition's daily artifacts, slot 1 first (article.md, article-2.md)."""
    base = EDITIONS[edition]["filename"]
    stem = base.removesuffix(".md")
    return [base] + [f"{stem}-{slot}.md" for slot in range(2, ARTICLES_PER_EDITION + 1)]


def edition_for_filename(filename: str) -> str | None:
    """Which edition owns a day artifact (application-2.md -> application)."""
    for name in EDITIONS:
        if filename in edition_filenames(name):
            return name
    return None


def edition_title_prefix(filename: str) -> str:
    """WeChat push title prefix for a Markdown artifact name; unknown files get none."""
    edition = edition_for_filename(filename)
    return EDITIONS[edition]["title_prefix"] if edition else ""
