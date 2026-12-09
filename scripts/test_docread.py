import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('docread', Path(__file__).with_name('docread.py'))
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class DocreadTests(unittest.TestCase):
    def search(self, cache, query='命中', **kwargs):
        args = SimpleNamespace(query=query, regex=False, ignore_case=False, context=2, max_hits=20, **kwargs)
        out = io.StringIO()
        with patch.object(d, 'get_cache', return_value=(cache / 'source.pdf', cache)), contextlib.redirect_stdout(out):
            d.search_command(args)
        return out.getvalue()

    def test_overlapping_context_keeps_later_hit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'document.md').write_text('\n'.join(['前文', '命中一', '中间', '中间', '命中二', '尾部']))
            text = self.search(root)
            self.assertIn('命中一', text)
            self.assertIn('命中二', text)
            self.assertEqual(text.count('--- L'), 1)

    def test_existing_cache_full_image_ocr_is_searchable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ocr = '前文' * 300 + '隐藏关键词' + '后文' * 300
            (root / 'document.md').write_text('正文\n  - OCR：' + ocr[:500])
            (root / 'images.jsonl').write_text(json.dumps({'id': 'img-0001', 'page': 3, 'ocr_text': ocr}))
            text = self.search(root, '隐藏关键词')
            self.assertIn('img-0001 page=3', text)
            self.assertIn('隐藏关键词', text)
            self.assertLess(len(text), 400)

    def test_doc_rejected_before_any_process_or_cache_write(self):
        with patch.object(d, 'ensure_source', return_value=Path('/tmp/source.doc')), patch.object(d, 'run') as run, patch.object(d, 'cache_root') as cache:
            with self.assertRaisesRegex(SystemExit, 'WPS'):
                d.index_command(SimpleNamespace(source='/tmp/source.doc'))
            run.assert_not_called()
            cache.assert_not_called()

    def test_word_render_routes_before_cache_access(self):
        with patch.object(d, 'ensure_source', return_value=Path('/tmp/source.docx')), patch.object(d, 'get_cache') as cache:
            with self.assertRaisesRegex(SystemExit, 'WPS'):
                d.render_command(SimpleNamespace(source='/tmp/source.docx'))
            cache.assert_not_called()

    def test_word_pages_are_not_fake_native_pages(self):
        with patch.object(d, 'get_cache', return_value=(Path('/tmp/a.docx'), Path('/tmp/cache'))):
            with self.assertRaisesRegex(SystemExit, '真实分页'):
                d.show_command(SimpleNamespace(source='/tmp/a.docx', pages='1'))

    def test_docling_respects_ocr_switches(self):
        for mode, flag in [('never', '--no-ocr'), ('always', '--force-ocr')]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                with patch.object(d, 'find_tool', return_value='/fake/docling'), patch.object(d, 'run', return_value=SimpleNamespace(returncode=1, stderr='fixture', stdout='')) as run:
                    d.docling_convert(Path('/tmp/a.pdf'), Path(tmp), 'chi_sim+eng', mode)
                    self.assertIn(flag, run.call_args.args[0])

    def test_language_detection_runs_once_per_process(self):
        d.available_tesseract_lang.cache_clear()
        with patch.object(d, 'find_tool', return_value='/fake/tesseract'), patch.object(d, 'run', return_value=SimpleNamespace(stdout='List:\nchi_sim\neng\n')) as run:
            for _ in range(4):
                self.assertEqual(d.available_tesseract_lang('chi_sim+eng'), 'chi_sim+eng')
            self.assertEqual(run.call_count, 1)
        d.available_tesseract_lang.cache_clear()

    def test_no_match_preserves_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'document.md').write_text('无相关内容')
            with self.assertRaises(SystemExit) as error:
                self.search(root)
            self.assertEqual(error.exception.code, 1)


if __name__ == '__main__':
    unittest.main()
