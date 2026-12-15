import json
from urllib.error import HTTPError
from urllib.parse import parse_qs

import pytest

import src.delivery as delivery
from src.renderer import write_article_output


class Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


def test_send_to_wechat_posts_markdown_without_logging_key(monkeypatch):
    captured = {}

    def fake_urlopen(request, **_kwargs):
        captured["url"] = request.full_url
        captured["data"] = request.data
        return Response({"code": 0, "data": {"pushid": "1"}})

    monkeypatch.setattr(delivery, "urlopen", fake_urlopen)
    result = delivery.send_to_wechat("标题", "# 正文", sendkey="SCT1234567890")
    assert result["code"] == 0
    assert "SCT1234567890" in captured["url"]
    assert b"desp=%23+%E6%AD%A3%E6%96%87" in captured["data"]


def test_render_to_wechat_uses_plain_opening_and_no_duplicate_title(monkeypatch, tmp_path):
    sent = {}

    def fake_urlopen(request, **_kwargs):
        sent.update(parse_qs(request.data.decode()))
        return Response({"code": 0})

    monkeypatch.setattr(delivery, "urlopen", fake_urlopen)
    article = {
        "selected_title": "新工具 2.0 用上了 Ctrl+I",
        "lead": "按 Ctrl+I，1.5 秒后窗口打开。",
        "sections": [{"paragraphs": ["接着输入任务。"]}],
    }
    path = write_article_output(
        {"article": article, "topic": {"evidence": [{"url": "https://example.com/report"}]}},
        out_root=tmp_path, filename="application.md",
    )
    delivery.deliver_daily_markdown(path.parent, sendkey="SCT1234567890")
    assert sent == {
        "title": ["AI应用|新工具 2.0 用上了 Ctrl+I"],
        "short": [article["lead"]],
        "desp": ["按 Ctrl\\+I，1\\.5 秒后窗口打开。\n\n接着输入任务。"],
    }
    assert "ai-daily-sources" in path.read_text(encoding="utf-8")


def test_preview_skips_legacy_format_and_bounds_length():
    text = "# 标题\n\n> **导读**｜摘要\n\n---\n\n## 标题一\n\n" + "开头" * 70
    assert delivery.article_preview(text) == "开头" * 59 + "开…"


def test_delivery_error_redacts_sendkey(monkeypatch):
    secret = "SCT1234567890"

    def fail(request, **_kwargs):
        raise HTTPError(request.full_url, 500, "bad", {}, None)

    monkeypatch.setattr(delivery, "urlopen", fail)
    with pytest.raises(delivery.DeliveryError) as caught:
        delivery.send_to_wechat("标题", "正文", sendkey=secret)
    assert secret not in str(caught.value)


def test_load_daily_markdowns_reads_edition_files(tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text("# 一个吸引人的标题？\n\n正文\n", encoding="utf-8")
    loaded = delivery.load_daily_markdowns(day_dir)
    assert [path.name for path, _markdown in loaded] == ["article.md"]
    assert delivery.article_title(loaded[0][1]) == "一个吸引人的标题？"


def test_load_daily_markdowns_requires_at_least_one_article(tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    with pytest.raises(delivery.DeliveryError, match="找不到当日"):
        delivery.load_daily_markdowns(day_dir)


def test_delivery_never_checks_quality_gate(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text("# 标题：发生了什么？\n\n正文\n", encoding="utf-8")
    sent = []
    monkeypatch.setattr(
        delivery,
        "send_to_wechat",
        lambda title, markdown, sendkey=None: sent.append((title, markdown, sendkey)) or {"code": 0},
    )
    assert delivery.deliver_daily_markdown(day_dir, sendkey="test-key") == {
        "article.md": {"code": 0}
    }
    assert sent[0][0] == "标题：发生了什么？"


def test_delivery_strips_hidden_source_comments(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text(
        "# 标题：发生了什么？\n\n正文\n\n<!-- ai-daily-sources:\n  https://example.com/source\n-->\n",
        encoding="utf-8",
    )
    sent = []
    monkeypatch.setattr(
        delivery,
        "send_to_wechat",
        lambda title, markdown, sendkey=None: sent.append((title, markdown)) or {"code": 0},
    )
    assert delivery.deliver_daily_markdown(day_dir, sendkey="test-key") == {
        "article.md": {"code": 0}
    }
    assert "ai-daily-sources" not in sent[0][1]
    assert "https://example.com/source" not in sent[0][1]
    assert sent[0][1].endswith("正文")


def test_delivery_prefixes_application_title_only(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text("# 资讯标题\n\n正文\n", encoding="utf-8")
    (day_dir / "application.md").write_text("# 应用标题\n\n正文\n", encoding="utf-8")
    sent = []
    monkeypatch.setattr(
        delivery,
        "send_to_wechat",
        lambda title, markdown, sendkey=None: sent.append(title) or {"code": 0},
    )
    delivered = delivery.deliver_daily_markdown(day_dir, sendkey="test-key")
    assert sorted(delivered) == ["application.md", "article.md"]
    assert sent == ["资讯标题", "AI应用|应用标题"]


def test_delivery_only_filter_pushes_just_named_files(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text("# 资讯标题\n\n正文\n", encoding="utf-8")
    (day_dir / "application.md").write_text("# 应用标题\n\n正文\n", encoding="utf-8")
    sent = []
    monkeypatch.setattr(
        delivery,
        "send_to_wechat",
        lambda title, markdown, sendkey=None: sent.append(title) or {"code": 0},
    )
    delivered = delivery.deliver_daily_markdown(
        day_dir, sendkey="test-key", only=["application.md"]
    )
    assert list(delivered) == ["application.md"]
    assert sent == ["AI应用|应用标题"]


def test_delivery_only_filter_fails_when_named_file_missing(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text("# 资讯标题\n\n正文\n", encoding="utf-8")
    with pytest.raises(delivery.DeliveryError, match="application.md"):
        delivery.load_daily_markdowns(day_dir, only=["application.md"])


def test_delivery_partial_failure_still_returns_successes(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text("# 资讯标题\n\n正文\n", encoding="utf-8")
    (day_dir / "application.md").write_text("# 应用标题\n\n正文\n", encoding="utf-8")

    def fake_send(title, _markdown, sendkey=None):
        if title.startswith("AI应用|"):
            raise delivery.DeliveryError("微信推送返回 HTTP 500")
        return {"code": 0}

    monkeypatch.setattr(delivery, "send_to_wechat", fake_send)
    delivered = delivery.deliver_daily_markdown(day_dir, sendkey="test-key")
    assert list(delivered) == ["article.md"]


def test_delivery_all_failures_raise(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-08-27"
    day_dir.mkdir()
    (day_dir / "article.md").write_text("# 资讯标题\n\n正文\n", encoding="utf-8")
    (day_dir / "application.md").write_text("# 应用标题\n\n正文\n", encoding="utf-8")

    def fail(_title, _markdown, sendkey=None):
        raise delivery.DeliveryError("微信推送返回 HTTP 500")

    monkeypatch.setattr(delivery, "send_to_wechat", fail)
    with pytest.raises(delivery.DeliveryError, match="article.md"):
        delivery.deliver_daily_markdown(day_dir, sendkey="test-key")


def test_delivery_covers_all_slots_with_title_prefixes(monkeypatch, tmp_path):
    day_dir = tmp_path / "2026-12-02"
    day_dir.mkdir()
    for filename, title in (
        ("article.md", "资讯一"),
        ("article-2.md", "资讯二"),
        ("application.md", "应用一"),
        ("product.md", "产品一"),
    ):
        (day_dir / filename).write_text(f"# {title}\n\n正文\n", encoding="utf-8")

    sent = []
    monkeypatch.setattr(
        delivery,
        "send_to_wechat",
        lambda title, markdown, sendkey=None: sent.append(title) or {"code": 0},
    )
    delivered = delivery.deliver_daily_markdown(day_dir, sendkey="test-key")
    assert list(delivered) == ["article.md", "article-2.md", "application.md", "product.md"]
    assert sent == ["资讯一", "资讯二", "AI应用|应用一", "AI产品|产品一"]


def test_only_reads_selected_files_and_never_follows_aliases(tmp_path):
    good = tmp_path / "application.md"
    good.write_text("# 标题\n\n正文", encoding="utf-8")
    (tmp_path / "article.md").write_bytes(b"\xff")
    (tmp_path / "article-2.md").symlink_to(good)
    assert delivery.load_daily_markdowns(tmp_path, only=["application.md"])[0][0] == good
    with pytest.raises(delivery.DeliveryError, match="符号链接"):
        delivery.load_daily_markdowns(tmp_path, only=["article-2.md"])
    with pytest.raises(delivery.DeliveryError, match="product.md"):
        delivery.load_daily_markdowns(tmp_path, only=["application.md", "product.md"])
    with pytest.raises(delivery.DeliveryError, match="文件名为空"):
        delivery.load_daily_markdowns(tmp_path, only=[])


def test_cli_reports_partial_failures_after_sending_remaining_slots(monkeypatch, tmp_path, capsys):
    (tmp_path / "article.md").write_bytes(b"\xff")
    (tmp_path / "article-2.md").write_text("# 缺正文\n\n<!-- 注释 -->", encoding="utf-8")
    (tmp_path / "application.md").write_text("# 应用\n\n用法", encoding="utf-8")
    (tmp_path / "product.md").write_text("# 产品\n\n对比", encoding="utf-8")
    sent = []

    def send(title, _body, sendkey=None):
        sent.append(title)
        if title.endswith("应用"):
            raise delivery.DeliveryError("服务暂时不可用")
        return {"code": 0}

    monkeypatch.setattr(delivery, "send_to_wechat", send)
    monkeypatch.setattr(delivery.sys, "argv", ["delivery", "--day-dir", str(tmp_path)])
    assert delivery.main() == 1
    assert sent == ["AI应用|应用", "AI产品|产品"]
    err = capsys.readouterr().err
    assert all(f in err for f in ("article.md", "article-2.md", "application.md"))
    assert "product.md" not in err


def test_preview_markdown_cannot_be_sent(tmp_path, monkeypatch):
    from src.writer import fallback_article

    path = write_article_output(fallback_article({}), out_root=tmp_path)
    monkeypatch.setattr(delivery, "send_to_wechat", lambda *_a, **_kw: pytest.fail("sent preview"))
    with pytest.raises(delivery.DeliveryError, match="预览稿"):
        delivery.deliver_daily_markdown(path.parent)


def test_server_error_cannot_echo_sendkey(monkeypatch):
    secret = "SCT1234567890"
    monkeypatch.setattr(
        delivery, "urlopen", lambda *_args, **_kwargs: Response({"code": 500, "message": secret})
    )
    with pytest.raises(delivery.DeliveryError, match="500") as caught:
        delivery.send_to_wechat("标题", "正文", sendkey=secret)
    assert secret not in str(caught.value)


def test_standalone_delivery_loads_dotenv_without_overriding_existing_values(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("WECHAT_SENDKEY", raising=False)
    monkeypatch.setenv("EXISTING", "from-process")
    (tmp_path / ".env").write_text(
        '# comment\nWECHAT_SENDKEY="SCT1234567890"\nEXISTING=from-file\n', encoding="utf-8"
    )
    (tmp_path / "article.md").write_text("# 标题\n\n正文", encoding="utf-8")
    monkeypatch.setattr(delivery, "urlopen", lambda *_a, **_kw: Response({"code": 0}))
    monkeypatch.setattr(delivery.sys, "argv", ["delivery", "--day-dir", str(tmp_path)])
    assert delivery.main() == 0
    assert delivery.os.environ["EXISTING"] == "from-process"


def test_truncated_response_raises_redacted_delivery_error(monkeypatch):
    from http.client import IncompleteRead

    def broken_connection(*_args, **_kwargs):
        raise IncompleteRead(b"response")

    monkeypatch.setattr(delivery, "urlopen", broken_connection)
    with pytest.raises(delivery.DeliveryError, match="IncompleteRead"):
        delivery.send_to_wechat("标题", "正文", sendkey="SCT1234567890")
