# Agent 昨天还好好的，今天突然不灵了：Polly 怎么定位转折点

> **导读**｜LangChain 在 LangSmith 里上线 beta 版 Polly，用自然语言帮开发者读 trace、查多轮对话、改提示词。本文按公开信息还原一条可复现路径：先接 tracing，再在 Trace/Thread 视图提问，最后改 prompt 并重跑验证。

---

Agent 跑了几百步后出错，最难的往往不是修，而是不知道哪一步坏了。LangChain 在 LangSmith 里放了 beta 版 Polly，一个专门读 Agent 执行记录的 AI 助手。它不替你写业务，但能把你从几百行 trace 里捞出来——前提是 tracing 已经接好。

## Polly 不是另一个 Agent，它是读 Agent 的助手

LangChain 团队在 LangSmith 里上线了 Polly，定位是“AI agent engineer”：帮开发者调试、分析、改进 Agent。页面注明，截至 2026 年 12 月，Polly 已并入 LangSmith Engine；目前仍是 beta。

它解决的是一个很具体的问题：Agent 的系统提示词动辄几百上千行，一次执行能跑几百步，还会跨几小时甚至几天的多轮对话。出错时，人很难从海量记录里判断是哪条指令、哪次工具调用或哪一轮对话导致。

这里只需要理解一个概念：LangSmith 把 Agent 的行为记成三层——run 是单步，比如一次 LLM 调用或工具执行；trace 是一次完整执行，由多个 run 组成；thread 是一整段对话，包含多个 trace。Polly 的“眼睛”就是这套 tracing 记录。没接 tracing，它看不到东西。

## 动手前：账号、数据和成本先确认

你需要一个 LangSmith 账号，以及一个已经或能够接入 LangSmith tracing 的 Agent。Polly 内嵌在 LangSmith 里，不是独立应用；入口在 LangSmith 的 Trace view 和 Thread view 中。具体菜单名称和点击路径，官方文章没有逐步展开，需要按实际界面找。

成本方面，页面横幅提到新用户可在 12/31 前免费构建 Managed Agents；但 Polly 本身是否单独收费、beta 结束后如何计价，公开信息没有说明。企业如果在意数据权限，也应先自行确认 trace 的可见范围，文章没有给出相关策略。

如果 Agent 还没有 tracing，先按 LangSmith 的 tracing 设置指南接入。官方说“几分钟”可以完成，但没有在文中给出具体 SDK 代码或配置命令，这一步需要照官方指南自行操作。

## 第一步：先让一次 Agent 执行变成可读的 trace

先跑一个你最近真实遇到问题的 Agent 任务，比如“查资料后调用工具下单”或“多轮修改一份文案”。不要只跑一次简单问答；Polly 的价值在长执行和多轮对话里。

跑完后回到 LangSmith，确认能看到这次执行对应的 trace，并且 trace 里包含多个 run：至少有一次 LLM 调用，最好还有工具执行。看到这些记录，才算 tracing 接成功。

如果只看到一条孤零零的调用，或者完全没有记录，先别急着找 Polly；公开信息没有给出排错清单，需要回到 tracing 指南检查接入。

## 第二步：在 Trace view 里问对问题

打开出问题的 trace，在 Trace view 里找 Polly。官方没有给出输入框的具体位置和按钮文案，需要按界面提示进入。

可以直接用官方给出的英文问题，避免自己临时编提示词：Did the agent do anything that could be more efficient? Did the agent make any mistakes? Why did the agent choose this approach instead of that one? Where exactly did things go wrong? 这些问题分别对应效率、错误、决策原因和出错位置。

判断成功的标准不是“Polly 回了话”，而是它能把问题落到具体步骤：哪一次工具调用多余、哪一步判断错了、哪段提示词可能造成影响。如果回答仍然泛泛，公开信息没有给出更多追问模板，需要自行尝试缩小问题范围。

## 第三步：用 Thread view 查“之前还好，后来突然坏了”

多轮 Agent 最常见的一种故障是：前面几轮正常，后面突然跑偏。单看一条 trace 很难发现，Thread view 会把整段对话里的多个 trace 放在一起。

在 Thread view 里让 Polly 做四件事：总结多次交互发生了什么；找出 Agent 行为随时间变化的模式；解释它在两轮之间为什么换了做法；指出它从哪一刻开始丢失重要上下文。

成功标志是它能指出转折点：是哪一轮之后开始偏离、当时丢了哪类信息。官方说 Polly 能定位“agent was working fine, and then suddenly it wasn't”的位置，这也是它比人工翻记录更省事的地方。

## 第四步：让 Polly 改 prompt，再跑一次验证

确认问题后，在 Polly 里用自然语言描述你想要的行为，让它更新系统提示词。官方说它还能帮忙定义结构化输出 schema、配置工具定义、补充或修改 few\-shot 例子，以及在保留关键指令的前提下压缩 prompt 长度。

这里要留一个心眼：Polly 会改 prompt，但公开信息没有说它会自动帮你做回归测试。改完后要重新跑同一类任务，生成新的 trace，再检查同类错误是否消失、有没有引入新问题。

成功标准可以定得很具体：新 trace 里原来那类错误不再出现；如果还在，至少 Polly 能指出剩余问题在哪一步。官方说未来会教 Polly 分析实验、优化 prompt，这意味着当前版本还不是完整的自动评测闭环。

## 适合谁，不适合谁

适合已经在用 LangSmith、Agent 执行链较长、团队里有人能判断业务对错的团队。Polly 省掉的是翻几百步 trace 的时间，不是替你做产品决策。官方也明确说，Agent 不擅长替代有判断力的工程决策。

如果只是单次 LLM 调用、没有多轮对话、也没有接 tracing，Polly 能帮上的忙很有限；先接 tracing 的成本可能比问题本身还高。Polly 仍是 beta，能力集中在调试 trace、分析对话和改 prompt，别把它当成全自动修 Bug 工具。

下一步可以怎么扩展：把“出问题—问 Polly—改 prompt—重跑”固化成团队例行流程；等官方开放实验分析和 prompt 优化后，再考虑接入自动评测。现在最值得做的是先把 tracing 数据养好，否则再聪明的助手也只能猜。

---

Polly 的出现说明一件事：Agent 工程的门槛正在从“会不会写 prompt”转向“能不能读懂执行记录”。如果你手上正好有一个跑了几百步才出错的 Agent，今天就能做的不是等更强模型，而是把 tracing 接上，挑一条坏掉的 trace，问它第一个问题：到底哪一步开始不对。

<!-- ai-daily-sources:
  https://www.langchain.com/blog/introducing-polly-your-ai-agent-engineer
-->
