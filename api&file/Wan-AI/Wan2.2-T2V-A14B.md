

Wan-AI/Wan2.2-T2V-A14B
Wan2.2-T2V-A14B
Wan2.2-T2V-A14B 是由阿里巴巴发布的、业界首个采用混合专家（MoE）架构的开源视频生成模型。该模型专注于文本到视频（Text-to-Video）的生成任务，能够制作时长 5 秒、分辨率为 480P 或 720P 的视频。通过引入 MoE 架构，模型在保持推...
视频
MoE
27B
视频生成
AIGC 内容创作
Skip to main content

简体中文

Search...
Ctrl K
用户指南
场景示例
API手册
更新公告
条款与协议
开始使用
产品简介
快速上手
在编程工具中使用本文档
功能特性
流式输出
语言模型
多模态模型（视觉/音频/视频）
视频生成模型
生图模型
文本转语音模型
推理模型
JSON 模式
前缀续写
FIM 补全
Function Calling
模型微调
批量推理
常见问题
实名认证
开具发票
错误处理
模型问题
使用问题
财务问题
上架指南
Rate Limits
硅基流动产品集
SiliconFlow 平台
OneDiff 多模态推理加速引擎
企业级 MaaS 平台

On this page
1. 使用场景
2. 使用建议
3. 体验地址
4. 支持模型
4.1 文生视频模型
4.2 图生视频模型
功能特性
视频生成模型
​
1. 使用场景
视频生成模型是一种利用文本或图像描述生成动态视频内容的技术，随着技术的不断发展，它的应用场景也越来越广泛。以下是一些潜在的应用领域：
动态内容生成：视频生成模型可以生成动态的视觉内容，用于描述和解释信息；
多模态智能交互：结合图像和文本输入，视频生成模型可用于更智能、更交互式的应用场景；
替代传统视觉技术：视频生成模型可以替代或增强传统的机器视觉技术，解决更复杂的多模态问题； 随着技术的进步，视频生成模型的多模态能力会与视觉语言模型融合，推动其在智能交互、自动化内容生成以及复杂场景模拟等领域的全面应用。此外，视频生成模型还能与图像生成模型（图生视频）结合，进一步拓展其应用范围，实现更加丰富和多样化的视觉内容生成。
​
2. 使用建议
在编写提示词时，请关注详细、按时间顺序描述动作和场景。包含具体的动作、外貌、镜头角度以及环境细节，所有内容都应连贯地写在一个段落中，直接从动作开始，描述应具体和精确，将自己想象为在描述镜头脚本的摄影师，提示词保持在200单词以内。
为了获得最佳效果，请按照以下结构构建提示词：
从主要动作的一句话开始
示例：A woman with light skin, wearing a blue jacket and a black hat with a veil,She first looks down and to her right, then raises her head back up as she speaks.
添加关于动作和手势的具体细节
示例：She first looks down and to her right, then raises her head back up as she speaks.
精确描述角色/物体的外观
示例：She has brown hair styled in an updo, light brown eyebrows, and is wearing a white collared shirt under her blue jacket.
包括背景和环境的细节
示例：The background is out of focus, but shows trees and people in period clothing.
指定镜头角度和移动方式
示例：The camera remains stationary on her face as she speaks.
描述光线和颜色效果
示例：The scene is captured in real-life footage, with natural lighting and true-to-life colors.
注意任何变化或突发事件
示例：A gust of wind blows through the trees, causing the woman’s veil to flutter slightly.
上述prompt生成的视频示例：
​
3. 体验地址
可以点击 playground 进行体验，也可以通过 API文档 查看 api 调用方式。
​
4. 支持模型
​
4.1 文生视频模型
目前已经支持的文生视频模型：
Wan-AI/Wan2.2-T2V-A14B
​
4.2 图生视频模型
目前已经支持的图生视频模型：
Wan-AI/Wan2.2-I2V-A14B
图生视频的分辨率 根据用户上传图片的宽高比自动匹配分辨率：
16:9 👉 1280×720
9:16 👉 720×1280
1:1 👉 960×960
为了保证最佳生成效果，建议您使用宽高比为 16:9 / 9:16 / 1:1 的图片生成视频。
注意：支持的文生视频模型可能发生调整，请在「模型广场」筛选“视频”标签，了解支持的模型列表。
多模态模型（视觉/音频/视频）
生图模型
Powered by
This documentation is built and hosted on Mintlify, a developer documentation platform
