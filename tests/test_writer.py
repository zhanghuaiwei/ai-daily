import pytest

import src.writer as writer


def evidence():
    return [{
        "id": 1,
        "title": "来源标题",
        "source": "官方来源",
        "url": "https://example.com/source",
        "published_at": "2026-08-24T00:00:00+00:00",
        "excerpt": "来源正文",
        "retrieved": True,
    }]


def valid_article():
    paragraph = "这项技术通过新的训练方法降低了部署成本，同时保留了可验证的性能边界。" * 8
    return {
        "title_candidates": [
            {"title": "技术进展背后的真正变化", "angle": "悬念型", "score": 92},
            {"title": "这项新技术解决了什么问题？", "angle": "问题型", "score": 88},
            {"title": "开发者为什么需要关注这次更新", "angle": "影响型", "score": 86},
        ],
        "selected_title": "技术进展背后的真正变化",
        "abstract": "这是一段面向泛读者的文章摘要，说明事件、技术价值与仍需观察的局限，也解释它可能如何影响开发者和普通用户，并区分已经确认的事实与仍待验证的说法。",
        "lead": "一个具体问题正在推动这项技术从研究原型走向真实场景。",
        "sections": [
            {"heading": f"第{index}个问题", "paragraphs": [paragraph]}
            for index in range(1, 6)
        ],
        "conclusion": "真正需要观察的不是宣传口号，而是它能否在更多真实任务中保持稳定。",
    }


def test_article_sanitization_selects_highest_scoring_title():
    raw = valid_article()
    raw["selected_title"] = raw["title_candidates"][1]["title"]
    article = writer._sanitize_article(raw)
    assert article["selected_title"] == "技术进展背后的真正变化"


@pytest.mark.parametrize("suffix", ["", "：为什么这次不一样？", "：背后发生了什么？"])
def test_concrete_title_needs_no_canned_hook(suffix):
    raw = valid_article()
    raw["title_candidates"][0]["title"] = "导出一份账单少点了两次鼠标" + suffix
    raw["selected_title"] = raw["title_candidates"][0]["title"]
    article = writer._sanitize_article(raw)
    assert article["selected_title"] == "导出一份账单少点了两次鼠标"
    assert writer.article_metrics(article)["checks"]["headline_quality"]


def test_single_continuous_story_needs_no_heading_abstract_or_signoff():
    raw = valid_article()
    del raw["abstract"], raw["conclusion"]
    raw["sections"] = [{"paragraphs": ["账单在哪里？", "在邮件里。"]}]
    article = writer._sanitize_article(raw)
    assert article["sections"] == [{"heading": "", "paragraphs": ["账单在哪里？", "在邮件里。"]}]
    assert not article["conclusion"]
    assert writer.article_metrics(article)["checks"]["structure"]


def test_remove_generic_labels_preserve_content_and_meaningful_headings():
    raw = valid_article()
    raw["sections"] = [
        {"heading": "发生了什么？", "paragraphs": [raw["lead"], "有两张账单。"]},
        {"heading": "为什么值得关心：钱扣了两次", "paragraphs": ["先看时间。"]},
        {"heading": "写在最后", "paragraphs": ["退了一笔。", "退了一笔。"]},
    ]
    raw["conclusion"] = "退了一笔。"
    article = writer._sanitize_article(raw)
    assert article["sections"] == [
        {"heading": "", "paragraphs": ["有两张账单。"]},
        {"heading": "钱扣了两次", "paragraphs": ["先看时间。"]},
        {"heading": "", "paragraphs": ["退了一笔。"]},
    ]
    assert not article["conclusion"]
    assert writer.article_metrics(article)["checks"]["clear_structure"]


@pytest.mark.parametrize("paragraphs", [None, "一段", [], ["让我们拭目以待。"]])
def test_empty_or_malformed_body_is_not_an_article(paragraphs):
    raw = valid_article()
    raw["sections"] = [{"paragraphs": paragraphs}]
    with pytest.raises(ValueError, match="有效正文"):
        writer._sanitize_article(raw)


def test_sanitization_removes_known_ai_taste_phrases():
    raw = valid_article()
    raw["lead"] = "随着人工智能的快速发展，这项技术进入真实场景。"
    raw["sections"][0]["paragraphs"][0] += "综上所述，让我们拭目以待。"
    article = writer._sanitize_article(raw)
    body = str(article)
    assert all(phrase not in body for phrase in writer.AI_TASTE_PHRASES)
    assert article["lead"] == "这项技术进入真实场景。"
    assert article["sections"][0]["paragraphs"][0].endswith("性能边界。")


def test_cleaning_preserves_quotations_and_the_meaning_of_clauses():
    raw = valid_article()
    quote = "客户说：“我实测过。值得注意的是，有时会扣两次。”"
    raw["lead"] = "总的来说，" + quote
    article = writer._sanitize_article(raw)
    assert article["lead"] == quote
    assert not writer.article_metrics(article)["style_issues"]
    assert writer._remove_ai_taste("这次升级无疑将改变价格。", 100) == "这次升级无疑将改变价格。"


def test_sanitization_accepts_object_paragraphs_from_model():
    raw = valid_article()
    raw["sections"][0]["paragraphs"] = [{"text": "模型仍可能返回对象形态的段落。", "source_ids": [9]}]
    article = writer._sanitize_article(raw)
    assert article["sections"][0]["paragraphs"] == ["模型仍可能返回对象形态的段落。"]


def test_metrics_are_diagnostic_and_allow_attention_headline():
    article = writer._sanitize_article(valid_article())
    metrics = writer.article_metrics(article, target_chars=2_000)
    assert metrics["quality_passed"] is True
    article["selected_title"] = "震惊：技术进展背后的真正变化"
    article["title_candidates"][0]["title"] = article["selected_title"]
    metrics = writer.article_metrics(article, target_chars=2_000)
    assert metrics["checks"]["headline_quality"] is True


def test_metrics_still_report_quality_failures():
    article = writer._sanitize_article(valid_article())
    article["lead"] = "这次升级带来了无限可能。"
    metrics = writer.article_metrics(article, target_chars=2_000)
    assert metrics["checks"]["human_style"] is False
    assert metrics["ai_phrases"] == ["带来了无限可能"]
    assert metrics["quality_passed"] is False


def test_fallback_article_is_not_delivery_ready():
    topic = {"working_title": "待审核话题", "reason": "证据不足", "evidence": evidence()}
    bundle = writer.fallback_article(topic, "simulated failure")
    assert bundle["delivery_ready"] is False
    assert bundle["generation_error"] == "simulated failure"


def test_write_article_uses_source_excerpt_in_one_bounded_request(monkeypatch):
    topic = {"working_title": "话题", "angle": "角度", "reason": "理由", "evidence": evidence()}
    topic["evidence"][0]["excerpt"] = "只能依据的来源正文"
    captured = {}

    def fake_request(_system, prompt, **kwargs):
        captured["prompt"] = prompt
        captured.update(kwargs)
        return valid_article()

    monkeypatch.setattr(writer, "request_json", fake_request)
    article = writer.write_article(topic, target_chars=2_000)
    assert article["selected_title"]
    assert "只能依据的来源正文" in captured["prompt"]
    assert captured["max_output_tokens"] == 6_000
    assert "source_ids" not in captured["prompt"]


def test_produce_article_is_delivery_ready_even_when_diagnostic_fails(monkeypatch):
    topic = {"working_title": "话题", "angle": "角度", "reason": "理由", "evidence": evidence()}
    article = writer._sanitize_article(valid_article())
    article["sections"] = [{"paragraphs": ["正文过短。"]}]
    monkeypatch.setattr(writer, "write_article", lambda *_args, **_kwargs: article)
    bundle = writer.produce_article(topic, target_chars=2_000)
    assert bundle["delivery_ready"] is True
    assert bundle["metrics"]["quality_passed"] is False
    assert "review" not in bundle


def test_produce_article_raises_when_no_complete_draft_exists(monkeypatch):
    topic = {"working_title": "话题", "angle": "角度", "reason": "理由", "evidence": evidence()}
    monkeypatch.setattr(
        writer,
        "write_article",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("provider down")),
    )
    with pytest.raises(writer.ArticleGenerationError, match="provider down"):
        writer.produce_article(topic)


def test_write_article_edition_angle_reaches_prompt(monkeypatch):
    topic = {"working_title": "话题", "angle": "角度", "reason": "理由", "evidence": evidence()}
    captured = {}

    def fake_request(_system, prompt, **kwargs):
        captured["prompt"] = prompt
        captured["kwargs"] = kwargs
        return valid_article()

    monkeypatch.setattr(writer, "request_json", fake_request)

    writer.write_article(topic, target_chars=2_000)
    assert "「AI 应用」线路" not in captured["prompt"]

    writer.write_article(topic, target_chars=2_000, edition="application")
    assert "「AI 应用」线路" in captured["prompt"]
    assert "照着复现出同样的结果" in captured["prompt"]
    assert "看到什么才算成功" in captured["prompt"]
    assert captured["kwargs"]["max_output_tokens"] == 6_000

    writer.write_article(topic, target_chars=2_000, edition="product")
    assert "「AI 产品」线路" in captured["prompt"]
    assert "替代做法" in captured["prompt"]
    assert "可以没有小标题" in captured["prompt"]
    assert "禁止编造" in captured["prompt"]


def test_produce_article_passes_edition_through(monkeypatch):
    topic = {"working_title": "话题", "angle": "角度", "reason": "理由", "evidence": evidence()}
    seen = {}

    def fake_write_article(_topic, target_chars=1_200, model=None, edition="news"):
        seen["edition"] = edition
        return writer._sanitize_article(valid_article())

    monkeypatch.setattr(writer, "write_article", fake_write_article)
    writer.produce_article(topic, target_chars=2_000, edition="application")
    assert seen["edition"] == "application"


def test_clean_draft_is_sent_without_a_second_request(monkeypatch):
    prompts = []

    def request(_system, prompt, **_kwargs):
        prompts.append(prompt)
        return valid_article()

    monkeypatch.setattr(writer, "request_json", request)
    result = writer.produce_article({"evidence": evidence()})
    assert result["delivery_ready"]
    assert len(prompts) == 1


@pytest.mark.parametrize("opening", [
    "这不是换皮，而是重做。它不是提速，而是改变工作流。",
    "文档没有提到报价。网页没有给出入口。公司未披露成本。",
    "我亲测过这个功能。",
    "根据证据包，本次更新很有意义。",
])
def test_targeted_revision_once_with_original_evidence(monkeypatch, opening):
    prompts = []

    def request(_system, prompt, **_kwargs):
        prompts.append(prompt)
        draft = valid_article()
        draft["lead"] = opening if len(prompts) == 1 else "导出账单时，多了一个按钮。"
        return draft

    monkeypatch.setattr(writer, "request_json", request)
    result = writer.produce_article({"evidence": evidence()}, edition="application")
    assert len(prompts) == 2
    assert opening in prompts[1] and "来源正文" in prompts[1]
    assert "「AI 应用」线路" in prompts[1]
    assert result["article"]["lead"] == "导出账单时，多了一个按钮。"
    assert result["metrics"]["checks"]["human_style"]


def test_optional_edit_failure_preserves_complete_article(monkeypatch):
    draft = valid_article()
    draft["lead"] = "这不是换皮，而是重做。它不是提速，而是改变工作流。"
    responses = iter([draft, {}])
    monkeypatch.setattr(writer, "request_json", lambda *_a, **_kw: next(responses))
    result = writer.produce_article({"evidence": evidence()})
    assert result["article"]["lead"] == draft["lead"]
    assert not result["metrics"]["checks"]["human_style"]
    assert result["delivery_ready"]


@pytest.mark.parametrize(("opening", "error"), [
    ("我亲测了三天。", "亲测"),
    ("进入这个页面，为创作带来了无限可能。", "宣传套话"),
    ("作为一个 AI 语言模型，我不能替你操作。", "助手自述"),
])
def test_reject_persistent_boilerplate_or_fictitious_byline(monkeypatch, opening, error):
    prompts = []

    def request(_system, prompt, **_kwargs):
        prompts.append(prompt)
        draft = valid_article()
        draft["lead"] = opening
        return draft

    monkeypatch.setattr(writer, "request_json", request)
    with pytest.raises(writer.ArticleGenerationError, match=error):
        writer.produce_article({"evidence": evidence()})
    assert len(prompts) == 2


def test_empty_evidence_stops_before_writing(monkeypatch):
    monkeypatch.setattr(writer, "request_json", lambda *_a, **_kw: pytest.fail("no evidence"))
    with pytest.raises(writer.ArticleGenerationError, match="来源正文和摘要均为空"):
        writer.produce_article({"evidence": [{"excerpt": "   "}]})
    assert not writer.produce_article({}, dry_run=True)["delivery_ready"]


def test_do_not_cut_a_long_paragraph_at_an_arbitrary_character():
    raw = valid_article()
    paragraph = "你可以直接点开那一条记录。" * 100 + "退款条件还在。"
    raw["sections"] = [{"paragraphs": [paragraph]}]
    article = writer._sanitize_article(raw)
    assert article["sections"][0]["paragraphs"] == [paragraph]


def test_style_revision_does_not_swap_in_a_fragment(monkeypatch):
    original = valid_article()
    original["lead"] = "这不是换皮，而是重做。它不是提速，而是改变工作流。"
    fragment = valid_article()
    fragment["sections"] = [{"paragraphs": ["一句话。"]}]
    drafts = iter([original, fragment])
    monkeypatch.setattr(writer, "request_json", lambda *_a, **_kw: next(drafts))
    result = writer.produce_article({"evidence": evidence()}, target_chars=2000)
    assert result["article"]["lead"] == original["lead"]


def test_description_of_product_is_not_treated_as_assistant_self_introduction():
    raw = valid_article()
    raw["lead"] = "作为一个 AI 助手，Polly 能读日志。它作为AI助手还有哪些限制？"
    assert not writer.article_metrics(writer._sanitize_article(raw))["publication_error"]
