---
name: read-local-documents
description: 本地读取、索引和搜索 DOC、DOCX、PDF，复用缓存并仅提取相关章节、页面或图片；扫描内容按需使用本地 OCR。
---

# 本地文档读取

使用 `scripts/docread` 读取 Word／PDF。索引一次，随后复用缓存；不启动 Office 应用做普通内容读取。已知章节／页码时直接读取目标，不额外生成全量摘要。

```bash
<skill-dir>/scripts/docread index /absolute/path/file.pdf
<skill-dir>/scripts/docread outline /absolute/path/file.pdf
<skill-dir>/scripts/docread search /absolute/path/file.pdf "关键词" --max-hits 10 --context 1
<skill-dir>/scripts/docread show /absolute/path/file.pdf --pages 12-15
<skill-dir>/scripts/docread show /absolute/path/file.docx --section "建设内容"
```

- `search` 同时搜索正文和图片完整 OCR；旧缓存无需重建。相邻命中的上下文会合并。
- 旧 `.doc` 先通过 `wps-fast-delivery` 用 WPS 副本转换成 DOCX；Word 按章节／行读取，真实页码需先由 WPS 副本导出 PDF。
- 按任务选择 outline、search、show，不每次执行全部命令。运行失败且指向环境依赖时才执行 `docread doctor`。
- DOCX 的标题级别、编号等结构以 OOXML 为准；缓存结果不够时才用对应 OOXML 工具补取，不在索引前固定再解析一遍。Excel／PPT 只需目标区域或页面时直接用相应本地工具。
- 普通 PDF 用默认 auto 引擎。干净文字层可选 `--ocr never`；空白／低文本页和相关图片才用本地 OCR。快路径无法恢复复杂表格、阅读顺序或扫描内容时再用 `--engine docling`。处理保持本地。
- 图片先用 `docread images <path>` 找到相关项，再用 `docread image <path> --id img-0001` 查看；不默认逐张看图。
- PDF 布局问题只渲染相关页：`docread render <path.pdf> --pages 1,3`。DOC/DOCX 的真实分页或转换使用 `wps-fast-delivery` 和 WPS 副本；不把本地解析描述为原生排版，也不承诺 WPS 完全无界面。
- 任务需要多少内容就读多少；不默认把整个 document.md 或全量图片 OCR 送进上下文。缓存和渲染都是中间文件。
- 一个普通读取／核对任务直接完成，不因步骤多就创建子任务、定时器或监控。

提取质量、OCR 语言或缓存异常时才读 [路由细节](references/routing.md)。修改交付文件时切换相应创建技能和 WPS 验收流程。
