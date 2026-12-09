#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

VERSION = "1.1.0"
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def eprint(*args):
    print(*args, file=sys.stderr)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd: list[str], *, check=True, text=True, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, text=text, capture_output=True, cwd=cwd)


def find_tool(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    skill_dir = Path(__file__).resolve().parent.parent
    candidates = [skill_dir / ".venv" / "bin" / name, Path.cwd() / ".venv" / "bin" / name]
    for candidate in candidates:
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def ensure_source(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise SystemExit(f"文件不存在: {path}")
    if path.suffix.lower() not in {".doc", ".docx", ".pdf"}:
        raise SystemExit(f"暂不支持的格式: {path.suffix}")
    return path


def cache_root(args) -> Path:
    raw = getattr(args, "cache_dir", None) or os.environ.get("DOCREAD_CACHE_DIR") or str(Path.cwd() / ".doc-cache")
    root = Path(raw).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def config_hash(args) -> str:
    data = {
        "version": VERSION,
        "engine": getattr(args, "engine", "auto"),
        "ocr": getattr(args, "ocr", "auto"),
        "ocr_lang": getattr(args, "ocr_lang", "chi_sim+eng"),
        "min_page_chars": getattr(args, "min_page_chars", 80),
        "image_ocr": getattr(args, "image_ocr", "auto"),
    }
    if data["engine"] == "docling":
        data["ocr_policy_version"] = 2
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:8]


def cache_path_for(source: Path, root: Path, digest: str, cfg: str) -> Path:
    safe_stem = re.sub(r"[^\w.-]+", "_", source.stem, flags=re.UNICODE)[:60] or "document"
    return root / f"{safe_stem}-{digest[:12]}-{cfg}"


def latest_cache(source: Path, root: Path) -> Path:
    digest = sha256_file(source)
    matches = []
    for manifest_path in root.glob("*/manifest.json"):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if manifest.get("source_sha256") == digest:
            matches.append((manifest_path.stat().st_mtime, manifest_path.parent))
    if not matches:
        raise SystemExit(f"尚未建立缓存，请先运行 index: {source}")
    return max(matches)[1]


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip() + "\n"


def substantive_chars(text: str) -> int:
    return len(re.sub(r"\s", "", text))


def image_size(path: Path) -> tuple[int | None, int | None]:
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        pass
    try:
        data = path.read_bytes()[:32]
        if data.startswith(b"\x89PNG"):
            return struct.unpack(">II", data[16:24])
        if data[:2] == b"\xff\xd8":
            data = path.read_bytes()
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                length = int.from_bytes(data[i + 2:i + 4], "big")
                if marker in range(0xC0, 0xC4):
                    return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
                i += 2 + length
    except Exception:
        pass
    return None, None


@lru_cache(maxsize=None)
def available_tesseract_lang(requested: str) -> str:
    tess = find_tool("tesseract")
    if not tess:
        return ""
    try:
        out = run([tess, "--list-langs"]).stdout.splitlines()[1:]
        have = set(x.strip() for x in out if x.strip())
    except Exception:
        return ""
    wanted = [x for x in requested.split("+") if x in have]
    if wanted:
        return "+".join(wanted)
    return "eng" if "eng" in have else (next(iter(have)) if have else "")


def tesseract_ocr(image: Path, requested_lang: str) -> str:
    tess = find_tool("tesseract")
    lang = available_tesseract_lang(requested_lang)
    if not tess or not lang:
        return ""
    proc = run([tess, str(image), "stdout", "-l", lang, "--psm", "6"], check=False)
    return normalize_text(proc.stdout) if proc.returncode == 0 else ""


def docx_relationships(zf: zipfile.ZipFile) -> dict[str, str]:
    rel_path = "word/_rels/document.xml.rels"
    if rel_path not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read(rel_path))
    result = {}
    for rel in root.findall(f"{{{NS_REL}}}Relationship"):
        result[rel.attrib.get("Id", "")] = rel.attrib.get("Target", "")
    return result


def docx_styles(zf: zipfile.ZipFile) -> dict[str, str]:
    if "word/styles.xml" not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read("word/styles.xml"))
    result = {}
    for style in root.findall(f".//{{{NS_W}}}style"):
        sid = style.attrib.get(f"{{{NS_W}}}styleId", "")
        name = style.find(f"{{{NS_W}}}name")
        if sid and name is not None:
            result[sid] = name.attrib.get(f"{{{NS_W}}}val", sid)
    return result


def docx_direct_markdown(source: Path) -> str:
    with zipfile.ZipFile(source) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
        styles = docx_styles(zf)
        body = root.find(f"{{{NS_W}}}body")
        blocks = []
        if body is None:
            return ""
        for child in body:
            if child.tag == f"{{{NS_W}}}p":
                text = "".join(t.text or "" for t in child.findall(f".//{{{NS_W}}}t")).strip()
                if not text:
                    continue
                pstyle = child.find(f".//{{{NS_W}}}pStyle")
                style_id = pstyle.attrib.get(f"{{{NS_W}}}val", "") if pstyle is not None else ""
                style_name = styles.get(style_id, style_id)
                match = re.search(r"(?:Heading|标题)\s*([1-6])", style_name, re.I)
                blocks.append(("#" * int(match.group(1)) + " " + text) if match else text)
            elif child.tag == f"{{{NS_W}}}tbl":
                rows = []
                for tr in child.findall(f"{{{NS_W}}}tr"):
                    cells = []
                    for tc in tr.findall(f"{{{NS_W}}}tc"):
                        cells.append(" ".join(t.text or "" for t in tc.findall(f".//{{{NS_W}}}t")).strip())
                    if cells:
                        rows.append(cells)
                if rows:
                    width = max(len(row) for row in rows)
                    rows = [row + [""] * (width - len(row)) for row in rows]
                    blocks.append("| " + " | ".join(rows[0]) + " |")
                    blocks.append("| " + " | ".join(["---"] * width) + " |")
                    blocks.extend("| " + " | ".join(row) + " |" for row in rows[1:])
        return normalize_text("\n\n".join(blocks))


def markitdown_convert(source: Path, output: Path) -> tuple[str, float]:
    tool = find_tool("markitdown")
    if not tool:
        return "", 0.0
    started = time.perf_counter()
    proc = run([tool, str(source), "-o", str(output)], check=False)
    elapsed = time.perf_counter() - started
    if proc.returncode == 0 and output.exists():
        return normalize_text(output.read_text(encoding="utf-8", errors="replace")), elapsed
    return "", elapsed


def extract_docx_images(source: Path, cache_dir: Path, do_ocr: bool, ocr_lang: str) -> list[dict]:
    assets = cache_dir / "assets"
    assets.mkdir(exist_ok=True)
    entries = []
    seen = set()
    with zipfile.ZipFile(source) as zf:
        rels = docx_relationships(zf)
        paragraph_refs = {}
        try:
            root = ET.fromstring(zf.read("word/document.xml"))
            last_text = ""
            paragraph_no = 0
            for p in root.findall(f".//{{{NS_W}}}p"):
                paragraph_no += 1
                ptext = "".join(t.text or "" for t in p.findall(f".//{{{NS_W}}}t")).strip()
                if ptext:
                    last_text = ptext
                for blip in p.findall(f".//{{{NS_A}}}blip"):
                    rid = blip.attrib.get(f"{{{NS_R}}}embed", "")
                    target = rels.get(rid, "")
                    if target:
                        paragraph_refs[Path(target).name] = {"paragraph": paragraph_no, "nearby_text": last_text[:240]}
        except Exception:
            paragraph_refs = {}
        media = sorted(n for n in zf.namelist() if n.startswith("word/media/") and not n.endswith("/"))
        for name in media:
            data = zf.read(name)
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            ext = Path(name).suffix.lower() or ".bin"
            image_id = f"img-{len(entries) + 1:04d}"
            out = assets / f"{image_id}{ext}"
            out.write_bytes(data)
            width, height = image_size(out)
            area = (width or 0) * (height or 0)
            ocr_text = tesseract_ocr(out, ocr_lang) if do_ocr and area >= 10_000 else ""
            entry = {
                "id": image_id, "source_name": Path(name).name, "path": str(out.resolve()),
                "sha256": digest, "width": width, "height": height,
                "ocr_text": ocr_text.strip(), "kind": "embedded_image",
            }
            entry.update(paragraph_refs.get(Path(name).name, {}))
            entries.append(entry)
    return entries


def pdf_page_count(source: Path) -> int:
    tool = find_tool("pdfinfo")
    if not tool:
        return 0
    proc = run([tool, str(source)], check=False)
    match = re.search(r"^Pages:\s+(\d+)", proc.stdout, re.M)
    return int(match.group(1)) if match else 0


def pdf_text_pages(source: Path) -> list[str]:
    tool = find_tool("pdftotext")
    if not tool:
        return []
    proc = run([tool, "-layout", str(source), "-"], check=False)
    if proc.returncode != 0:
        return []
    pages = proc.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return [normalize_text(p) if p.strip() else "" for p in pages]


def render_pdf_page(source: Path, page: int, output_prefix: Path, dpi=180) -> Path | None:
    tool = find_tool("pdftoppm")
    if not tool:
        return None
    output_prefix.parent.mkdir(parents=True, exist_ok=True)
    proc = run([tool, "-f", str(page), "-l", str(page), "-r", str(dpi), "-png", "-singlefile", str(source), str(output_prefix)], check=False)
    candidate = output_prefix.with_suffix(".png")
    return candidate if proc.returncode == 0 and candidate.exists() else None


def extract_pdf_images(source: Path, cache_dir: Path, do_ocr: bool, ocr_lang: str) -> list[dict]:
    list_tool = find_tool("pdfimages")
    if not list_tool:
        return []
    assets = cache_dir / "assets"
    assets.mkdir(exist_ok=True)
    listing = run([list_tool, "-list", str(source)], check=False).stdout.splitlines()
    meta = []
    for line in listing:
        parts = line.split()
        if len(parts) >= 4 and parts[0].isdigit() and parts[1].isdigit():
            meta.append({"page": int(parts[0]), "num": int(parts[1]), "type": parts[2]})
    prefix = assets / "raw"
    run([list_tool, "-png", str(source), str(prefix)], check=False)
    files = sorted(assets.glob("raw-*"))
    entries, seen = [], set()
    for idx, path in enumerate(files):
        digest = sha256_file(path)
        if digest in seen:
            path.unlink(missing_ok=True)
            continue
        seen.add(digest)
        width, height = image_size(path)
        area = (width or 0) * (height or 0)
        if area and area < 4_000:
            path.unlink(missing_ok=True)
            continue
        image_id = f"img-{len(entries) + 1:04d}"
        final_path = assets / f"{image_id}{path.suffix.lower()}"
        path.rename(final_path)
        m = meta[idx] if idx < len(meta) else {}
        ocr_text = tesseract_ocr(final_path, ocr_lang) if do_ocr and area >= 10_000 else ""
        entries.append({
            "id": image_id, "page": m.get("page"), "pdf_image_type": m.get("type"),
            "path": str(final_path.resolve()), "sha256": digest,
            "width": width, "height": height, "ocr_text": ocr_text.strip(), "kind": "embedded_image",
        })
    for leftover in assets.glob("raw-*"):
        leftover.unlink(missing_ok=True)
    return entries


def write_images(entries: list[dict], cache_dir: Path) -> None:
    path = cache_dir / "images.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for entry in entries:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def image_index_markdown(entries: list[dict]) -> str:
    if not entries:
        return ""
    lines = ["## 图片索引", ""]
    for item in entries:
        location = f"第{item.get('page')}页" if item.get("page") else f"段落{item.get('paragraph', '?')}"
        lines.append(f"- [{item['id']}] {location} {item.get('width') or '?'}x{item.get('height') or '?'}: `{item['path']}`")
        if item.get("nearby_text"):
            lines.append(f"  - 邻近文本：{item['nearby_text']}")
        if item.get("ocr_text"):
            compact = re.sub(r"\s+", " ", item["ocr_text"]).strip()[:500]
            lines.append(f"  - OCR：{compact}")
    return "\n".join(lines) + "\n"


def build_outline(markdown: str) -> str:
    lines = markdown.splitlines()
    output = ["# 文档目录", ""]
    found = False
    for i, line in enumerate(lines, 1):
        match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if match:
            found = True
            output.append(f"{'  ' * (len(match.group(1)) - 1)}- L{i}: {match.group(2)}")
    if not found:
        output.append("- 未检测到 Markdown 标题；请使用 search 或按页读取。")
    return "\n".join(output) + "\n"


def docling_convert(source: Path, cache_dir: Path, ocr_lang: str, ocr: str = "auto") -> tuple[str, float, str]:
    tool = find_tool("docling")
    if not tool:
        return "", 0.0, "docling executable missing"
    out = cache_dir / "docling"
    out.mkdir(exist_ok=True)
    cmd = [tool, "convert", str(source), "--to", "md", "--image-export-mode", "referenced",
           "--output", str(out), "--device", "cpu", "--ocr-engine", "rapidocr", "--table-mode", "accurate"]
    if ocr == "never":
        cmd.append("--no-ocr")
    elif ocr == "always":
        cmd.append("--force-ocr")
    started = time.perf_counter()
    proc = run(cmd, check=False)
    elapsed = time.perf_counter() - started
    md_files = sorted(out.glob("*.md"))
    if proc.returncode == 0 and md_files:
        return normalize_text(md_files[0].read_text(encoding="utf-8", errors="replace")), elapsed, ""
    return "", elapsed, (proc.stderr or proc.stdout)[-2000:]


def index_command(args) -> None:
    source = ensure_source(args.source)
    if source.suffix.lower() == ".doc":
        raise SystemExit("旧 .doc 请先通过 wps-fast-delivery 用 WPS 副本转换为 DOCX，再索引；源文件保持不变。")
    root = cache_root(args)
    digest = sha256_file(source)
    cfg = config_hash(args)
    cache_dir = cache_path_for(source, root, digest, cfg)
    manifest_path = cache_dir / "manifest.json"
    total_started = time.perf_counter()
    if manifest_path.exists() and not args.force:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        result = {"status": "cache_hit", "cache_dir": str(cache_dir), "elapsed_seconds": round(time.perf_counter() - total_started, 6), "manifest": manifest}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    cache_dir.mkdir(parents=True, exist_ok=True)
    for generated in ["document.md", "outline.md", "qa.json", "images.jsonl"]:
        (cache_dir / generated).unlink(missing_ok=True)
    timings = {}
    warnings = []
    work_source = source
    image_ocr = args.image_ocr == "always" or (args.image_ocr == "auto" and args.ocr != "never")
    started = time.perf_counter()
    images = extract_docx_images(work_source, cache_dir, image_ocr, args.ocr_lang) if work_source.suffix.lower() == ".docx" else extract_pdf_images(work_source, cache_dir, image_ocr, args.ocr_lang)
    timings["image_extraction_and_ocr"] = time.perf_counter() - started
    write_images(images, cache_dir)
    page_texts = []
    ocr_pages = []
    markdown = ""
    markitdown_tmp = cache_dir / ".markitdown.md"
    markdown, timings["markitdown"] = markitdown_convert(work_source, markitdown_tmp)
    markitdown_tmp.unlink(missing_ok=True)
    if work_source.suffix.lower() == ".pdf":
        started = time.perf_counter()
        page_texts = pdf_text_pages(work_source)
        timings["native_page_text"] = time.perf_counter() - started
        count = max(pdf_page_count(work_source), len(page_texts))
        page_texts += [""] * max(0, count - len(page_texts))
        should_ocr = args.ocr != "never"
        for i, text in enumerate(page_texts, 1):
            if not should_ocr:
                continue
            if args.ocr == "always" or substantive_chars(text) < args.min_page_chars:
                started = time.perf_counter()
                img = render_pdf_page(work_source, i, cache_dir / "ocr-pages" / f"page-{i:04d}", dpi=180)
                ocr = tesseract_ocr(img, args.ocr_lang) if img else ""
                timings[f"ocr_page_{i}"] = time.perf_counter() - started
                if substantive_chars(ocr) > substantive_chars(text):
                    page_texts[i - 1] = ocr
                    ocr_pages.append(i)
        joined_pages = "\n\n".join(f"# 第 {i} 页\n\n{text.strip()}" for i, text in enumerate(page_texts, 1))
        if substantive_chars(markdown) < max(120, substantive_chars(joined_pages) // 2):
            markdown = normalize_text(joined_pages)
            warnings.append("MarkItDown 输出过短，已使用分页文本/OCR结果")
    elif not markdown:
        started = time.perf_counter()
        markdown = docx_direct_markdown(work_source)
        timings["direct_ooxml_fallback"] = time.perf_counter() - started
        warnings.append("MarkItDown 不可用或失败，已使用直接 OOXML 解析")
    if args.engine == "docling":
        docling_md, elapsed, error = docling_convert(work_source, cache_dir, args.ocr_lang, args.ocr)
        timings["docling"] = elapsed
        if docling_md:
            markdown = docling_md
        else:
            warnings.append(f"Docling 失败，保留快速解析结果: {error}")
    markdown = normalize_text(markdown)
    idx_md = image_index_markdown(images)
    if idx_md:
        markdown = markdown.rstrip() + "\n\n" + idx_md
    (cache_dir / "document.md").write_text(markdown, encoding="utf-8")
    pages_dir = cache_dir / "pages"
    pages_dir.mkdir(exist_ok=True)
    if page_texts:
        for i, text in enumerate(page_texts, 1):
            (pages_dir / f"{i:04d}.md").write_text(f"# 第 {i} 页\n\n{text.strip()}\n", encoding="utf-8")
    else:
        (pages_dir / "0001.md").write_text(markdown, encoding="utf-8")
    outline = build_outline(markdown)
    (cache_dir / "outline.md").write_text(outline, encoding="utf-8")
    qa = {
        "characters": substantive_chars(markdown), "replacement_characters": markdown.count("�"),
        "page_count": len(page_texts) or 1, "ocr_pages": ocr_pages,
        "image_count": len(images), "images_with_ocr": sum(bool(i.get("ocr_text")) for i in images),
        "warnings": warnings,
    }
    (cache_dir / "qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    timings["total"] = time.perf_counter() - total_started
    manifest = {
        "version": VERSION, "source": str(source), "source_sha256": digest,
        "mime_type": mimetypes.guess_type(source.name)[0], "cache_key": cache_dir.name,
        "engine": args.engine, "ocr": args.ocr, "ocr_lang_requested": args.ocr_lang,
        "ocr_lang_available": available_tesseract_lang(args.ocr_lang),
        "created_unix": time.time(), "timings_seconds": {k: round(v, 6) for k, v in timings.items()},
        "qa": qa,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": "indexed", "cache_dir": str(cache_dir), "elapsed_seconds": round(timings["total"], 6), "manifest": manifest}, ensure_ascii=False, indent=2))


def get_cache(args) -> tuple[Path, Path]:
    source = ensure_source(args.source)
    return source, latest_cache(source, cache_root(args))


def outline_command(args) -> None:
    _, cache = get_cache(args)
    print((cache / "outline.md").read_text(encoding="utf-8"), end="")


def search_command(args) -> None:
    _, cache = get_cache(args)
    lines = (cache / "document.md").read_text(encoding="utf-8").splitlines()
    flags = re.I if args.ignore_case else 0
    pattern = re.compile(args.query if args.regex else re.escape(args.query), flags)
    hits = [i for i, line in enumerate(lines) if pattern.search(line)]
    windows = []
    for hit in hits[:args.max_hits]:
        start, end = max(0, hit - args.context), min(len(lines), hit + args.context + 1)
        if windows and start <= windows[-1][1]:
            windows[-1][1] = max(windows[-1][1], end)
        else:
            windows.append([start, end])
    for start, end in windows:
        print(f"--- L{start + 1}-L{end} ---")
        for i in range(start, end):
            print(f"{i + 1}: {lines[i]}")
    image_hits = 0
    for item in load_images(cache):
        if len(hits[:args.max_hits]) + image_hits >= args.max_hits:
            break
        ocr = item.get("ocr_text", "")
        match = pattern.search(ocr)
        if match:
            # A short Markdown preview may already contain the query; avoid duplicates.
            preview = re.sub(r"\s+", " ", ocr).strip()
            if any(pattern.search(line) and preview[:500] in line for line in lines):
                continue
            start, end = max(0, match.start() - 120), min(len(ocr), match.end() + 120)
            print(f"--- 图片 {item['id']} page={item.get('page') or '-'} OCR ---")
            print(ocr[start:end])
            image_hits += 1
    if not hits and not image_hits:
        raise SystemExit(1)


def parse_ranges(spec: str, maximum: int | None = None) -> list[int]:
    values = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            values.update(range(int(a), int(b) + 1))
        else:
            values.add(int(part))
    result = sorted(v for v in values if v >= 1 and (maximum is None or v <= maximum))
    if not result:
        raise SystemExit("页码范围为空或无效")
    return result


def show_section(text: str, name: str) -> str:
    lines = text.splitlines()
    target = None
    level = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.+)$", line)
        if m and name.casefold() in m.group(2).casefold():
            target, level = i, len(m.group(1))
            break
    if target is None:
        raise SystemExit(f"未找到章节: {name}")
    end = len(lines)
    for i in range(target + 1, len(lines)):
        m = re.match(r"^(#{1,6})\s+", lines[i])
        if m and len(m.group(1)) <= level:
            end = i
            break
    return "\n".join(lines[target:end]) + "\n"


def show_command(args) -> None:
    _, cache = get_cache(args)
    if args.pages:
        if Path(args.source).suffix.lower() != ".pdf":
            raise SystemExit("Word 缓存不包含真实分页；请用 --section/--lines 读取，真实页码通过 WPS 副本导出 PDF 后读取。")
        page_files = sorted((cache / "pages").glob("*.md"))
        for page in parse_ranges(args.pages, len(page_files)):
            print(page_files[page - 1].read_text(encoding="utf-8"), end="\n")
        return
    text = (cache / "document.md").read_text(encoding="utf-8")
    if args.section:
        print(show_section(text, args.section), end="")
        return
    if args.lines:
        start, end = parse_ranges(args.lines)[0], parse_ranges(args.lines)[-1]
        lines = text.splitlines()
        print("\n".join(lines[start - 1:end]))
        return
    eprint("未指定范围；为保护上下文，仅显示前 120 行。使用 --section、--pages 或 --lines 精确读取。")
    print("\n".join(text.splitlines()[:120]))


def load_images(cache: Path) -> list[dict]:
    path = cache / "images.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def images_command(args) -> None:
    _, cache = get_cache(args)
    entries = load_images(cache)
    for item in entries:
        compact = re.sub(r"\s+", " ", item.get("ocr_text", ""))[:160]
        print(f"{item['id']}\tpage={item.get('page') or '-'}\t{item.get('width') or '?'}x{item.get('height') or '?'}\tOCR={compact}")
    if not entries:
        print("未提取到嵌入图片；SmartArt、形状或矢量图请使用 render。")


def image_command(args) -> None:
    _, cache = get_cache(args)
    for item in load_images(cache):
        if item["id"] == args.id:
            print(json.dumps(item, ensure_ascii=False, indent=2))
            return
    raise SystemExit(f"未找到图片: {args.id}")


def render_command(args) -> None:
    source = ensure_source(args.source)
    if source.suffix.lower() != ".pdf":
        raise SystemExit("Word 原生渲染请通过 wps-fast-delivery 用 WPS 副本导出 PDF，再用 docread render 读取目标页。")
    _, cache = get_cache(args)
    out = cache / "rendered"
    paths = []
    for page in parse_ranges(args.pages):
        rendered = render_pdf_page(source, page, out / f"page-{page:04d}", dpi=args.dpi)
        if not rendered:
            raise SystemExit(f"PDF 第 {page} 页渲染失败")
        paths.append(str(rendered.resolve()))
    print(json.dumps({"rendered": paths}, ensure_ascii=False, indent=2))


def doctor_command(args) -> None:
    tools = ["markitdown", "docling", "pdftotext", "pdfinfo", "pdfimages", "pdftoppm", "tesseract", "rg"]
    result = {name: find_tool(name) for name in tools}
    result["render_backend"] = {"pdf": "pdftoppm", "word": "wps-fast-delivery (WPS QA copy -> PDF)"}
    result["tesseract_languages"] = available_tesseract_lang("chi_sim+eng")
    result["python"] = sys.executable
    result["version"] = VERSION
    print(json.dumps(result, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="docread", description="本地、缓存优先的 DOC/DOCX/PDF 读取工具")
    parser.add_argument("--cache-dir", help="缓存根目录；默认当前目录/.doc-cache")
    sub = parser.add_subparsers(dest="command", required=True)
    idx = sub.add_parser("index", help="解析并建立缓存")
    idx.add_argument("source")
    idx.add_argument("--engine", choices=["auto", "fast", "docling"], default="auto")
    idx.add_argument("--ocr", choices=["auto", "always", "never"], default="auto")
    idx.add_argument("--ocr-lang", default="chi_sim+eng")
    idx.add_argument("--min-page-chars", type=int, default=80)
    idx.add_argument("--image-ocr", choices=["auto", "always", "never"], default="auto")
    idx.add_argument("--force", action="store_true")
    idx.set_defaults(func=index_command)
    for name, func, help_text in [
        ("outline", outline_command, "显示目录"), ("images", images_command, "列出图片索引")
    ]:
        p = sub.add_parser(name, help=help_text); p.add_argument("source"); p.set_defaults(func=func)
    search = sub.add_parser("search", help="搜索缓存文本")
    search.add_argument("source"); search.add_argument("query")
    search.add_argument("--regex", action="store_true"); search.add_argument("--ignore-case", action="store_true")
    search.add_argument("--context", type=int, default=2)
    search.add_argument("--max-hits", "--max-results", dest="max_hits", type=int, default=20)
    search.set_defaults(func=search_command)
    show = sub.add_parser("show", help="按范围读取")
    show.add_argument("source"); group = show.add_mutually_exclusive_group()
    group.add_argument("--section"); group.add_argument("--pages"); group.add_argument("--lines")
    show.set_defaults(func=show_command)
    image = sub.add_parser("image", help="显示单张图片元数据和路径")
    image.add_argument("source"); image.add_argument("--id", required=True); image.set_defaults(func=image_command)
    render = sub.add_parser("render", help="按页渲染 PDF（Word 先通过 WPS 副本导出 PDF）")
    render.add_argument("source"); render.add_argument("--pages", required=True); render.add_argument("--dpi", type=int, default=160)
    render.set_defaults(func=render_command)
    doctor = sub.add_parser("doctor", help="检查本地依赖"); doctor.set_defaults(func=doctor_command)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
