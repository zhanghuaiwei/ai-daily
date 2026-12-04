# 手把手：用 Claude Code \+ Expo 在浏览器里跑 iOS/Android 模拟器

> **导读**｜freeCodeCamp 发布免费教程，教你用 Claude Code 作为 AI 编码助手，结合 Expo 云模拟器和并行 Agent 工作流，从零构建一个跨平台旅行规划 App。只需一个 Claude Code 环境和 Expo 账号，无需本地安装模拟器，即可在浏览器中实时查看 iOS 和 Android 双端运行效果。本文提炼核心步骤与成功标准。

---

你有一个 App 想法，但一想到要配置 iOS 和 Android 两套开发环境就头疼？现在，你只需要一个 Claude Code 环境和一个 Expo 账号，就能在浏览器里同时看到 App 在两个平台的运行效果，而且整个过程由 AI 辅助完成。freeCodeCamp 最近发布了一门 41 分钟的免费教程，手把手教你用 Claude Code 作为编码 Agent，结合 Expo 的云模拟器和并行 AI Agent 工作流，从零构建一个跨平台旅行规划 App「Pocket Trip」。本文为你拆解这套流程的核心步骤和成功标准，让你看完就能动手复现。

## 你需要准备什么

开始之前，请确保你拥有以下三项前置条件：

1\. 一个 Claude Code 环境（需要 Anthropic 账号并安装 Claude Code 命令行工具）。

2\. 一个 Expo 账号（免费注册即可），用于使用 Expo 的云模拟器服务（EAS）。

3\. 一个 GitHub 仓库（用于后续并行测试工作流）。

成本方面：Claude Code 按 API 调用量计费，Expo 免费层提供有限的云模拟器时长，并行 Agent 工作流会消耗更多资源。具体费用请参考各自官方定价。

所有操作都在浏览器和终端中完成，不需要本地安装 Xcode 或 Android Studio。

## 第一步：规划与项目初始化

打开 Claude Code，用自然语言描述你的 App 需求。教程中以旅行规划 App 为例：用户能创建旅行、添加活动。让 Claude Code 生成一份开发计划，包括功能列表、数据模型和页面结构。

然后，使用 Expo CLI 创建一个新的 React Native 项目。具体命令教程中未给出，但标准做法是运行 \`npx create\-expo\-app PocketTrip\`。接着，安装 Expo 为 AI Agent 提供的 Skills 包——这一步让 Claude Code 能直接操控 Expo 的云模拟器。

成功标志：项目创建成功，能在本地终端看到项目文件夹结构，并且 Claude Code 可以识别 Expo 的 Skills。

## 第二步：启动云模拟器

安装 EAS CLI（Expo Application Services 命令行工具），然后使用 \`eas simulator:start\` 命令启动一个 iOS 或 Android 模拟器会话。这个模拟器运行在 Expo 的云端基础设施上，你会在浏览器中看到一个可交互的模拟器窗口。

关键点：不需要本地模拟器，Windows 和 macOS 用户都能通过浏览器访问。模拟器启动后，Claude Code 可以通过 EAS Simulator Skill 向模拟器发送操作指令（如点击、输入、截图）。

成功标志：浏览器中显示一个模拟器界面，并且你能看到 App 的默认启动画面。修改代码后，模拟器会自动热更新，UI 变化实时反映在浏览器中。

## 第三步：编写代码与自动化测试

让 Claude Code 根据之前的计划开始编写代码。你可以通过对话描述功能需求，Claude Code 会自动生成 React Native 组件、导航和状态管理代码。

教程中演示了一个自动化测试场景：让 Claude Code 使用 EAS Simulator Skill 打开 App，创建一个旅行，添加一个活动，然后截图并报告结果。这一步验证了 AI 不仅能写代码，还能自动运行并检查 App 行为是否符合预期。

成功标志：Claude Code 成功在模拟器中完成一系列操作，并返回截图和测试报告。你可以在浏览器中看到 App 的完整交互流程。

## 第四步：并行 Agent 测试（QA Swarm）

这是教程的亮点：同时运行多个 AI Agent，每个 Agent 拥有自己的云模拟器和独立的测试任务。例如，一个 Agent 测试创建旅行功能，另一个测试添加活动功能，它们可以并行执行。

配置方法：将你的 GitHub 仓库连接到 Expo，然后在 Claude Code 中设置环境变量——包括 Expo access token 和 Claude Code OAuth token。教程中未给出具体的 YAML 或配置文件内容，你需要参考 Expo 官方文档关于 QA Swarm 工作流的说明。

成功标志：多个模拟器窗口同时出现在浏览器中，每个 Agent 独立运行测试，最终汇总一份测试报告，显示哪些功能通过、哪些失败。

## 第五步：生成上线材料

当 App 功能开发完毕，Claude Code 还可以帮助你生成着陆页、隐私政策和服务条款。这些内容可以直接用于 App 的发布准备。教程中演示了如何让 Claude Code 根据 App 功能描述自动撰写这些文档。

成功标志：获得一份完整的 landing page HTML 文件、隐私政策文本和服务条款文本，可以直接复制到你的网站上。

---

这套工作流最适合两类人：一是想快速验证 App 想法的独立开发者，不需要在本地搭建复杂环境；二是希望用 AI 自动化测试的团队，并行 Agent 能显著缩短回归测试时间。但它不适合对代码控制要求极高的场景——AI 生成的代码仍需人工审查，且云模拟器的响应速度受网络影响。如果你追求极致性能或需要深度原生功能，传统的本地开发环境仍是首选。下一步，你可以尝试将这套流程集成到 CI/CD 管线中，实现每次提交代码后自动在云端运行并行测试。

<!-- ai-daily-sources:
  https://www.freecodecamp.org/news/build-ios-android-apps-with-claude-code-expo-and-parallel-ai-agents/
-->
