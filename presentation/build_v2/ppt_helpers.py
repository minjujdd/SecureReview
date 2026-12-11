"""Build SecureReview_Final_Presentation.pptx from real results (summary.json) and real screenshots."""
import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu
from PIL import Image

BASE = Path(__file__).resolve().parents[2]
REPO = BASE  # build_v2 -> presentation -> repo root
SHOT = REPO / "docs" / "screenshots"
IMG = Path(__file__).resolve().parent / "img"
S = json.loads((REPO / "evaluation" / "results" / "summary.json").read_text(encoding="utf-8"))

DARK, TEAL, ACC = RGBColor(0x14, 0x3C, 0x38), RGBColor(0x17, 0x54, 0x4C), RGBColor(0x20, 0x67, 0x5E)
LIGHT, LIGHT2, LINE = RGBColor(0xEF, 0xF5, 0xF2), RGBColor(0xDD, 0xED, 0xE6), RGBColor(0xCE, 0xDB, 0xD6)
TEXT, MUTED, WHITE = RGBColor(0x17, 0x36, 0x33), RGBColor(0x5B, 0x71, 0x6D), RGBColor(0xFF, 0xFF, 0xFF)
RED, REDBG, AMBER, AMBERBG = RGBColor(0xB0, 0x3A, 0x24), RGBColor(0xFD, 0xE8, 0xE4), RGBColor(0x9A, 0x62, 0x10), RGBColor(0xFF, 0xF3, 0xDC)
PURPLE, PURPLEBG = RGBColor(0x45, 0x30, 0x7A), RGBColor(0xEC, 0xE6, 0xF6)
FONT = "맑은 고딕"



def text(slide, x, y, w, h, content, size=16, bold=False, color=TEXT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         spacing=1.1, bullets=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    paras = content if isinstance(content, list) else [content]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        runs = para if isinstance(para, tuple) else ((para, {}),) if isinstance(para, str) else para
        if isinstance(para, str):
            runs = [(("• " if bullets else "") + para, {})]
        for value, fmt in runs:
            r = p.add_run()
            r.text = value
            f = r.font
            f.name = FONT
            f.size = Pt(fmt.get("size", size))
            f.bold = fmt.get("bold", bold)
            f.color.rgb = fmt.get("color", color)
        if bullets and i:
            p.space_before = Pt(6)
    return tb


def box(slide, x, y, w, h, fill=LIGHT, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    return s


def label_box(slide, x, y, w, h, title, body, fill=LIGHT, title_color=TEAL, size=15, title_size=17, line=None):
    box(slide, x, y, w, h, fill, line)
    text(slide, x + 0.15, y + 0.12, w - 0.3, 0.45, title, title_size, True, title_color)
    text(slide, x + 0.15, y + 0.6, w - 0.3, h - 0.7, body, size, False, TEXT, spacing=1.15, bullets=isinstance(body, list))


def picture(slide, path, x, y, w, h, border=True):
    im = Image.open(path)
    ratio = min(w / im.width, h / im.height)
    pw, ph = im.width * ratio, im.height * ratio
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    pic = slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        pic.line.color.rgb = LINE
        pic.line.width = Pt(0.75)
    return pic


def table(slide, x, y, w, rows, col_w, size=13, header_fill=ACC, row_h=0.42, first_bold=False, fills=None):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    t = shape.table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, value in enumerate(row):
            cell = t.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = header_fill
            elif fills and fills.get((i, j)):
                cell.fill.fore_color.rgb = fills[(i, j)]
            else:
                cell.fill.fore_color.rgb = LIGHT if i % 2 else WHITE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = ""
            r = p.add_run()
            r.text = str(value)
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.bold = i == 0 or (first_bold and j == 0)
            r.font.color.rgb = WHITE if i == 0 else TEXT
    return shape


def header(slide, section, title, subtitle=None, number=None):
    box(slide, 0, 0, 13.333, 0.12, TEAL)
    text(slide, 0.6, 0.28, 10, 0.35, f"SECUREREVIEW  /  {section}", 12, True, ACC)
    text(slide, 0.6, 0.62, 12.2, 0.75, title, 28, True, DARK)
    if subtitle:
        text(slide, 0.62, 1.38, 12.1, 0.55, subtitle, 15, False, MUTED)
    if number:
        text(slide, 12.2, 7.05, 0.9, 0.3, str(number), 11, False, MUTED, PP_ALIGN.RIGHT)


def footer(slide, value):
    text(slide, 0.6, 6.98, 11.4, 0.4, value, 11, False, MUTED)




def arrow(slide, x1, y1, x2, y2, color=ACC, width=2):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    from lxml import etree
    tail = etree.SubElement(ln, "{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd")
    tail.set("type", "triangle")
    return c


def pct(a, b):
    return f"{a / b * 100:.1f}%" if b else "-"


