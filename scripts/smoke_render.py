"""Offline rendering smoke test — no API calls.

Feeds hand-written data covering every layout through the assembler + builder so
we can validate the .pptx output independently of the LLM / quota.

Run: python scripts/smoke_render.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.builder import build_pptx  # noqa: E402
from src.generation import assemble_deck  # noqa: E402
from src.schema import (  # noqa: E402
    DeckInput,
    DeckOutline,
    Item,
    Layout,
    SectionPlan,
    SlideContent,
    SlidePlan,
)
from src.theme import get_theme  # noqa: E402


def main() -> int:
    inp = DeckInput(topic="渲染冒烟测试", brief="覆盖全部版式", audience="开发者")

    outline = DeckOutline(
        title="Slidesmith 渲染冒烟测试",
        subtitle="一次覆盖所有版式的视觉验证",
        theme="ocean",
        sections=[
            SectionPlan(name="基础版式", slides=[
                SlidePlan(layout=Layout.BULLETS, title="要点列表", brief=""),
                SlidePlan(layout=Layout.CARDS, title="卡片网格", brief=""),
                SlidePlan(layout=Layout.STEPS, title="步骤流程", brief=""),
            ]),
            SectionPlan(name="进阶版式", slides=[
                SlidePlan(layout=Layout.COMPARISON, title="双栏对比", brief=""),
                SlidePlan(layout=Layout.STAT, title="关键数字", brief=""),
                SlidePlan(layout=Layout.QUOTE, title="金句", brief=""),
                SlidePlan(layout=Layout.TAKEAWAYS, title="小结", brief=""),
            ]),
        ],
    )

    grouped = [
        [
            SlideContent(layout=Layout.BULLETS, title="变量是什么", bullets=[
                "变量就是给数据起一个名字，方便反复使用",
                "用等号赋值：name = \"小明\"",
                "变量可以随时被重新赋值",
                "命名要见名知意，区分大小写",
            ]),
            SlideContent(layout=Layout.CARDS, title="四种核心数据类型", items=[
                Item(heading="整数 int", body="表示不带小数的数字，例如 42"),
                Item(heading="字符串 str", body="表示文本，用引号包裹"),
                Item(heading="列表 list", body="有序可变的一组元素"),
                Item(heading="字典 dict", body="键值对的集合，按键取值"),
            ]),
            SlideContent(layout=Layout.STEPS, title="写第一个程序", items=[
                Item(heading="打开编辑器", body="新建一个 .py 文件"),
                Item(heading="写代码", body="输入 print(\"Hello\")"),
                Item(heading="运行", body="执行 python hello.py"),
                Item(heading="看结果", body="终端打印出 Hello"),
            ]),
        ],
        [
            SlideContent(layout=Layout.COMPARISON, title="列表 vs 字典", items=[
                Item(heading="列表 List", body="按顺序存放 / 用下标访问 / 适合排队的数据"),
                Item(heading="字典 Dict", body="按键存放 / 用键访问 / 适合查表的数据"),
            ]),
            SlideContent(layout=Layout.STAT, title="为什么值得学", items=[
                Item(heading="30分钟", body="就能写出能跑的代码"),
                Item(heading="Top 1", body="最受欢迎的入门语言"),
                Item(heading="无限", body="从数据到 AI 的可能性"),
            ]),
            SlideContent(layout=Layout.QUOTE, title="编程不是天赋，而是可以练出来的手艺。",
                         subtitle="—— 给每一个刚起步的人"),
            SlideContent(layout=Layout.TAKEAWAYS, title="今天记住这些就够了", bullets=[
                "变量、循环、函数是三块基石",
                "列表和字典解决大多数数据问题",
                "先跑起来，再慢慢优化",
                "多动手，报错是最好的老师",
            ]),
        ],
    ]

    slides = assemble_deck(outline, grouped, inp)
    out = Path(__file__).resolve().parent.parent / "output" / "smoke_render.pptx"
    out.parent.mkdir(parents=True, exist_ok=True)
    count = build_pptx(slides, get_theme(outline.theme), outline.title, str(out))
    print(f"OK: wrote {count} slides -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
