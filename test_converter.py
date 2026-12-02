import tempfile
import unittest
from pathlib import Path

from docx import Document

from converter import ConversionSettings, MarkdownToDocxConverter


def list_numbers(docx_path):
    result = []
    for p in Document(str(docx_path)).paragraphs:
        numPr = p._p.pPr.numPr if p._p.pPr is not None else None
        if numPr is not None and numPr.numId is not None:
            result.append((numPr.numId.val, p.text))
    return result


class TestConverter(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def convert(self, text, name="test.md"):
        md = self.folder / name
        md.write_text(text, encoding="utf-8")
        out = self.folder / "out" / "result.docx"
        ok, msg, _ = MarkdownToDocxConverter().convert_file(md, out)
        self.assertTrue(ok, msg)
        return out

    def test_saves_to_given_path(self):
        out = self.convert("# 제목\n\n본문")
        self.assertTrue(out.is_file())

    def test_numbered_lists_restart(self):
        out = self.convert("1. a\n2. b\n\n본문\n\n1. c\n2. d\n")
        nums = list_numbers(out)
        first = {n for n, t in nums if t in ("a", "b")}
        second = {n for n, t in nums if t in ("c", "d")}
        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 1)
        self.assertNotEqual(first, second)

    def all_text(self, docx_path):
        return "\n".join(p.text for p in Document(str(docx_path)).paragraphs)

    def test_nested_blocks_kept(self):
        md = (
            "1. 첫째\n\n   ```\n   목록안코드\n   ```\n\n"
            "> 인용\n>\n> - 인용안목록\n>\n> ### 인용안제목\n\n"
            "<div>HTML블록</div>\n"
        )
        text = self.all_text(self.convert(md))
        for word in ("목록안코드", "인용안목록", "인용안제목", "HTML블록"):
            self.assertIn(word, text)

    def test_br_tag_line_break(self):
        text = self.all_text(self.convert("첫줄<br>둘째줄"))
        self.assertIn("첫줄\n둘째줄", text)

    def test_heading_style(self):
        settings = ConversionSettings(heading_font_name="굴림", h1_size=24.0)
        md = self.folder / "h.md"
        md.write_text("# 큰제목\n\n본문", encoding="utf-8")
        out = self.folder / "h.docx"
        MarkdownToDocxConverter(settings).convert_file(md, out)
        run = Document(str(out)).paragraphs[0].runs[0]
        self.assertEqual(run.font.name, "굴림")
        self.assertEqual(run.font.size.pt, 24.0)

    def convert_with(self, settings, text):
        md = self.folder / "toc.md"
        md.write_text(text, encoding="utf-8")
        out = self.folder / "toc.docx"
        MarkdownToDocxConverter(settings).convert_file(md, out)
        return [p.text for p in Document(str(out)).paragraphs if p.text]

    def test_toc_top(self):
        texts = self.convert_with(
            ConversionSettings(toc_enabled=True, toc_exclude=["참고"]),
            "# 서론\n\n본문\n\n## 배경\n\n# 참고\n",
        )
        self.assertEqual(texts[:3], ["목차", "서론", "배경"])
        self.assertEqual(texts.count("참고"), 1)

    def test_toc_marker(self):
        texts = self.convert_with(ConversionSettings(toc_enabled=True), "표지\n\n[TOC]\n\n# 서론\n")
        self.assertEqual(texts[:3], ["표지", "목차", "서론"])
        self.assertNotIn("[TOC]", texts)

    def test_missing_file(self):
        ok, _, _ = MarkdownToDocxConverter().convert_file(self.folder / "none.md", self.folder / "x.docx")
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
