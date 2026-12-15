# GitHub 自动生成与微信推送

项目每天按北京时间生成四篇 Markdown，由 GitHub Actions 提交后通过 Server酱推送到个人微信。各篇独立生成和投递。

| 线路 | 当日文件 | 微信标题前缀 |
|---|---|---|
| 资讯 | `article.md`、`article-2.md` | 无 |
| 应用实践 | `application.md` | `AI应用\|` |
| 产品分析 | `product.md` | `AI产品\|` |

## 1. 配置 Actions Secrets

仓库进入 **Settings → Secrets and variables → Actions**。

至少配置一个云端文字模型 Key：

- `LLM_API_KEY`，可选 `LLM_BASE_URL`、`LLM_MODEL`、`LLM_REASONING_EFFORT`；
- 或 `DEEPSEEK_API_KEY`；
- 或 `WORKBUDDY_API_KEY`；
- 或 `QWEN_API_KEY`。

再配置：

- `WECHAT_SENDKEY`：Server酱 Turbo SendKey。

可在 Actions Variables 中配置 `LLM_PROVIDER_ORDER`。项目只接受云端 OpenAI 兼容接口，不支持 Ollama、本机地址或端口 `11434`。

## 2. 手动验证

1. 打开 **Actions → AI Daily Markdown**。
2. 选择 **Run workflow**。
3. 查看两个资讯步骤、应用步骤和产品步骤的结果。当天已有非空文件的步骤会跳过。
4. 在 `output/<北京时间日期>/` 里检查文章。标题下直接接正文，文末隐藏注释保存来源。
5. 对照微信检查本次新生成的文章，预览应显示首段。出现部分投递失败时看日志里的文件名，按下文单独补发。

手动运行正式工作流会提交文件并发送微信。仅验证结构时，请使用第 6 节的本地预演。

## 3. 定时规则

每日 05:50 首次运行，06:30 和 07:10 备用，均为北京时间。每次运行以开始检查时的日期为准。备用触发只补生成缺失或空文件的文章，不能用来补发已经归档的文章。

## 4. 重试微信

若文件已提交但微信未收到，打开 **Actions → Retry Existing WeChat Delivery → Run workflow**。

- `edition_date` 填北京时间日期，如 `2026-12-15`。
- `only` 填失败文件名，多个用英文逗号隔开，如 `article-2.md,product.md`。**留空会重发该日现行四个文件中已存在的全部文章**，包括之前成功的文章。

补发不会重新生成文章。命令行会在尝试完指定文章后报告错误。若请求超时，先核对微信，避免重复发送已收到的文章。

本地也可以在项目根目录的 `.env` 配置 `WECHAT_SENDKEY` 后运行下列命令，仅补发指定的一篇。

```bash
python -m src.delivery --day-dir output/2026-12-15 --only article-2.md
```

## 5. 常见失败

| 现象 | 处理 |
|---|---|
| 未配置文字模型 Key | 至少配置一个云端供应商 Key |
| 本地/Ollama 地址被拒绝 | 改用供应商 HTTPS 云端兼容接口 |
| 所有候选都曾使用 | 该线路停止并让工作流标红；扩大 `--window-hours` 或增加新信息源，不会强行重复 |
| 部分生成失败 | 其他成功文章照常提交并推送。检查日志后手动运行主工作流，只补生成缺失或空文件的文章 |
| 篇幅或标题分数不理想 | 记录警告，完整稿件继续投递 |
| 来源正文和摘要均为空、模型返回残稿或改稿后仍有指定套话或虚构亲测 | 该篇生成失败，检查来源、模型和日志后重新生成 |
| `WECHAT_SENDKEY` 无效 | 在 Server酱重新生成并更新 Secret |
| 当日 Markdown 不存在 | 先修复生成步骤，再执行微信重试 |

## 6. 本地测试

```bash
python -m compileall -q src tests
ruff check src tests
python -m pytest
python -m src.pipeline --dry-run --window-hours 72
python -m src.pipeline --slot 2 --dry-run --window-hours 72
python -m src.pipeline --edition application --dry-run --window-hours 72
python -m src.pipeline --edition product --dry-run --window-hours 72
```
