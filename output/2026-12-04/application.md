# 手把手教你：用Genkit在Workers上跑AI，服务器都不用管

> **导读**｜Google开源的Genkit框架结合Cloudflare Workers，让你无需管理服务器就能部署AI应用。本文基于freeCodeCamp最新教程，完整复现从零搭建“Explainer”解释器并部署到全球边缘节点的全过程，附带所有兼容性修复和验证步骤。

---

你想快速做一个AI解释器，输入一个技术概念，让它用大白话讲给你听——但不想折腾服务器、不想买GPU、不想处理冷启动？Google开源的Genkit框架加上Cloudflare Workers，可以让你在几分钟内从零到上线，而且代码几乎不用改。

## 发生了什么

freeCodeCamp 发布了一篇详细教程，教你用 Google 开源的 Genkit 框架构建一个叫“Explainer”的 AI 应用，并一键部署到 Cloudflare Workers 边缘网络。Genkit 支持结构化输出、工具调用、RAG 和流式响应，而且可以通过统一的 ai\.generate\(\) API 切换 Gemini、OpenAI 或 Claude，无需重写业务逻辑。Cloudflare Workers 则是一个无服务器平台，代码运行在 V8 隔离沙箱中，启动时间毫秒级，没有传统云函数的冷启动问题。

但 Genkit 在 Workers 上直接跑会报错——教程专门解决了这个兼容性问题，并给出了三处修复方案。

## 为什么值得关心

对于个人开发者或小团队来说，部署 AI 应用最大的门槛往往不是写代码，而是运维：要注册云服务、配置 GPU 实例、处理弹性伸缩、担心账单超支。Cloudflare Workers 的免费额度（每天 10 万次请求）对原型验证完全够用，而 Genkit 让你可以快速切换底层模型，不被某一家厂商绑定。

更重要的是，教程里的修复方法同样适用于其他基于 V8 的无服务器环境（比如 Deno Deploy），学会一次就能举一反三。

## 前置条件

你需要：一个 Cloudflare 账号（免费即可）、一个 Gemini API 密钥（Google AI Studio 可免费申请）、pnpm 包管理器、curl 或 Postman 用于测试。教程假设你有 TypeScript 基础，并且了解 Genkit 的基本概念（flow 和 ai\.generate\(\)）。

如果你还想体验多模型回退，可以额外申请一个 Groq API 密钥（教程提供了可选章节）。

## 核心步骤：从克隆到部署

第一步：克隆官方 starter 仓库并安装依赖。打开终端，运行：

git clone https://github\.com/orimdominic/genkit\-apps\-on\-cloudflare\-workers

cd genkit\-apps\-on\-cloudflare\-workers

pnpm install

这个仓库基于 Cloudflare Workers 模板，使用了 Hono 框架（一个轻量级路由库，兼容 Workers、Node\.js、Deno 和 Bun）。

第二步：修复 Workers 兼容性问题。Genkit 在 Workers 上会报两个错误：

1\. eval 和 new Function\(\) 被禁止——Workers 出于安全考虑不允许从字符串生成代码。Genkit 的 schema 验证器默认用 new Function\(\) 编译 JSON Schema，需要改为“解释模式”。在代码中设置 jsonSchemaMode: "interpret"，并安装 @cfworker/json\-schema 包。

2\. 传递 prompt 时，如果直接传字符串，Genkit 内部的 dotprompt 库会用 new Function\(\) 编译 Handlebars 模板。解决方案是将 prompt 写成数组形式：

// 错误写法（会崩溃）

await ai\.generate\(\{ system: 'You are a helpful teacher\.' \}\);

// 正确写法（绕过模板编译器）

await ai\.generate\(\{ system: \[\{ text: 'You are a helpful teacher\.' \}\] \}\);

教程中所有 prompt 都使用这种 parts 形式。

第三步：解决 Express 模块加载崩溃。Genkit 的反射服务器（用于 Dev UI）在导入时自动加载 Express，而 Express 依赖的 iconv\-lite 在 Workers 运行时会报错。解决方案是用 wrangler 配置一个 Express 的桩模块（stub），让 Express 的方法在加载时不执行实际逻辑。具体做法是在 wrangler\.toml 中添加模块替换规则，将 express 指向一个空函数文件。

第四步：构建 Explainer 流。你只需要定义一个 flow，接收用户输入的软件工程主题，调用 ai\.generate\(\) 返回通俗解释。教程中使用了 Gemini 模型，你也可以换成 OpenAI 或 Claude，只需修改模型配置。

第五步：添加 HTTP 端点。使用 Hono 的 app\.post\('/explain', \.\.\.\) 接收请求，调用 flow 并返回结果。

第六步：本地测试。运行 pnpm run dev 启动 worker，然后用 curl 发送 POST 请求：

curl \-X POST http://localhost:8787/explain \-H "Content\-Type: application/json" \-d '\{"topic":"什么是闭包"\}'

如果看到 JSON 格式的通俗解释，说明本地跑通了。

第七步：部署到 Cloudflare Workers。运行 pnpm run deploy，wrangler 会自动上传代码并分配一个 workers\.dev 子域名。之后你就可以通过公网 URL 调用你的 Explainer 了。

## 验证结果

部署成功后，用 curl 或浏览器访问你的 workers\.dev 域名，发送 POST 请求到 /explain 端点。返回的 JSON 中应该包含一个字段（如 explanation），内容是对你输入主题的通俗解释。如果你同时配置了 Groq 作为回退模型，当 Gemini 不可用时，系统会自动切换到 Groq，返回结果不变。

教程还提供了 Genkit Dev UI 的本地启动方法，你可以在浏览器中可视化调试 flow 的调用链和 token 消耗。

---

这套方案最适合有 TypeScript 基础、想快速验证 AI 应用想法的个人开发者或小团队。如果你需要重度依赖 Node\.js 原生模块（如文件系统、子进程），Workers 环境可能不适合。下一步可以探索流式响应（教程最后有专门章节）或添加 RAG 能力，让解释器能参考你的私有文档。教程中也提到了当前的一些限制，比如 Workers 不支持 eval，所以某些依赖动态代码生成的 Genkit 插件可能无法直接使用——但至少对于常见的聊天、解释、结构化输出场景，这套组合已经足够实用。

<!-- ai-daily-sources:
  https://www.freecodecamp.org/news/deploy-genkit-apps-on-cloudflare-workers/
-->
