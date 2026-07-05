#!/usr/bin/env python
"""slidesmith CLI — turn a JSON brief into a cohesive 25-30 slide .pptx.

Usage:
    python generate.py --input examples/1_python.json --output output/python.pptx
    python generate.py -i brief.json -o deck.pptx --profile fast

The whole pipeline is: outline (1 call) -> content (parallel/batched) ->
assemble -> render. It prints slide count, wall-clock time, and an estimated
LLM cost when finished.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

# Windows consoles often default to GBK; force UTF-8 so status output (and any
# CJK) prints cleanly regardless of the active code page.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

# Allow running as a script from anywhere.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.builder import build_pptx  # noqa: E402
from src.config import Settings  # noqa: E402
from src.generation import (  # noqa: E402
    assemble_deck,
    generate_content,
    generate_outline,
)
from src.llm import LLM  # noqa: E402
from src.schema import DeckInput  # noqa: E402
from src.theme import get_theme  # noqa: E402


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate a cohesive .pptx deck from a JSON brief.")
    p.add_argument("-i", "--input", required=True, help="Path to input JSON (topic/brief/audience)")
    p.add_argument("-o", "--output", required=True, help="Path to output .pptx")
    p.add_argument(
        "-p", "--profile", default="quality", choices=["quality", "fast"],
        help="quality = max beauty; fast = cost/speed trade-off (default: quality)",
    )
    p.add_argument("--min-slides", type=int, default=25)
    p.add_argument("--max-slides", type=int, default=30)
    return p.parse_args()


def load_input(path: str) -> DeckInput:
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return DeckInput(**raw)


def main() -> int:
    load_dotenv()
    args = parse_args()

    try:
        settings = Settings.load(args.profile)
    except Exception as e:
        print(f"[config error] {e}", file=sys.stderr)
        return 2
    settings.min_slides = args.min_slides
    settings.max_slides = args.max_slides

    try:
        inp = load_input(args.input)
    except Exception as e:
        print(f"[input error] could not read {args.input}: {e}", file=sys.stderr)
        return 2

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    llm = LLM(api_key=settings.api_key)
    t0 = time.time()

    print(f"▶ Topic: {inp.topic}")
    print(f"▶ Profile: {settings.profile.name} | model: {settings.profile.content_model}")

    print("① Generating outline (narrative arc + layouts + theme) …")
    outline = generate_outline(llm, settings, inp)
    theme = get_theme(outline.theme)
    n_planned = sum(len(s.slides) for s in outline.sections)
    print(f"   → '{outline.title}' | theme={theme.key} | {len(outline.sections)} sections, {n_planned} content slides")

    print("② Generating slide content …")
    grouped = generate_content(llm, settings, inp, outline)

    print("③ Assembling + rendering .pptx …")
    slides = assemble_deck(outline, grouped, inp)
    count = build_pptx(slides, theme, outline.title, str(out_path))

    dt = time.time() - t0
    cost = llm.usage.cost_usd(settings.price_in_per_m, settings.price_out_per_m)
    print("─" * 60)
    print(f"✅ Wrote {count} slides → {out_path}")
    print(f"   time: {dt:.1f}s | LLM calls: {llm.usage.calls} | "
          f"tokens in/out: {llm.usage.input_tokens}/{llm.usage.output_tokens} | "
          f"est. cost: ${cost:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
