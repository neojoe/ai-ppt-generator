"""Generate the 5 dev-set demos in both versions and record cost/latency.

Produces:
  demos/quality/<name>.pptx   (max-beauty version)
  demos/fast/<name>.pptx      (trade-off version)
  demos/metrics.md            (a markdown table for DESIGN.md)

Run: python scripts/run_demos.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

from dotenv import load_dotenv  # noqa: E402

from src.builder import build_pptx  # noqa: E402
from src.config import Settings  # noqa: E402
from src.generation import (  # noqa: E402
    assemble_deck,
    generate_content,
    generate_outline,
)
from src.llm import LLM, Usage  # noqa: E402
from src.schema import DeckInput  # noqa: E402
from src.theme import get_theme  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = [
    ("1_python", "examples/1_python.json"),
    ("2_review", "examples/2_review.json"),
    ("3_coffee", "examples/3_coffee.json"),
    ("4_rust", "examples/4_rust.json"),
    ("5_kyoto", "examples/5_kyoto.json"),
]
PROFILES = [("quality", "最大化美观度版"), ("fast", "Trade-off 版")]


def run_one(profile_name: str, name: str, json_path: str) -> dict:
    settings = Settings.load(profile_name)
    inp = DeckInput.model_validate_json((ROOT / json_path).read_text(encoding="utf-8"))
    usage = Usage()
    llm = LLM(api_key=settings.api_key, usage=usage)

    t0 = time.time()
    outline = generate_outline(llm, settings, inp)
    theme = get_theme(outline.theme)
    grouped = generate_content(llm, settings, inp, outline)
    slides = assemble_deck(outline, grouped, inp)
    out_path = ROOT / "demos" / profile_name / f"{name}.pptx"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    count = build_pptx(slides, theme, outline.title, str(out_path))
    dt = time.time() - t0

    cost = usage.cost_usd(settings.price_in_per_m, settings.price_out_per_m)
    print(f"[{profile_name:7}] {name:9} → {count} slides, {dt:5.1f}s, "
          f"{usage.calls} calls, ${cost:.4f}  ({theme.key})", flush=True)
    return {
        "name": name, "profile": profile_name, "slides": count,
        "seconds": dt, "calls": usage.calls,
        "in": usage.input_tokens, "out": usage.output_tokens, "cost": cost,
        "model": settings.profile.content_model, "theme": theme.key,
    }


def main() -> int:
    load_dotenv(ROOT / ".env")
    rows = []
    for profile_name, _ in PROFILES:
        for name, path in EXAMPLES:
            try:
                rows.append(run_one(profile_name, name, path))
            except Exception as e:  # noqa: BLE001
                print(f"[{profile_name}] {name} FAILED: {e}")

    # Write markdown metrics.
    lines = ["# Demo 实测数据\n"]
    for profile_name, label in PROFILES:
        subset = [r for r in rows if r["profile"] == profile_name]
        if not subset:
            continue
        model = subset[0]["model"]
        lines.append(f"\n## {label}（profile=`{profile_name}`, model=`{model}`）\n")
        lines.append("| 主题 | 页数 | 用时(s) | LLM调用 | 输入token | 输出token | 估算成本(USD) | 主题色 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in subset:
            lines.append(
                f"| {r['name']} | {r['slides']} | {r['seconds']:.1f} | {r['calls']} | "
                f"{r['in']} | {r['out']} | ${r['cost']:.4f} | {r['theme']} |"
            )
        if subset:
            n = len(subset)
            lines.append(
                f"| **均值** | {sum(r['slides'] for r in subset)//n} | "
                f"{sum(r['seconds'] for r in subset)/n:.1f} | "
                f"{sum(r['calls'] for r in subset)//n} | — | — | "
                f"${sum(r['cost'] for r in subset)/n:.4f} | — |"
            )
    (ROOT / "demos" / "metrics.md").parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "demos" / "metrics.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nMetrics written -> {ROOT / 'demos' / 'metrics.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
