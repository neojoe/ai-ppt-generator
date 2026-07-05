"""Visual theme system.

A theme is a small, self-consistent design system: a color palette plus a font
pairing. Every slide in a deck is rendered with the same theme, which is what
guarantees a deck looks like *one set* rather than a pile of unrelated slides.

We ship several distinct themes so that different topics/audiences can get a
visually different result (diversity) while any single deck stays internally
consistent.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    key: str
    mood: str  # human description; also used to help the LLM pick a fitting theme
    bg: str  # slide background
    surface: str  # card / panel fill
    surface_alt: str  # secondary panel fill
    primary: str  # headings / strong elements
    accent: str  # main accent (bars, numbers, highlights)
    accent2: str  # secondary accent
    text: str  # body text
    muted: str  # captions / secondary text
    on_accent: str  # text placed on top of accent fills
    on_primary: str  # text placed on top of primary fills
    heading_font: str
    body_font: str


# All hex values are 6-digit RRGGBB (no leading '#').
THEMES = {
    "midnight": Theme(
        key="midnight",
        mood="professional, corporate, finance, serious, trustworthy",
        bg="FFFFFF",
        surface="F3F5FB",
        surface_alt="E7EBF7",
        primary="16224A",
        accent="3355E6",
        accent2="D9A441",
        text="2B3350",
        muted="7C86A3",
        on_accent="FFFFFF",
        on_primary="FFFFFF",
        heading_font="Microsoft YaHei",
        body_font="Microsoft YaHei",
    ),
    "graphite": Theme(
        key="graphite",
        mood="modern, minimal, tech, engineering, clean, developer",
        bg="FFFFFF",
        surface="F4F5F7",
        surface_alt="E9EBEE",
        primary="1F2328",
        accent="2F6FED",
        accent2="27C093",
        text="2C313A",
        muted="8A929E",
        on_accent="FFFFFF",
        on_primary="FFFFFF",
        heading_font="Microsoft YaHei",
        body_font="Microsoft YaHei",
    ),
    "forest": Theme(
        key="forest",
        mood="natural, calm, lifestyle, sustainability, growth, organic",
        bg="FFFFFF",
        surface="F0F5EF",
        surface_alt="E1EDDF",
        primary="1E3D2F",
        accent="2E8B57",
        accent2="C9843E",
        text="2A3B33",
        muted="7E8F84",
        on_accent="FFFFFF",
        on_primary="FFFFFF",
        heading_font="Microsoft YaHei",
        body_font="Microsoft YaHei",
    ),
    "sunset": Theme(
        key="sunset",
        mood="warm, creative, friendly, casual, personal, energetic, storytelling",
        bg="FFFFFF",
        surface="FDF2EC",
        surface_alt="FAE3D6",
        primary="7A2E1E",
        accent="E4632B",
        accent2="E0A83B",
        text="4A3129",
        muted="A88778",
        on_accent="FFFFFF",
        on_primary="FFFFFF",
        heading_font="Microsoft YaHei",
        body_font="Microsoft YaHei",
    ),
    "ocean": Theme(
        key="ocean",
        mood="fresh, bright, education, approachable, informative, beginner-friendly",
        bg="FFFFFF",
        surface="EEF6F8",
        surface_alt="DBEDF1",
        primary="0E3A45",
        accent="1E9AB0",
        accent2="F0A63C",
        text="24424A",
        muted="789AA2",
        on_accent="FFFFFF",
        on_primary="FFFFFF",
        heading_font="Microsoft YaHei",
        body_font="Microsoft YaHei",
    ),
    "plum": Theme(
        key="plum",
        mood="elegant, premium, cultural, travel, refined, editorial",
        bg="FFFFFF",
        surface="F6F1F7",
        surface_alt="ECE0EE",
        primary="3D2247",
        accent="8E4A9E",
        accent2="D08A3E",
        text="3A2E40",
        muted="9B8AA0",
        on_accent="FFFFFF",
        on_primary="FFFFFF",
        heading_font="Microsoft YaHei",
        body_font="Microsoft YaHei",
    ),
}

DEFAULT_THEME = "graphite"


def get_theme(key: str) -> Theme:
    return THEMES.get(key, THEMES[DEFAULT_THEME])


def theme_catalog() -> str:
    """A compact catalog string the outline LLM uses to pick a fitting theme."""
    return "\n".join(f"- {t.key}: {t.mood}" for t in THEMES.values())
