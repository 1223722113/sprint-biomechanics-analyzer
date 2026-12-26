"""Plain-language Personal Sprint Review & 8-Week Training Prescription Word (.docx) Engine."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path
from typing import Any

from PIL import Image as PILImage
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

from .detailed_docx_engine import (
    FONT_CN,
    NAVY_HEX,
    NAVY_RGB,
    SLATE_DARK,
    SLATE_BODY,
    SLATE_MUTED,
    WHITE_RGB,
    PAGE_W_CM,
    PAGE_H_CM,
    MARGIN_LR_CM,
    MARGIN_TB_CM,
    USABLE_W_CM,
    USABLE_W_IN,
    set_run_font,
    set_cell_shading,
    set_cell_margins,
    set_cell_borders,
    set_table_borders,
    set_table_fixed_layout,
    set_row_cant_split,
    set_row_header,
    add_bottom_border_to_paragraph,
    add_page_number_fields,
    add_formatted_runs,
)


def _visual_len(s: str) -> float:
    s = re.sub(r'\*\*|`|\*', "", s)
    s = re.sub(r'<br\s*/?>', "\n", s)
    max_w = 0.0
    for ln in s.split("\n"):
        w = sum(1.75 if unicodedata.east_asian_width(ch) in ("W", "F") else 0.92 for ch in ln)
        max_w = max(max_w, w)
    return max(max_w, 3.0)


def _compute_col_widths(rows: list[list[str]], total_cm: float, custom_ratios: list[float] | None = None) -> list[float]:
    ncols = len(rows[0])
    if custom_ratios and len(custom_ratios) == ncols:
        s = sum(custom_ratios)
        return [total_cm * r / s for r in custom_ratios]
    col_scores = []
    for c in range(ncols):
        hw = _visual_len(rows[0][c])
        bws = [_visual_len(r[c]) for r in rows[1:] if c < len(r)]
        avg_b = (sum(bws) / len(bws)) if bws else hw
        max_b = max(bws) if bws else hw
        eff = max(hw * 0.65, avg_b * 0.72 + max_b * 0.28)
        col_scores.append(eff ** 0.78)
    min_cm = 1.05 if ncols >= 9 else (1.45 if ncols >= 6 else 1.85)
    s = sum(col_scores)
    widths = [max(min_cm, total_cm * sc / s) for sc in col_scores]
    scale = total_cm / sum(widths)
    return [w * scale for w in widths]


def _add_table(doc, headers, body_rows, accent_hex=NAVY_HEX, alignments=None, col_ratios=None, zebra_hex="F6F9FC"):
    rows = [headers] + body_rows
    ncols = len(headers)
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_fixed_layout(table)
    set_table_borders(table, accent_hex=accent_hex)

    widths_cm = _compute_col_widths(rows, USABLE_W_CM, col_ratios)
    if ncols >= 9:
        font_sz, pad_lr, pad_tb = 7.4, 38, 36
    elif ncols >= 6:
        font_sz, pad_lr, pad_tb = 8.1, 48, 42
    elif ncols == 5:
        font_sz, pad_lr, pad_tb = 8.4, 58, 46
    else:
        font_sz, pad_lr, pad_tb = 8.8, 72, 48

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
                set_cell_shading(cell, zebra_hex)

            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.15

            align = alignments[c_idx] if (alignments and c_idx < len(alignments)) else ("center" if ncols >= 7 and c_idx > 0 else "left")
            if is_header or align == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif align == "right":
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT

            txt = str(row_data[c_idx]) if c_idx < len(row_data) else ""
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


def _add_callout(doc, title, lines, border_hex="1D4ED8", fill_hex="EFF6FF", title_hex="1E3A8A"):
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
    title_rgb = RGBColor.from_string(title_hex)
    first = True
    if title:
        p0 = cell.paragraphs[0]
        p0.paragraph_format.space_after = Pt(2.5)
        r0 = p0.add_run(title)
        set_run_font(r0, FONT_CN, 9.4, bold=True, color=title_rgb)
        first = False

    for ln in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_before = Pt(1.1)
        p.paragraph_format.space_after = Pt(1.8)
        p.paragraph_format.line_spacing = 1.20
        if ln.startswith("- "):
            p.paragraph_format.left_indent = Cm(0.45)
            p.paragraph_format.first_line_indent = Cm(-0.30)
            rb = p.add_run("▪ ")
            set_run_font(rb, FONT_CN, 8.8, bold=True, color=title_rgb)
            add_formatted_runs(p, ln[2:], base_size=8.8, base_color=SLATE_BODY)
        else:
            add_formatted_runs(p, ln, base_size=8.8, base_color=SLATE_BODY)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def _add_h1(doc, text, accent_hex=NAVY_HEX, page_break=False):
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    add_formatted_runs(p, text, base_size=14.2, base_color=RGBColor.from_string(accent_hex), base_bold=True)
    add_bottom_border_to_paragraph(p, accent_hex, sz=10)


def _add_h2(doc, text, accent_hex=NAVY_HEX):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3.5)
    p.paragraph_format.keep_with_next = True
    r_bar = p.add_run("▍ ")
    set_run_font(r_bar, FONT_CN, 11.2, bold=True, color=RGBColor.from_string(accent_hex))
    add_formatted_runs(p, text, base_size=11.2, base_color=NAVY_RGB, base_bold=True)


def _add_h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5.5)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.keep_with_next = True
    add_formatted_runs(p, text, base_size=10.0, base_color=SLATE_DARK, base_bold=True)


def _add_para(doc, text, space_after=4.0, size=9.3):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(1.5)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.24
    add_formatted_runs(p, text, base_size=size, base_color=SLATE_BODY)


def _add_bullets(doc, items, accent_hex=NAVY_HEX, numbered=False):
    accent_rgb = RGBColor.from_string(accent_hex)
    for idx, item in enumerate(items, 1):
        lvl = 1 if item.startswith("  ") else 0
        txt = item.strip()
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.55 + lvl * 0.50)
        p.paragraph_format.first_line_indent = Cm(-0.42 if numbered else -0.35)
        p.paragraph_format.space_before = Pt(1.2)
        p.paragraph_format.space_after = Pt(2.2)
        p.paragraph_format.line_spacing = 1.20
        prefix = f"{idx}. " if (numbered and lvl == 0) else ("◦ " if lvl >= 1 else "▪ ")
        rm = p.add_run(prefix)
        set_run_font(rm, FONT_CN, 9.0, bold=True, color=(accent_rgb if lvl == 0 else SLATE_MUTED))
        add_formatted_runs(p, txt, base_size=9.0, base_color=SLATE_BODY)


def _add_figure_with_guide(doc, img_path, caption, guide_lines, accent_hex=NAVY_HEX, max_h_in=4.95):
    if not os.path.exists(img_path):
        raise FileNotFoundError(f"Missing image: {img_path}")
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
    p_img.add_run().add_picture(str(img_path), width=Inches(w_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(3.5)
    p_cap.paragraph_format.keep_with_next = True
    rc = p_cap.add_run(caption)
    set_run_font(rc, FONT_CN, 8.8, bold=True, color=RGBColor.from_string(accent_hex))

    if guide_lines:
        _add_callout(doc, "【大白话看图解读】", guide_lines, border_hex=accent_hex, fill_hex="F8FAFC", title_hex=accent_hex)


def build_personal_report(cfg: dict[str, Any], out_path: str | Path) -> Path:
    """Build a complete, plain-language personal sprint review & 8-week training handbook (.docx)."""
    doc = Document()
    accent = cfg["accent_hex"]
    light_bg = cfg["light_bg"]
    soft_text = cfg["banner_sub_rgb"]
    if isinstance(soft_text, str):
        soft_text = RGBColor.from_string(soft_text)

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
    normal.font.size = Pt(9.3)
    normal.font.color.rgb = SLATE_BODY
    rFonts = normal._element.get_or_add_rPr().find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        normal._element.get_or_add_rPr().insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(attr), FONT_CN)

    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hp.add_run(f"个人高速跑技术复盘与 8 周训练处方  |  {cfg['athlete_label']}（大白话全量实战版）")
    set_run_font(rh, FONT_CN, 8.0, color=SLATE_MUTED)
    add_bottom_border_to_paragraph(hp, "CBD5E1", sz=4)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_fields(fp)

    # Cover banner (compactly calibrated to guarantee 1-page cover fit)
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
    set_cell_shading(bc, accent)
    set_cell_margins(bc, top=165, bottom=165, left=195, right=195)

    p0 = bc.paragraphs[0]
    p0.paragraph_format.space_after = Pt(4)
    r0 = p0.add_run(cfg["cover_kicker"])
    set_run_font(r0, FONT_CN, 9.0, bold=True, color=soft_text)

    p1 = bc.add_paragraph()
    p1.paragraph_format.space_after = Pt(6)
    p1.paragraph_format.line_spacing = 1.16
    r1 = p1.add_run(cfg["cover_title"])
    set_run_font(r1, FONT_CN, 20.5, bold=True, color=WHITE_RGB)

    p2 = bc.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run(cfg["cover_subtitle"])
    set_run_font(r2, FONT_CN, 9.8, color=RGBColor(0xF1, 0xF5, 0xF9))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(5)
    sp.paragraph_format.space_after = Pt(2)

    _add_table(doc, ["档案项目", "实拍核验详情"], cfg["profile_rows"],
               accent_hex=NAVY_HEX, alignments=["left", "left"], col_ratios=[1.0, 3.6], zebra_hex=light_bg)

    _add_callout(doc, "【一句话体检总评（先看这一段就明白核心）】", [cfg["one_line_verdict"]],
                 border_hex=accent, fill_hex=light_bg, title_hex=accent)

    # 3 quick cards
    ct = doc.add_table(rows=1, cols=3)
    ct.alignment = WD_TABLE_ALIGNMENT.CENTER
    ct.autofit = False
    set_table_fixed_layout(ct)
    cw = USABLE_W_CM / 3.0
    tblGrid = ct._tbl.tblGrid
    for ch in list(tblGrid):
        tblGrid.remove(ch)
    for _ in range(3):
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(cw * 566.929))))
        tblGrid.append(gc)
    set_row_cant_split(ct.rows[0])

    quick_cards = [
        ("你的三大好底子（千万保留）", "059669", "ECFDF5", cfg["quick_strengths"]),
        ("最拖慢你的三大毛病（优先改）", "DC2626", "FEF2F2", cfg["quick_flaws"]),
        ("坚持练 4–8 周的验收目标", "1D4ED8", "EFF6FF", cfg["quick_targets"]),
    ]
    for idx, (ctitle, ccol, cbg, clines) in enumerate(quick_cards):
        cell = ct.rows[0].cells[idx]
        cell.width = Cm(cw)
        tcW = OxmlElement("w:tcW")
        tcW.set(qn("w:w"), str(int(round(cw * 566.929))))
        tcW.set(qn("w:type"), "dxa")
        cell._tc.get_or_add_tcPr().append(tcW)
        set_cell_shading(cell, cbg)
        set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
        set_cell_borders(
            cell,
            top={"val": "single", "sz": 18, "color": ccol},
            bottom={"val": "single", "sz": 5, "color": "CBD5E1"},
            left={"val": "single", "sz": 5, "color": "CBD5E1"},
            right={"val": "single", "sz": 5, "color": "CBD5E1"},
        )
        pt0 = cell.paragraphs[0]
        pt0.paragraph_format.space_after = Pt(3)
        rt0 = pt0.add_run(ctitle)
        set_run_font(rt0, FONT_CN, 9.3, bold=True, color=RGBColor.from_string(ccol))
        for ln in clines:
            pl = cell.add_paragraph()
            pl.paragraph_format.space_before = Pt(0.5)
            pl.paragraph_format.space_after = Pt(1.8)
            pl.paragraph_format.line_spacing = 1.14
            add_formatted_runs(pl, f"• {ln}", base_size=8.1, base_color=SLATE_BODY)

    sp_c = doc.add_paragraph()
    sp_c.paragraph_format.space_before = Pt(6)
    sp_c.paragraph_format.space_after = Pt(2)
    rc_h = sp_c.add_run("这份手册怎么用？（5 个部分一目了然）")
    set_run_font(rc_h, FONT_CN, 10.0, bold=True, color=NAVY_RGB)
    guide_toc = [
        "第一部分：视频全貌与你的身体“体检表”——还原视频里的每个细节，用大白话看懂你的速度、步频、左右脚差别和脚步声秘密",
        "第二部分：看图识动作（含 30 秒小白图例）——直接看你的 3 张 4K 高清实拍分析图，眼见为实找到问题出在哪一帧",
        "第三部分：高速跑全流程 + 每一步 6 个环节拆解——从起跑到后程、从落脚到摆臂，逐一告诉你“怎么改”和“跑步时脑子里念什么口令”",
        "第四部分：你的技术优势与改错先后顺序——先改哪条提速最快、最防拉伤，绝不眉毛胡子一把抓",
        "第五部分：专为你定制的 8 周全套训练处方——力量（练硬弹簧）、技术（跑道改动作）、体能（冲刺与耐力）+ 每周打勾课表 + 换鞋与复测指南",
    ]
    accent_rgb_cov = RGBColor.from_string(accent)
    for item in guide_toc:
        pt = doc.add_paragraph()
        pt.paragraph_format.left_indent = Cm(0.50)
        pt.paragraph_format.first_line_indent = Cm(-0.32)
        pt.paragraph_format.space_before = Pt(0.6)
        pt.paragraph_format.space_after = Pt(1.2)
        pt.paragraph_format.line_spacing = 1.14
        rm = pt.add_run("▪ ")
        set_run_font(rm, FONT_CN, 8.5, bold=True, color=accent_rgb_cov)
        add_formatted_runs(pt, item, base_size=8.5, base_color=SLATE_BODY)
    doc.add_page_break()

    # Part 1
    _add_h1(doc, "一、视频全貌与你的跑步“体检报告”", accent_hex=accent)
    _add_h2(doc, "1.1 视频里拍到了什么？（画面与声音细节全清点）", accent_hex=accent)
    _add_bullets(doc, cfg["scene_inventory"], accent_hex=accent, numbered=True)
    _add_callout(doc, "【为什么要特别提你的鞋子与装备？】", [cfg["shoe_note"]],
                 border_hex="D97706", fill_hex="FFFBEB", title_hex="92400E")
    _add_h2(doc, "1.2 你的核心跑步数据体检表（大白话解读版）", accent_hex=accent)
    _add_table(doc, ["体检项目（大白话解释）", "你的实测表现", "高手/好跑姿参考", "这对你意味着什么？"],
               cfg["summary_metrics_rows"], accent_hex=accent, alignments=["left", "center", "center", "left"],
               col_ratios=[1.4, 1.35, 1.15, 2.3], zebra_hex=light_bg)
    _add_h2(doc, "1.3 逐帧记录：画面里你跑过的每一步详单", accent_hex=accent)
    _add_para(doc, cfg["step_table_intro"], size=8.9)
    _add_table(doc, cfg["step_headers"], cfg["step_rows"], accent_hex=NAVY_HEX,
               alignments=cfg.get("step_aligns"), zebra_hex="F6F9FC")
    _add_callout(doc, "【关键动作姿态实测数字（帮你和 4K 画面一一对上号）】", cfg["key_pose_notes"],
                 border_hex=NAVY_HEX, fill_hex="F8FAFC", title_hex=NAVY_HEX)

    # Part 2
    _add_h1(doc, "二、看图识动作：你的 3 张 4K 高清实拍分析图", accent_hex=accent, page_break=True)
    _add_callout(doc, "【30 秒看懂图上所有英文小标签（小白对照表）】", [
        "- **F176 / t=2.92s**：表示视频第 176 帧（第 2.92 秒），每 1 帧间隔约 0.017 秒，可拖进度条对照查看。",
        "- **TD（触地瞬间）**：脚底刚挨到跑道的那一刻——最容易看出有没有“迈太远踩刹车”或“脚跟先砸地”。",
        "- **MS（垂直支撑）**：身体正好压在支撑脚正上方、最吃劲的那一刻——最容易看出脚后跟有没有塌下去、膝盖软不软。",
        "- **TO（蹬离瞬间）**：脚尖刚要离开地面那一刻——最容易看出有没有在屁股后面死命蹬直腿拖时间。",
        "- **GCT（踩地耗时） / FT（腾空时间）**：脚粘在地上的时间 vs 人飞在空中的时间。高速跑想快，必须“踩得越短、弹得越脆”！",
        "- **Casting（前甩小腿）**：脚还没落地就忍不住把小腿往前踢出去，这是造成“落地踩刹车”的常见元凶。",
    ], border_hex="059669", fill_hex="ECFDF5", title_hex="065F46")
    for fig in cfg["figures"]:
        _add_figure_with_guide(doc, fig["path"], fig["caption"], fig["guide"], accent_hex=accent, max_h_in=fig.get("max_h", 4.85))

    # Part 3
    _add_h1(doc, "三、高速跑全过程与每一步 6 大环节逐一拆解", accent_hex=accent, page_break=True)
    _add_h2(doc, "3.1 先看大局：整趟高速跑 4 个阶段，你现在处在什么位置？", accent_hex=accent)
    _add_table(doc, ["整趟冲刺阶段", "这个阶段本来该怎么跑？", "结合你视频里的表现，需要注意什么？"],
               cfg["macro_phases_rows"], accent_hex=NAVY_HEX, alignments=["left", "left", "left"],
               col_ratios=[1.1, 2.2, 2.7], zebra_hex="F6F9FC")
    _add_h2(doc, "3.2 放大每一步：6 个核心动作环节 + 摆臂与上身逐一复盘", accent_hex=accent)
    _add_para(doc, "高速跑其实就是把下面 6 个动作像齿轮一样不断循环。只要其中 1 个环节卡壳，后面 5 个都会跟着变形。下面逐个对照你的视频画面，给你讲透问题和“一念就能照着改”的跑步口令：", size=9.1)
    for ph in cfg["micro_phases"]:
        _add_h3(doc, ph["title"])
        _add_table(
            doc, ["维度", "详细复盘与实操指南"],
            [
                ["视频里你真实怎么跑的", ph["observed"]],
                ["好跑姿标准 & 你的差距", ph["gap"]],
                ["为什么会这样（大白话根因）", ph["cause"]],
                ["怎么改 + 跑步默念口令", ph["fix_cue"]],
            ],
            accent_hex=accent, alignments=["left", "left"], col_ratios=[1.25, 4.75], zebra_hex=light_bg,
        )

    # Part 4
    _add_h1(doc, "四、你的技术好底子与改错先后顺序", accent_hex=accent, page_break=False)
    _add_h2(doc, "4.1 这些是你已经做得很棒的地方（训练中千万保持住！）", accent_hex=accent)
    _add_bullets(doc, cfg["strengths_list"], accent_hex="059669", numbered=True)
    _add_h2(doc, "4.2 改错优先级排行榜（别贪多，按这个顺序改提速最快！）", accent_hex=accent)
    _add_table(doc, ["紧急程度", "要改的问题", "视频里的铁证", "不改有什么害处？", "改好能赚多少？"],
               cfg["priority_rows"], accent_hex=NAVY_HEX, alignments=["center", "left", "left", "left", "left"],
               col_ratios=[0.85, 1.35, 1.55, 1.35, 1.2], zebra_hex="F6F9FC")

    # Part 5
    _add_h1(doc, "五、专为你定制的 8 周系统训练处方（力量 × 技术 × 体能）", accent_hex=accent, page_break=True)
    _add_callout(doc, "【训练总原则：先改动作、练硬弹簧，再冲极限速度！】", [cfg["training_philosophy"]],
                 border_hex=accent, fill_hex=light_bg, title_hex=accent)
    _add_h2(doc, "5.1 维度一：力量训练处方（把你的“脚踝弹簧、大腿刹车线、腰腹支柱”练硬）", accent_hex=accent)
    _add_table(doc, ["练哪块 / 治什么毛病", "具体动作与新手零门槛做法", "做几组、几次、休多久？（含专属加量）", "动作避坑提醒"],
               cfg["strength_rows"], accent_hex=NAVY_HEX, alignments=["left", "left", "left", "left"],
               col_ratios=[1.2, 2.35, 1.45, 1.2], zebra_hex="F6F9FC")
    _add_h2(doc, "5.2 维度二：跑道专项技术练习（直接把动作习惯改顺）", accent_hex=accent)
    _add_callout(doc, "【头号王牌练习：直接改造跑道上现有的彩色标志碟！】", cfg["wicket_plan"],
                 border_hex="059669", fill_hex="ECFDF5", title_hex="065F46")
    _add_table(doc, ["专项练习名称", "操场上怎么一步步练？（保姆级教程）", "练多少量？", "专门治你的哪个毛病 & 自我检查点"],
               cfg["drill_rows"], accent_hex=accent, alignments=["left", "left", "left", "left"],
               col_ratios=[1.15, 2.45, 0.95, 1.65], zebra_hex=light_bg)
    _add_h2(doc, "5.3 维度三：体能冲刺方案、8 周完整课表与换鞋/复测指南", accent_hex=accent)
    _add_h3(doc, "（1）三大跑道体能模块（别再瞎跑累吐，这样练提速才快！）")
    _add_bullets(doc, cfg["conditioning_items"], accent_hex=accent, numbered=True)
    _add_h3(doc, "（2）专为你排好的 8 周每周训练日历（每周 3 次跑道 + 2 次力量，照表打勾就能练）")
    _add_table(doc, ["每周训练日", "第 1–4 周：改跑姿、把脚踝练硬（打地基期）", "第 5–8 周：冲极速、提步频（兑现提速期）"],
               cfg["schedule_rows"], accent_hex=NAVY_HEX, alignments=["left", "left", "left"],
               col_ratios=[1.15, 2.45, 2.4], zebra_hex="F6F9FC")
    _add_h3(doc, "（3）安全换鞋与着装升级阶梯（千万别明天直接穿钉鞋狠冲！）")
    _add_callout(doc, "【防受伤红线提醒】", [
        "你现在习惯了穿厚底软垫跑鞋，脚后跟和小腿跟腱还没适应硬底鞋的猛烈反弹。如果突然直接穿钉鞋跑大量冲刺，极易引起跟腱发炎或小腿拉伤！请严格按下面三步循序过渡："
    ] + cfg["shoe_transition"], border_hex="D97706", fill_hex="FFFBEB", title_hex="92400E")
    _add_h3(doc, "（4）第 4 周 & 第 8 周自我复测验收清单（拍一条视频就知道进步多大！）")
    _add_bullets(doc, cfg["retest_checklist"], accent_hex="059669", numbered=True)
    _add_callout(doc, "【坦诚说明：本次侧面单镜头能看到什么、还看不到什么？】", cfg["limitations"],
                 border_hex="475569", fill_hex="F8FAFC", title_hex="334155")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path
