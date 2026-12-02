# 别再手动给每个AI客户端装技能了！n8n一招解决同步噩梦

> **导读**｜n8n 预览支持 Skills over MCP，让你在 n8n 中统一管理 AI 技能，所有兼容的 MCP 客户端自动同步更新。本文手把手教你配置，从开启服务器到连接客户端，5 步搞定，无需重复安装。

---

如果你用过多个 AI 客户端（比如不同的聊天机器人、代码助手），一定经历过这种痛苦：每个工具都要单独安装技能，改一个参数就要挨个更新，一不小心就版本错乱。n8n 刚刚在预览版中支持了 Skills over MCP 扩展，让你在 n8n 中管理一次技能，所有连接上的 MCP 客户端自动获取最新版本，再也不用复制粘贴、重复上传了。

## 什么是 Skills over MCP？

MCP（Model Context Protocol）是 AI 客户端与工具之间的标准通信协议。Skills over MCP 是它的一个扩展（编号 SEP\-2640），允许 MCP 服务器直接把技能列表推送给客户端。客户端通过已有的 MCP 连接就能看到这些技能，并在匹配任务时自动加载。

简单说：以前你给每个客户端单独塞技能文件，现在客户端自己从 n8n 里“拉”技能，你只需要在 n8n 里改一次。目前该扩展在 MCP 规范中仍处于 Beta 阶段，但 n8n 已经抢先支持预览，方向已经很明确了。

## 动手试试：5 步让 AI 客户端自动加载技能

前置条件：你需要一个 n8n 实例（Cloud Starter 或 Pro 计划，或是自托管的 Community、Registered Community、Business 版本，暂不支持 Enterprise）。还需要一个支持 Skills over MCP 扩展的 AI 客户端（比如某些聊天应用或 IDE 插件，具体兼容列表可查看 caniuse\.dev 或 MCPJam）。

第一步：开启 n8n 的 MCP 服务器。进入 n8n 后台，点击 Settings → Instance MCP，确保 MCP access 开关是打开的。

第二步：添加一个技能。以 open source 技能 humanizer 为例，它能把 AI 味十足的文字改得像人话。进入 Settings → Context → Skills，点击 Create skills → Connect to GitHub，粘贴仓库地址 https://github\.com/blader/humanizer，选择你的个人项目，然后导入。

第三步：让技能对 MCP 客户端可见。打开刚导入的技能，点击右上角的三个点菜单（⋯），找到并打开 Enable for MCP clients 开关。注意：这个开关目前有点隐蔽，关闭菜单后可能看不到图标，建议重新打开技能确认开关已保持开启。回到技能列表，技能旁边会出现一个 MCP 图标，表示它已对 MCP 客户端可用。

第四步：连接你的 AI 客户端。在客户端中添加 n8n MCP 服务器（如果之前已连接，需要断开重连，以便客户端拉取新技能）。

第五步：使用技能。直接向客户端发指令：“Use the humanizer skill on this: Let's delve into a robust, game changing tapestry of seamless synergy\.” 如果返回的内容听起来像正常人写的，说明技能生效了。更智能的是，你也可以只说“make this sound less like a robot wrote it”，客户端应该能自动匹配 humanizer 技能并执行。

## 几个需要注意的细节

目前这是预览功能，n8n 和 MCP 扩展都可能在未来版本中发生变化，不建议用于生产环境。

技能更新的生效速度取决于客户端的实现方式，有些客户端可能不会立即显示新添加的技能，需要等待或手动刷新。官方表示还在研究这个问题。

权限控制依然有效：客户端只能看到你有权限访问的技能。

如果你的客户端还不支持 Skills over MCP 扩展，n8n MCP 服务器仍然提供了 skill 工具（search\_n8n\_skills 和 get\_skill），客户端可以手动搜索和读取技能，只是无法自动加载。

---

这个功能最适合同时使用多个 AI 客户端、需要频繁更新技能的用户。如果你只有一个客户端，或者技能数量很少，手动安装也未必麻烦。但一旦技能超过三五个、客户端超过两个，统一管理的价值就会非常明显。下一步，n8n 计划推出技能中心（Skill Hub）实现多实例同步、把工作流嵌入技能、甚至直接在 n8n 中创建自定义 MCP 服务器。现在就可以去试试，有任何问题欢迎到社区论坛反馈。

<!-- ai-daily-sources:
  https://blog.n8n.io/skills-over-mcp-support-in-n8n/
-->
