![Read Local Documents](cover.png)

[简体中文](../README.md) · [Recorded output](../examples/查询结果.txt) · [Agent instructions (ZH)](../SKILL.md)

# Search a local PDF or Word document by passage

**docread** indexes Word documents and PDFs on your machine so you can retrieve a passage by keyword, a Word section by heading or a PDF page by number. Use it from the command line or through an agent. It supports local OCR and reuses cached indexes.

## Run it yourself

Use Python 3.10+ and Poppler for PDFs. Install Tesseract with the appropriate language data for scans. Replace the path with your own file.

```sh
git clone https://github.com/yewanstar/read-local-documents.git
cd read-local-documents
file="/path/to/source.pdf"
scripts/docread index "$file"
scripts/docread search "$file" "service term" \
    --ignore-case --context 1
scripts/docread show "$file" --lines 1-5
scripts/docread show "$file" --pages 1
```

Search is case-sensitive by default. Use `--ignore-case` as shown above to match “Service Term” too. A search with no matches exits with status 1.

No file handy? Run the bundled tests with `python3 -B -m unittest discover -s scripts`. If a tool is missing, run `scripts/docread doctor`.

## A real search result

This was the second of three passages returned for 费用 (cost) in an anonymized PDF.

```text
--- L23-L25 ---
23: 输入输出Token特征
24: API采购参考费用
25: 响应要求
```

Line 24 refers to estimated API procurement costs. The surrounding lines help distinguish it from a section heading. These are extracted line numbers. For page-level evidence, inspect the PDF page. The original file is private.

## Use it in Codex

For Codex, run this in your project with [Skills CLI](https://github.com/vercel-labs/skills) (Node.js 22.20+). Other agents can read [SKILL.md](../SKILL.md) from a full checkout.

```sh
npx skills add yewanstar/read-local-documents -a codex
```

> Use $read-local-documents to find the service term and start date in my local PDF. Quote the relevant lines and verify the source pages. Keep conflicting passages separate.

The default cache is `.doc-cache/` under the working directory and can contain extracted text and images. Use `DOCREAD_CACHE_DIR` to choose another location. Queries use the most recently written index for matching content, so use separate cache directories when comparing OCR configurations. Search DOCX by heading or line. Legacy DOC conversion and exact Word pagination require WPS working on a copy.

[Dependencies](../DEPENDENCIES.md) · [OCR and cache details](../references/routing.md) · [CLI source](../scripts/docread.py)

---

**Yewanstar**　[Travel](https://github.com/yewanstar/travel-site-kit) · [Presentations](https://github.com/yewanstar/client-ppt-workflow) · [Slide reconstruction](https://github.com/yewanstar/ppt-image-hybrid-rebuild) · [Bids](https://github.com/yewanstar/bid-writing) · **Document search** · [Reading journal](https://github.com/yewanstar/reading-journal-workflow)
