# 100 个网页任务，1\.98 美元和 26\.71 美元的区别

100 个网页任务跑完，Stagehand 这套工具的总账单是 1\.98 美元。同样 100 个任务，换成 Playwright MCP，账单 26\.71 美元，通过率还从 90% 降到 78%。

这是 LangChain 的 Sydney Runkle 在博客里贴出的对比。先分清两个数：1\.98 和 26\.71 是 100 个任务加起来的成本，17\.4 秒是 Stagehand 的单任务中位耗时，不是总时长。

他们做的事不复杂：给 LangSmith Managed Agents 里的深度 Agent 配一个浏览器，让它能操作那些没有公开 API 的网站。

做法是先比七个工具集，模型和任务固定，只换工具。七个工具集的通过率都落在 78% 到 90% 之间，差距不算大，但成本和速度拉得很开。

Playwright MCP 的成本约为 Stagehand 的 13 倍，单任务耗时是后者的三倍。

差在哪？材料给了两个数。在 Playwright MCP 上，一个 WebVoyager 任务平均要 26 个模型回合；通过 Browserbase 托管 MCP 服务导航一次，返回内容的中位数约 17,000 字符。

回合多、页面内容长，上下文就被撑大，每一步都要为这些内容付钱。Stagehand 的设计正好针对这两点：code mode 让 Agent 写一段代码，一次调用里跑完多个浏览器步骤；snapshot 只把页面的无障碍树和带 ID 的交互元素压成紧凑文本，不把整页内容塞进去。

Stagehand 给 Agent 的工具只有三个。snapshot 读页面，给可交互元素标上 ID；run 执行动作，可以是一批 click、fill，也可以是使用 Playwright 风格 page 对象的 JavaScript；screenshot 截取渲染后的页面。

材料里 Browserbase 的说法是，Playwright 是为测试造的，Stagehand 是为 Agent 造的。

想照着复现这套对比，材料里能确认的入口有这些。Stagehand 在 GitHub 上，来自 Browserbase；托管浏览器用 Browserbase，它负责 CAPTCHA、机器人拦截和规模化跑多个浏览器；实验记录和 trace 在 LangSmith，Managed Agents 新用户到 12 月 31 日可以免费构建。

三个测试集是 WebVoyager 的 100 个日常任务、Browserbase 的 HardBench 102 个较难任务、微软的 WebTailBench 150 个长尾任务。

WebVoyager 用 Claude Sonnet 5\.5 跑，HardBench 大多用 Claude Opus 5\.5。

操作顺序上，材料讲的是迭代循环：先在 benchmark 上跑 Agent，到 LangSmith 里读 trace，看哪一步多花了回合或 token，改工具，再跑 evals 确认改动有用。

每次运行都是一个 LangSmith experiment，可以并排比较不同配置，也能从任意一个数字点进背后的 trace。

所有 harness 都要求返回结构化 JSON，免得“该给表格却回了一行字”这种格式问题被算到浏览能力头上。这个选项后来也被他们上游给了 Browserbase 的 evals。

这里要说清楚：博客没有给安装命令、API key 配置、harness 代码或 eval 的具体设置。能复现的是方法和判断标准，不是一条可以粘贴执行的命令。门槛也在 eval 基建：没有 trace 和可重复的评分，你只能看到总账单，看不出钱花在哪个回合。

难任务上的结果也支持这个判断。HardBench 的 38 个核心任务，Deep Agents 用 Stagehand 的 code\-writing run 工具过了 30 个，用 Browserbase 的命令式 browse CLI 过了 21 个，后者每个任务的成本是前者的三倍。

同一个模型、同一批任务，差别来自工具怎么让 Agent 调用浏览器。

那组 1\.98 和 26\.71 的数字，说明的是工具设计还有很大的改进空间，前提是你有办法看见 Agent 每一步在干什么。材料里 DataDome 的数据说，九月 agentic browser 请求涨了 4\.7 倍；请求越多，这种按回合和字符计价的差距就越不是小数。

<!-- ai-daily-sources:
  https://www.langchain.com/blog/how-we-optimized-browser-use-for-deep-agents
-->
