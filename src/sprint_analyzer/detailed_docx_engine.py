"""Professional Detailed Technical Review Word (.docx) Report Engine + XML Leak Auditor."""

from __future__ import annotations

import os
import re
import unicodedata
import zipfile
from pathlib import Path
from typing import Any

from PIL import Image as PILImage
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

FONT_CN = "微软雅黑"
NAVY_HEX = "1B365D"
NAVY_RGB = RGBColor(0x1B, 0x36, 0x5D)
SLATE_DARK = RGBColor(0x1E, 0x29, 0x3B)
SLATE_BODY = RGBColor(0x27, 0x34, 0x49)
SLATE_MUTED = RGBColor(0x64, 0x74, 0x8B)
WHITE_RGB = RGBColor(0xFF, 0xFF, 0xFF)
CODE_RGB = RGBColor(0x0F, 0x4C, 0x81)

PAGE_W_CM = 21.0
PAGE_H_CM = 29.7
MARGIN_LR_CM = 1.5
MARGIN_TB_CM = 1.45
USABLE_W_CM = PAGE_W_CM - 2 * MARGIN_LR_CM  # 18.0 cm
USABLE_W_IN = USABLE_W_CM / 2.54            # 7.0866 in

INLINE_RE = re.compile(r'(\*\*.*?\*\*|`[^`]+`|\*[^*\n]+\*)')


def set_run_font(run, font_name=FONT_CN, size_pt=None, bold=None, italic=None, color=None):
    run.font.name = font_name
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(attr), font_name)
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def set_cell_shading(cell, fill_hex: str):
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=46, bottom=46, left=70, right=70):
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    cell._tc.get_or_add_tcPr().append(tcMar)


def set_cell_borders(cell, top=None, bottom=None, left=None, right=None):
    tcBorders = OxmlElement("w:tcBorders")
    for side, spec in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        if spec is None:
            continue
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), spec.get("val", "single"))
        b.set(qn("w:sz"), str(spec.get("sz", 4)))
        b.set(qn("w:space"), "0")
        b.set(qn("w:color"), spec.get("color", "CBD5E1"))
        tcBorders.append(b)
    cell._tc.get_or_add_tcPr().append(tcBorders)


def set_table_borders(table, accent_hex=NAVY_HEX, color="CBD5E1", sz=4):
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz + 2}" w:space="0" w:color="{accent_hex}"/>'
        f'<w:bottom w:val="single" w:sz="{sz + 2}" w:space="0" w:color="{accent_hex}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="E2E8F0"/>'
        f'</w:tblBorders>'
    ))


def set_table_fixed_layout(table):
    table._tbl.tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))


def set_row_cant_split(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def add_bottom_border_to_paragraph(p, color_hex=NAVY_HEX, sz=10):
    p._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex}"/></w:pBdr>'
    ))


def add_page_number_fields(p):
    def _field(fld_name: str):
        for xml_str in [
            f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>',
            f'<w:instrText {nsdecls("w")} xml:space="preserve"> {fld_name} </w:instrText>',
            f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>',
            f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>',
        ]:
            r = p.add_run()
            set_run_font(r, FONT_CN, 8.5, color=SLATE_MUTED)
            r._r.append(parse_xml(xml_str))
    r1 = p.add_run("第 ")
    set_run_font(r1, FONT_CN, 8.5, color=SLATE_MUTED)
    _field("PAGE")
    r2 = p.add_run(" 页  /  共 ")
    set_run_font(r2, FONT_CN, 8.5, color=SLATE_MUTED)
    _field("NUMPAGES")
    r3 = p.add_run(" 页")
    set_run_font(r3, FONT_CN, 8.5, color=SLATE_MUTED)


def clean_inline_math_and_links(text: str) -> str:
    text = re.sub(r'\$I\s*=\s*\\sum\s*m\s*r\^2\$', "I = ∑ m·r²", text)
    text = re.sub(r'\\Delta', "Δ", text)
    text = re.sub(r'\\times', "×", text)
    text = re.sub(r'\\pm', "±", text)
    text = re.sub(r'\\approx', "≈", text)
    text = re.sub(r'\\leq?', "≤", text)
    text = re.sub(r'\\geq?', "≥", text)
    text = re.sub(r'\$([^$\n]+)\$', lambda m: m.group(1).replace(r'\text{', "").replace("}", "").replace(r'\;', " "), text)
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    return text


def add_formatted_runs(p, text: str, base_size=9.2, base_color=SLATE_BODY, base_bold=False, base_italic=False):
    text = clean_inline_math_and_links(text)
    parts = re.split(r'<br\s*/?>', text)
    for idx, part in enumerate(parts):
        if idx > 0:
            p.add_run().add_break()
        pos = 0
        for m in INLINE_RE.finditer(part):
            if m.start() > pos:
                r = p.add_run(part[pos:m.start()])
                set_run_font(r, FONT_CN, base_size, bold=base_bold, italic=base_italic, color=base_color)
            tok = m.group(0)
            if tok.startswith("**") and tok.endswith("**"):
                add_formatted_runs(p, tok[2:-2], base_size, base_color, True, base_italic)
            elif tok.startswith("`") and tok.endswith("`"):
                r = p.add_run(tok[1:-1])
                set_run_font(r, FONT_CN, max(base_size - 0.2, 7.0), bold=base_bold, italic=False,
                             color=(WHITE_RGB if base_color == WHITE_RGB else CODE_RGB))
            elif tok.startswith("*") and tok.endswith("*"):
                add_formatted_runs(p, tok[1:-1], base_size, base_color, base_bold, True)
            pos = m.end()
        if pos < len(part):
            r = p.add_run(part[pos:])
            set_run_font(r, FONT_CN, base_size, bold=base_bold, italic=base_italic, color=base_color)


def _visual_len(s: str) -> float:
    s = re.sub(r'\*\*|`|\*', "", clean_inline_math_and_links(s))
    s = re.sub(r'<br\s*/?>', "\n", s)
    max_w = 0.0
    for ln in s.split("\n"):
        w = sum(1.75 if unicodedata.east_asian_width(ch) in ("W", "F") else 0.92 for ch in ln)
        max_w = max(max_w, w)
    return max(max_w, 3.0)


def _compute_col_widths(rows: list[list[str]], total_cm: float) -> list[float]:
    ncols = len(rows[0])
    col_scores = []
    for c in range(ncols):
        hw = _visual_len(rows[0][c])
        bws = [_visual_len(r[c]) for r in rows[1:] if c < len(r)]
        avg_b = (sum(bws) / len(bws)) if bws else hw
        max_b = max(bws) if bws else hw
        eff = max(hw * 0.65, avg_b * 0.72 + max_b * 0.28)
        col_scores.append(eff ** 0.78)
    min_cm = 0.92 if ncols >= 11 else (1.05 if ncols >= 9 else (1.35 if ncols >= 6 else 1.80))
    s = sum(col_scores)
    widths = [max(min_cm, total_cm * sc / s) for sc in col_scores]
    scale = total_cm / sum(widths)
    return [w * scale for w in widths]


def add_styled_table(doc, rows: list[list[str]], alignments: list[str], accent_hex=NAVY_HEX):
    ncols = len(rows[0])
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_fixed_layout(table)
    set_table_borders(table, accent_hex=accent_hex)

    widths_cm = _compute_col_widths(rows, USABLE_W_CM)
    if ncols >= 11:
        font_sz, pad_lr, pad_tb = 6.9, 32, 32
    elif ncols >= 9:
        font_sz, pad_lr, pad_tb = 7.3, 38, 36
    elif ncols >= 6:
        font_sz, pad_lr, pad_tb = 7.9, 48, 40
    elif ncols == 5:
        font_sz, pad_lr, pad_tb = 8.3, 56, 44
    else:
        font_sz, pad_lr, pad_tb = 8.7, 68, 44

    tblGrid = table._tbl.tblGrid
    for ch in list(tblGrid):
        tblGrid.remove(ch)
    for w_cm in widths_cm:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w_cm * 566.929))))
        tblGrid.append(gc)

    for r_idx, row_data in enumerate(rows):
        row = table.rows[r_idx]
        set_row_cant_split(row)
        is_header = (r_idx == 0)
        if is_header:
            set_row_header(row)
        is_summary = (not is_header and any(k in str(row_data[0]) for k in ["汇总", "总计", "平均"]))

        for c_idx in range(ncols):
            cell = row.cells[c_idx]
            w_cm = widths_cm[c_idx]
            cell.width = Cm(w_cm)
            tcW = OxmlElement("w:tcW")
            tcW.set(qn("w:w"), str(int(round(w_cm * 566.929))))
            tcW.set(qn("w:type"), "dxa")
            cell._tc.get_or_add_tcPr().append(tcW)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell, top=pad_tb, bottom=pad_tb, left=pad_lr, right=pad_lr)

            if is_header:
                set_cell_shading(cell, accent_hex)
            elif is_summary:
                set_cell_shading(cell, "E2ECF7")
            elif r_idx % 2 == 0:
                set_cell_shading(cell, "F6F9FC")

            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.13

            align = alignments[c_idx] if c_idx < len(alignments) else "left"
            if is_header or align == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif align == "right":
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT

            txt = row_data[c_idx] if c_idx < len(row_data) else ""
            if is_header:
                add_formatted_runs(p, txt, base_size=font_sz, base_color=WHITE_RGB, base_bold=True)
            elif is_summary:
                add_formatted_runs(p, txt, base_size=font_sz, base_color=NAVY_RGB, base_bold=True)
            else:
                add_formatted_runs(p, txt, base_size=font_sz, base_color=SLATE_BODY,
                                   base_bold=(c_idx == 0 and ncols <= 5))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_callout_box(doc, lines: list[str], kind="QUOTE", accent_hex=NAVY_HEX):
    styles = {
        "IMPORTANT": ("1D4ED8", "EFF6FF", "重要发现", RGBColor(0x1E, 0x3A, 0x8A)),
        "TIP":       ("059669", "ECFDF5", "实战建议", RGBColor(0x06, 0x5F, 0x46)),
        "WARNING":   ("D97706", "FFFBEB", "安全警示", RGBColor(0x92, 0x40, 0x0E)),
        "QUOTE":     (accent_hex, "F8FAFC", None,     SLATE_DARK),
    }
    border_hex, fill_hex, badge, title_rgb = styles.get(kind, styles["QUOTE"])

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_fixed_layout(tbl)
    cell = tbl.rows[0].cells[0]
    cell.width = Cm(USABLE_W_CM)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(int(round(USABLE_W_CM * 566.929))))
    tcW.set(qn("w:type"), "dxa")
    cell._tc.get_or_add_tcPr().append(tcW)
    set_row_cant_split(tbl.rows[0])
    set_cell_shading(cell, fill_hex)
    set_cell_margins(cell, top=60, bottom=60, left=130, right=110)
    set_cell_borders(
        cell,
        top={"val": "single", "sz": 4, "color": "E2E8F0"},
        bottom={"val": "single", "sz": 4, "color": "E2E8F0"},
        right={"val": "single", "sz": 4, "color": "E2E8F0"},
        left={"val": "single", "sz": 24, "color": border_hex},
    )

    first = True
    if badge:
        p0 = cell.paragraphs[0]
        p0.paragraph_format.space_after = Pt(2.5)
        rb = p0.add_run(f"【{badge}】")
        set_run_font(rb, FONT_CN, 9.3, bold=True, color=title_rgb)
        first = False

    for raw_ln in lines:
        ln = raw_ln.strip()
        if not ln:
            continue
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_before = Pt(1.2)
        p.paragraph_format.space_after = Pt(1.8)
        p.paragraph_format.line_spacing = 1.20
        if ln.startswith("- "):
            p.paragraph_format.left_indent = Cm(0.45)
            p.paragraph_format.first_line_indent = Cm(-0.30)
            r_bul = p.add_run("▪ ")
            set_run_font(r_bul, FONT_CN, 8.7, bold=True, color=title_rgb)
            add_formatted_runs(p, ln[2:], base_size=8.7, base_color=SLATE_BODY)
        else:
            add_formatted_runs(p, ln, base_size=8.7, base_color=SLATE_BODY)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_figure_block(doc, img_path: str | Path, caption_text: str, accent_hex=NAVY_HEX, max_h_in=5.0):
    img_path = str(img_path)
    if not os.path.exists(img_path):
        raise FileNotFoundError(f"Missing figure: {img_path}")
    with PILImage.open(img_path) as im:
        iw, ih = im.size
    aspect = ih / iw
    w_in = USABLE_W_IN
    h_in = w_in * aspect
    if h_in > max_h_in:
        h_in = max_h_in
        w_in = h_in / aspect

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(5)
    p_img.paragraph_format.space_after = Pt(2.5)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Inches(w_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.keep_with_next = True
    rc = p_cap.add_run(caption_text)
    set_run_font(rc, FONT_CN, 8.8, bold=True, color=RGBColor.from_string(accent_hex))


def _parse_table_block(lines: list[str]) -> tuple[list[list[str]], list[str]]:
    rows, alignments = [], []
    for i, ln in enumerate(lines):
        raw = ln.strip()
        if raw.startswith("|"):
            raw = raw[1:]
        if raw.endswith("|"):
            raw = raw[:-1]
        cells = [c.strip() for c in raw.split("|")]
        if i == 1 and all(re.match(r'^:?-{2,}:?$', c) for c in cells if c):
            for c in cells:
                if c.startswith(":") and c.endswith(":"):
                    alignments.append("center")
                elif c.endswith(":"):
                    alignments.append("right")
                else:
                    alignments.append("left")
            continue
        rows.append(cells)
    if not alignments and rows:
        alignments = ["left"] * len(rows[0])
    return rows, alignments


def build_detailed_word_from_markdown(
    md_path: str | Path,
    meta: dict[str, Any],
    fig_map: list[tuple[str, str, str]],
    out_docx: str | Path,
) -> Path:
    """Compile a detailed technical Markdown review report + cover metadata + figures into an A4 .docx."""
    lines = Path(md_path).read_text(encoding="utf-8").splitlines()
    doc = Document()
    accent = meta["accent_hex"]
    soft_rgb = meta["soft_rgb"]
    if isinstance(soft_rgb, str):
        soft_rgb = RGBColor.from_string(soft_rgb)

    sec = doc.sections[0]
    sec.page_width = Cm(PAGE_W_CM)
    sec.page_height = Cm(PAGE_H_CM)
    sec.left_margin = Cm(MARGIN_LR_CM)
    sec.right_margin = Cm(MARGIN_LR_CM)
    sec.top_margin = Cm(MARGIN_TB_CM)
    sec.bottom_margin = Cm(MARGIN_TB_CM)
    sec.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = FONT_CN
    normal.font.size = Pt(9.2)
    normal.font.color.rgb = SLATE_BODY
    rFonts = normal._element.get_or_add_rPr().find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        normal._element.get_or_add_rPr().insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(attr), FONT_CN)

    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hp.add_run(f"4K 60fps 固定机位高速跑生物力学深度复盘报告  |  {meta['video_label']}（{meta['athlete_desc']}）")
    set_run_font(rh, FONT_CN, 8.0, color=SLATE_MUTED)
    add_bottom_border_to_paragraph(hp, "CBD5E1", sz=4)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_fields(fp)

    # Cover banner
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    banner.autofit = False
    set_table_fixed_layout(banner)
    bc = banner.rows[0].cells[0]
    bc.width = Cm(USABLE_W_CM)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(int(round(USABLE_W_CM * 566.929))))
    tcW.set(qn("w:type"), "dxa")
    bc._tc.get_or_add_tcPr().append(tcW)
    set_cell_shading(bc, NAVY_HEX)
    set_cell_margins(bc, top=190, bottom=190, left=200, right=200)
    set_cell_borders(bc, bottom={"val": "single", "sz": 28, "color": accent})

    p0 = bc.paragraphs[0]
    p0.paragraph_format.space_after = Pt(5)
    r0 = p0.add_run(f"4K 60FPS SPRINT BIOMECHANICS TECHNICAL REVIEW  ·  {meta['video_label'].upper()}")
    set_run_font(r0, FONT_CN, 9.0, bold=True, color=soft_rgb)

    p1 = bc.add_paragraph()
    p1.paragraph_format.space_after = Pt(7)
    p1.paragraph_format.line_spacing = 1.18
    r1 = p1.add_run("4K 60fps 固定机位高速跑\n深度生物力学与技术复盘报告")
    set_run_font(r1, FONT_CN, 22, bold=True, color=WHITE_RGB)

    p2 = bc.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run(f"分析对象：{meta['video_label']} · {meta['athlete_desc']}  |  专业详尽版")
    set_run_font(r2, FONT_CN, 10.0, color=RGBColor(0xE2, 0xE8, 0xF0))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(8)
    sp.paragraph_format.space_after = Pt(3)

    meta_rows = [
        ["档案项目", "实测参数与复盘配置"],
        ["源视频文件", meta["source_filename"]],
        ["分辨率与帧率", meta["resolution_fps"]],
        ["时长与总帧数", meta["duration_frames"]],
        ["受测对象识别", meta["athlete_desc"]],
        ["核心方法体系", "原生 4K 逐帧提取 + ffprobe 精确毫秒时间戳 + 48 kHz 音轨脚步声互证 + 1:1 4K 解剖网格核验"],
        ["报告编制日期", meta.get("report_date", "2026 年")],
    ]
    add_styled_table(doc, meta_rows, ["left", "left"], accent_hex=NAVY_HEX)
    add_callout_box(doc, [meta["summary_verdict"]], kind="IMPORTANT", accent_hex=accent)

    # 3 executive summary cards
    cards = meta.get("key_metrics_cards", [])
    if cards:
        ct = doc.add_table(rows=1, cols=len(cards))
        ct.alignment = WD_TABLE_ALIGNMENT.CENTER
        ct.autofit = False
        set_table_fixed_layout(ct)
        cw = USABLE_W_CM / len(cards)
        tblGrid = ct._tbl.tblGrid
        for ch in list(tblGrid):
            tblGrid.remove(ch)
        for _ in cards:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(cw * 566.929))))
            tblGrid.append(gc)
        set_row_cant_split(ct.rows[0])
        for i, (ctitle, ccol, cbg, clines) in enumerate(cards):
            cell = ct.rows[0].cells[i]
            cell.width = Cm(cw)
            tcW = OxmlElement("w:tcW")
            tcW.set(qn("w:w"), str(int(round(cw * 566.929))))
            tcW.set(qn("w:type"), "dxa")
            cell._tc.get_or_add_tcPr().append(tcW)
            set_cell_shading(cell, cbg)
            set_cell_margins(cell, top=70, bottom=70, left=80, right=80)
            set_cell_borders(
                cell,
                top={"val": "single", "sz": 18, "color": ccol},
                bottom={"val": "single", "sz": 5, "color": "CBD5E1"},
                left={"val": "single", "sz": 5, "color": "CBD5E1"},
                right={"val": "single", "sz": 5, "color": "CBD5E1"},
            )
            pc0 = cell.paragraphs[0]
            pc0.paragraph_format.space_after = Pt(3.5)
            rc0 = pc0.add_run(ctitle)
            set_run_font(rc0, FONT_CN, 9.3, bold=True, color=RGBColor.from_string(ccol))
            for ln in clines:
                pl = cell.add_paragraph()
                pl.paragraph_format.space_before = Pt(0.8)
                pl.paragraph_format.space_after = Pt(1.8)
                pl.paragraph_format.line_spacing = 1.15
                add_formatted_runs(pl, f"• {ln}", base_size=8.1, base_color=SLATE_BODY)

    doc.add_page_break()

    i, n = 0, len(lines)
    while i < n and not lines[i].startswith("## "):
        i += 1

    embedded_figs: set[str] = set()
    fig_lookup = {k: (p, cap) for k, p, cap in fig_map}

    while i < n:
        ln = lines[i]
        stripped = ln.strip()
        if not stripped or stripped == "---":
            i += 1
            continue

        img_m = re.match(r'^!\[(.*?)\]\((.*?)\)$', stripped)
        if img_m:
            cap = img_m.group(1).strip()
            raw_p = img_m.group(2).strip()
            bn = os.path.basename(raw_p)
            if bn in fig_lookup:
                fpath, def_cap = fig_lookup[bn]
                add_figure_block(doc, fpath, cap or def_cap, accent_hex=accent, max_h_in=4.9)
                embedded_figs.add(bn)
            elif os.path.exists(raw_p):
                add_figure_block(doc, raw_p, cap, accent_hex=accent, max_h_in=4.9)
                embedded_figs.add(bn)
            i += 1
            continue

        if stripped.startswith("## "):
            title = stripped[3:].strip()
            if any(title.startswith(pref) for pref in ("三、", "3.", "五、", "5.", "六、", "6.")):
                doc.add_page_break()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(4.5)
            p.paragraph_format.keep_with_next = True
            add_formatted_runs(p, title, base_size=14.0, base_color=NAVY_RGB, base_bold=True)
            add_bottom_border_to_paragraph(p, accent, sz=10)
            i += 1
            continue

        if stripped.startswith("### "):
            title = stripped[4:].strip()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(7.5)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.keep_with_next = True
            rb = p.add_run("▍ ")
            set_run_font(rb, FONT_CN, 11.0, bold=True, color=RGBColor.from_string(accent))
            add_formatted_runs(p, title, base_size=11.0, base_color=NAVY_RGB, base_bold=True)
            i += 1
            continue

        if stripped.startswith("#### "):
            title = stripped[5:].strip()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            add_formatted_runs(p, title, base_size=10.0, base_color=SLATE_DARK, base_bold=True)
            i += 1
            continue

        if stripped.startswith("|"):
            tbl_lns = []
            while i < n and lines[i].strip().startswith("|"):
                tbl_lns.append(lines[i])
                i += 1
            rows, aligns = _parse_table_block(tbl_lns)
            if rows:
                add_styled_table(doc, rows, aligns, accent_hex=NAVY_HEX)
            continue

        if stripped.startswith(">"):
            bq_lns = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lns.append(lines[i].strip()[1:].strip())
                i += 1
            kind = "QUOTE"
            if bq_lns:
                ma = re.match(r'^\[!(IMPORTANT|TIP|WARNING|NOTE|CAUTION)\]\s*(.*)$', bq_lns[0])
                if ma:
                    kind = ma.group(1)
                    rest = ma.group(2).strip()
                    bq_lns = ([rest] if rest else []) + bq_lns[1:]
            add_callout_box(doc, bq_lns, kind=kind, accent_hex=accent)
            continue

        num_m = re.match(r'^(\s*)(\d+)\.\s+(.*)$', ln)
        if num_m:
            lvl = 1 if len(num_m.group(1)) >= 2 else 0
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.55 + lvl * 0.50)
            p.paragraph_format.first_line_indent = Cm(-0.42)
            p.paragraph_format.space_before = Pt(1.0)
            p.paragraph_format.space_after = Pt(1.8)
            p.paragraph_format.line_spacing = 1.18
            rn = p.add_run(f"{num_m.group(2)}. ")
            set_run_font(rn, FONT_CN, 8.9, bold=True, color=NAVY_RGB)
            add_formatted_runs(p, num_m.group(3), base_size=8.9, base_color=SLATE_BODY)
            i += 1
            continue

        bul_m = re.match(r'^(\s*)-\s+(.*)$', ln)
        if bul_m:
            lvl = 1 if len(bul_m.group(1)) >= 2 else 0
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.55 + lvl * 0.50)
            p.paragraph_format.first_line_indent = Cm(-0.34)
            p.paragraph_format.space_before = Pt(1.0)
            p.paragraph_format.space_after = Pt(1.8)
            p.paragraph_format.line_spacing = 1.18
            rm = p.add_run("◦ " if lvl >= 1 else "▪ ")
            set_run_font(rm, FONT_CN, 8.9, bold=True, color=(RGBColor.from_string(accent) if lvl == 0 else SLATE_MUTED))
            add_formatted_runs(p, bul_m.group(2), base_size=8.9, base_color=SLATE_BODY)
            i += 1
            continue

        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(1.5)
        p.paragraph_format.space_after = Pt(3.5)
        p.paragraph_format.line_spacing = 1.22
        add_formatted_runs(p, stripped, base_size=9.1, base_color=SLATE_BODY)
        i += 1

    missing_figs = [(k, p, cap) for k, p, cap in fig_map if k not in embedded_figs]
    if missing_figs:
        doc.add_page_break()
        ph = doc.add_paragraph()
        ph.paragraph_format.space_before = Pt(6)
        ph.paragraph_format.space_after = Pt(5)
        ph.paragraph_format.keep_with_next = True
        add_formatted_runs(ph, "附：4K 高清运动表现可视化分析图谱全集", base_size=14.0, base_color=NAVY_RGB, base_bold=True)
        add_bottom_border_to_paragraph(ph, accent, sz=10)
        for _, fpath, cap in missing_figs:
            add_figure_block(doc, fpath, cap, accent_hex=accent, max_h_in=4.85)

    out_path = Path(out_docx)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path


def audit_docx(docx_path: str | Path) -> dict[str, Any]:
    """Audit a generated .docx for embedded media count and leaked raw Markdown/HTML/LaTeX tokens."""
    docx_path = Path(docx_path)
    with zipfile.ZipFile(docx_path) as z:
        media = sorted(n for n in z.namelist() if n.startswith("word/media/"))
    d = Document(str(docx_path))
    all_txt = "\n".join(p.text for p in d.paragraphs)
    for t in d.tables:
        for row in t.rows:
            for cell in row.cells:
                all_txt += "\n" + cell.text
    leaks = {}
    for name, pat in [
        ("raw_bold", r"\*\*"),
        ("raw_backtick", r"`"),
        ("raw_br", r"<br"),
        ("raw_file_uri", r"file:///"),
        ("raw_dollar", r"\$"),
        ("raw_alert", r"\[!"),
    ]:
        cnt = len(re.findall(pat, all_txt))
        if cnt > 0:
            leaks[name] = cnt
    return {
        "file": docx_path.name,
        "size_mb": round(docx_path.stat().st_size / (1024 * 1024), 2),
        "media_count": len(media),
        "paragraphs": len(d.paragraphs),
        "tables": len(d.tables),
        "leaks": leaks,
        "passed": len(leaks) == 0,
    }
