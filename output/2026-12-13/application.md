# OpenAI 让 Codex 自己干活，但 token 可能先扛不住：影响有多大？

> **导读**｜OpenAI 为 Codex 的 GPT\-6\.3 Astra 加了 Persistent Mode：打开后，你描述目标，它就能连续处理多阶段任务，不必每步都发提示词。代价是 token 可能明显增加。本文按官方文档拆成可复现步骤，并给出验收标准。

---

你让 AI 改一个 JavaScript 项目，它改完一个文件就停下来等你；你再发一句，它再动一下。OpenAI 在 Codex 里给 GPT\-6\.3 Astra 加了 Persistent Mode，目标就是把这串“发一句、动一下”变成一次描述、连续推进。它默认关闭，打开后模型选择器会多一个 ∞ 图标；但官方也提醒，有些任务会明显更费 token。

## 先准备什么

这不是网页版随手试一下的功能。按 OpenAI 文档，入口在 ChatGPT 桌面应用的设置里；你需要能选到 GPT\-6\.3 Astra 和 Codex 的账号。Persistent Mode 默认关闭。

任务侧，准备一个多阶段、结果可检查的项目。文档给的典型例子是把 React Native 应用拆成 Android 的 Kotlin 和 iOS 的 Swift 两个原生应用；更贴近日常开发的例子，是把一个 JavaScript 代码库迁到 TypeScript。本文用后者做演示，因为它有明确验收条件：原有行为不变、strict mode 下编译且不出现显式 any、完整测试套件通过。

成本要先说清：OpenAI 明确提醒，有些任务会消耗显著更多 token，可能更早碰到用量上限。具体价格和额度取决于你的套餐，公开信息没有给出统一数字。你还要接受常规权限和审批仍然生效。

## 第一步：在桌面应用里打开 Persistent Mode

打开 ChatGPT 桌面应用，进入 Settings &gt; General，把 Persistent Mode 打开。成功标志是模型选择器里出现一个无限符号 ∞。

在聊天里选 GPT\-6\.3 Astra，点击 reasoning slider 旁边的 ∞ 图标，然后描述你想要的结果。选择器会显示“Persistent”，并且模式激活期间 reasoning effort 保持固定。看到这两个变化，才算真正进入持久模式。

如果找不到 ∞，先确认你用的是桌面应用、模型是 GPT\-6\.3 Astra；文档没有给出更多排错路径，需要自行尝试。

## 第二步：把“做什么”写成“验收什么”

文档建议描述结果，而不是一步步指挥。提示词要写清约束：用哪些工具、边界在哪、什么必须保持兼容、避免哪些做法；再给测试、指标或其他验收标准，让 Codex 自己检查进度。

文档里的示例可以直接改成你的项目：Migrate this codebase from JavaScript to TypeScript\. Preserve existing behavior, compile in strict mode without explicit any types, and make the full test suite pass\. 这句话里，迁移是结果，保持行为、strict mode、不出现显式 any 是约束，测试全过是验收。

如果你还没想清目标，先用 /plan。ChatGPT 会提问、澄清约束，并起草一个带可衡量成功标准的目标；然后再用 /goal 开始。文档说，在支持持久模式的模型上，/persistent 和 /goal 都会激活 Persistent Mode，不需要单独管理一个 goal。目标不清楚时不要硬开，否则它可能朝错方向连续跑。

## 第三步：运行中怎么插手，什么算成功

启动后，Codex 会朝目标连续迭代；发现可改进处就继续改，而不是每一步等你发话。你可以中途插话。文档的例子是：它在修 bug 时，你问“这个 bug 是什么原因”，它可以解释发现，然后继续修，不需要你再发一次“继续”。

等待输入时，它会进入“Resting”状态。OpenAI 说这个状态不消耗模型 token；只有它检查变化或采取行动时才恢复消耗。看到 Resting 不代表任务失败，代表它在等下一轮检查或反馈。

验收就看你在提示词里写的标准。以迁移任务为例：按项目现有方式跑完整测试套件，确认全过；检查编译在 strict mode 下通过，且没有显式 any；再抽查关键行为是否保持。具体测试命令取决于项目，官方文档没有给出统一命令，需要你按仓库现有方式执行。

另一个可观察结果是耗时和 token。文档给了一个对比：同一个“用动画演示 Navier\-Stokes 方程证明”的请求，Persistent Mode 跑了约 25 分钟，Ultra Mode 约 7 分钟。这不是说越久越好，而是说明它会把时间花在迭代上；你要用验收标准判断这些时间是否值得。

## 适合谁，什么时候别用

适合：任务分多阶段、目标能用测试或指标验收、你愿意让它跑一段时间并中途纠偏。比如应用迁移、3D 场景调整、需要根据评论反复修改的页面。文档还提到，在 ChatGPT Space 里审阅页面时，Codex 可以检查新评论、编辑、在讨论串里回复，然后等下一轮反馈，不需要你再发提示。

不适合：目标还模糊、只是一次性小改、预算或额度很紧。Persistent Mode 默认关闭是有原因的：它可能显著多耗 token，让你更早撞上限。我的判断是，把它当成“带验收标准的连续施工队”，而不是“更聪明的自动补全”；没有验收标准，连续跑只会放大返工。

想扩展，可以先把一个多阶段任务拆出可测的成功标准，再用 /plan 把目标写清，最后用 /goal 或 /persistent 启动。官方文档没有覆盖所有模型和所有入口的细节，遇到不可用时，按文档说法，/goal 会在桌面应用、Codex CLI 或 IDE 扩展里启动 Goal Mode；这时 goal 既是开场提示，也是完成标准。

---

Persistent Mode 真正改变的不是模型会不会写代码，而是你要不要每一步都当监工。把目标、约束和验收写清楚，再决定要不要让它连续跑；这比单纯追一个 ∞ 图标更有用。

<!-- ai-daily-sources:
  https://the-decoder.com/openai-details-codexs-persistent-mode-for-keeping-gpt-6-3-astra-working-without-repeated-prompts/
-->
