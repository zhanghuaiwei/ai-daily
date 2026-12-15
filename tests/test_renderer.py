import datetime as dt

from src.renderer import _today_str, render_article_markdown, write_article_output


def bundle():
    return {
        "topic": {
            "evidence": [{
                "id": 1,
                "title": "来源标题",
                "source": "官方来源",
                "url": "https://example.com/source",
            }],
        },
        "article": {
            "selected_title": "AI 新变化：为什么这次不一样？",
            "abstract": "一段清楚说明事件与影响的导读。",
            "lead": "这件事从一个具体变化开始。",
            "sections": [
                {
                    "heading": "发生了什么",
                    "paragraphs": ["正文事实。"],
                },
            ],
            "conclusion": "最后留下一个仍需观察的问题。",
        },
    }


def test_today_uses_beijing_timezone_across_utc_date_boundary():
    now = dt.datetime(2026, 8, 23, 16, 30, tzinfo=dt.UTC)
    assert _today_str(now) == "2026-08-24"


def test_markdown_escapes_untrusted_markup():
    value = bundle()
    value["article"]["sections"][0]["paragraphs"][0] = "<script>x</script> **事实**"
    markdown = render_article_markdown(value)
    assert markdown.startswith("# AI 新变化：为什么这次不一样？")
    assert "&lt;script&gt;x&lt;/script&gt;" in markdown
    assert "\\*\\*事实\\*\\*" in markdown


def test_markdown_drops_template_scaffolding_and_citations():
    markdown = render_article_markdown(bundle())
    assert "导读" not in markdown
    assert "---" not in markdown
    assert markdown.split("\n\n")[1] == "这件事从一个具体变化开始。"
    assert "## 写在最后" not in markdown
    assert "## 参考资料" not in markdown
    assert "【1】" not in markdown
    assert "资料整理日期" not in markdown
    assert "最后留下一个仍需观察的问题。" in markdown


def test_render_continuous_prose_with_an_optional_specific_heading():
    value = bundle()
    value["article"] = {
        "selected_title": "同一张账单寄了两遍",
        "lead": "邮箱里多了两封信。",
        "sections": [
            {"paragraphs": ["金额一样。", "时间差了一分钟。"]},
            {"heading": "", "paragraphs": ["再看订单号。"]},
            {"heading": "订单号只有一个", "paragraphs": ["原来是重发。"]},
        ],
    }
    markdown = render_article_markdown(value)
    assert markdown.split("<!--")[0] == (
        "# 同一张账单寄了两遍\n\n邮箱里多了两封信。\n\n金额一样。\n\n时间差了一分钟。\n\n"
        "再看订单号。\n\n## 订单号只有一个\n\n原来是重发。\n\n"
    )


def test_mobile_breaks_keep_quotes_decimals_and_sentences_intact():
    value = bundle()
    first = "一" * 61 + "“点开。再点开！”页面显示 1.5 元。"
    last = "二" * 79 + "。"
    value["article"]["lead"] = first + last
    markdown = render_article_markdown(value)
    assert markdown.split("\n\n")[1:3] == [first.replace(".", r"\."), last]


def test_markdown_keeps_hidden_sources_for_repository_dedupe():
    markdown = render_article_markdown(bundle())
    assert "ai-daily-sources" in markdown
    assert "https://example.com/source" in markdown


def test_write_output_creates_only_one_markdown_file(tmp_path):
    legacy_day = tmp_path / "2026-08-27"
    legacy_article = legacy_day / "article-01"
    legacy_article.mkdir(parents=True)
    (legacy_day / "articles.json").write_text("{}", encoding="utf-8")
    (legacy_day / "digest.md").write_text("old", encoding="utf-8")
    (legacy_article / "article.md").write_text("old", encoding="utf-8")
    path = write_article_output(bundle(), out_root=tmp_path, date="2026-08-27")
    assert path == tmp_path / "2026-08-27" / "article.md"
    assert sorted(item.name for item in path.parent.iterdir()) == ["article.md"]


def test_write_output_honors_edition_filename(tmp_path):
    path = write_article_output(
        bundle(), out_root=tmp_path, date="2026-08-27", filename="application.md"
    )
    assert path == tmp_path / "2026-08-27" / "application.md"
    assert path.read_text(encoding="utf-8").startswith("# AI 新变化：为什么这次不一样？")


def test_output_does_not_follow_symlinked_day_directory(tmp_path):
    import pytest

    other = tmp_path / "other"
    other.mkdir()
    (tmp_path / "2026-12-15").symlink_to(other, target_is_directory=True)
    with pytest.raises(OSError, match="符号链接"):
        write_article_output(bundle(), out_root=tmp_path, date="2026-12-15")
    assert not list(other.iterdir())


def test_source_metadata_accepts_only_valid_single_line_urls():
    value = bundle()
    value["topic"]["evidence"].append({"url": "https://invalid.example/\n-->\n正文插入"})
    markdown = render_article_markdown(value)
    assert "正文插入" not in markdown
    assert "https://example.com/source" in markdown
