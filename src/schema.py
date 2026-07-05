"""Pydantic models shared across the pipeline.

These double as the JSON schemas we hand to Gemini for structured output, so the
model returns data that drops straight into the renderers with no parsing glue.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DeckInput(BaseModel):
    """The single JSON the CLI consumes."""

    topic: str
    brief: str = ""
    audience: str = ""


# ---------------------------------------------------------------------------
# Layout vocabulary
# ---------------------------------------------------------------------------
# Keep this list tight and meaningful. Every value here must have a renderer in
# layouts.py. The LLM is only allowed to pick from these.
class Layout(str, Enum):
    COVER = "cover"          # deck title slide (auto, first slide)
    TOC = "toc"             # table of contents (auto)
    SECTION = "section"      # section divider (auto, one per section)
    BULLETS = "bullets"      # title + 3-5 bullet points
    CARDS = "cards"          # 2-4 titled cards in a grid
    STEPS = "steps"          # ordered process, 3-5 steps
    COMPARISON = "comparison"  # two-sided compare (A vs B / before-after / pros-cons)
    STAT = "stat"           # 1-3 headline numbers with captions
    QUOTE = "quote"         # a single strong takeaway / quote
    TAKEAWAYS = "takeaways"  # summary of key points
    CLOSING = "closing"      # thank-you / call to action (auto, last slide)


# Layouts the outline LLM may assign to *content* slides.
CONTENT_LAYOUTS = [
    Layout.BULLETS,
    Layout.CARDS,
    Layout.STEPS,
    Layout.COMPARISON,
    Layout.STAT,
    Layout.QUOTE,
    Layout.TAKEAWAYS,
]


# ---------------------------------------------------------------------------
# Outline stage
# ---------------------------------------------------------------------------
class SlidePlan(BaseModel):
    """One planned slide, produced by the outline stage."""

    layout: Layout
    title: str = Field(description="Concise slide headline")
    brief: str = Field(
        description="1-2 sentence description of what this slide should convey; "
        "the content stage expands this into final slide text.",
    )


class SectionPlan(BaseModel):
    name: str = Field(description="Short section name for the table of contents")
    slides: list[SlidePlan]


class DeckOutline(BaseModel):
    title: str = Field(description="Final presentation title")
    subtitle: str = Field(description="One-line subtitle / tagline")
    theme: str = Field(description="Chosen theme key from the provided catalog")
    sections: list[SectionPlan]


# ---------------------------------------------------------------------------
# Content stage
# ---------------------------------------------------------------------------
class Item(BaseModel):
    """A generic content unit used by cards / steps / comparison / stat."""

    heading: str = Field(default="", description="Item title, stat value, or side label")
    body: str = Field(default="", description="Supporting text for the item")


class SlideContent(BaseModel):
    """Filled-in content for a single content slide.

    Renderers read only the fields relevant to their layout, so the model can
    leave the rest empty.
    """

    layout: Layout
    title: str
    subtitle: str = ""
    bullets: list[str] = Field(default_factory=list)
    items: list[Item] = Field(default_factory=list)
    note: str = Field(default="", description="Optional speaker note (plain text)")


class SectionContent(BaseModel):
    slides: list[SlideContent]


class DeckContent(BaseModel):
    slides: list[SlideContent]


# ---------------------------------------------------------------------------
# Resolved deck (what the builder renders)
# ---------------------------------------------------------------------------
class ResolvedSlide(BaseModel):
    layout: Layout
    title: str = ""
    subtitle: str = ""
    bullets: list[str] = Field(default_factory=list)
    items: list[Item] = Field(default_factory=list)
    note: str = ""
    # Navigation context filled by the builder:
    section_name: str = ""
    section_index: int = 0  # 1-based, 0 for non-section-scoped slides
    page_number: int = 0
