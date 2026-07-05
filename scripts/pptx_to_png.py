"""Export a .pptx to per-slide PNGs using PowerPoint COM (Windows-only dev tool).

Run: python scripts/pptx_to_png.py output/smoke_render.pptx output/preview
"""

import sys
from pathlib import Path

import win32com.client  # type: ignore


def export(pptx_path: str, out_dir: str) -> None:
    pptx = Path(pptx_path).resolve()
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = win32com.client.Dispatch("PowerPoint.Application")
    pres = app.Presentations.Open(str(pptx), WithWindow=False)
    try:
        # 3 = ppSaveAsPNG at native slide size scaled up for clarity.
        for i, slide in enumerate(pres.Slides, 1):
            slide.Export(str(out / f"slide_{i:02d}.png"), "PNG", 1280, 720)
        print(f"Exported {pres.Slides.Count} slides -> {out}")
    finally:
        pres.Close()
        app.Quit()


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "output/smoke_render.pptx"
    dst = sys.argv[2] if len(sys.argv) > 2 else "output/preview"
    export(src, dst)
