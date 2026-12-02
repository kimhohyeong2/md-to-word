import re
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import mistune
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Mm, Pt, RGBColor


@dataclass
class ConversionSettings:
    font_name: str = "돋움"
    font_size: float = 11.0
    line_spacing: float = 1.15
    margin_top: float = 20.0
    margin_bottom: float = 20.0
    margin_left: float = 20.0
    margin_right: float = 20.0
    heading_font_name: str = ""
    h1_size: float = 19.0
    h2_size: float = 16.0
    h3_size: float = 14.0
    toc_enabled: bool = False
    toc_exclude: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversionSettings":
        return cls(
            font_name=str(data.get("font_name", "돋움")),
            font_size=float(data.get("font_size", 11.0)),
            line_spacing=float(data.get("line_spacing", 1.15)),
            margin_top=float(data.get("margin_top", 20.0)),
            margin_bottom=float(data.get("margin_bottom", 20.0)),
            margin_left=float(data.get("margin_left", 20.0)),
            margin_right=float(data.get("margin_right", 20.0)),
            heading_font_name=str(data.get("heading_font_name", "")),
            h1_size=float(data.get("h1_size", 19.0)),
            h2_size=float(data.get("h2_size", 16.0)),
            h3_size=float(data.get("h3_size", 14.0)),
            toc_enabled=bool(data.get("toc_enabled", False)),
            toc_exclude=[str(t) for t in data.get("toc_exclude", [])],
        )


class MarkdownToDocxConverter:
    def __init__(self, settings: Optional[ConversionSettings] = None):
        self.settings = settings or ConversionSettings()
        self.md_parser = mistune.create_markdown(
            renderer="ast",
            plugins=["table", "strikethrough"],
        )
        self._warnings: List[str] = []
        self._toc: Optional[List[Tuple[int, str]]] = None

    def read_markdown(self, md_path: Path) -> str:
        path = Path(md_path)
        if not path.is_file():
            raise FileNotFoundError(f"파일을 찾을 수 없습니다: {path}")

        for encoding in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
            try:
                return path.read_text(encoding=encoding)
            except UnicodeDecodeError:
                continue
        raise UnicodeDecodeError("utf-8", b"", 0, 1, f"지원하지 않는 파일 인코딩입니다: {path}")

    def parse_markdown(self, md_text: str) -> List[Dict[str, Any]]:
        tokens = self.md_parser(md_text)
        return tokens if isinstance(tokens, list) else []

    def _apply_font_to_run(
        self,
        run,
        font_size: Optional[float] = None,
        bold: bool = False,
        italic: bool = False,
        strike: bool = False,
        color: Optional[RGBColor] = None,
        font_name_override: Optional[str] = None,
    ) -> None:
        font_name = font_name_override or self.settings.font_name
        size = font_size if font_size is not None else self.settings.font_size

        run.font.name = font_name
        run.font.size = Pt(size)
        run.bold = bold
        run.italic = italic
        run.font.strike = strike
        if color is not None:
            run.font.color.rgb = color

        rPr = run._r.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = parse_xml(f'<w:rFonts {nsdecls("w")}/>')
            rPr.insert(0, rFonts)
        rFonts.set(qn("w:ascii"), font_name)
        rFonts.set(qn("w:hAnsi"), font_name)
        rFonts.set(qn("w:eastAsia"), font_name)
        rFonts.set(qn("w:cs"), font_name)

    def _configure_document(self, doc: Document) -> None:
        for section in doc.sections:
            section.top_margin = Mm(self.settings.margin_top)
            section.bottom_margin = Mm(self.settings.margin_bottom)
            section.left_margin = Mm(self.settings.margin_left)
            section.right_margin = Mm(self.settings.margin_right)

        normal_style = doc.styles["Normal"]
        normal_style.font.name = self.settings.font_name
        normal_style.font.size = Pt(self.settings.font_size)
        normal_style.paragraph_format.line_spacing = self.settings.line_spacing

        rPr = normal_style.element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = parse_xml(f'<w:rFonts {nsdecls("w")}/>')
            rPr.insert(0, rFonts)
        rFonts.set(qn("w:ascii"), self.settings.font_name)
        rFonts.set(qn("w:hAnsi"), self.settings.font_name)
        rFonts.set(qn("w:eastAsia"), self.settings.font_name)

    def _set_paragraph_spacing(self, paragraph, space_after_pt: float = 4.0) -> None:
        paragraph.paragraph_format.line_spacing = self.settings.line_spacing
        paragraph.paragraph_format.space_after = Pt(space_after_pt)

    def _get_max_content_width_emu(self, doc: Document) -> int:
        section = doc.sections[0]
        available = section.page_width - section.left_margin - section.right_margin
        return max(int(available), int(Mm(50)))

    def _insert_image(self, paragraph, img_src: str, alt_text: str, base_dir: Path, doc: Document) -> None:
        raw_path = Path(img_src)
        img_path = raw_path if raw_path.is_absolute() else (base_dir / raw_path).resolve()

        if not img_path.is_file():
            self._warnings.append(f"사진 파일을 찾을 수 없어 텍스트로 대체했습니다: {img_src}")
            run = paragraph.add_run(f"[오류로 인해 사진이 누락 되었습니다: {alt_text or img_src}]")
            self._apply_font_to_run(run, italic=True, color=RGBColor(180, 50, 50))
            return

        try:
            run = paragraph.add_run()
            shape = run.add_picture(str(img_path))
            max_width = self._get_max_content_width_emu(doc)
            if shape.width > max_width:
                ratio = max_width / float(shape.width)
                shape.width = int(max_width)
                shape.height = int(shape.height * ratio)
        except Exception as exc:
            self._warnings.append(f"사진 삽입 실패 ({img_src}): {exc}")
            run = paragraph.add_run(f"[사진 오류입니다: {alt_text or img_src}]")
            self._apply_font_to_run(run, italic=True, color=RGBColor(180, 50, 50))

    def _render_inline_tokens(
        self,
        paragraph,
        tokens: List[Dict[str, Any]],
        base_dir: Path,
        doc: Document,
        bold: bool = False,
        italic: bool = False,
        strike: bool = False,
        font_size: Optional[float] = None,
        color: Optional[RGBColor] = None,
    ) -> None:
        for token in tokens:
            t_type = token.get("type")

            if t_type == "text":
                text = token.get("raw", token.get("text", ""))
                if text:
                    run = paragraph.add_run(text)
                    self._apply_font_to_run(
                        run, font_size=font_size, bold=bold, italic=italic, strike=strike, color=color
                    )

            elif t_type == "strong":
                self._render_inline_tokens(
                    paragraph,
                    token.get("children", []),
                    base_dir,
                    doc,
                    bold=True,
                    italic=italic,
                    strike=strike,
                    font_size=font_size,
                    color=color,
                )

            elif t_type == "emphasis":
                self._render_inline_tokens(
                    paragraph,
                    token.get("children", []),
                    base_dir,
                    doc,
                    bold=bold,
                    italic=True,
                    strike=strike,
                    font_size=font_size,
                    color=color,
                )

            elif t_type == "strikethrough":
                self._render_inline_tokens(
                    paragraph,
                    token.get("children", []),
                    base_dir,
                    doc,
                    bold=bold,
                    italic=italic,
                    strike=True,
                    font_size=font_size,
                    color=color,
                )

            elif t_type == "codespan":
                code_text = token.get("raw", token.get("text", ""))
                run = paragraph.add_run(code_text)
                self._apply_font_to_run(
                    run,
                    font_size=(font_size or self.settings.font_size) * 0.92,
                    bold=bold,
                    italic=italic,
                    color=RGBColor(40, 70, 120),
                    font_name_override="Consolas",
                )

            elif t_type == "link":
                attrs = token.get("attrs", {})
                url = attrs.get("url", token.get("link", ""))
                children = token.get("children", [])
                if children:
                    self._render_inline_tokens(
                        paragraph,
                        children,
                        base_dir,
                        doc,
                        bold=bold,
                        italic=italic,
                        strike=strike,
                        font_size=font_size,
                        color=RGBColor(17, 85, 204),
                    )
                if url:
                    run = paragraph.add_run(f" ({url})")
                    self._apply_font_to_run(
                        run,
                        font_size=(font_size or self.settings.font_size) * 0.9,
                        color=RGBColor(100, 100, 100),
                    )

            elif t_type == "image":
                attrs = token.get("attrs", {})
                img_src = attrs.get("url", token.get("src", ""))
                alt_children = token.get("children", [])
                alt_text = "".join(c.get("raw", c.get("text", "")) for c in alt_children)
                self._insert_image(paragraph, img_src, alt_text, base_dir, doc)

            elif t_type == "softbreak":
                run = paragraph.add_run(" ")
                self._apply_font_to_run(run, font_size=font_size)

            elif t_type == "linebreak":
                paragraph.add_run().add_break()

            elif t_type == "inline_html":
                if re.match(r"<br\s*/?>", token.get("raw", ""), re.IGNORECASE):
                    paragraph.add_run().add_break()

    def _render_heading(self, doc: Document, token: Dict[str, Any], base_dir: Path) -> None:
        attrs = token.get("attrs", {})
        level = max(1, min(int(attrs.get("level", token.get("level", 1))), 6))
        sizes = {1: self.settings.h1_size, 2: self.settings.h2_size, 3: self.settings.h3_size}
        size_delta = {4: 1.5, 5: 0.5, 6: 0.0}
        heading_size = sizes.get(level, self.settings.font_size + size_delta.get(level, 0.0))

        p = doc.add_heading(level=level)
        p.paragraph_format.line_spacing = self.settings.line_spacing
        p.paragraph_format.space_before = Pt(10 if level == 1 else 7)
        p.paragraph_format.space_after = Pt(4)

        self._render_inline_tokens(
            p,
            token.get("children", []),
            base_dir,
            doc,
            bold=True,
            font_size=heading_size,
            color=RGBColor(25, 35, 55),
        )
        if self.settings.heading_font_name:
            for run in p.runs:
                self._set_run_font_name(run, self.settings.heading_font_name)

    def _set_run_font_name(self, run, font_name: str) -> None:
        run.font.name = font_name
        rFonts = run._r.get_or_add_rPr().find(qn("w:rFonts"))
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rFonts.set(qn(attr), font_name)

    def _plain_text(self, tokens: List[Dict[str, Any]]) -> str:
        text = ""
        for token in tokens:
            if "children" in token:
                text += self._plain_text(token["children"])
            else:
                text += token.get("raw", token.get("text", ""))
        return text.strip()

    def _collect_toc(self, tokens: List[Dict[str, Any]]) -> List[Tuple[int, str]]:
        exclude = {t.strip() for t in self.settings.toc_exclude if t.strip()}
        headings = []
        for token in tokens:
            if token.get("type") == "heading":
                text = self._plain_text(token.get("children", []))
                if text and text not in exclude:
                    headings.append((int(token.get("attrs", {}).get("level", 1)), text))
        return headings

    def _render_toc(self, doc: Document, headings: List[Tuple[int, str]]) -> None:
        p = doc.add_paragraph()
        self._set_paragraph_spacing(p, space_after_pt=6.0)
        self._apply_font_to_run(p.add_run("목차"), font_size=self.settings.h2_size, bold=True)
        for level, text in headings:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Mm(6 * (level - 1))
            self._set_paragraph_spacing(p, space_after_pt=2.0)
            self._apply_font_to_run(p.add_run(text))
        doc.add_paragraph()

    def _new_list_num_id(self, doc: Document, style_name: str) -> int:
        numbering = doc.part.numbering_part.element
        base_num_id = doc.styles[style_name].element.pPr.numPr.numId.val
        abstract_id = numbering.num_having_numId(base_num_id).abstractNumId.val
        num = numbering.add_num(abstract_id)
        num.add_lvlOverride(ilvl=0).add_startOverride(1)
        return num.numId

    def _render_list(self, doc: Document, token: Dict[str, Any], base_dir: Path, depth: int = 0) -> None:
        attrs = token.get("attrs", {})
        ordered = bool(attrs.get("ordered", token.get("ordered", False)))
        style_name = "List Number" if ordered else "List Bullet"
        num_id = self._new_list_num_id(doc, style_name) if ordered else None

        for item in token.get("children", []):
            if item.get("type") != "list_item":
                continue

            wrote_primary = False
            for child in item.get("children", []):
                c_type = child.get("type")
                if c_type in ("block_text", "paragraph"):
                    if not wrote_primary:
                        p = doc.add_paragraph(style=style_name)
                        if num_id is not None:
                            numPr = p._p.get_or_add_pPr().get_or_add_numPr()
                            numPr.get_or_add_ilvl().val = 0
                            numPr.get_or_add_numId().val = num_id
                        wrote_primary = True
                    else:
                        p = doc.add_paragraph()

                    self._set_paragraph_spacing(p, space_after_pt=2.0)
                    if depth > 0:
                        p.paragraph_format.left_indent = Mm(7.0 * (depth + 1))

                    self._render_inline_tokens(p, child.get("children", []), base_dir, doc)

                elif c_type == "list":
                    self._render_list(doc, child, base_dir, depth=depth + 1)

                else:
                    self._render_blocks(doc, [child], base_dir)

    def _render_table(self, doc: Document, token: Dict[str, Any], base_dir: Path) -> None:
        rows_data: List[Tuple[bool, List[Dict[str, Any]]]] = []

        for section in token.get("children", []):
            s_type = section.get("type")
            if s_type == "table_head":
                head_children = section.get("children", [])
                if head_children and head_children[0].get("type") == "table_row":
                    for row in head_children:
                        rows_data.append((True, row.get("children", [])))
                else:
                    rows_data.append((True, head_children))
            elif s_type == "table_body":
                for row in section.get("children", []):
                    if row.get("type") == "table_row":
                        rows_data.append((False, row.get("children", [])))

        if not rows_data:
            return

        num_rows = len(rows_data)
        num_cols = max(len(cells) for _, cells in rows_data)
        if num_cols == 0:
            return

        table = doc.add_table(rows=num_rows, cols=num_cols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER

        align_map = {
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT,
        }

        for r_idx, (is_header, cells) in enumerate(rows_data):
            row_cells = table.rows[r_idx].cells
            for c_idx in range(num_cols):
                cell = row_cells[c_idx]
                p = cell.paragraphs[0]
                p.paragraph_format.line_spacing = 1.1
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)

                if is_header:
                    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="EEF2F7"/>')
                    cell._tc.get_or_add_tcPr().append(shading)

                if c_idx < len(cells):
                    cell_token = cells[c_idx]
                    align = cell_token.get("attrs", {}).get("align")
                    if align in align_map:
                        p.alignment = align_map[align]

                    self._render_inline_tokens(
                        p,
                        cell_token.get("children", []),
                        base_dir,
                        doc,
                        bold=is_header,
                        font_size=max(self.settings.font_size - 0.5, 8.0),
                    )

        doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def _render_block_code(self, doc: Document, token: Dict[str, Any]) -> None:
        raw_code = token.get("raw", token.get("text", "")).rstrip("\n")
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.1
        p.paragraph_format.left_indent = Mm(4)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(6)

        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F5F6F8"/>')
        p._p.get_or_add_pPr().append(shading)

        run = p.add_run(raw_code)
        self._apply_font_to_run(
            run,
            font_size=max(self.settings.font_size - 1.0, 8.5),
            color=RGBColor(45, 45, 45),
            font_name_override="Consolas",
        )

    def _render_block_quote(self, doc: Document, token: Dict[str, Any], base_dir: Path) -> None:
        for child in token.get("children", []):
            if child.get("type") == "paragraph":
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Mm(8)
                self._set_paragraph_spacing(p, space_after_pt=4.0)
                pBdr = parse_xml(
                    f'<w:pBdr {nsdecls("w")}>'
                    f'<w:left w:val="single" w:sz="12" w:space="8" w:color="9AA5B4"/>'
                    f"</w:pBdr>"
                )
                p._p.get_or_add_pPr().append(pBdr)
                self._render_inline_tokens(
                    p,
                    child.get("children", []),
                    base_dir,
                    doc,
                    italic=True,
                    color=RGBColor(85, 95, 110),
                )
            else:
                self._render_blocks(doc, [child], base_dir)

    def _render_blocks(self, doc: Document, tokens: List[Dict[str, Any]], base_dir: Path) -> None:
        for token in tokens:
            t_type = token.get("type")

            if t_type == "heading":
                self._render_heading(doc, token, base_dir)
            elif t_type == "paragraph" and self._toc is not None and self._plain_text(token.get("children", [])) == "[TOC]":
                self._render_toc(doc, self._toc)
            elif t_type == "paragraph":
                p = doc.add_paragraph()
                self._set_paragraph_spacing(p, space_after_pt=4.0)
                self._render_inline_tokens(p, token.get("children", []), base_dir, doc)
            elif t_type == "list":
                self._render_list(doc, token, base_dir, depth=0)
            elif t_type == "table":
                self._render_table(doc, token, base_dir)
            elif t_type == "block_code":
                self._render_block_code(doc, token)
            elif t_type == "block_quote":
                self._render_block_quote(doc, token, base_dir)
            elif t_type == "thematic_break":
                p = doc.add_paragraph()
                pBdr = parse_xml(
                    f'<w:pBdr {nsdecls("w")}>'
                    f'<w:bottom w:val="single" w:sz="6" w:space="1" w:color="CCCCCC"/>'
                    f"</w:pBdr>"
                )
                p._p.get_or_add_pPr().append(pBdr)
            elif t_type == "block_html":
                text = re.sub(r"<[^>]+>", "", token.get("raw", "")).strip()
                if text:
                    p = doc.add_paragraph()
                    self._set_paragraph_spacing(p, space_after_pt=4.0)
                    run = p.add_run(text)
                    self._apply_font_to_run(run)
            elif t_type != "blank_line":
                self._warnings.append(f"지원하지 않는 형식이라 건너뛰었습니다: {t_type}")

    def convert_file(self, md_path: Path, output_path: Path) -> Tuple[bool, str, List[str]]:
        self._warnings = []
        try:
            src_path = Path(md_path).resolve()
            dest_path = Path(output_path).resolve()
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            md_text = self.read_markdown(src_path)
            tokens = self.parse_markdown(md_text)

            doc = Document()
            self._configure_document(doc)

            self._toc = self._collect_toc(tokens) if self.settings.toc_enabled else None
            has_marker = any(
                t.get("type") == "paragraph" and self._plain_text(t.get("children", [])) == "[TOC]"
                for t in tokens
            )
            if self._toc is not None and not has_marker:
                self._render_toc(doc, self._toc)

            self._render_blocks(doc, tokens, src_path.parent)

            doc.save(str(dest_path))
            return True, str(dest_path), list(self._warnings)

        except Exception as exc:
            return False, str(exc), list(self._warnings)
