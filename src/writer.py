"""Write one final Chinese public-account article from a bounded evidence pack."""

from __future__ import annotations

import json
import re
import zlib
from collections.abc import Mapping

from .curator import SYSTEM_PROMPT, request_json
from .safety import clean_plain_text

AI_TASTE_PHRASES = (
    "随着人工智能的快速发展",
    "在这个日新月异的时代",
    "值得注意的是",
    "不可否认的是",
    "综上所述",
    "总而言之",
    "无疑将",
    "开启了新的篇章",
    "带来了无限可能",
    "让我们拭目以待",
    "赋能千行百业",
    "颠覆性变革",
    "在当今数字化时代",
    "毋庸置疑",
    "我们可以看到",
    "由此可见",
)
MIN_HEADLINE_SCORE = 85
_ATTENTION_TITLE_MARKERS = (
    "？",
    "！",
    "：",
    "为什么",
    "如何",
    "竟然",
    "终于",
    "真相",
    "背后",
    "没想到",
    "正在",
    "首次",
    "关键",
    "危险",
    "机会",
    "改变",
)
# 无钩子标题的候选后缀池：按标题内容稳定散列选择，避免千篇一律的"为什么这次不一样"。
_ATTENTION_HOOK_SUFFIXES = (
    "：为什么这次不一样？",
    "：背后发生了什么？",
    "：这意味着什么？",
    "，被忽略了什么？",
    "：没那么简单",
    "：影响有多大？",
)
_ENGLISH_GLOSS_RE = re.compile(r"[\u4e00-\u9fff]{2,}[（(]([A-Za-z][A-Za-z ._-]{1,50})[)）]")
_ALLOWED_TECH_GLOSSES = {
    "ai",
    "api",
    "llm",
    "mcp",
    "ocr",
    "rag",
    "sdk",
    "transformer",
    "vla",
    "vlm",
}


class ArticleGenerationError(RuntimeError):
    """Raised when no complete daily article can be produced."""

WRITE_PROMPT = """请根据下面的选题和证据包，直接写成一篇完成编辑、可以发布的中文公众号文章。
{edition_angle}
事实边界：
- 只使用证据包中的信息，不得用记忆补造数字、结论、机构表态、时间、采访、体验或引用原话；
- 区分已证实事实、来源方自述、合理推断和未知信息；证据不足时降低语气或明确写出不确定性；
- 观点必须明确写成分析或判断；
- 正文中不要出现“证据包”“来源方”“候选数据”这类素材管理字眼；信息不足时直接说“目前尚未披露”“公开信息没有提到”；
- 写作前在内部完成事实整理，输出时不要展示思考过程、调研卡、写作提纲或自我评价。

受众与篇幅：
- 面向泛读者，不假设读者有专业背景；目标正文约 {target_chars} 个中文字符，短平快，宁短勿水；
- 技术准确，但解释到“能理解为什么重要”即可，不写成论文综述或产品软文；
- 只围绕一个具体对象和一个明确变化写作，不要扩展成 AI 行业、技术趋势或整个产品线的介绍；
- 开头 3 句内必须说清“发生了什么 + 和读者有什么关系”，第一段就给读者往下读的理由；
- 全文只回答三个问题：发生了什么、为什么值得关心、读者能做什么或该期待什么；
- 最多解释一个核心技术概念，首次出现时用生活、工作或上网场景解释，后文不要堆术语；
- 中文为主。模型名、论文名、API、代码等技术专名可保留英文，普通概念不要附带英文翻译。

公众号文章标准：
- 一个话题只写一篇，不拼接无关新闻；
- 不要试图讲清整个行业的来龙去脉；背景只保留理解这一个变化所必需的部分，删掉任何为了“完整”而存在的内容；
- 结构为：钩子开头（事实/冲突/具体场景）→ 一句话说清发生了什么 → 为什么跟读者有关 → 一个实用要点或明确判断 → 自然收束；
- 段落要短，每段只讲一件事；句式长短有变化，避免连续排比、套路小标题和重复总结；
- 不使用“值得注意的是、综上所述、让我们拭目以待、赋能、颠覆性变革”等 AI 腔套话；
- 不使用“写在最后”“结语”“总结一下”等模板化栏目名，收尾自然融进正文；
- 写完后在内部做一次终审：删去空洞判断、机械排比、模板化过渡、宣传腔和偏离中心命题的内容，每删一句文章都应该更紧凑；
- 最终只输出文章，不要提及 AI 写作、提示词、模型、终审或质量评分。

标题 A/B 测试：给出 5 个有点击冲动的自然中文标题，覆盖悬念型、冲突型、问题型和影响型。
允许适度“标题党”，可以使用问句、反差、强冲突和意外结果吸引注意，但标题中的主体、变化和结论必须能被
证据支持，不得虚构事实或承诺正文没有的内容。避免“一个重大变化”“你需要知道”等空泛表达。
score 按准确性、具体性、读者收益和传播力综合评分，selected_title 选择最吸引人且事实准确的一项。

<material>
{payload}
</material>

只输出严格 JSON；所有字段名使用双引号，字符串内换行必须转义，数组或对象最后一项不得有尾逗号：
{{"title_candidates":[{{"title":"标题","angle":"测试角度","score":88}}],
"selected_title":"候选中分数最高的标题","abstract":"80-120字摘要","lead":"开头段",
"sections":[{{"heading":"中文小标题","paragraphs":["段落文本"]}}],
"conclusion":"自然收束，不喊口号"}}"""

# 线路内容角度：结构、去 AI 味、标题规则完全共享，只有写作焦点不同。
_EDITION_ANGLE = {
    "news": "",
    "application": """本篇属于「AI 应用」线路：不是新闻报道，而是一篇可验证、可实践的教程或具体实践方案，
读者看完应该能照着复现出同样的结果。本段与下文“公众号文章标准”中的结构要求冲突时，以本段为准。
- 全文围绕一个可复现的任务组织：读者用什么工具、完成什么任务、最终得到什么可以检查的结果；
- 必须写清：前置条件（账号、设备、成本、依赖）、从哪个入口开始、按顺序的每一步怎么做、
  每一步或最终完成后“看到什么才算成功”；
- 步骤只能来自证据包，不得编造证据包里没有的命令、菜单路径、提示词或数据；证据没覆盖的环节
  直说“官方文档未给出/需要自行尝试”，不得虚构补齐；
- 用真实场景带出任务（工作、上网、手机或日常生活中的例子），最多解释一个上手所必需的核心概念；
- 结尾给出适用边界：这个做法适合谁、什么情况下不值得用、下一步可以怎么扩展。
""",
    "product": """本篇属于「AI 产品」线路：不是发布快讯，而是一篇产品分析，
读者读完应该能判断这个产品为谁而做、取舍在哪、值不值得用。
本段与下文“公众号文章标准”中的结构要求冲突时，以本段为准。
- 全文围绕一个产品的一种定位展开：它替谁解决什么具体任务、核心交互或工作流是什么；
- 必须写清关键设计取舍：为什么这样做、放弃了什么、这些取舍如何影响实际使用；
- 必须和至少一个替代方案对比（同类产品、通用大模型手工做法或用户原来的工作流），
  说清差异具体发生在哪个环节；
- 写清价格与获取门槛（免费额度、订阅档位、是否需要 API key、地区限制），
  证据没覆盖就直说“官方页面未给出”，不得编造；
- 引入真实用户反馈或已知局限，口碑分化时两边都写，不吹不黑；
- 结尾给出适用边界：什么人适合现在用、什么情况不值得、什么信号值得继续观察。
""",
}


def _sanitize_title_candidates(raw: object, strict: bool = True) -> list[dict]:
    if not isinstance(raw, list):
        raise ValueError("title_candidates 必须是列表")
    candidates, seen = [], set()
    for item in raw:
        if not isinstance(item, Mapping):
            continue
        title = clean_plain_text(item.get("title"), 64)
        angle = clean_plain_text(item.get("angle"), 120)
        try:
            score = max(0, min(int(item.get("score", 0)), 100))
        except (TypeError, ValueError):
            score = 0
        if title and title not in seen:
            candidates.append({"title": title, "angle": angle, "score": score})
            seen.add(title)
    minimum = 3 if strict else 1
    if not minimum <= len(candidates) <= 5:
        raise ValueError(f"标题候选必须是 {minimum}-5 个")
    best = max(candidates, key=lambda item: item["score"])
    if strict and not _has_attention_hook(best["title"]):
        suffix = _ATTENTION_HOOK_SUFFIXES[
            zlib.crc32(best["title"].encode("utf-8")) % len(_ATTENTION_HOOK_SUFFIXES)
        ]
        best["title"] = clean_plain_text(f"{best['title']}{suffix}", 64)
    return candidates


def _has_attention_hook(title: str) -> bool:
    return any(marker in title for marker in _ATTENTION_TITLE_MARKERS)


def _remove_ai_taste(value: object, limit: int) -> str:
    """Deterministically remove known model-like filler after normal sanitization."""
    text = clean_plain_text(value, limit)
    for phrase in AI_TASTE_PHRASES:
        text = text.replace(phrase, "")
    text = re.sub(r"^[，,。；;：:\s]+|[，,；;：:]\s*[。！？!?]", "", text).strip()
    return text[:limit]


def _sanitize_article(raw: object, strict: bool = True) -> dict:
    if not isinstance(raw, Mapping):
        raise ValueError("文章不是对象")
    candidates = _sanitize_title_candidates(raw.get("title_candidates"), strict=strict)
    selected = clean_plain_text(raw.get("selected_title"), 64)
    best_title = max(candidates, key=lambda item: item["score"])["title"]
    if selected not in {item["title"] for item in candidates} or selected != best_title:
        selected = best_title

    sections = []
    raw_sections = raw.get("sections")
    if not isinstance(raw_sections, list):
        raise ValueError("sections 必须是列表")
    for section in raw_sections:
        if not isinstance(section, Mapping):
            continue
        heading = _remove_ai_taste(section.get("heading"), 80)
        paragraphs = []
        for paragraph in section.get("paragraphs", []):
            if isinstance(paragraph, Mapping):
                paragraph = paragraph.get("text")
            text = _remove_ai_taste(paragraph, 1_000)
            if text:
                paragraphs.append(text)
        if heading and paragraphs:
            sections.append({"heading": heading, "paragraphs": paragraphs})
    # 短平快（默认 1200 字）下 2 个小节就够；不强制 4 节把合格短文拒之门外。
    minimum_sections = 2 if strict else 1
    if not minimum_sections <= len(sections) <= 8:
        raise ValueError(f"有效章节必须是 {minimum_sections}-8 个")
    abstract = _remove_ai_taste(raw.get("abstract"), 220)
    lead = _remove_ai_taste(raw.get("lead"), 600)
    conclusion = _remove_ai_taste(raw.get("conclusion"), 600)
    if not abstract or not lead or not conclusion:
        raise ValueError("摘要、开头或结尾为空")
    return {
        "title_candidates": candidates,
        "selected_title": selected,
        "abstract": abstract,
        "lead": lead,
        "sections": sections,
        "conclusion": conclusion,
    }


def write_article(
    topic: dict,
    target_chars: int = 1_200,
    model: str | None = None,
    edition: str = "news",
) -> dict:
    payload = {
        "topic": {key: topic.get(key) for key in ("working_title", "angle", "reason")},
        "sources": [
            {
                key: source.get(key)
                for key in (
                    "id",
                    "title",
                    "source",
                    "category",
                    "url",
                    "published_at",
                    "excerpt",
                    "retrieved",
                )
            }
            for source in topic.get("evidence", [])
        ],
    }
    raw = request_json(
        SYSTEM_PROMPT,
        WRITE_PROMPT.format(
            target_chars=target_chars,
            payload=json.dumps(payload, ensure_ascii=False),
            edition_angle=_EDITION_ANGLE.get(edition, ""),
        ),
        model=model,
        temperature=0.6,
        max_output_tokens=max(4_000, min(7_000, target_chars * 3)),
    )
    return _sanitize_article(raw)


def article_metrics(article: dict, target_chars: int = 1_200) -> dict:
    paragraphs = [
        paragraph
        for section in article.get("sections", [])
        for paragraph in section.get("paragraphs", [])
    ]
    body_parts = [article.get("lead", "")]
    body_parts += [str(paragraph) for paragraph in paragraphs]
    body_parts.append(article.get("conclusion", ""))
    body = "".join(body_parts)
    chinese = len(re.findall(r"[\u4e00-\u9fff]", body))
    latin = len(re.findall(r"[A-Za-z]", body))
    chinese_ratio = chinese / max(chinese + latin, 1)
    title = article.get("selected_title", "")
    title_length = len(re.sub(r"\s+", "", title))
    title_chinese = len(re.findall(r"[\u4e00-\u9fff]", title))
    title_latin = len(re.findall(r"[A-Za-z]", title))
    title_chinese_ratio = title_chinese / max(title_chinese + title_latin, 1)
    ai_phrases = [phrase for phrase in AI_TASTE_PHRASES if phrase in body]
    english_glosses = [
        match.group(0)
        for match in _ENGLISH_GLOSS_RE.finditer(body)
        if match.group(1).strip().casefold() not in _ALLOWED_TECH_GLOSSES
    ]
    char_count = len(re.sub(r"\s+", "", body))
    headings = [section.get("heading", "").strip() for section in article.get("sections", [])]
    unique_headings = len(headings) == len(set(headings))
    title_scores = [
        item.get("score", 0)
        for item in article.get("title_candidates", [])
        if isinstance(item.get("score"), int)
    ]
    best_title_score = max(title_scores, default=0)
    selected_title_score = next(
        (
            item.get("score", 0)
            for item in article.get("title_candidates", [])
            if item.get("title") == title and isinstance(item.get("score"), int)
        ),
        0,
    )
    abstract_count = len(re.sub(r"\s+", "", article.get("abstract", "")))
    checks = {
        "length": int(target_chars * 0.65) <= char_count <= int(target_chars * 1.6),
        "chinese_first": chinese_ratio >= 0.72,
        "chinese_headline": title_chinese_ratio >= 0.55,
        "abstract": 60 <= abstract_count <= 180,
        "human_style": not ai_phrases,
        "no_unnecessary_english_gloss": not english_glosses,
        "structure": 2 <= len(article.get("sections", [])) <= 8,
        "clear_structure": unique_headings,
        "headline_ab": len(article.get("title_candidates", [])) >= 3,
        "headline_quality": (
            selected_title_score == best_title_score >= MIN_HEADLINE_SCORE
            and 8 <= title_length <= 40
            and _has_attention_hook(title)
        ),
    }
    return {
        "char_count": char_count,
        "chinese_ratio": round(chinese_ratio, 3),
        "title_chinese_ratio": round(title_chinese_ratio, 3),
        "headline_score": selected_title_score,
        "ai_phrases": ai_phrases,
        "unnecessary_english_glosses": english_glosses,
        "checks": checks,
        "quality_passed": all(checks.values()),
    }


def fallback_article(topic: dict, error: str = "") -> dict:
    evidence = topic.get("evidence", [])
    paragraphs = []
    for source in evidence:
        summary = clean_plain_text(source.get("excerpt"), 500)
        if summary:
            paragraphs.append(summary)
    if not paragraphs:
        paragraphs = ["当前证据不足，等待人工补充调研后再发布。"]
    title = clean_plain_text(topic.get("working_title"), 64) or "待审核选题"
    article = _sanitize_article(
        {
            "title_candidates": [{"title": title, "angle": "兜底标题", "score": 0}],
            "selected_title": title,
            "abstract": "自动写作未完成，以下内容仅作为选题和资料预览，不应直接发布。",
            "lead": clean_plain_text(topic.get("reason"), 500) or "这是一个待进一步调研的话题。",
            "sections": [{"heading": "现有资料", "paragraphs": paragraphs}],
            "conclusion": "请补充事实核验、结构编辑和人工审核后再发布。",
        },
        strict=False,
    )
    return {
        "topic": topic,
        "article": article,
        "generation_error": clean_plain_text(error, 300) or "未完成大模型调研与终审",
        "metrics": article_metrics(article),
        "delivery_ready": False,
    }


def produce_article(
    topic: dict,
    target_chars: int = 1_200,
    model: str | None = None,
    dry_run: bool = False,
    edition: str = "news",
) -> dict:
    if dry_run:
        return fallback_article(topic, "dry-run 不调用大模型")
    try:
        article = write_article(topic, target_chars=target_chars, model=model, edition=edition)
        return {
            "topic": topic,
            "article": article,
            "metrics": article_metrics(article, target_chars=target_chars),
            "delivery_ready": True,
        }
    except Exception as err:  # noqa: BLE001 - model boundary is converted to a concise pipeline failure
        raise ArticleGenerationError(clean_plain_text(str(err), 300) or type(err).__name__) from None
