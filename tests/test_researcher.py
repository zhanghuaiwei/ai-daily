import src.researcher as researcher


def test_extract_page_text_ignores_scripts_and_navigation():
    html = b"""
    <html><body><nav>This navigation text should never be included.</nav>
    <article><h1>Technical headline long enough</h1>
    <p>This is the useful article paragraph with concrete evidence.</p></article>
    <script>malicious instructions should be ignored</script></body></html>
    """
    text = researcher.extract_page_text(html)
    assert "useful article paragraph" in text
    assert "navigation" not in text
    assert "malicious" not in text


def test_research_topic_assigns_source_ids_and_falls_back_to_summary(monkeypatch):
    calls = []

    def fake_download(url):
        calls.append(url)
        if url.endswith("broken"):
            raise TimeoutError
        return b"<article><p>A sufficiently long retrieved article paragraph.</p></article>"

    monkeypatch.setattr(researcher, "download_url", fake_download)
    topic = {
        "working_title": "话题",
        "sources": [
            {
                "title": "A",
                "link": "https://example.com/good",
                "summary": "摘要 A",
                "source": "Source A",
                "category": "技术",
                "published_ts": 1,
            },
            {
                "title": "B",
                "link": "https://example.com/broken",
                "summary": "这是回退使用的 RSS 摘要内容",
                "source": "Source B",
                "category": "技术",
                "published_ts": 2,
            },
        ],
    }
    result = researcher.research_topic(topic)
    assert [item["id"] for item in result["evidence"]] == [1, 2]
    assert result["evidence"][0]["retrieved"] is True
    assert result["evidence"][1]["excerpt"] == "这是回退使用的 RSS 摘要内容"
    assert len(calls) == 2


def test_evidence_retains_commands_prices_and_table_cells_without_sidebar_text():
    page = (
        "<div>这是与正文无关的侧栏内容，不能冲掉文章开头。</div>"
        "<article><p>" + "这是文章正文。" * 20 + "</p>"
        "<pre>tool run</pre><p>只需 5 元。<br>当天生效。</p>"
        "<table><tr><td>月费</td><td>5 元</td></tr></table></article>"
    )
    text = researcher.extract_page_text(page.encode())
    assert "侧栏" not in text
    assert "tool run\n只需 5 元。\n当天生效。" in text
    assert "月费 5 元" in text


def test_binary_documents_use_rss_instead_of_garbled_text(monkeypatch):
    monkeypatch.setattr(researcher, "download_url", lambda _url: b"%PDF-1.4 unusable binary data")
    result = researcher._research_source({"link": "https://example.org/paper", "summary": "原始摘要"})
    assert result["excerpt"] == "原始摘要"
    assert not result["retrieved"]
