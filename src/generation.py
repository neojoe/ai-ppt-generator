"""The two-stage generation pipeline + deck assembly.

Stage 1 (outline): one LLM call designs the narrative arc, sections, per-slide
layout assignments, and picks a theme.

Stage 2 (content): fills in final on-slide text. Either one parallel call per
section (quality) or a single call for the whole deck (fast).

The outline plan is treated as the source of truth for layout/order/count; the
content stage only supplies text. This makes the renderer's job deterministic
and keeps us resilient to the model returning the wrong number of slides.
"""

import asyncio
import sys

from .config import Settings
from .llm import LLM
from .prompts import (
    content_prompt_section,
    content_prompt_whole_deck,
    outline_prompt,
)
from .schema import (
    CONTENT_LAYOUTS,
    DeckContent,
    DeckInput,
    DeckOutline,
    Item,
    Layout,
    ResolvedSlide,
    SectionContent,
    SlideContent,
    SlidePlan,
)
from .theme import THEMES, DEFAULT_THEME, theme_catalog


# ---------------------------------------------------------------------------
# Stage 1: outline
# ---------------------------------------------------------------------------
def generate_outline(llm: LLM, settings: Settings, inp: DeckInput) -> DeckOutline:
    # We ask for content slides only; cover/toc/section/closing are added later.
    # Reserve budget for the auto slides so the total lands in [min, max].
    target_content = _target_content_slides(settings)
    prompt = outline_prompt(
        inp=inp,
        n_slides=target_content,
        theme_catalog=theme_catalog(),
        content_layouts=[l.value for l in CONTENT_LAYOUTS],
        richness=settings.profile.richness,
    )
    outline = llm.generate(
        model=settings.profile.outline_model,
        prompt=prompt,
        schema=DeckOutline,
        thinking_budget=settings.profile.thinking_budget,
    )
    if outline.theme not in THEMES:
        outline.theme = DEFAULT_THEME
    _clamp_outline(outline, settings)
    return outline


def _target_content_slides(settings: Settings) -> int:
    # Auto slides = cover + toc + (1 divider per section, ~4) + closing ≈ 7.
    mid = (settings.min_slides + settings.max_slides) // 2
    return max(16, mid - 6)


def _clamp_outline(outline: DeckOutline, settings: Settings) -> None:
    """Trim/pad content slides so total (with auto slides) fits [min, max]."""
    n_sections = max(1, len(outline.sections))
    auto = 2 + n_sections + 1  # cover + toc + dividers + closing
    max_content = settings.max_slides - auto
    min_content = settings.min_slides - auto

    all_slides = [(si, s) for si, sec in enumerate(outline.sections) for s in sec.slides]

    # Trim from the end if too many.
    if len(all_slides) > max_content:
        keep = set(id(s) for _, s in all_slides[:max_content])
        for sec in outline.sections:
            sec.slides = [s for s in sec.slides if id(s) in keep]

    # Pad with bullet slides if too few (rare).
    total = sum(len(sec.slides) for sec in outline.sections)
    while total < min_content and outline.sections:
        target = max(outline.sections, key=lambda s: 0)  # first section
        target = outline.sections[total % len(outline.sections)]
        target.slides.append(
            SlidePlan(
                layout=Layout.BULLETS,
                title=f"{target.name} — 补充要点",
                brief="Expand on the section's key ideas with concrete detail.",
            )
        )
        total += 1


def outline_to_text(outline: DeckOutline) -> str:
    lines = []
    n = 0
    for si, sec in enumerate(outline.sections, 1):
        lines.append(f"Section {si}: {sec.name}")
        for s in sec.slides:
            n += 1
            lines.append(f"  Slide {n}: [{s.layout.value}] {s.title} — {s.brief}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Stage 2: content
# ---------------------------------------------------------------------------
def generate_content(
    llm: LLM, settings: Settings, inp: DeckInput, outline: DeckOutline
) -> list[list[SlideContent]]:
    """Return content grouped per section, aligned 1:1 with the outline plan."""
    if settings.profile.content_strategy == "whole_deck":
        return _content_whole_deck(llm, settings, inp, outline)
    return asyncio.run(_content_per_section(llm, settings, inp, outline))


def _content_whole_deck(
    llm: LLM, settings: Settings, inp: DeckInput, outline: DeckOutline
) -> list[list[SlideContent]]:
    prompt = content_prompt_whole_deck(
        inp=inp,
        deck_title=outline.title,
        full_outline_text=outline_to_text(outline),
        richness=settings.profile.richness,
    )
    deck = llm.generate(
        model=settings.profile.content_model,
        prompt=prompt,
        schema=DeckContent,
        thinking_budget=settings.profile.thinking_budget,
    )
    # Split the flat list back into sections by plan counts, reconciling.
    flat = deck.slides
    grouped: list[list[SlideContent]] = []
    cursor = 0
    for sec in outline.sections:
        n = len(sec.slides)
        chunk = flat[cursor : cursor + n]
        cursor += n
        grouped.append(_reconcile(sec.slides, chunk))
    return grouped


async def _content_per_section(
    llm: LLM, settings: Settings, inp: DeckInput, outline: DeckOutline
) -> list[list[SlideContent]]:
    full_text = outline_to_text(outline)
    sem = asyncio.Semaphore(settings.profile.max_concurrency)

    async def run_section(sec):
        async with sem:
            prompt = content_prompt_section(
                inp=inp,
                deck_title=outline.title,
                full_outline_text=full_text,
                section=sec,
                richness=settings.profile.richness,
            )
            try:
                res: SectionContent = await llm.agenerate(
                    model=settings.profile.content_model,
                    prompt=prompt,
                    schema=SectionContent,
                    thinking_budget=settings.profile.thinking_budget,
                )
                return _reconcile(sec.slides, res.slides)
            except Exception as e:  # noqa: BLE001
                # Surface the failure (so a silent fallback isn't mistaken for
                # real content), then fall back to plan-derived minimal content.
                print(
                    f"   ⚠ 章节「{sec.name}」内容生成失败，改用占位内容：{e}",
                    file=sys.stderr,
                    flush=True,
                )
                return _reconcile(sec.slides, [])

    results = await asyncio.gather(*(run_section(sec) for sec in outline.sections))
    return list(results)


def _reconcile(
    plan: list[SlidePlan], content: list[SlideContent]
) -> list[SlideContent]:
    """Align generated content to the plan; plan wins on layout/order/count."""
    out: list[SlideContent] = []
    for i, p in enumerate(plan):
        c = content[i] if i < len(content) else None
        if c is None:
            # Synthesize a minimal slide from the plan so nothing is blank.
            out.append(_fallback_slide(p))
            continue
        # Force the planned layout so the renderer always matches.
        c.layout = p.layout
        if not c.title:
            c.title = p.title
        if _is_empty(c):
            out.append(_fallback_slide(p))
        else:
            out.append(c)
    return out


def _is_empty(c: SlideContent) -> bool:
    return not c.bullets and not c.items and c.layout not in (Layout.QUOTE,)


def _fallback_slide(p: SlidePlan) -> SlideContent:
    if p.layout in (Layout.CARDS, Layout.STEPS, Layout.STAT, Layout.COMPARISON):
        return SlideContent(
            layout=p.layout,
            title=p.title,
            items=[Item(heading=p.title, body=p.brief)],
        )
    if p.layout == Layout.QUOTE:
        return SlideContent(layout=p.layout, title=p.brief or p.title)
    return SlideContent(layout=p.layout, title=p.title, bullets=[p.brief])


# ---------------------------------------------------------------------------
# Assembly: outline + content -> renderable deck
# ---------------------------------------------------------------------------
def assemble_deck(
    outline: DeckOutline,
    grouped_content: list[list[SlideContent]],
    inp: DeckInput,
) -> list[ResolvedSlide]:
    slides: list[ResolvedSlide] = []

    # Cover
    slides.append(
        ResolvedSlide(
            layout=Layout.COVER,
            title=outline.title,
            subtitle=outline.subtitle,
            note=inp.audience,
        )
    )

    # Table of contents
    slides.append(
        ResolvedSlide(
            layout=Layout.TOC,
            title="目录" if _looks_chinese(outline.title) else "Contents",
            items=[Item(heading=sec.name) for sec in outline.sections],
        )
    )

    # Sections + content
    page = 1
    for si, (sec, content) in enumerate(zip(outline.sections, grouped_content), 1):
        slides.append(
            ResolvedSlide(
                layout=Layout.SECTION,
                title=sec.name,
                section_index=si,
                section_name=sec.name,
            )
        )
        for sc in content:
            slides.append(
                ResolvedSlide(
                    layout=sc.layout,
                    title=sc.title,
                    subtitle=sc.subtitle,
                    bullets=list(sc.bullets),
                    items=list(sc.items),
                    note=sc.note,
                    section_name=sec.name,
                    section_index=si,
                    page_number=page,
                )
            )
            page += 1

    # Closing
    slides.append(
        ResolvedSlide(
            layout=Layout.CLOSING,
            title="谢谢" if _looks_chinese(outline.title) else "Thank you",
            subtitle=outline.subtitle,
        )
    )
    return slides


def _looks_chinese(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)
