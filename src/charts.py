"""Generate WeChat 2.35:1 cover banner and high-DPI Top-10 LLM benchmark chart."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

ORG_COLORS = {
    "openai": "#10A37F",
    "google": "#2563EB",
    "anthropic": "#D97706",
    "deepseek": "#4F46E5",
    "alibaba": "#F97316",
    "qwen": "#F97316",
    "moonshot": "#0EA5E9",
    "zhipu": "#7C3AED",
    "xai": "#334155",
    "meta": "#0284C7",
    "mistral": "#EA580C",
    "bytedance": "#06B6D4",
}

FONT_CANDIDATES_REGULAR = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/NotoSansSC-VF.ttf",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]

FONT_CANDIDATES_BOLD = [
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/NotoSansSC-VF.ttf",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]


def _find_font(candidates: list[str]) -> str | None:
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def _load_pil_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_path = _find_font(FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REGULAR)
    if font_path:
        try:
            return ImageFont.truetype(font_path, size=size)
        except Exception as exc:
            logger.debug("Could not load font %s: %s", font_path, exc)
    return ImageFont.load_default()


def generate_cover_image(report_data: dict[str, Any], out_path: Path) -> Path:
    """Create a crisp 900x383 (2.35:1) WeChat official account cover banner."""
    width, height = 900, 383
    img = Image.new("RGB", (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Smooth vertical slate-to-deep-indigo gradient
    for y in range(height):
        ratio = y / max(height - 1, 1)
        r = int(12 + (24 - 12) * ratio)
        g = int(20 + (39 - 20) * ratio)
        b = int(38 + (74 - 38) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Subtle decorative geometric rings & accent bar
    draw.ellipse((620, -90, 990, 280), outline=(37, 99, 235), width=2)
    draw.ellipse((665, -45, 945, 235), outline=(16, 185, 129), width=1)
    draw.rectangle((46, 0, 126, 5), fill=(16, 185, 129))
    font_tag = _load_pil_font(17, bold=True)
    font_title = _load_pil_font(44, bold=True)
    font_sub = _load_pil_font(20, bold=False)
    font_card_label = _load_pil_font(15, bold=False)
    font_card_model = _load_pil_font(16, bold=True)
    font_card_score = _load_pil_font(22, bold=True)

    report_date = report_data.get("report_date", "")
    account_name = report_data.get("account_name", "大模型智能日报")

    tag_text = f"DAILY · {report_date}"
    tb = draw.textbbox((0, 0), tag_text, font=font_tag)
    pill_w = (tb[2] - tb[0]) + 34
    draw.rounded_rectangle((46, 44, 46 + pill_w, 78), radius=17, fill=(16, 185, 129))
    draw.text((46 + 17, 49), tag_text, fill=(10, 20, 35), font=font_tag)
    draw.text((46, 98), f"{account_name}", fill=(248, 250, 252), font=font_title)
    draw.text(
        (46, 158),
        "LMArena 综合智商 · 编程 · Agent · SWE-bench · 官方服务状态",
        fill=(148, 163, 184),
        font=font_sub,
    )

    # Top-3 live leaderboard cards across bottom
    entries = (
        report_data.get("boards", {})
        .get("text_overall", {})
        .get("entries", [])[:3]
    )
    card_w = 256
    card_h = 114
    gap = 20
    start_x = 46
    start_y = 224
    medal_colors = [(250, 204, 21), (203, 213, 225), (251, 146, 60)]

    for i, entry in enumerate(entries):
        x0 = start_x + i * (card_w + gap)
        y0 = start_y
        draw.rounded_rectangle(
            (x0, y0, x0 + card_w, y0 + card_h),
            radius=12,
            fill=(30, 41, 59),
            outline=(51, 65, 85),
            width=1,
        )
        accent = medal_colors[i] if i < len(medal_colors) else (56, 189, 248)
        draw.rounded_rectangle((x0 + 14, y0 + 14, x0 + 54, y0 + 38), radius=6, fill=accent)
        draw.text((x0 + 22, y0 + 16), f"#{entry['rank']}", fill=(15, 23, 42), font=font_card_label)
        draw.text(
            (x0 + 64, y0 + 16),
            str(entry.get("org_zh", entry.get("organization", "")))[:12],
            fill=(148, 163, 184),
            font=font_card_label,
        )
        mname = str(entry.get("model_name", ""))
        max_w = card_w - 28
        while len(mname) > 8 and draw.textbbox((0, 0), mname, font=font_card_model)[2] > max_w:
            mname = mname[:-2] + "…"
        draw.text((x0 + 14, y0 + 50), mname, fill=(248, 250, 252), font=font_card_model)
        draw.text(
            (x0 + 14, y0 + 77),
            f"ELO {entry['score']:.1f}",
            fill=(52, 211, 153),
            font=font_card_score,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    logger.info("Generated WeChat cover banner: %s", out_path)
    return out_path


def generate_top10_chart(report_data: dict[str, Any], out_path: Path, top_n: int = 10) -> Path | None:
    """Render a clean horizontal bar chart of Top-N LLM overall ELO ratings."""
    entries = (
        report_data.get("boards", {})
        .get("text_overall", {})
        .get("entries", [])[:top_n]
    )
    if not entries:
        logger.warning("No text_overall entries available for chart generation.")
        return None

    font_path = _find_font(FONT_CANDIDATES_REGULAR)
    font_prop = font_manager.FontProperties(fname=font_path) if font_path else None
    font_bold_path = _find_font(FONT_CANDIDATES_BOLD)
    font_bold_prop = font_manager.FontProperties(fname=font_bold_path) if font_bold_path else font_prop

    # Reverse so #1 is at top
    ordered = list(reversed(entries))
    labels = [f"#{e['rank']}  {e['model_name']}" for e in ordered]
    scores = [float(e["score"]) for e in ordered]
    colors = [
        ORG_COLORS.get(str(e.get("organization", "")).lower(), "#0D9488")
        for e in ordered
    ]

    min_score = min(scores)
    max_score = max(scores)
    x_min = max(0, int((min_score - 35) // 10 * 10))
    x_max = int((max_score + 38) // 10 * 10)

    fig, ax = plt.subplots(figsize=(9.2, 5.6), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    y_pos = list(range(len(ordered)))
    bars = ax.barh(y_pos, scores, height=0.62, color=colors, edgecolor="none", zorder=3)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=10.5, color="#1E293B", fontproperties=font_prop)
    ax.set_xlim(x_min, x_max)
    ax.xaxis.grid(True, linestyle="--", alpha=0.35, color="#CBD5E1", zorder=0)
    ax.set_axisbelow(True)

    for spine in ("top", "right", "bottom"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.tick_params(axis="x", colors="#64748B", labelsize=9.5)
    ax.tick_params(axis="y", length=0, pad=8)

    for bar, entry in zip(bars, ordered):
        val = float(entry["score"])
        org_zh = entry.get("org_zh", "")
        delta = entry.get("score_delta")
        delta_txt = ""
        if delta is not None and delta != 0:
            sign = "+" if delta > 0 else ""
            delta_txt = f" ({sign}{delta:.1f})"
        ax.text(
            val + (x_max - x_min) * 0.012,
            bar.get_y() + bar.get_height() / 2,
            f"{val:.1f}{delta_txt} · {org_zh}",
            va="center",
            ha="left",
            fontsize=9.5,
            color="#0F172A",
            fontproperties=font_bold_prop,
        )

    pub_date = report_data.get("boards", {}).get("text_overall", {}).get("publish_date", "")
    title_str = f"全球主流大模型综合智能榜 Top {len(ordered)}（LMArena ELO）"
    subtitle_str = f"统计日期：{report_data.get('report_date', '')}   |   榜单快照：{pub_date or '最新'}"

    fig.text(0.04, 0.94, title_str, fontsize=14, color="#0F172A", fontproperties=font_bold_prop)
    fig.text(0.04, 0.895, subtitle_str, fontsize=9.5, color="#64748B", fontproperties=font_prop)
    fig.text(
        0.04,
        0.02,
        f"数据来源：LMArena Official Dataset  ·  制图：{report_data.get('account_name', '大模型智能日报')}",
        fontsize=8.5,
        color="#94A3B8",
        fontproperties=font_prop,
    )

    plt.subplots_adjust(left=0.33, right=0.95, top=0.84, bottom=0.10)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160, facecolor="#FFFFFF")
    plt.close(fig)
    logger.info("Generated Top-%d chart: %s", len(ordered), out_path)
    return out_path
