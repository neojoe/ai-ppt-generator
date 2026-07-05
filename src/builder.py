"""Assemble the final .pptx from resolved slides."""

from pptx import Presentation
from pptx.util import Inches

from .layouts import SW, SH, render_slide
from .schema import ResolvedSlide
from .theme import Theme


def build_pptx(
    slides: list[ResolvedSlide],
    theme: Theme,
    deck_title: str,
    out_path: str,
) -> int:
    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    blank = prs.slide_layouts[6]  # the blank layout

    ctx = {"deck_title": deck_title, "total": len(slides)}
    for data in slides:
        slide = prs.slides.add_slide(blank)
        render_slide(slide, data, theme, ctx)
        if data.note:
            slide.notes_slide.notes_text_frame.text = data.note

    prs.save(out_path)
    return len(slides)
