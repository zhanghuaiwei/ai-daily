# ai-daily：每日四篇 AI 热门话题

[![CI](https://github.com/zhanghuaiwei/ai-daily/actions/workflows/ci.yml/badge.svg)](https://github.com/zhanghuaiwei/ai-daily/actions/workflows/ci.yml)

`ai-daily` 每天从多个 AI 信息源中生成四篇互不重复的中文公众号文章，推送到个人微信：「AI 资讯」两篇（当天最热的具体 AI 事件）、「AI 应用实践」一篇（Agent、大模型的可复现做法）、「AI 产品分析」一篇（产品设计取舍、竞品对比与值不值得用）。每篇都经过多源调研、中文写作、去 AI 味和公众号 Markdown 排版，提交到 GitHub 后经 Server酱 推送。

## 固定规则

- 每天三条线路共四篇：资讯线产物是 `output/YYYY-MM-DD/article.md` 与 `article-2.md`，应用实践线是 `application.md`，产品分析线是 `product.md`。
- 同一天从旧版流程迁移或重跑时，会移除该日期的旧摘要、JSON、HTML 和 `article-XX` 目录；已生成的其他槽位文章保留。
- 同日多篇之间也做去重：当天已写文章的来源链接和标题都会排除，避免四篇撞题。
- 资讯线选题热度优先：优先选择 Hacker News、Reddit、GitHub Trending 等社区热点源或多个独立来源同时在报道的具体 AI 事件，必须能说清“一个对象、一个变化、一个读者问题”；热门事件与往日重复时，降级选择最新的未写 AI 事件。
- 应用实践线只写可验证、可实践的教程或具体实践方案：选题必须来自带上手细节（步骤、命令、提示词、配置、实测结果）的候选，文章回答“准备什么 → 怎么做 → 看到什么才算成功”；只有事件没有做法的描述性新闻（产品发布、融资、跑分报道）不选。
- 产品分析线只写有分析空间的具体产品：候选必须同时提供产品事实（发布、文档、定价）和使用材料（实测、对比、社区讨论），文章回答“替谁解决什么问题 → 关键取舍 → 和替代方案差在哪 → 值不值得用”；只有一句发布消息或融资、财报、人事新闻不选。
- 三条线共享同一个已用链接去重池（同一 URL 全仓库最多用一次），标题史按线路分开；同一天四个槽位不写同一话题。
- 拒绝 AI 行业趋势、智能体时代、大模型竞争、宏观影响、技术原理综述等大而空或纯理论话题；优先产品功能、模型更新、开源项目、论文实验、规则变化和真实事故。
- 去重覆盖仓库内全部往日 Markdown 和旧版文章记录，不因当天候选不足而复用旧来源。
- 标题直接写对象和具体变化，陈述句、问句都可以，程序不会自动拼接悬念后缀。
- 写作时从真实细节切入，写完清理套话、重复段落和模板栏目。禁止虚构亲测、采访和使用经历。
- 篇幅和标题评分等只记录诊断警告。改稿后仍命中指定宣传套话、助手自述或无依据的亲测表述时，该篇生成失败，其他文章照常推送。
- 仅保留 GitHub 和 Server酱微信两个出口；不生成 HTML、JSON、图片，也不发送邮件。
- 仅支持云端 OpenAI 兼容文字接口；拒绝 Ollama、localhost 和默认 Ollama 端口 `11434`。
- GitHub Actions 每天北京时间 05:50 自动执行（06:30、07:10 为备用触发；某个槽位当日文章已存在时该槽位自动跳过，不重复生成和推送）。四个槽位互相独立，一条失败不拖垮其他，但任一执行过的槽位失败会让工作流标红。

## 流程

```text
三条线路独立执行（资讯线 ×2 / 应用实践线 ×1 / 产品分析线 ×1，信息源不同）：
RSS 抓取
  → 全历史来源去重（三条线共享链接池，且排除当天已写来源）
  → 话题选择（资讯=热门事件，应用=可复现做法，产品=设计取舍与竞品对比）
  → 选题失败时按线路筛选未写过的最新候选
  → 最多 4 个来源交叉调研
  → 依据材料成稿，清理模板并按需改稿一次
  → 公众号 Markdown（article.md / article-2.md / application.md / product.md）
  → 同一次提交推上 GitHub
  → 各自推送到个人微信（应用线带「AI应用|」、产品线带「AI产品|」前缀）
```

来源正文和摘要全部为空、模型无法给出完整稿、终稿标题与历史重复时，对应槽位会失败，其他槽位独立执行。选题降级时，应用线筛选带教程或操作线索的候选，产品线要求同时有产品事实和使用材料。降级筛选基于标题和摘要，可能漏掉只在原文里提供细节的好文章。

## 快速开始

环境要求：Python 3.11+。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.lock
cp .env.example .env
```

先运行不调用文字模型的结构预演：

```bash
python -m src.pipeline --dry-run --window-hours 72                        # 资讯线
python -m src.pipeline --edition application --dry-run --window-hours 72  # 应用实践线
python -m src.pipeline --edition product --dry-run --window-hours 72      # 产品分析线
```

正式生成文章（资讯线每天两篇，用 `--slot` 指定第几篇；其余线各一篇）：

```bash
python -m src.pipeline --target-chars 2000                        # 资讯第 1 篇
python -m src.pipeline --slot 2 --target-chars 2000               # 资讯第 2 篇
python -m src.pipeline --edition application --target-chars 2000  # 应用实践
python -m src.pipeline --edition product --target-chars 2000      # 产品分析
```

本地推送已生成的 Markdown（当天四篇都推，应用线与产品线自动带标题前缀）：

```bash
python -m src.delivery --day-dir output/2026-08-27
# 只补发失败的两篇
python -m src.delivery --day-dir output/2026-08-27 --only article-2.md,product.md
```

## 配置

生成正式文章需要至少一个文字模型 Key，推送还需要微信配置。两个命令都读取本地 `.env`，以已有环境变量为准。预览稿会写入 `output-dryrun/`，推送命令会拒绝带预览标记的文件。

| 变量 | 作用 |
|---|---|
| `LLM_PROVIDER_ORDER` | 云端模型顺序，默认 GPT、DeepSeek、WorkBuddy、千问 |
| `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | GPT 或兼容云端接口 |
| `DEEPSEEK_*` | DeepSeek 云端故障转移 |
| `WORKBUDDY_*` | 腾讯云 TokenHub 云端故障转移 |
| `QWEN_*` | 千问最终兜底 |
| `WECHAT_SENDKEY` | Server酱 Turbo 微信推送 |

默认给单次长文模型请求 300 秒，并关闭 SDK 内部重复等待；供应商额度不足或未授权后会在本次运行中熔断。千问关闭长思考模式。通常只需一次成稿请求，发现明显文风问题时会带上原始材料和初稿再改一次。

本地配置写入 `.env`；GitHub 配置写入仓库 Actions Secrets。完整步骤见 [DEPLOY.md](./DEPLOY.md)。

## 写作和微信排版

从一个可以核实的细节开始，顺着读者接下来会问的问题往下写。资讯可以围绕两组容易混淆的数字展开，教程可以从一次失败的操作讲起，产品分析可以对照同一个任务用两种工具分别怎么做。

- Markdown 只保留一个一级标题，下面直接接首段。没有固定导读、分隔线和独立总结。
- 段落长短由内容决定。需要换场或方便回查步骤时才加小标题，全文可以没有小标题。过长的段落优先在中文句末拆开。
- 程序清理句首套话和通用栏目名，保留引语和具体内容。检测到连续套用相同句式、反复交代未披露事项等问题时，最多再改一稿。普通文风问题改稿失败时保留完整初稿。
- 微信标题和首段预览使用纯文本，正文不再重复标题。归档中的隐藏来源注释只用于历史去重，发送前会剥离。

## 选题口径

每篇文章只处理一件具体的事，优先采用“一个具体对象 + 一个明确动作/变化 + 一个实际影响”的结构。资讯线看“发生了什么”（社区热点源或多源交叉报道的事件）；应用实践线看“怎么做成一件事”——只选带步骤、命令、提示词或实测结果的教程与实践方案，交代必要条件、操作顺序、判断结果的方法和适用范围（来源见 `config/sources-application.yaml`）；产品分析线看“这个产品为什么这样设计、值不值得用”——只选同时有产品事实和使用材料的产品，结合使用反馈、价格和替代做法说明产品取舍（来源见 `config/sources-product.yaml`）。正文 CI 目标 2000 字左右，短平快，宁短勿水。文章不尝试概括整个行业或技术发展史，最多解释一个读者必须知道的核心概念，并用工作、上网、手机或日常生活中的场景说明它为什么值得关注。

## 历史去重

项目永久保留每日 Markdown，因为它们同时承担发布归档和去重索引。每次运行会读取：

- 资讯线 `output/*/article.md` 与 `article-2.md`、应用实践线 `output/*/application.md`、产品分析线 `output/*/product.md`（来源链接在文末隐藏注释里）；
- 过去使用过的编号文件（如 `application-2.md`）、旧版 `digest.md` 和 `article-*/article.md` 中的原文链接；
- 旧版 JSON 中的来源和标题，仅用于兼容已有历史。

链接去重池由三条线路共享：同一个 URL 在全仓库范围内最多使用一次；生成当天后续文章时，当天已写文章的来源也会排除。标题去重按线路分开（应用线可以在往日之后换角度写同一事件），但同一天四个槽位不会写同一话题。

如果一条线路的所有候选来源都已经出现过，该线路会停止。当日跨线标题优先进入选题提示词，程序还会分别对工作标题和最终标题做历史相似度检查。不同链接且标题差异较大的同一事件仍需要人工留意。

## 开发验证

```bash
python -m compileall -q src tests
ruff check src tests
python -m pytest
```

## 项目结构

```text
src/
├── settings.py      # 生成、推送命令共用的本地配置
├── safety.py        # 不可信数据清洗和 URL 校验（横切层）
├── editions.py      # 线路注册表：来源、槽位产物名、推送标题前缀
├── fetcher.py       # RSS 并发抓取、SSRF 防护
├── curator.py       # 热门选题、最新降级、多模型故障转移（按线路选提示词）
├── history.py       # 全历史链接和标题去重（链接池共享、标题史分线、同日多篇互相排除）
├── researcher.py    # 原文调研
├── writer.py        # 写作、去 AI 味、标题和诊断（按线路插内容角度）
├── renderer.py      # 单篇 Markdown 排版
├── delivery.py      # Server酱微信推送（当天全部槽位文章）
└── pipeline.py      # 每日槽位入口（--edition news|application|product --slot 1|2）
```

信息源分三份：资讯线 `config/sources.yaml`，应用实践线 `config/sources-application.yaml`，产品分析线 `config/sources-product.yaml`。实现细节分析见 [ANALYSIS.md](./ANALYSIS.md)。

## 安全说明

- `.env` 和所有真实密钥不得提交。
- 微信推送正文会经过 Server酱第三方服务。
- RSS、网页正文和模型输出都按不可信数据处理。
- 调研抓取的不可信 URL 会拒绝内网、回环和保留地址（含重定向跳转）。
- 自动生成内容仍应在公开发布前进行人工事实核验。

MIT License。
