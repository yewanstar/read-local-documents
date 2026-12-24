![Read Local Documents](cover.png)

[简体中文](../README.md) · [Recorded output](../examples/查询结果.txt) · [Agent instructions](../SKILL.md)

# Search a local PDF or Word document by passage

**docread** is a standalone CLI and an Agent Skill. Index the file locally, then search the extracted text and available image OCR. Repeated indexing with the same file and configuration can reuse the cache.

## Run it yourself

Use Python 3.10+ and Poppler for PDFs. Install Tesseract with the appropriate language data for scans. Replace the path with your own file.

```sh
git clone https://github.com/yewanstar/read-local-documents.git
cd read-local-documents
file="/path/to/source.pdf"
scripts/docread index "$file"
scripts/docread search "$file" "service term" --context 1
scripts/docread show "$file" --pages 1
```

No file handy? Run the bundled tests with `python3 -B -m unittest discover -s scripts`. If a tool is missing, run `scripts/docread doctor`.

## A real search result

Searching for 费用 (cost) returned this passage among the first three matches returned in an anonymized PDF.

```text
--- L23-L25 ---
23: 输入输出Token特征
24: API采购参考费用
25: 响应要求
```

Line 24 refers to estimated API procurement costs. The surrounding lines help distinguish it from a section heading. These are extracted line numbers. For page-level evidence, inspect the PDF page. The original file is private.

## Use it in Codex

The [Skills CLI](https://github.com/vercel-labs/skills) requires Node.js 22.20+.

```sh
npx skills add yewanstar/read-local-documents -a codex
```

> Use $read-local-documents to find the service term and start date in my local PDF. Quote the relevant lines and verify the source pages. Keep conflicting passages separate.

The default cache is `.doc-cache/` under the working directory and can contain extracted text and images. Use `DOCREAD_CACHE_DIR` to choose another location. Queries use the most recently written index for matching content, so use separate cache directories when comparing OCR configurations. Search DOCX by heading or line. Legacy DOC conversion and exact Word pagination require WPS working on a copy.

[Dependencies](../DEPENDENCIES.md) · [OCR and cache details](../references/routing.md) · [CLI source](../scripts/docread.py)

---

**Yewanstar**　[Travel](https://github.com/yewanstar/travel-site-kit) · [Presentations](https://github.com/yewanstar/client-ppt-workflow) · [Slide reconstruction](https://github.com/yewanstar/ppt-image-hybrid-rebuild) · [Bids](https://github.com/yewanstar/bid-writing) · **Document search** · [Reading journal](https://github.com/yewanstar/reading-journal-workflow)
