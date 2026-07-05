"""python-pptx renderers — one function per layout.

Design principles baked in here:
- One theme drives every color/font, so a deck reads as a single set.
- A shared grid (margins, header, footer) keeps slides aligned.
- Section dividers use a dark theme-primary background; content slides are light.
  That light/dark rhythm signals chapters and makes the deck feel authored.

All positions are in inches on a 16:9 canvas (13.333 x 7.5).
"""

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from .schema import Item, Layout, ResolvedSlide
from .theme import Theme

# --- geometry ---------------------------------------------------------------
SW, SH = 13.333, 7.5
MARGIN = 0.92
CONTENT_W = SW - 2 * MARGIN
BODY_TOP = 2.05
BODY_BOTTOM = 6.85


def rgb(hexstr: str) -> RGBColor:
    return RGBColor.from_string(hexstr)


def _run_font(run, name: str) -> None:
    """Set latin + east-asian typeface so CJK renders in the intended font."""
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set("typeface", name)


class Canvas:
    """Convenience wrapper over a slide + theme."""

    def __init__(self, slide, theme: Theme):
        self.slide = slide
        self.theme = theme

    def rect(
        self,
        x,
        y,
        w,
        h,
        fill=None,
        line=None,
        line_w=1.0,
        shape=MSO_SHAPE.RECTANGLE,
    ):
        sp = self.slide.shapes.add_shape(
            shape, Inches(x), Inches(y), Inches(w), Inches(h)
        )
        sp.shadow.inherit = False
        if fill is None:
            sp.fill.background()
        else:
            sp.fill.solid()
            sp.fill.fore_color.rgb = rgb(fill)
        if line is None:
            sp.line.fill.background()
        else:
            sp.line.color.rgb = rgb(line)
            sp.line.width = Pt(line_w)
        return sp

    def oval(self, x, y, w, h, fill=None, line=None, line_w=1.0):
        return self.rect(x, y, w, h, fill, line, line_w, shape=MSO_SHAPE.OVAL)

    def text(
        self,
        x,
        y,
        w,
        h,
        paras,
        anchor=MSO_ANCHOR.TOP,
        wrap=True,
    ):
        """paras: list of dicts {runs:[{t,size,bold,color,font,italic}],
        align, space_after, line}."""
        tb = self.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = wrap
        tf.vertical_anchor = anchor
        tf.margin_left = 0
        tf.margin_right = 0
        tf.margin_top = 0
        tf.margin_bottom = 0
        for i, p in enumerate(paras):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.alignment = p.get("align", PP_ALIGN.LEFT)
            if "space_after" in p:
                para.space_after = Pt(p["space_after"])
            if "space_before" in p:
                para.space_before = Pt(p["space_before"])
            if "line" in p:
                para.line_spacing = p["line"]
            for r in p["runs"]:
                run = para.add_run()
                run.text = r["t"]
                run.font.size = Pt(r.get("size", 16))
                run.font.bold = r.get("bold", False)
                run.font.italic = r.get("italic", False)
                run.font.color.rgb = rgb(r.get("color", self.theme.text))
                _run_font(run, r.get("font") or self.theme.body_font)
        return tb


# --- small builders ---------------------------------------------------------
def _run(t, size, color, bold=False, italic=False, font=None):
    return {"t": t, "size": size, "color": color, "bold": bold, "italic": italic,
            "font": font}


def set_bg(slide, color: str) -> None:
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(color)


# --- shared chrome ----------------------------------------------------------
def header(c: Canvas, data: ResolvedSlide) -> None:
    t = c.theme
    # short accent tab
    c.rect(MARGIN, 0.72, 0.42, 0.11, fill=t.accent)
    if data.section_name:
        label = data.section_name.upper() if data.section_name.isascii() else data.section_name
        c.text(
            MARGIN + 0.56, 0.55, CONTENT_W - 0.56, 0.4,
            [{"runs": [_run(label, 11.5, t.muted, bold=True, font=t.heading_font)]}],
            anchor=MSO_ANCHOR.MIDDLE,
        )
    # title
    c.text(
        MARGIN, 1.02, CONTENT_W, 0.95,
        [{"runs": [_run(data.title, 27, t.primary, bold=True, font=t.heading_font)],
          "line": 1.02}],
        anchor=MSO_ANCHOR.TOP,
    )
    # subtitle (optional)
    if data.subtitle:
        c.text(
            MARGIN, 1.86, CONTENT_W, 0.35,
            [{"runs": [_run(data.subtitle, 13, t.muted, font=t.body_font)]}],
        )


def footer(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    c.rect(MARGIN, 7.02, CONTENT_W, 0.014, fill=t.surface_alt)
    c.text(
        MARGIN, 7.06, CONTENT_W * 0.7, 0.32,
        [{"runs": [_run(ctx.get("deck_title", ""), 9.5, t.muted, font=t.body_font)]}],
        anchor=MSO_ANCHOR.MIDDLE,
    )
    if data.page_number:
        c.text(
            SW - MARGIN - 1.6, 7.06, 1.6, 0.32,
            [{"runs": [_run(str(data.page_number), 9.5, t.muted, bold=True,
                            font=t.heading_font)],
              "align": PP_ALIGN.RIGHT}],
            anchor=MSO_ANCHOR.MIDDLE,
        )


def _body_top(data: ResolvedSlide) -> float:
    return 2.35 if data.subtitle else BODY_TOP


# --- badge helper -----------------------------------------------------------
def _badge(c: Canvas, x, y, d, number: str, fill: str, fg: str):
    c.oval(x, y, d, d, fill=fill)
    c.text(
        x, y, d, d,
        [{"runs": [_run(number, 15, fg, bold=True, font=c.theme.heading_font)],
          "align": PP_ALIGN.CENTER}],
        anchor=MSO_ANCHOR.MIDDLE,
    )


# ===========================================================================
# Renderers
# ===========================================================================
def render_cover(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    # decorative light shape bottom-right
    c.oval(SW - 3.6, SH - 3.4, 5.2, 5.2, fill=t.surface)
    c.rect(SW - 2.2, 0, 2.2, 0.55, fill=t.surface_alt)
    # vertical accent bar
    c.rect(MARGIN, 2.35, 0.14, 2.4, fill=t.accent)
    # title
    c.text(
        MARGIN + 0.42, 2.25, CONTENT_W - 0.9, 2.2,
        [{"runs": [_run(data.title, 42, t.primary, bold=True, font=t.heading_font)],
          "line": 1.05}],
        anchor=MSO_ANCHOR.TOP,
    )
    # subtitle
    if data.subtitle:
        c.text(
            MARGIN + 0.42, 4.55, CONTENT_W - 0.9, 0.9,
            [{"runs": [_run(data.subtitle, 17, t.text, font=t.body_font)], "line": 1.15}],
        )
    # audience pill
    if data.note:
        pill_w = min(6.0, 0.9 + len(data.note) * 0.14)
        c.rect(MARGIN + 0.42, 5.6, pill_w, 0.5, fill=t.surface_alt,
               shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.text(
            MARGIN + 0.42, 5.6, pill_w, 0.5,
            [{"runs": [_run(("面向：" if _cjk(data.note) else "For: ") + data.note,
                            12, t.primary, bold=True, font=t.body_font)],
              "align": PP_ALIGN.CENTER}],
            anchor=MSO_ANCHOR.MIDDLE,
        )


def render_toc(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    c.rect(MARGIN, 0.9, 0.42, 0.13, fill=t.accent)
    c.text(
        MARGIN, 1.1, CONTENT_W, 1.0,
        [{"runs": [_run(data.title, 32, t.primary, bold=True, font=t.heading_font)]}],
    )
    n = len(data.items)
    two_col = n > 5
    per_col = (n + 1) // 2 if two_col else n
    col_w = (CONTENT_W - 0.6) / 2 if two_col else CONTENT_W
    row_h = min(0.92, (BODY_BOTTOM - 2.7) / max(1, per_col))
    for i, it in enumerate(data.items):
        col = 0 if i < per_col else 1
        row = i if col == 0 else i - per_col
        x = MARGIN + col * (col_w + 0.6)
        y = 2.7 + row * row_h
        _badge(c, x, y, 0.5, f"{i+1:02d}", t.accent, t.on_accent)
        c.text(
            x + 0.72, y, col_w - 0.72, 0.5,
            [{"runs": [_run(it.heading, 16, t.text, bold=True, font=t.heading_font)]}],
            anchor=MSO_ANCHOR.MIDDLE,
        )


def render_section(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.primary)
    # giant translucent-looking number using accent
    c.text(
        MARGIN - 0.1, 1.1, 6.0, 3.2,
        [{"runs": [_run(f"{data.section_index:02d}", 150, t.accent, bold=True,
                        font=t.heading_font)]}],
        anchor=MSO_ANCHOR.TOP,
    )
    c.rect(MARGIN + 0.05, 4.75, 0.9, 0.12, fill=t.accent)
    c.text(
        MARGIN, 5.0, CONTENT_W, 1.4,
        [{"runs": [_run(data.title, 34, t.on_primary, bold=True, font=t.heading_font)],
          "line": 1.05}],
    )
    label = f"SECTION {data.section_index}" if data.title.isascii() else f"第 {data.section_index} 部分"
    c.text(
        MARGIN, 4.35, CONTENT_W, 0.4,
        [{"runs": [_run(label, 12, t.accent2, bold=True, font=t.heading_font)]}],
    )


def render_bullets(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    header(c, data)
    footer(c, data, ctx)
    top = _body_top(data)
    bullets = data.bullets[:6] or [it.body or it.heading for it in data.items][:6]
    if not bullets:
        return
    n = len(bullets)
    avail = BODY_BOTTOM - top
    # Comfortable fixed row height, then vertically center the block so a slide
    # with few bullets still looks balanced instead of top-loaded with emptiness.
    row_h = 1.0 if n <= 4 else 0.8
    block = min(avail, row_h * n)
    row_h = block / n
    start = top + max(0.0, (avail - block) / 2)
    size = 18 if n <= 3 else (17 if n <= 4 else 15)
    for i, b in enumerate(bullets):
        y = start + i * row_h
        c.rect(MARGIN, y + row_h / 2 - 0.08, 0.16, 0.16, fill=t.accent,
               shape=MSO_SHAPE.OVAL)
        c.text(
            MARGIN + 0.4, y, CONTENT_W - 0.4, row_h,
            [{"runs": [_run(b, size, t.text, font=t.body_font)], "line": 1.1}],
            anchor=MSO_ANCHOR.MIDDLE,
        )


def render_cards(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    header(c, data)
    footer(c, data, ctx)
    top = _body_top(data)
    items = data.items[:4] or [Item(heading=b) for b in data.bullets[:4]]
    if not items:
        return
    n = len(items)
    cols = n if n <= 3 else 2
    rows = (n + cols - 1) // cols
    gap = 0.4
    cw = (CONTENT_W - gap * (cols - 1)) / cols
    ch = min(2.6, (BODY_BOTTOM - top - gap * (rows - 1)) / rows)
    for i, it in enumerate(items):
        r, col = divmod(i, cols)
        x = MARGIN + col * (cw + gap)
        y = top + r * (ch + gap)
        c.rect(x, y, cw, ch, fill=t.surface, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.rect(x, y, 0.12, ch, fill=t.accent)
        c.text(
            x + 0.34, y + 0.24, cw - 0.5, 0.7,
            [{"runs": [_run(it.heading, 16, t.primary, bold=True, font=t.heading_font)],
              "line": 1.0}],
        )
        if it.body:
            c.text(
                x + 0.34, y + 0.92, cw - 0.5, ch - 1.1,
                [{"runs": [_run(it.body, 12.5, t.text, font=t.body_font)], "line": 1.1}],
            )


def render_steps(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    header(c, data)
    footer(c, data, ctx)
    top = _body_top(data)
    items = data.items[:5] or [Item(heading=b) for b in data.bullets[:5]]
    if not items:
        return
    n = len(items)
    avail = BODY_BOTTOM - top
    row_h = min(1.05, avail / n)
    for i, it in enumerate(items):
        y = top + i * row_h
        _badge(c, MARGIN, y + row_h / 2 - 0.28, 0.56, str(i + 1), t.accent, t.on_accent)
        if i < n - 1:
            c.rect(MARGIN + 0.27, y + row_h / 2 + 0.3, 0.02, row_h - 0.56,
                   fill=t.surface_alt)
        head = it.heading or it.body
        c.text(
            MARGIN + 0.85, y, CONTENT_W - 0.85, row_h * 0.5,
            [{"runs": [_run(head, 16, t.primary, bold=True, font=t.heading_font)]}],
            anchor=MSO_ANCHOR.MIDDLE if not it.body else MSO_ANCHOR.BOTTOM,
        )
        if it.body and it.heading:
            c.text(
                MARGIN + 0.85, y + row_h * 0.5, CONTENT_W - 0.85, row_h * 0.5,
                [{"runs": [_run(it.body, 12.5, t.text, font=t.body_font)], "line": 1.05}],
                anchor=MSO_ANCHOR.TOP,
            )


def render_comparison(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    header(c, data)
    footer(c, data, ctx)
    top = _body_top(data)
    items = (data.items[:2] + [Item(heading="—"), Item(heading="—")])[:2]
    gap = 0.5
    pw = (CONTENT_W - gap) / 2
    ph = BODY_BOTTOM - top
    side_colors = [t.accent, t.accent2]
    for i, it in enumerate(items):
        x = MARGIN + i * (pw + gap)
        c.rect(x, top, pw, ph, fill=t.surface, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.rect(x, top, pw, 0.72, fill=side_colors[i],
               shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.text(
            x + 0.3, top, pw - 0.6, 0.72,
            [{"runs": [_run(it.heading, 16, t.on_accent, bold=True,
                            font=t.heading_font)]}],
            anchor=MSO_ANCHOR.MIDDLE,
        )
        points = [p.strip() for p in (it.body or "").replace("；", "/").split("/") if p.strip()]
        paras = []
        for p in points[:5]:
            paras.append({
                "runs": [_run("— ", 13, side_colors[i], bold=True),
                         _run(p, 13, t.text, font=t.body_font)],
                "space_after": 8, "line": 1.05,
            })
        if paras:
            c.text(x + 0.34, top + 0.95, pw - 0.64, ph - 1.1, paras)


def render_stat(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    header(c, data)
    footer(c, data, ctx)
    top = _body_top(data)
    items = data.items[:3] or [Item(heading=b) for b in data.bullets[:3]]
    if not items:
        return
    n = len(items)
    gap = 0.5
    cw = (CONTENT_W - gap * (n - 1)) / n
    ch = min(3.4, BODY_BOTTOM - top)
    y = top + (BODY_BOTTOM - top - ch) / 2
    for i, it in enumerate(items):
        x = MARGIN + i * (cw + gap)
        c.rect(x, y, cw, ch, fill=t.surface, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.text(
            x + 0.2, y + 0.5, cw - 0.4, 1.5,
            [{"runs": [_run(it.heading, 52, t.accent, bold=True, font=t.heading_font)],
              "align": PP_ALIGN.CENTER}],
            anchor=MSO_ANCHOR.MIDDLE,
        )
        if it.body:
            c.text(
                x + 0.3, y + ch - 1.4, cw - 0.6, 1.2,
                [{"runs": [_run(it.body, 13.5, t.text, font=t.body_font)],
                  "align": PP_ALIGN.CENTER, "line": 1.1}],
                anchor=MSO_ANCHOR.TOP,
            )


def render_quote(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.surface)
    c.text(
        MARGIN, 1.2, 3.0, 2.2,
        [{"runs": [_run("“", 150, t.accent, bold=True, font=t.heading_font)]}],
    )
    c.text(
        MARGIN + 0.2, 2.7, CONTENT_W - 0.4, 2.8,
        [{"runs": [_run(data.title, 30, t.primary, bold=True, font=t.heading_font)],
          "line": 1.15}],
        anchor=MSO_ANCHOR.MIDDLE,
    )
    if data.subtitle:
        c.rect(MARGIN + 0.2, 5.7, 0.6, 0.08, fill=t.accent)
        c.text(
            MARGIN + 0.95, 5.5, CONTENT_W - 1.0, 0.5,
            [{"runs": [_run(data.subtitle, 14, t.muted, italic=True, font=t.body_font)]}],
            anchor=MSO_ANCHOR.MIDDLE,
        )
    footer(c, data, ctx)


def render_takeaways(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.bg)
    header(c, data)
    footer(c, data, ctx)
    top = _body_top(data)
    bullets = data.bullets[:5] or [it.body or it.heading for it in data.items][:5]
    if not bullets:
        return
    panel_h = BODY_BOTTOM - top
    c.rect(MARGIN, top, CONTENT_W, panel_h, fill=t.surface,
           shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    row_h = min(0.95, (panel_h - 0.5) / len(bullets))
    for i, b in enumerate(bullets):
        y = top + 0.3 + i * row_h
        # check mark badge
        c.oval(MARGIN + 0.4, y + row_h / 2 - 0.16, 0.32, 0.32, fill=t.accent)
        c.text(
            MARGIN + 0.4, y + row_h / 2 - 0.16, 0.32, 0.32,
            [{"runs": [_run("✓", 13, t.on_accent, bold=True)], "align": PP_ALIGN.CENTER}],
            anchor=MSO_ANCHOR.MIDDLE,
        )
        c.text(
            MARGIN + 0.95, y, CONTENT_W - 1.4, row_h,
            [{"runs": [_run(b, 15.5, t.text, font=t.body_font)], "line": 1.05}],
            anchor=MSO_ANCHOR.MIDDLE,
        )


def render_closing(c: Canvas, data: ResolvedSlide, ctx: dict) -> None:
    t = c.theme
    set_bg(c.slide, t.primary)
    c.oval(-1.6, SH - 3.0, 4.5, 4.5, fill=t.primary)
    c.rect(SW - 2.4, 0, 2.4, 0.5, fill=t.accent)
    c.text(
        MARGIN, 2.7, CONTENT_W, 1.6,
        [{"runs": [_run(data.title, 50, t.on_primary, bold=True, font=t.heading_font)],
          "align": PP_ALIGN.CENTER}],
        anchor=MSO_ANCHOR.MIDDLE,
    )
    if data.subtitle:
        c.text(
            MARGIN, 4.4, CONTENT_W, 0.8,
            [{"runs": [_run(data.subtitle, 16, t.accent2, font=t.body_font)],
              "align": PP_ALIGN.CENTER}],
            anchor=MSO_ANCHOR.MIDDLE,
        )
    c.rect(SW / 2 - 0.45, 4.02, 0.9, 0.09, fill=t.accent)


def _cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


RENDERERS = {
    Layout.COVER: render_cover,
    Layout.TOC: render_toc,
    Layout.SECTION: render_section,
    Layout.BULLETS: render_bullets,
    Layout.CARDS: render_cards,
    Layout.STEPS: render_steps,
    Layout.COMPARISON: render_comparison,
    Layout.STAT: render_stat,
    Layout.QUOTE: render_quote,
    Layout.TAKEAWAYS: render_takeaways,
    Layout.CLOSING: render_closing,
}


def render_slide(slide, data: ResolvedSlide, theme: Theme, ctx: dict) -> None:
    c = Canvas(slide, theme)
    renderer = RENDERERS.get(data.layout, render_bullets)
    renderer(c, data, ctx)
