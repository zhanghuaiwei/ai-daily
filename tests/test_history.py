import json

from src.history import (
    load_cross_edition_titles,
    load_recent_links,
    load_recent_topic_titles,
)


def test_history_reads_all_markdown_editions_and_legacy_json(tmp_path):
    new_day = tmp_path / "2026-01-02"
    new_day.mkdir()
    (new_day / "article.md").write_text(
        "# 新格式话题\n\n正文段落。\n\n<!-- ai-daily-sources:\n"
        "  https://example.com/new?utm_source=x\n-->\n",
        encoding="utf-8",
    )

    legacy_markdown_day = tmp_path / "2026-01-01"
    legacy_markdown_day.mkdir()
    (legacy_markdown_day / "article.md").write_text(
        "# 往日 AI 热门话题\n\n1. [原文](<https://example.com/old-link>)\n",
        encoding="utf-8",
    )

    legacy_day = tmp_path / "2025-01-01" / "article-01"
    legacy_day.mkdir(parents=True)
    (legacy_day / "article.json").write_text(
        json.dumps({
            "topic": {
                "working_title": "旧版工作标题",
                "evidence": [{"url": "https://example.com/legacy"}],
            },
            "article": {"selected_title": "旧版最终标题"},
        }),
        encoding="utf-8",
    )

    links = load_recent_links(tmp_path, "2026-08-27")
    titles = load_recent_topic_titles(tmp_path, "2026-08-27")
    assert links == {
        "https://example.com/new",
        "https://example.com/old-link",
        "https://example.com/legacy",
    }
    assert titles == ["新格式话题", "往日 AI 热门话题", "旧版工作标题", "旧版最终标题"]


def test_history_excludes_current_day_and_can_limit_window(tmp_path):
    for day in ("2026-08-01", "2026-08-26", "2026-08-27"):
        day_dir = tmp_path / day
        day_dir.mkdir()
        (day_dir / "article.md").write_text(
            f"# {day}\n\n[原文](<https://example.com/{day}>)\n",
            encoding="utf-8",
        )
    assert load_recent_topic_titles(tmp_path, "2026-08-27", history_days=2) == ["2026-08-26"]
    assert load_recent_links(tmp_path, "2026-08-27", history_days=0) == set()


def test_application_titles_are_separate_but_links_share_one_pool(tmp_path):
    day = tmp_path / "2026-08-26"
    day.mkdir()
    (day / "article.md").write_text(
        "# 资讯话题\n\n<!-- ai-daily-sources:\n  https://example.com/news-only\n-->\n",
        encoding="utf-8",
    )
    (day / "application.md").write_text(
        "# 应用话题\n\n<!-- ai-daily-sources:\n  https://example.com/app-only\n-->\n",
        encoding="utf-8",
    )
    assert load_recent_topic_titles(tmp_path, "2026-08-27") == ["资讯话题"]
    assert load_recent_topic_titles(tmp_path, "2026-08-27", edition="application") == ["应用话题"]
    assert load_recent_links(tmp_path, "2026-08-27") == {
        "https://example.com/news-only",
        "https://example.com/app-only",
    }


def test_cross_edition_titles_cover_only_the_same_day(tmp_path):
    day = tmp_path / "2026-08-27"
    day.mkdir()
    (day / "article.md").write_text("# 当天资讯标题\n\n正文\n", encoding="utf-8")
    older = tmp_path / "2026-08-26"
    older.mkdir()
    (older / "article.md").write_text("# 往日资讯标题\n\n正文\n", encoding="utf-8")
    assert load_cross_edition_titles(tmp_path, "2026-08-27", "application") == ["当天资讯标题"]
    assert load_cross_edition_titles(tmp_path, "2026-08-27", "news") == []


def test_cross_edition_titles_tolerate_missing_files(tmp_path):
    assert load_cross_edition_titles(tmp_path, "2026-08-27", "application") == []


def test_slot_files_join_history_and_current_day_can_be_included(tmp_path):
    day = tmp_path / "2026-12-02"
    day.mkdir()
    (day / "article.md").write_text(
        "# 资讯第一篇\n\n<!-- ai-daily-sources:\n  https://example.com/one\n-->\n",
        encoding="utf-8",
    )
    (day / "article-2.md").write_text(
        "# 资讯第二篇\n\n<!-- ai-daily-sources:\n  https://example.com/two\n-->\n",
        encoding="utf-8",
    )
    (day / "product.md").write_text(
        "# 产品分析一篇\n\n<!-- ai-daily-sources:\n  https://example.com/three\n-->\n",
        encoding="utf-8",
    )

    assert load_recent_links(tmp_path, "2026-12-02") == set()
    assert load_recent_links(tmp_path, "2026-12-02", include_current_day=True) == {
        "https://example.com/one",
        "https://example.com/two",
        "https://example.com/three",
    }
    assert load_recent_topic_titles(tmp_path, "2026-12-02") == []
    assert load_recent_topic_titles(
        tmp_path, "2026-12-02", include_current_day=True
    ) == ["资讯第一篇", "资讯第二篇"]
    assert load_cross_edition_titles(tmp_path, "2026-12-02", "application") == [
        "资讯第一篇",
        "资讯第二篇",
        "产品分析一篇",
    ]


def test_legacy_digest_and_retired_application_slots_remain_in_history(tmp_path):
    day = tmp_path / "2026-12-15"
    day.mkdir()
    (day / "application-2.md").write_text(
        "# Polly 1\\.5 使用记录\n\n<!-- ai-daily-sources:\n  https://example.org/practice\n-->",
        encoding="utf-8",
    )
    (day / "application-draft.md").write_text("# 预览", encoding="utf-8")
    (day / "digest.md").write_text("[原文链接](https://example.org/legacy)", encoding="utf-8")
    (day / "digest.json").write_text('{"picks":null}', encoding="utf-8")
    (day / "article.md").write_bytes(b"\xff")
    assert load_recent_links(tmp_path, "2026-12-16") == {
        "https://example.org/practice", "https://example.org/legacy",
    }
    assert load_recent_topic_titles(tmp_path, "2026-12-16", edition="application") == [
        "Polly 1.5 使用记录"
    ]
    assert load_cross_edition_titles(tmp_path, day.name, "product") == ["Polly 1.5 使用记录"]
