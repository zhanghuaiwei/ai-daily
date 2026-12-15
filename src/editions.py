"""每日线路注册表：资讯 / 应用实践 / 产品分析共用全部约束，只差来源、产物名和推送标题前缀。

每条线路每天产出 ``articles`` 篇：第一篇用 ``filename``，其余用 ``<stem>-<slot>.md``
（如 article.md、article-2.md）。pipeline / renderer / delivery / history 都按这里的
命名取默认值；所有线路的已用链接去重池是共享的（见 history.load_recent_links）。
"""

from __future__ import annotations

EDITIONS: dict[str, dict] = {
    "news": {
        "sources": "config/sources.yaml",
        "filename": "article.md",
        "title_prefix": "",
        "label": "资讯",
        "articles": 2,
    },
    "application": {
        "sources": "config/sources-application.yaml",
        "filename": "application.md",
        "title_prefix": "AI应用|",
        "label": "应用",
        "articles": 1,
    },
    "product": {
        "sources": "config/sources-product.yaml",
        "filename": "product.md",
        "title_prefix": "AI产品|",
        "label": "产品",
        "articles": 1,
    },
}
DEFAULT_EDITION = "news"


def edition_article_count(edition: str) -> int:
    """How many articles this edition writes per day."""
    return int(EDITIONS[edition].get("articles", 1))


def max_articles_per_edition() -> int:
    return max(edition_article_count(name) for name in EDITIONS)


def edition_filenames(edition: str) -> list[str]:
    """All of one edition's daily artifacts, slot 1 first (article.md, article-2.md)."""
    base = EDITIONS[edition]["filename"]
    stem = base.removesuffix(".md")
    return [base] + [
        f"{stem}-{slot}.md" for slot in range(2, edition_article_count(edition) + 1)
    ]


def edition_for_filename(filename: str) -> str | None:
    """Which edition owns a day artifact (product.md -> product)."""
    for name in EDITIONS:
        if filename in edition_filenames(name):
            return name
    return None


def edition_title_prefix(filename: str) -> str:
    """WeChat push title prefix for a Markdown artifact name; unknown files get none."""
    edition = edition_for_filename(filename)
    return EDITIONS[edition]["title_prefix"] if edition else ""
