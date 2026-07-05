"""Runtime configuration and generation profiles.

A "profile" bundles the trade-off knobs (which model, how many parallel calls,
how rich the content) so the CLI can switch between a max-beauty run and a
cost/speed-optimized run with a single flag.
"""

import os
from dataclasses import dataclass, field


@dataclass
class Profile:
    """A generation profile controls the beauty / cost / speed trade-off."""

    name: str
    outline_model: str
    content_model: str
    # How slide content is expanded:
    #   "per_section" -> one parallel LLM call per section (richer, more calls)
    #   "whole_deck"  -> a single call expands every slide (cheapest, fastest)
    content_strategy: str
    max_concurrency: int
    # Soft guidance passed into prompts to steer verbosity/detail.
    richness: str
    # >0 enables GLM "thinking" (deeper but much slower/verbose); 0 disables it.
    thinking_budget: int


QUALITY = Profile(
    name="quality",
    outline_model="glm-4.7-flash",
    content_model="glm-4.7-flash",
    content_strategy="per_section",
    # Free-tier GLM has a very low QPS cap; serialize section calls (each takes
    # ~15s, which naturally spaces requests) to avoid 429s and silent fallbacks.
    max_concurrency=1,
    richness="high",
    thinking_budget=0,
)

FAST = Profile(
    name="fast",
    outline_model="glm-4.7-flash",
    content_model="glm-4.7-flash",
    content_strategy="whole_deck",
    max_concurrency=2,
    richness="standard",
    thinking_budget=0,
)

PROFILES = {"quality": QUALITY, "fast": FAST}


@dataclass
class Settings:
    api_key: str
    profile: Profile
    min_slides: int = 25
    max_slides: int = 30
    # glm-4.7-flash is free; pricing is kept at 0 and we still report token
    # counts. Set these if you switch to a paid model.
    price_in_per_m: float = 0.0
    price_out_per_m: float = 0.0

    @staticmethod
    def load(profile_name: str = "quality") -> "Settings":
        api_key = (
            os.environ.get("GLM_API_KEY", "").strip()
            or os.environ.get("ZHIPU_API_KEY", "").strip()
        )
        if not api_key:
            raise RuntimeError(
                "GLM_API_KEY is not set. Copy .env.example to .env and add your key, "
                "or export GLM_API_KEY in your shell."
            )
        profile = PROFILES.get(profile_name)
        if profile is None:
            raise ValueError(
                f"Unknown profile '{profile_name}'. Choose one of: {', '.join(PROFILES)}"
            )
        # Allow env overrides for models.
        if os.environ.get("SLIDESMITH_OUTLINE_MODEL"):
            profile.outline_model = os.environ["SLIDESMITH_OUTLINE_MODEL"]
        if os.environ.get("SLIDESMITH_CONTENT_MODEL"):
            profile.content_model = os.environ["SLIDESMITH_CONTENT_MODEL"]
        return Settings(api_key=api_key, profile=profile)
