![本地文档检索 · Read Local Documents](docs/cover.png)

[English](docs/english.md) · [实录](examples/README.md) · [命令](#命令速查) · [依赖](DEPENDENCIES.md) · [SKILL.md](SKILL.md)

# 从长文档里找一句原话

**docread** 在本机给 Word 和 PDF 建索引。搜一个词就能读到原句和上下文，也可以直接读 Word 的某一节或 PDF 的某一页。

它能在终端独立运行，也能交给助手调用。扫描件可按需做本地 OCR，同一份文件沿用相同配置时可以复用索引。

## 搜一次“费用”

下面摘自一份匿名流程页的[真实查询结果](examples/查询结果.txt)。关键词在第 24 行，前后各带一行，能看出这里说的是模型采购。

```sh
scripts/docread search \
    source.pdf 费用 \
    --max-hits 3 --context 1
```

```text
--- L23-L25 ---
23: 输入输出Token特征
24: API采购参考费用
25: 响应要求
```

这是本次返回的三段结果中的第二段。`L24` 是提取文本的行号。需要核对 PDF 页码或表格版面时，可以再按页查看。公开仓库保留了输出，原始业务文件和索引留在本机。

## 快速开始

**用终端。** 需要 Python 3.10+。读取 PDF 请先安装 [Poppler](DEPENDENCIES.md)，扫描件识别另需 Tesseract 及相应语言包。将下面的路径换成自己的文件。

```sh
git clone https://github.com/yewanstar/read-local-documents.git
cd read-local-documents
file="/path/to/source.pdf"
scripts/docread index "$file"
scripts/docread search "$file" 费用 --max-hits 3 --context 1
```

**交给助手。** 在 Codex 项目目录里运行下面的 [Skills CLI](https://github.com/vercel-labs/skills) 命令（Node.js 22.20+），或让其他助手读取完整仓库里的 [SKILL.md](SKILL.md)。请提供本地文件路径，并在运行环境备好上面的命令行依赖。

```sh
npx skills add yewanstar/read-local-documents -a codex
```

```text
用 $read-local-documents 查本地 PDF。
找出“服务期限”和“起算日期”。
保留原句和上下文。
如有冲突，分别列出来源页，不要合并。
```

## 命令速查

先对要读的文件运行一次 `index`。之后按问题任选一条命令，在同一工作目录运行。

```sh
scripts/docread outline "$file"
scripts/docread show "$file" --lines 23-25
scripts/docread show "$file" --pages 1,3
scripts/docread images "$file"
scripts/docread render "$file" --pages 1
```

Word 按章节或行定位。下面的章节名要换成文档中已有的标题。

```sh
scripts/docread index report.docx
scripts/docread show report.docx --section "建设内容"
```

- **扫描件**　默认对文字过少的 PDF 页和符合条件的图片尝试本地 OCR。可搜索已提取的图片文字。干净文字版可在 `index` 时指定 `--ocr never`。
- **缓存位置**　默认写入当前目录的 `.doc-cache/`，其中可能有正文和提取的图片。可用 `DOCREAD_CACHE_DIR` 指定位置。换目录后仍需指向同一缓存。
- **多套配置**　同一文件有多个索引时，查询会读取最近生成的那份。需要比较不同 OCR 设置时，建议分别指定缓存目录。
- **Word 分页**　旧 `.doc` 先用 WPS 副本另存为 DOCX。需要 Word 实际页码时，用 WPS 将副本导出成 PDF 再查。

遇到依赖问题可以运行 `scripts/docread doctor`。复杂表格或多栏顺序异常时，再看[解析策略](references/routing.md)和[本地工具要求](DEPENDENCIES.md)。

[查看命令源码](scripts/docread.py) · [运行示例和测试](examples/README.md) · [分享范围](PORTABILITY.md)

---

**Yewanstar**　[旅行网站](https://github.com/yewanstar/travel-site-kit) · [客户汇报](https://github.com/yewanstar/client-ppt-workflow) · [PPT 还原](https://github.com/yewanstar/ppt-image-hybrid-rebuild) · [标书编制](https://github.com/yewanstar/bid-writing) · **文档检索** · [阅读室](https://github.com/yewanstar/reading-journal-workflow)
