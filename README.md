# 本地文档读取

在本机索引和搜索 Word、PDF，按章节、页面和图片读取。

复用内容哈希缓存，只对需要的页面或图片做本地 OCR。

![用途与案例](examples/images/workflow.png)

## 看案例

[图片、文字说明和使用指令](examples/README.md)。每个例子说明其来源性质，真实产物预览和方法演示分别标注。

## 使用

将本仓库完整下载到当前 AI 工具支持的 Skill 目录，读取 [SKILL.md](SKILL.md)。Codex 常见目录为 `~/.codex/skills/read-local-documents`；安装位置按自己的工具配置选择。

```text
请使用 $read-local-documents，根据我提供的材料完成任务。
沿用我指定的范围和模板，输出新文件；缺少业务事实时不要编造。
```


基础命令需要 Python 3.10+；PDF 读取和渲染需要 Poppler，扫描识别需要 Tesseract 及中文语言包。高级解析可选 MarkItDown、Pillow 和 Docling。详见[依赖](DEPENDENCIES.md)。

## 分享内容

核心流程见 [SKILL.md](SKILL.md)，环境适配和脱敏范围见 [PORTABILITY.md](PORTABILITY.md)。本仓库保留该 Skill 的特点，不携带客户合同、人员资料、企业品牌包或本机运行环境。
