# 别再用AI画图了，写代码出图才是真可控：影响有多大？

> **导读**｜前沿大模型不仅能写代码，还能用代码生成2D插画。本文手把手演示如何用Gemini 4 Neon生成可编辑的SVG海报，比传统AI图像模型更灵活、可反复修改，适合需要精准控制的设计场景。

---

如果你用AI画过图，一定遇到过这种崩溃：改一次文字，整张图崩了；想换个颜色，鸟的翅膀变成了一团糊。现在，一个新玩法正在流行——让AI写代码来画图。你得到的不再是一张无法修改的位图，而是一份可编辑的SVG、Python脚本或HTML Canvas代码。改文字、调颜色、移动图层，就像操作设计师的源文件一样简单。

## 为什么代码出图比直接出图更实用？

传统AI图像模型（如DALL·E、Midjourney）直接输出位图，每次修改都像重新抽卡——你很难精准控制某个元素。而代码出图的思路是：让大模型（比如Gemini 4 Neon、Claude Opus 5\.5、GPT\-6 Astra）生成一段绘图代码（SVG、Python脚本等），然后由代码渲染成图像。

这意味着：你可以直接编辑SVG里的文字、颜色、形状；可以打开Inkscape或Adobe Illustrator继续调整；甚至可以让模型再写一段代码来修改上一段代码。整个过程没有“随机崩坏”的风险。

Simon Willison 在他的博客里演示了一个真实案例：用Gemini 4 Neon生成一张宣传新西兰鸮鹦鹉（Kakapo）保护项目的海报，风格是1970年代平面设计。他反复要求模型调整鸮鹦鹉的脸部细节、修复文字与背景的错位，最终得到一张完全可编辑的SVG海报。

## 动手实践：用Gemini 4 Neon生成可编辑海报

前置条件：你需要一个Google账号，访问AI Studio（aistudio\.google\.com），并选择Gemini 4 Neon模型（目前该模型在AI Studio中可用，但可能需要排队或付费，具体请查看Google官方文档）。成本：AI Studio有免费额度，超出后按量计费。

第一步：打开AI Studio，在模型选择中切换到Gemini 4 Neon。输入以下提示词（可直接复制）：

“Create an SVG poster promoting the Kakapo recovery project, research details first, make the poster look really cool and give it a 1970s graphic design”

第二步：模型会输出一段SVG代码。AI Studio不会自动渲染SVG，你需要手动将代码复制到浏览器地址栏（以data:image/svg\+xml开头）或保存为\.svg文件后用浏览器打开。看到一张海报雏形，就说明成功了。

第三步：迭代修改。如果你觉得鸮鹦鹉的脸不够真实，可以输入：“Make the kakapo a bit more realistic, especially the face \(image search for references\)”。如果发现文字和背景框错位，可以截图并输入：“The text here doesn't fit the pill, fix it”。模型会重新生成修正后的SVG代码。

成功标准：最终你得到一张视觉上满意的海报，并且它的SVG代码可以在任何文本编辑器中修改文字、颜色、位置。你可以用Inkscape、Boxy SVG等工具打开它，像编辑普通设计文件一样操作。

注意：AI Studio本身不渲染SVG，所以模型看不到自己生成的图像错误。你需要手动检查并反馈。Gemini 4 Neon在迭代中会调用Google搜索来核实数据（比如鸮鹦鹉的种群数量），你可以在输出中看到它引用的来源。

## 不止SVG：代码出图的更多可能

SVG只是起点。模型还可以生成Python脚本（用matplotlib或Pillow绘图）、HTML Canvas代码、Blender脚本、WebGPU着色器，甚至PDF。只要图像能通过代码生成，模型就能写出来。

这也是为什么“vibe游戏开发”最近火爆的原因——模型能通过写代码生成3D模型、纹理、精灵图等游戏资产，而且修改起来就是改几行代码的事。

相比之下，即使是最新的AI图像模型（如Google的Nano Banana、OpenAI的ChatGPT Images）在迭代编辑时仍会出现奇怪的伪影，而且文字排版无法保证字体一致性。代码出图则完美解决了这些问题——文字是真正的字体，图层是独立的。

当然，代码出图不适合生成照片级写实图像。如果你需要逼真的照片，传统图像模型仍然是更好的选择。但对于解释性图表、海报设计、UI组件、可视化、游戏素材——代码出图是更可靠、更可控的路径。

---

这个做法最适合两类人：一是需要反复修改设计稿的非设计师（比如程序员做PPT、产品经理画原型图），二是希望把AI生成内容纳入正式工作流的创作者。如果你只是随手生成一张装饰图，用Midjourney更快。但如果你需要精确控制、反复迭代，甚至想把设计源文件交给别人继续改——让AI写代码画图，值得一试。下一步，你可以尝试让模型生成一个3D模型（Blender脚本）或一个可交互的HTML Canvas动画，原理完全相同。

<!-- ai-daily-sources:
  https://simonwillison.net/2026/Nov/28/code-driven-ai-illustrations/
-->
