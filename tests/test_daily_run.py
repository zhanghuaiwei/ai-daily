"""Exercise the actual four-slot flow with offline HTTP and model boundaries."""

import json
import sys
from types import SimpleNamespace
from urllib.parse import parse_qs

import pytest

from src import curator, delivery, fetcher, pipeline, researcher
from src.history import load_recent_links

DAY = "2026-12-15"
SLOTS = [
    ("news", "1", "article.md", "邮件助手把通知合并到一封信里"),
    ("news", "2", "article-2.md", "翻译模型开始支持方言录音"),
    ("application", "1", "application.md", "如何用 AI 搭建发票识别工作流"),
    ("product", "1", "product.md", "实测 AI 会议纪要的价格与用量限制"),
]


@pytest.fixture
def offline_feeds(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AI_DAILY_DATE", DAY)
    (tmp_path / "feed.yaml").write_text(
        'sources:\n  - {name: Test, url: "https://example.org/feed", category: AI}',
        encoding="utf-8",
    )
    xml = "".join(
        f"<item><title>{title}</title><link>https://example.org/{i}</link></item>"
        for i, (_, _, _, title) in enumerate(SLOTS)
    )
    monkeypatch.setattr(
        fetcher, "_download_feed", lambda url: f"<rss><channel>{xml}</channel></rss>".encode()
    )
    monkeypatch.setattr(
        researcher, "download_url", lambda url: b"<p>Some verifiable source text on this topic.</p>"
    )
    return tmp_path


def _run(monkeypatch, edition, slot, *options):
    monkeypatch.setattr(sys, "argv", [
        "pipeline", "--sources", "feed.yaml", "--edition", edition, "--slot", slot, *options,
    ])
    return pipeline.main()


def test_four_slots_from_rss_to_wechat_payload(offline_feeds, monkeypatch):
    directory = offline_feeds / "output" / DAY
    archive = offline_feeds / "output" / "2026-12-14"
    archive.mkdir(parents=True)
    for num in range(2, 25):
        (archive / f"application-{num}.md").write_text(f"# 旧教程第{num}篇", encoding="utf-8")
    provider = curator.LLMProvider("gpt", "fake", "https://example.org", "test")
    monkeypatch.setattr(curator, "_configured_providers", lambda: [provider])
    monkeypatch.setattr(curator, "_UNAVAILABLE_PROVIDERS", set())
    candidates = []
    recent = []

    def complete(messages, **_kwargs):
        prompt = messages[-1]["content"]

        def field(name):
            return json.loads(prompt.split(f"<{name}>")[1].split(f"</{name}>")[0])

        if "<candidate_data>" in prompt:
            items = field("candidate_data")
            candidates.append(len(items))
            recent.append(field("recent_topics"))
            result = {"topics": [{
                "working_title": items[0]["title"], "angle": "可见的差别", "reason": "有实际数据",
                "source_links": [items[0]["link"]],
            }]}
        else:
            material = field("material")
            assert "verifiable" in material["sources"][0]["excerpt"]
            title = material["topic"]["working_title"]
            result = {
                "title_candidates": [
                    {"title": title, "score": 92}, {"title": "另一个标题"}, {"title": "第三个标题"},
                ],
                "lead": "值得注意的是，先看这一处细节。",
                "sections": [{"heading": "发生了什么", "paragraphs": ["正文内容。"]}],
            }
        message = SimpleNamespace(content=json.dumps(result))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=complete)))
    monkeypatch.setattr(curator, "_build_client", lambda _: client)
    for edition, slot, filename, _ in SLOTS:
        assert _run(monkeypatch, edition, slot) == 0
        assert (directory / filename).is_file()
    assert candidates == [4, 3, 2, 1]
    assert all(s[3] in recent[2] for s in SLOTS[:2])
    assert len(load_recent_links("output", DAY, include_current_day=True)) == 4
    assert _run(monkeypatch, "news", "1") == 1  # no unused links remain

    sent = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def read(self):
            return b'{"code":0}'

    def capture(request, **_kwargs):
        sent.append(parse_qs(request.data.decode()))
        return Response()

    monkeypatch.setattr(delivery, "urlopen", capture)
    result = delivery.deliver_daily_markdown(directory, sendkey="SCT1234567890", require_all=True)
    assert list(result) == [s[2] for s in SLOTS]
    for index, payload in enumerate(sent):
        assert payload["title"] == [("", "", "AI应用|", "AI产品|")[index] + SLOTS[index][3]]
        assert payload["short"] == ["先看这一处细节。"]
        assert payload["desp"] == ["先看这一处细节。\n\n正文内容。"]


def test_dry_run_dedupes_siblings_but_allows_rerunning_same_slot(offline_feeds, monkeypatch):
    day = offline_feeds / "output-dryrun" / DAY
    for edition, slot, filename, _ in SLOTS:
        assert _run(monkeypatch, edition, slot, "--dry-run") == 0
        assert (day / filename).is_file()
    assert _run(monkeypatch, "product", "1", "--dry-run") == 0
    assert not (offline_feeds / "output").exists()
    assert len(load_recent_links("output-dryrun", DAY, include_current_day=True)) == 4


def test_duplicate_final_title_is_never_archived(offline_feeds, monkeypatch):
    day = offline_feeds / "output" / DAY
    day.mkdir(parents=True)
    (day / "application.md").write_text("# 同日已发布标题", encoding="utf-8")
    monkeypatch.setattr(curator, "_configured_providers", lambda: [])
    monkeypatch.setattr(
        pipeline, "produce_article",
        lambda *_args, **_kwargs: {"article": {"selected_title": "同日已发布标题！"}},
    )
    assert _run(monkeypatch, "news", "1") == 1
    assert not (day / "article.md").exists()


@pytest.mark.parametrize("args", [
    ["--edition", "product", "--slot", "2"],
    ["--window-hours", "0"],
    ["--target-chars", "999"],
])
def test_rejects_invalid_arguments_before_fetch(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["pipeline", *args])
    with pytest.raises(SystemExit) as exc:
        pipeline.main()
    assert exc.value.code == 2


def test_no_candidate_for_wrong_edition_does_not_produce_file(offline_feeds, monkeypatch):
    monkeypatch.setattr(
        fetcher, "_download_feed",
        lambda url: b"<rss><channel><item><title>AI funding</title>"
        b"<link>https://example.org/round</link></item></channel></rss>",
    )
    assert _run(monkeypatch, "product", "1", "--dry-run") == 1
    assert not (offline_feeds / "output-dryrun").exists()
