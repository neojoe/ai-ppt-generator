# Slidesmith · AI 演示文稿生成器

输入一段 JSON（主题 / 简介 / 受众），输出一份 **25–30 页、风格统一、可直接打开的 `.pptx`**。

一条命令即可完成「大纲 → 逐页内容 → 排版渲染」的全流程，不依赖任何「一键生成 PPT」的 SaaS 产品，全部由本地代码 + GLM 文本模型（`glm-4.7-flash`，免费）驱动。

---

## 效果速览

- 统一的设计系统（配色 / 字体 / 版式网格），整套幻灯片是「一套」而非「一堆」
- 封面、目录、章节页、多种内容版式、结束页，具备完整叙事结构
- 11 种版式（要点 / 卡片 / 步骤 / 对比 / 数据 / 金句 / 小结 …），由模型按内容自动选型
- 6 套主题配色，按主题与受众自动匹配，保证不同输入之间的「多样性」

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
cp .env.example .env
# 编辑 .env，填入你的 GLM_API_KEY
```

在 [智谱 BigModel 开放平台](https://open.bigmodel.cn/) 免费申请 Key（`glm-4.7-flash` 免费）。

### 3. 生成

```bash
python generate.py -i examples/1_python.json -o output/python.pptx
```

## 输入格式

```json
{
  "topic": "Python 入门 30 分钟",
  "brief": "帮零基础的人理解变量、循环、函数、列表、字典",
  "audience": "编程零基础"
}
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `topic` | 是 | 演示主题 |
| `brief` | 否 | 补充说明，越具体生成越贴合 |
| `audience` | 否 | 目标受众，影响语气、深度与用词 |

`examples/` 下提供 5 份不同领域的示例输入。

## 命令行参数

```bash
python generate.py -i <输入.json> -o <输出.pptx> [选项]
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `-i, --input` | — | 输入 JSON 路径（必填） |
| `-o, --output` | — | 输出 `.pptx` 路径（必填） |
| `-p, --profile` | `quality` | `quality`=最佳美观；`fast`=成本/速度优先 |
| `--min-slides` | 25 | 最少页数 |
| `--max-slides` | 30 | 最多页数 |

### 两种档位（Profile）

| 档位 | 内容生成策略 | LLM 调用数 | 特点 |
| --- | --- | --- | --- |
| `quality`（最佳美观版） | 每章一次、串行调用 | ~1 + 章节数 | 内容更充实、上下文更聚焦（串行以避开 GLM 免费档限流） |
| `fast`（Trade-off 版） | 整份一次调用 | 2 | 最省、最快 |

> 两档都使用 `glm-4.7-flash`（免费）；可用环境变量 `SLIDESMITH_OUTLINE_MODEL` / `SLIDESMITH_CONTENT_MODEL` 覆盖。

## 项目结构

```
.                          # 项目根目录
├── generate.py            # CLI 入口：JSON → .pptx
├── requirements.txt
├── .env.example
├── README.md
├── DESIGN.md              # 决策日志（架构/选型/一致性/成本/AI 协作复盘）
├── src/
│   ├── config.py          # 运行配置 + 档位定义（beauty/cost/speed 取舍）
│   ├── theme.py           # 主题系统：6 套配色 + 字体
│   ├── schema.py          # Pydantic 数据模型（同时作为 LLM 结构化输出 schema）
│   ├── prompts.py         # 大纲 / 内容阶段的 Prompt 构造
│   ├── llm.py             # GLM 封装：结构化输出 + 重试 + Token 计量
│   ├── generation.py      # 两阶段生成管线 + 组装成可渲染的 deck
│   ├── layouts.py         # python-pptx 渲染器，每种版式一个函数
│   └── builder.py         # 组装 .pptx 文件
├── examples/              # 5 份示例输入
├── scripts/
│   ├── smoke_render.py    # 离线渲染冒烟测试（不调 API）
│   ├── pptx_to_png.py     # 用 PowerPoint 导出预览图（Windows）
│   └── run_demos.py       # 批量生成 5 主题 × 两档 demo + 成本/时延表
├── demos/                # 交付 demo（.pptx）+ metrics.md
└── output/               # 生成结果（默认被 .gitignore 忽略）
```

## 工作原理（三步）

1. **大纲阶段（1 次调用）**：设计叙事主线，划分 3–6 个章节，为每页分配版式，并根据主题/受众挑选配色主题。
2. **内容阶段（并发/单次）**：把每页的 brief 展开为最终上稿文案（结构化 JSON），大纲决定版式与顺序，内容只负责填字。
3. **渲染阶段（本地）**：用 `python-pptx` 按统一设计系统把每页画出来，自动补上封面、目录、章节页、结束页与页码/页脚。

更详细的架构、模型选型、一致性/多样性策略、成本/延迟分析见 [DESIGN.md](DESIGN.md)。

## 开发者工具

```bash
# 不消耗 API，验证渲染是否正常（覆盖所有版式）
python scripts/smoke_render.py

# 把生成的 pptx 导出成逐页 PNG（需要本机安装 PowerPoint）
python scripts/pptx_to_png.py output/python.pptx output/preview
```

## 注意事项

- **不要把真实 API Key 提交到仓库。** `.env` 已在 `.gitignore` 中忽略。
- 幻灯片使用「微软雅黑」，在未安装该字体的系统上放映时会回退到系统默认中文字体。
- GLM 免费档有并发/QPS 限制，批量生成时如遇 `429`（“访问量过大”），程序会自动退避重试；`quality` 档已串行化章节调用以避开该限制。
