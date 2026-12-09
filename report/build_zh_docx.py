"""Build the Chinese Word edition of the ISA407 project report from the LaTeX source content."""

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

TEAL = RGBColor(0x0F, 0x76, 0x6E)
BODY_CJK = "宋体"
BODY_LATIN = "Times New Roman"
HEAD_CJK = "黑体"
HEAD_LATIN = "Times New Roman"

REPORT_DIR = Path(__file__).resolve().parent
MD_PATH = REPORT_DIR / "output" / "ISA407_Project_Report_zh.md"
OUT_PATH = REPORT_DIR / "output" / "ISA407_Project_Report_中文版.docx"

TITLE = "证据对齐揭示了误解感知型论文问答的优势假象"
AUTHORS = "Pengfei Wang, Zhihao Qian, Mengrui Li, Jiaming Hao"
AFFIL = "ISA407 自然语言处理小组项目"
DATE = "2026 年 12 月"

COVER_LINES = ((AFFIL, 11.5), (AUTHORS, 12), (DATE, 10.5))


def set_run_font(run, size=10.5, bold=False, cjk=BODY_CJK, latin=BODY_LATIN, color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = latin
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), cjk)


def add_rich_text(paragraph, text, size=10.5, cjk=BODY_CJK, latin=BODY_LATIN):
    """Render text, honouring **bold** spans and leaving plain text untouched."""
    for chunk in re.split(r"(\*\*.+?\*\*)", text):
        if not chunk:
            continue
        bold = chunk.startswith("**") and chunk.endswith("**")
        body = chunk[2:-2] if bold else chunk
        if not body:
            continue
        run = paragraph.add_run(body)
        set_run_font(run, size=size, bold=bold, cjk=cjk, latin=latin)
    return paragraph


def add_para(doc, text, size=10.5, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
             first_indent=True, space_before=0, space_after=4, cjk=BODY_CJK,
             latin=BODY_LATIN, color=None, line=1.5):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold, cjk=cjk, latin=latin, color=color)
    return p


def add_heading(doc, text, level=1):
    sizes = {1: 14, 2: 12, 3: 11}
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14 if level == 1 else 10)
    pf.space_after = Pt(6 if level == 1 else 4)
    pf.keep_with_next = True
    pf.line_spacing = 1.4
    run = p.add_run(text)
    set_run_font(run, size=sizes[level], bold=True, cjk=HEAD_CJK, latin=HEAD_LATIN,
                 color=TEAL if level == 1 else None)
    return p


def add_table(doc, header, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0]
    for i, text in enumerate(header):
        cell = hdr.cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(text)
        set_run_font(run, size=9, bold=True, cjk=HEAD_CJK, latin=HEAD_LATIN)
        shading = cell._tc.get_or_add_tcPr().makeelement(qn("w:shd"), {})
        shading.set(qn("w:val"), "clear")
        shading.set(qn("w:fill"), "E8F1F0")
        cell._tc.get_or_add_tcPr().append(shading)
    for row in rows:
        cells = table.add_row().cells
        for i, text in enumerate(row):
            cell = cells[i]
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            add_rich_text(p, text, size=9, cjk=BODY_CJK, latin=BODY_LATIN)
    if widths:
        table.autofit = False
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_figure(doc, png_path, width_cm=15.0):
    if not png_path.exists():
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(str(png_path), width=Cm(width_cm))
    return p


def add_caption(doc, text, above=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6 if not above else 2)
    p.paragraph_format.line_spacing = 1.25
    run = p.add_run(text)
    set_run_font(run, size=9, bold=True, cjk=HEAD_CJK, latin=HEAD_LATIN)
    return p


def strip_md(text):
    text = re.sub(r"\[\^([^\]]+)\]", r"[\1]", text)
    text = text.replace("**", "").replace("*", "")
    return text.strip()


def parse_blocks(md_text):
    blocks = []
    lines = md_text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            blocks.append(("table", rows))
            continue
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            blocks.append(("h", level, stripped.lstrip("#").strip()))
            i += 1
            continue
        if re.match(r"^\d+\.\s", stripped):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s*", "", lines[i].strip()))
                i += 1
            blocks.append(("ol", items))
            continue
        if stripped.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:])
                i += 1
            blocks.append(("ul", items))
            continue
        para = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(("|", "#", "- ")) \
                and not re.match(r"^\d+\.\s", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        blocks.append(("p", " ".join(para)))
    return blocks


def main():
    md = MD_PATH.read_text(encoding="utf-8")
    blocks = parse_blocks(md)

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.8)

    normal = doc.styles["Normal"]
    normal.font.name = BODY_LATIN
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_CJK)

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(48)
    title_p.paragraph_format.space_after = Pt(16)
    title_p.paragraph_format.line_spacing = 1.35
    set_run_font(title_p.add_run(TITLE), size=18, bold=True, cjk=HEAD_CJK,
                 latin=HEAD_LATIN, color=TEAL)

    for text, size in COVER_LINES:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(6)
        set_run_font(p.add_run(text), size=size, bold=False, cjk=BODY_CJK,
                     latin=BODY_LATIN)

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    in_refs = False
    pending_table_caption = None
    first_heading = True
    for block in blocks:
        kind = block[0]
        if kind == "h":
            level, text = block[1], strip_md(block[2])
            if first_heading:
                # The Markdown title duplicates the cover page; skip it.
                first_heading = False
                if text == TITLE:
                    continue
            if text == "参考文献":
                in_refs = True
            add_heading(doc, text, level=min(level, 3))
        elif kind == "p":
            raw = block[1]
            if raw.startswith("*图") and raw.endswith("*"):
                add_figure(doc, OUT_PATH.parent / "fig_success_rates.png")
                add_caption(doc, raw.strip("*"))
                continue
            text = strip_md(raw)
            if not text:
                continue
            if text.startswith("**表") and text.endswith("**"):
                add_caption(doc, text.strip("*"), above=True)
                pending_table_caption = text
            elif in_refs:
                p = doc.add_paragraph()
                pf = p.paragraph_format
                pf.left_indent = Pt(21)
                pf.first_line_indent = Pt(-21)
                pf.space_after = Pt(4)
                pf.line_spacing = 1.3
                set_run_font(p.add_run(text), size=9.5, cjk=BODY_CJK, latin=BODY_LATIN)
            else:
                add_para(doc, text)
        elif kind == "ul":
            for item in block[1]:
                p = doc.add_paragraph()
                pf = p.paragraph_format
                pf.left_indent = Pt(21)
                pf.first_line_indent = Pt(-10.5)
                pf.space_after = Pt(3)
                pf.line_spacing = 1.5
                set_run_font(p.add_run("• " + strip_md(item)), size=10.5,
                             cjk=BODY_CJK, latin=BODY_LATIN)
        elif kind == "ol":
            for idx, item in enumerate(block[1], start=1):
                p = doc.add_paragraph()
                pf = p.paragraph_format
                pf.left_indent = Pt(21)
                pf.first_line_indent = Pt(-14)
                pf.space_after = Pt(3)
                pf.line_spacing = 1.5
                set_run_font(p.add_run(f"{idx}. " + strip_md(item)), size=10.5,
                             cjk=BODY_CJK, latin=BODY_LATIN)
        elif kind == "table":
            rows = block[1]
            header = rows[0]
            body = rows[1:]
            add_table(doc, header, body)

    doc.save(str(OUT_PATH))
    print("wrote", OUT_PATH)


if __name__ == "__main__":
    main()
