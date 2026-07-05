"""Prompt builders for the outline and content stages.

All prompts are plain functions so the logic that assembles them is easy to read
and tweak. The structured-output schema does the heavy lifting on formatting, so
prompts focus on *intent, narrative, and quality bars* rather than JSON shape.
"""

from .schema import DeckInput, SectionPlan


RICHNESS_GUIDE = {
    "standard": "Keep text tight and scannable. Bullets ≤ 14 words. Prefer concrete nouns over filler.",
    "high": "Write vivid, specific, presentation-grade copy. Use concrete examples and numbers where honest. Bullets ≤ 16 words, no filler, no marketing fluff.",
}


def outline_prompt(
    inp: DeckInput,
    n_slides: int,
    theme_catalog: str,
    content_layouts: list[str],
    richness: str,
) -> str:
    return f"""You are a senior presentation designer and storyteller. Design the OUTLINE for a cohesive slide deck — one connected narrative, not a pile of independent cards.

# Input
- Topic: {inp.topic}
- Brief: {inp.brief or "(none provided)"}
- Audience: {inp.audience or "(general)"}

# Hard requirements
1. The deck MUST have a clear narrative arc: a hook/opening, logical development in sections, and a resolution/close.
2. Plan exactly {n_slides} CONTENT slides, grouped into 3-6 sections. Do NOT include cover, table-of-contents, section-divider, or closing slides — those are added automatically. Count only real content slides toward {n_slides}.
3. Sections must progress logically; slides within a section must build on each other. Avoid repetition across slides.
4. Tailor depth, tone, and examples to the audience: "{inp.audience or "general"}".
5. Vary the layouts so the deck feels designed, not templated. Do not use the same layout more than ~40% of the time. Pick the layout that best fits each slide's job.

# Available content layouts (choose per slide)
- bullets: a title + 3-5 short bullet points. Good for explanations and lists.
- cards: 2-4 titled cards, each with a heading + short body. Good for parallel concepts, features, options.
- steps: an ordered 3-5 step process, workflow, or sequence.
- comparison: a two-sided compare — A vs B, before vs after, or pros vs cons.
- stat: 1-3 headline numbers/metrics each with a short caption. Use only when real, meaningful numbers fit.
- quote: one strong sentence — a key insight, principle, or memorable takeaway.
- takeaways: a short recap of the key points of a section or the whole deck.
(Allowed layout keys: {", ".join(content_layouts)})

# Theme
Pick the ONE theme key whose mood best fits this topic + audience:
{theme_catalog}

# Style
{RICHNESS_GUIDE.get(richness, RICHNESS_GUIDE["standard"])}
Write all copy in the SAME language as the topic/brief (Chinese topic → Chinese slides).

# Output
Return the outline as structured JSON: a final title, a one-line subtitle, the chosen theme key, and the sections with their planned slides (each slide has a layout, a title, and a 1-2 sentence brief describing what it should convey).
"""


def content_prompt_section(
    inp: DeckInput,
    deck_title: str,
    full_outline_text: str,
    section: SectionPlan,
    richness: str,
) -> str:
    slide_lines = "\n".join(
        f"  {i+1}. [{s.layout.value}] {s.title} — {s.brief}"
        for i, s in enumerate(section.slides)
    )
    return f"""You are writing the final on-slide content for ONE section of a cohesive deck. Stay consistent with the overall narrative and do not repeat what other sections cover.

# Deck context
- Deck title: {deck_title}
- Topic: {inp.topic}
- Audience: {inp.audience or "general"}
- Full deck outline (for context, do not rewrite other sections):
{full_outline_text}

# This section: "{section.name}"
Produce final content for exactly these {len(section.slides)} slides, in order, keeping each slide's assigned layout:
{slide_lines}

# Per-layout field rules (fill ONLY the relevant fields; leave others empty)
- bullets: title + 3-5 `bullets` (NEVER fewer than 3). Each bullet is one crisp idea.
- cards: title + 2-4 `items`, each item = heading (2-5 words) + body (one sentence).
- steps: title + 3-5 `items` in order, each = heading (the step) + body (what happens).
- comparison: title + exactly 2 `items`; item.heading = side label, item.body = that side's points (you may separate points with " / ").
- stat: title + 1-3 `items`; item.heading = the number/metric (e.g. "3x", "80%"), item.body = what it means. Use only truthful, sensible figures; if none fit, keep it qualitative.
- quote: title = the one-sentence takeaway; optionally a short `subtitle` for attribution/context.
- takeaways: title + 3-5 `bullets` recapping the essential points.

# Quality bar
{RICHNESS_GUIDE.get(richness, RICHNESS_GUIDE["standard"])}
- Write in the SAME language as the topic/brief.
- Be specific and audience-appropriate. No lorem ipsum, no placeholders, no meta commentary.
- Add a short plain-text speaker `note` (1-2 sentences) per slide.

Return structured JSON with the slides in order.
"""


def content_prompt_whole_deck(
    inp: DeckInput,
    deck_title: str,
    full_outline_text: str,
    richness: str,
) -> str:
    return f"""You are writing the final on-slide content for an ENTIRE cohesive deck in one pass. Keep one connected narrative; do not repeat ideas across slides.

# Deck context
- Deck title: {deck_title}
- Topic: {inp.topic}
- Audience: {inp.audience or "general"}

# Planned slides (keep this exact order and each slide's assigned layout)
{full_outline_text}

# Per-layout field rules (fill ONLY the relevant fields; leave others empty)
- bullets: title + 3-5 `bullets` (NEVER fewer than 3).
- cards: title + 2-4 `items` (heading + one-sentence body).
- steps: title + 3-5 ordered `items` (heading + body).
- comparison: title + exactly 2 `items` (heading = side label, body = that side's points, " / "-separated).
- stat: title + 1-3 `items` (heading = number/metric, body = meaning). Truthful figures only.
- quote: title = one-sentence takeaway; optional short `subtitle`.
- takeaways: title + 3-5 `bullets`.

# Quality bar
{RICHNESS_GUIDE.get(richness, RICHNESS_GUIDE["standard"])}
- Same language as the topic/brief. Specific, audience-appropriate, no placeholders.
- Include a short plain-text speaker `note` per slide.

Return ALL slides as structured JSON, in the given order, one entry per planned slide.
"""
