# 依赖与范围

- Python 3.10+：脚本命令入口和直接 OOXML 读取。
- Poppler：`pdftotext`、`pdfinfo`、`pdftoppm`、`pdfimages`，用于 PDF 文字、页码、图片和渲染。
- Tesseract：扫描内容 OCR；优先安装 chi_sim 和 eng。
- 可选：Pillow、MarkItDown；只有默认解析不足时再安装并使用本地 Docling。
- `.doc` 转换和 Office 真实分页使用自己的 WPS 集成；没有时不承诺该能力。

不分发本机 .venv、缓存、原始客户文档或模型权重。脚本自动寻找当前 PATH、Skill 自己的 .venv 和当前项目 .venv。
