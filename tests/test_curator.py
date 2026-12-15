from types import SimpleNamespace

import pytest

import src.curator as curator
from src.fetcher import FeedItem

_PROVIDER_ENV_VARS = (
    "LLM_PROVIDER_ORDER",
    "GPT_API_KEY",
    "OPENAI_API_KEY",
    "LLM_API_KEY",
    "DEEPSEEK_API_KEY",
    "WORKBUDDY_API_KEY",
    "TOKENHUB_API_KEY",
    "QWEN_API_KEY",
    "DASHSCOPE_API_KEY",
    "LLM_BASE_URL",
    "GPT_BASE_URL",
    "OPENAI_BASE_URL",
    "DEEPSEEK_BASE_URL",
    "WORKBUDDY_BASE_URL",
    "TOKENHUB_BASE_URL",
    "QWEN_BASE_URL",
    "DASHSCOPE_BASE_URL",
)


@pytest.fixture(autouse=True)
def isolate_provider_state(monkeypatch):
    for name in _PROVIDER_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    curator._UNAVAILABLE_PROVIDERS.clear()


def make_item(
    title: str,
    source: str,
    published_ts: float,
    priority: int = 1,
    link: str | None = None,
    category: str = "AI",
) -> FeedItem:
    return FeedItem(
        title=title,
        link=link or f"https://example.com/{title}",
        summary=f"summary {title}",
        source=source,
        category=category,
        priority=priority,
        published_ts=published_ts,
    )


def test_round_robin_sampling_represents_each_source():
    items = [
        make_item("a1", "A", 3),
        make_item("a2", "A", 2),
        make_item("b1", "B", 1),
    ]
    assert [item["source"] for item in curator._sample_items(items)] == ["A", "B", "A"]


class ContentCompletions:
    def __init__(self, content: str):
        self.content = content

    def create(self, **_kwargs):
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def fake_client(completions):
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


class RecordingCompletions(ContentCompletions):
    def __init__(self, content: str):
        super().__init__(content)
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return super().create(**kwargs)


def test_openai_defaults_are_used_when_optional_values_are_empty(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "")
    captured = {}

    def fake_openai(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(curator, "OpenAI", fake_openai)
    assert curator._build_client() is not None
    assert captured["base_url"] == "https://api.openai.com/v1"


def test_request_json_uses_gpt_5_6_structured_output_options(monkeypatch):
    completions = RecordingCompletions('{"result": "ok"}')
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(curator, "_build_client", lambda _provider=None: fake_client(completions))
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "medium")

    assert curator.request_json("system", "user", temperature=0.6) == {"result": "ok"}
    assert completions.kwargs["model"] == "gpt-5.6-terra"
    assert completions.kwargs["reasoning_effort"] == "medium"
    assert completions.kwargs["response_format"] == {"type": "json_object"}
    assert "temperature" not in completions.kwargs


def test_non_gpt_5_6_provider_keeps_temperature(monkeypatch):
    completions = RecordingCompletions('{"result": "ok"}')
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(curator, "_build_client", lambda _provider=None: fake_client(completions))

    curator.request_json("system", "user", model="compatible-model", temperature=0.2)
    assert completions.kwargs["temperature"] == 0.2
    assert "reasoning_effort" not in completions.kwargs


def test_qwen_disables_thinking_and_bounds_output(monkeypatch):
    completions = RecordingCompletions('{"result": "ok"}')
    monkeypatch.setenv("QWEN_API_KEY", "qwen-key")
    monkeypatch.setattr(curator, "_build_client", lambda _provider=None: fake_client(completions))

    curator.request_json("system", "user", max_output_tokens=1_200)
    assert completions.kwargs["extra_body"] == {"enable_thinking": False}
    assert completions.kwargs["max_tokens"] == 1_200
    assert completions.kwargs["response_format"] == {"type": "json_object"}


def test_json_parser_repairs_only_common_trailing_commas():
    assert curator._parse_json_content('{"items": [1, 2,],}') == {"items": [1, 2]}


def test_json_parser_rejects_non_json_prose():
    with pytest.raises(ValueError):
        curator._parse_json_content("this is not json")


def test_topic_validation_clusters_real_candidate_sources():
    items = [make_item(f"item-{index}", f"S{index}", index) for index in range(1, 4)]
    raw = [{
        "working_title": "一个中文选题",
        "angle": "解释技术原理与实际影响",
        "reason": "有两个来源可以交叉验证",
        "source_links": [items[0].link, items[1].link],
    }]
    topics = curator._validate_topics(raw, items, maximum=3)
    assert topics[0]["ai_selected"] is True
    assert [source["link"] for source in topics[0]["sources"]] == [items[0].link, items[1].link]


def test_topic_validation_rejects_source_reused_across_topics():
    items = [make_item(f"item-{index}", f"S{index}", index) for index in range(1, 4)]
    raw = [
        {"working_title": "话题一", "angle": "角度", "reason": "理由", "source_links": [items[0].link]},
        {"working_title": "话题二", "angle": "角度", "reason": "理由", "source_links": [items[0].link]},
    ]
    with pytest.raises(ValueError, match="重复使用"):
        curator._validate_topics(raw, items, maximum=3)


def test_topic_validation_rejects_prior_topic_even_with_a_new_link():
    items = [make_item("New agent memory release", "Official", 1)]
    raw = [{
        "working_title": "AI 智能体记忆迎来新变化",
        "angle": "解释更新",
        "reason": "热门",
        "source_links": [items[0].link],
    }]
    with pytest.raises(ValueError, match="往日话题重复"):
        curator._validate_topics(
            raw,
            items,
            maximum=1,
            recent_titles=["AI 智能体记忆迎来新变化！"],
        )


def test_topic_validation_rejects_broad_or_theoretical_topic():
    item = make_item("AI industry update", "Official", 1)
    raw = [{
        "working_title": "AI 行业未来趋势：人工智能如何改变世界",
        "angle": "系统分析人工智能的发展、生态与宏观影响",
        "reason": "帮助读者理解整个行业的长期变化",
        "source_links": [item.link],
    }]
    with pytest.raises(ValueError, match="过于宽泛"):
        curator._validate_topics(raw, [item], maximum=1)


def test_fallback_topic_count_never_exceeds_target():
    items = [make_item(f"item-{index}", f"S{index}", index) for index in range(1, 5)]
    topics = curator.plan_topics_fallback(items, target=2)
    assert len(topics) == 2
    assert all(topic["ai_selected"] is False for topic in topics)


def test_fallback_skips_broad_topic_for_concrete_event():
    broad = make_item("AI 行业未来趋势", "A", 3)
    concrete = make_item("New AI tool release", "B", 2)
    topics = curator.plan_topics_fallback([broad, concrete], target=1)
    assert [topic["working_title"] for topic in topics] == ["New AI tool release"]


def test_topic_fallback_uses_latest_unique_ai_item():
    items = [
        make_item("Old AI model", "A", 1),
        make_item("Newest AI agent", "B", 3),
        make_item("Football transfer", "C", 4, category="General"),
    ]
    topics = curator.plan_topics_fallback(
        items,
        target=1,
        recent_titles=["Old AI model"],
    )
    assert [topic["working_title"] for topic in topics] == ["Newest AI agent"]


def test_qwen_is_always_the_last_configured_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER_ORDER", "qwen,deepseek,gpt,workbuddy")
    monkeypatch.setenv("LLM_API_KEY", "gpt-key")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-key")
    monkeypatch.setenv("WORKBUDDY_API_KEY", "workbuddy-key")
    monkeypatch.setenv("QWEN_API_KEY", "qwen-key")

    assert [provider.name for provider in curator._configured_providers()] == [
        "deepseek",
        "gpt",
        "workbuddy",
        "qwen",
    ]


def test_ollama_and_local_model_endpoint_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")
    assert curator._provider_config("gpt") is None


def test_topic_planner_accepts_up_to_configured_maximum(monkeypatch):
    items = [
        make_item(
            f"AI item {index}",
            f"S{index}",
            index,
            link=f"https://example.com/ai-item-{index}",
        )
        for index in range(1, 4)
    ]
    raw_topics = [
        {
            "working_title": f"AI 热门话题 {index}",
            "angle": "技术变化",
            "reason": "多个来源正在关注",
            "source_links": [items[index - 1].link],
        }
        for index in range(1, 4)
    ]
    monkeypatch.setattr(curator, "_configured_providers", lambda: [object()])
    monkeypatch.setattr(curator, "request_json", lambda *_args, **_kwargs: {"topics": raw_topics})
    topics = curator.plan_topics_with_llm(items, target=2, maximum=3)
    assert len(topics) == 3
    assert all(topic["ai_selected"] for topic in topics)


class FakeQuotaError(Exception):
    status_code = 429


class FakePaymentRequiredError(Exception):
    status_code = 402


def test_payment_required_opens_provider_circuit():
    assert curator._provider_is_unavailable(FakePaymentRequiredError("Insufficient Balance"))


class CountingCompletions:
    def __init__(self, content: str | None = None, error: Exception | None = None):
        self.content = content
        self.error = error
        self.calls = 0

    def create(self, **_kwargs):
        self.calls += 1
        if self.error is not None:
            raise self.error
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_quota_failure_switches_provider_and_opens_circuit(monkeypatch):
    providers = [
        curator.LLMProvider("gpt", "gpt-key", "https://gpt.example/v1", "gpt-5.6-terra"),
        curator.LLMProvider("qwen", "qwen-key", "https://qwen.example/v1", "qwen-model"),
    ]
    gpt = CountingCompletions(error=FakeQuotaError("insufficient_quota"))
    qwen = CountingCompletions(content='{"result": "千问兜底成功"}')
    clients = {"gpt": fake_client(gpt), "qwen": fake_client(qwen)}
    monkeypatch.setattr(curator, "_configured_providers", lambda: providers)
    monkeypatch.setattr(curator, "_build_client", lambda provider=None: clients[provider.name])

    assert curator.request_json("system", "user") == {"result": "千问兜底成功"}
    assert curator.request_json("system", "user") == {"result": "千问兜底成功"}
    assert gpt.calls == 1
    assert qwen.calls == 2
    assert "gpt" in curator._UNAVAILABLE_PROVIDERS


def test_invalid_json_tries_the_next_provider_without_opening_circuit(monkeypatch):
    providers = [
        curator.LLMProvider("deepseek", "ds-key", "https://ds.example", "deepseek-model"),
        curator.LLMProvider("qwen", "qwen-key", "https://qwen.example", "qwen-model"),
    ]
    deepseek = CountingCompletions(content="not-json")
    qwen = CountingCompletions(content='{"result": "ok"}')
    clients = {"deepseek": fake_client(deepseek), "qwen": fake_client(qwen)}
    monkeypatch.setattr(curator, "_configured_providers", lambda: providers)
    monkeypatch.setattr(curator, "_build_client", lambda provider=None: clients[provider.name])

    assert curator.request_json("system", "user") == {"result": "ok"}
    assert "deepseek" not in curator._UNAVAILABLE_PROVIDERS


def test_provider_error_summary_redacts_api_key():
    provider = curator.LLMProvider("qwen", "secret-key", "https://qwen.example", "qwen")
    summary = curator._safe_error_summary(RuntimeError("bad secret-key request"), provider)
    assert "secret-key" not in summary
    assert "***" in summary


def test_application_edition_uses_application_topic_prompt(monkeypatch):
    items = [make_item("Agent 应用上线", "S1", 1, link="https://example.com/app-1")]
    raw_topics = [{
        "working_title": "Agent 应用话题",
        "angle": "应用用法",
        "reason": "读者能上手",
        "source_links": [items[0].link],
    }]
    captured = {}

    def fake_request(_system, prompt, **_kwargs):
        captured["prompt"] = prompt
        return {"topics": raw_topics}

    monkeypatch.setattr(curator, "_configured_providers", lambda: [object()])
    monkeypatch.setattr(curator, "request_json", fake_request)
    topics = curator.plan_topics_with_llm(items, target=1, maximum=1, edition="application")
    assert len(topics) == 1 and topics[0]["ai_selected"]
    assert "这是一篇 AI 应用实践主题公众号的文章" in captured["prompt"]
    assert "照着做就能复现" in captured["prompt"]
    assert "没有可复现做法的描述性新闻" in captured["prompt"]
    assert "这是一篇 AI 主题公众号的文章" not in captured["prompt"]


def test_news_edition_keeps_news_topic_prompt(monkeypatch):
    items = [make_item("AI 事件", "S1", 1, link="https://example.com/news-1")]
    captured = {}

    def fake_request(_system, prompt, **_kwargs):
        captured["prompt"] = prompt
        return {"topics": []}

    monkeypatch.setattr(curator, "_configured_providers", lambda: [object()])
    monkeypatch.setattr(curator, "request_json", fake_request)
    curator.plan_topics_with_llm(items, target=1, maximum=1, edition="news")
    assert "这是一篇 AI 主题公众号的文章" in captured["prompt"]


def test_trailing_comma_fix_never_edits_article_strings():
    raw = r'{"items":["输出应为 ,] 或 ,}","原话是 \"保留,]\"。",],}'
    assert curator._parse_json_content(raw)["items"] == ['输出应为 ,] 或 ,}', '原话是 "保留,]"。']


def test_english_acronyms_touching_chinese_text_are_recognized():
    assert curator._is_ai_item(make_item("给AI写一份文档", "示例", 3, category="中文"))
    assert not curator._is_ai_item(make_item("RAIL Schedule", "示例", 3, category="中文"))


@pytest.mark.parametrize("edition", ["application", "product"])
def test_fallback_edition_requires_practical_or_product_material(edition):
    items = [
        make_item("AI公司完成融资", "A", 6),
        make_item("工具盘点 AI 教程和实测价格", "C", 5),
        make_item("AI新模型发布", "A", 4),
        make_item("如何用AI搭建本地工作流", "A", 3),
        make_item("实测某AI工具每月只要 5 元", "B", 2),
    ]
    expected = items[3] if edition == "application" else items[4]
    results = curator.plan_topics_with_llm(items, edition=edition)
    assert [r["working_title"] for r in results] == [expected.title]
    assert not curator.plan_topics_fallback(items[:3], 1, edition=edition)


def test_product_prompt_and_invalid_selection_still_use_product_fallback(monkeypatch):
    items = [
        make_item("AI 融资快讯", "A", 8),
        make_item("AI 写作功能对比评测", "B", 7),
    ]
    prompts = []
    monkeypatch.setattr(curator, "_configured_providers", lambda: [object()])

    def invalid_selection(_system, prompt, **_kwargs):
        prompts.append(prompt)
        return {"topics": []}

    monkeypatch.setattr(curator, "request_json", invalid_selection)
    selected = curator.plan_topics_with_llm(items, edition="product")
    assert "AI 产品分析主题" in prompts[0]
    assert selected[0]["working_title"] == items[1].title
    assert not selected[0]["ai_selected"]


def test_well_formed_json_with_invalid_schema_retries_then_uses_next_provider(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gpt-key")
    monkeypatch.setenv("QWEN_API_KEY", "qwen-key")
    invalid = CountingCompletions(content='{"lead":"残稿"}')
    valid = CountingCompletions(content='{"sections":[1]}')

    def check(article):
        if "sections" not in article:
            raise ValueError("缺少正文")

    def client(provider):
        return fake_client(invalid if provider.name == "gpt" else valid)

    monkeypatch.setattr(curator, "_build_client", client)
    result = curator.request_json("system", "prompt", validate=check)
    assert result == {"sections": [1]}
    assert (invalid.calls, valid.calls) == (2, 1)


def test_provider_setup_error_falls_through(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gpt-key")
    monkeypatch.setenv("QWEN_API_KEY", "qwen-key")

    def client(provider):
        if provider.name == "gpt":
            raise RuntimeError("cannot initialize")
        return fake_client(ContentCompletions('{"result":"ok"}'))

    monkeypatch.setattr(curator, "_build_client", client)
    assert curator.request_json("system", "prompt") == {"result": "ok"}
