"""Snapshot storage, day-over-day delta tracking, watched-model matching, and Chinese highlights."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from src.config import AppConfig

logger = logging.getLogger(__name__)

ORG_DISPLAY = {
    "openai": "OpenAI",
    "google": "Google",
    "anthropic": "Anthropic",
    "deepseek": "DeepSeek",
    "alibaba": "阿里 Qwen",
    "qwen": "阿里 Qwen",
    "moonshot": "月之暗面 Kimi",
    "zhipu": "智谱 GLM",
    "xai": "xAI",
    "meta": "Meta",
    "mistral": "Mistral",
    "bytedance": "字节豆包",
    "minimax": "MiniMax",
    "tencent": "腾讯混元",
    "baidu": "百度文心",
    "amazon": "Amazon",
}


def format_org(org: str) -> str:
    key = (org or "").strip().lower()
    return ORG_DISPLAY.get(key, org or "Unknown")


def load_previous_snapshot(snapshots_dir: Path, current_date: str) -> dict[str, Any] | None:
    """Load the most recent snapshot strictly earlier than current_date."""
    if not snapshots_dir.exists():
        return None
    candidates = sorted(
        p for p in snapshots_dir.glob("*.json") if p.stem < current_date
    )
    if not candidates:
        return None
    latest_prev = candidates[-1]
    try:
        return json.loads(latest_prev.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Failed to parse previous snapshot %s: %s", latest_prev, exc)
        return None


def save_snapshot(snapshots_dir: Path, report_date: str, data: dict[str, Any]) -> Path:
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    out = snapshots_dir / f"{report_date}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def _index_entries(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {e["model_name"].lower(): e for e in entries if e.get("model_name")}


def _attach_deltas(
    entries: list[dict[str, Any]],
    prev_entries: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    prev_map = _index_entries(prev_entries or [])
    enriched: list[dict[str, Any]] = []
    for entry in entries:
        item = dict(entry)
        item["org_zh"] = format_org(entry.get("organization", ""))
        prev = prev_map.get(entry["model_name"].lower())
        if prev:
            item["score_delta"] = round(entry["score"] - prev["score"], 1)
            # Positive rank_delta means moved UP (e.g., #4 -> #2 is +2)
            item["rank_delta"] = int(prev["rank"]) - int(entry["rank"])
            item["is_new"] = False
        else:
            item["score_delta"] = None
            item["rank_delta"] = None
            item["is_new"] = bool(prev_entries)
        enriched.append(item)
    return enriched


def _match_watched_models(
    cfg: AppConfig,
    overall: list[dict[str, Any]],
    coding: list[dict[str, Any]],
    agent: list[dict[str, Any]],
    webdev: list[dict[str, Any]],
    vision: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Find the top flagship model for each watched group plus exact pinned models."""
    coding_map = _index_entries(coding)
    agent_map = _index_entries(agent)
    webdev_map = _index_entries(webdev)
    vision_map = _index_entries(vision)

    def build_card(label: str, entry: dict[str, Any]) -> dict[str, Any]:
        key = entry["model_name"].lower()
        c_entry = coding_map.get(key)
        a_entry = agent_map.get(key)
        w_entry = webdev_map.get(key)
        v_entry = vision_map.get(key)
        return {
            "label": label,
            "model_name": entry["model_name"],
            "organization": entry["organization"],
            "org_zh": entry.get("org_zh", format_org(entry["organization"])),
            "overall_rank": entry["rank"],
            "overall_score": entry["score"],
            "score_delta": entry.get("score_delta"),
            "rank_delta": entry.get("rank_delta"),
            "is_new": entry.get("is_new", False),
            "coding_rank": c_entry["rank"] if c_entry else None,
            "coding_score": c_entry["score"] if c_entry else None,
            "agent_rank": a_entry["rank"] if a_entry else None,
            "agent_score": a_entry["score"] if a_entry else None,
            "webdev_rank": w_entry["rank"] if w_entry else None,
            "webdev_score": w_entry["score"] if w_entry else None,
            "vision_rank": v_entry["rank"] if v_entry else None,
            "vision_score": v_entry["score"] if v_entry else None,
        }

    cards: list[dict[str, Any]] = []
    seen_models: set[str] = set()

    # 1. Exact pinned models first
    overall_map = _index_entries(overall)
    for exact in cfg.pinned_exact_models:
        match = overall_map.get(exact.strip().lower())
        if match and match["model_name"].lower() not in seen_models:
            seen_models.add(match["model_name"].lower())
            cards.append(build_card("特别关注", match))

    # 2. Watched model families (best-ranked model in each family)
    for group in cfg.watched_models:
        label = str(group.get("label") or "关注系列")
        org_filter = str(group.get("organization") or "").strip().lower()
        keywords = [str(k).lower() for k in (group.get("keywords") or [])]

        best: dict[str, Any] | None = None
        for entry in overall:
            name_low = entry["model_name"].lower()
            org_low = entry["organization"].lower()
            if org_filter and org_low == org_filter:
                if not keywords or any(k in name_low for k in keywords):
                    best = entry
                    break
            elif keywords and any(k in name_low for k in keywords):
                best = entry
                break

        if best and best["model_name"].lower() not in seen_models:
            seen_models.add(best["model_name"].lower())
            cards.append(build_card(label, best))

    return cards


def _generate_insights(
    overall: list[dict[str, Any]],
    coding: list[dict[str, Any]],
    agent: list[dict[str, Any]],
    webdev: list[dict[str, Any]],
    swebench: dict[str, Any],
    statuses: list[dict[str, Any]],
    has_prev: bool,
) -> tuple[str, list[str]]:
    """Produce a sharp Chinese headline + 3-5 executive takeaways without needing an LLM call."""
    bullets: list[str] = []

    if overall:
        top1 = overall[0]
        top2 = overall[1] if len(overall) > 1 else None
        gap_str = ""
        if top2:
            gap = round(top1["score"] - top2["score"], 1)
            gap_str = f"，领先第二名 {top2['model_name']} {gap} 分"
        headline = f"{top1['model_name']} 领跑综合智商榜"
        bullets.append(
            f"综合智能榜首：{top1['model_name']}（{top1['org_zh']}）以 {top1['score']} ELO 稳居第一{gap_str}。"
        )
    else:
        headline = "主流大模型每日智能状态追踪"

    if coding:
        c1 = coding[0]
        bullets.append(
            f"编程能力标杆：{c1['model_name']}（{c1['org_zh']}）在 LMArena 代码专项中以 {c1['score']} 分排名第 1。"
        )

    if agent:
        a1 = agent[0]
        bullets.append(
            f"Agent 智能体实力：{a1['model_name']}（{a1['org_zh']}）位列 Agent 能力榜第 1（{a1['score']} 分），适合复杂多步工具调用任务。"
        )

    if webdev:
        # Highlight top open-weight or Chinese model in WebDev or Overall if present
        cn_orgs = {"deepseek", "alibaba", "qwen", "moonshot", "zhipu", "bytedance", "minimax"}
        cn_top = next((m for m in overall if m["organization"].lower() in cn_orgs), None)
        if cn_top:
            bullets.append(
                f"国产模型表现：{cn_top['model_name']}（{cn_top['org_zh']}）领跑国产阵营，当前综合榜第 {cn_top['rank']} 名（{cn_top['score']} 分）。"
            )

    # Highlight biggest movers if previous snapshot exists
    if has_prev and overall:
        movers = [
            m for m in overall[:30]
            if m.get("rank_delta") is not None and m["rank_delta"] != 0
        ]
        if movers:
            movers.sort(key=lambda x: abs(x["rank_delta"]), reverse=True)
            m = movers[0]
            direction = f"上升 {m['rank_delta']} 位" if m["rank_delta"] > 0 else f"下降 {abs(m['rank_delta'])} 位"
            bullets.append(f"榜单异动：{m['model_name']} 较上次快照{direction}，最新排第 {m['rank']} 名。")

    swe_entries = swebench.get("entries") or []
    if swe_entries:
        s1 = swe_entries[0]
        bullets.append(
            f"真实工程修 Bug（SWE-bench Verified）：{s1['model_name']} 解决率达到 {s1['score']}%。"
        )

    degraded = [s for s in statuses if s.get("level") not in {"operational", "unknown"}]
    if degraded:
        names = "、".join(s["provider"] for s in degraded)
        bullets.append(f"官方服务预警：{names} 当前检测到服务波动或维护，调用 API 请留意状态页。")
    elif statuses:
        bullets.append("官方服务状态：今日监测的主流大模型官方 API 均运行正常。")

    return headline, bullets[:6]


def build_daily_report_data(
    cfg: AppConfig,
    report_date: str,
    lmarena_raw: dict[str, Any],
    swebench_raw: dict[str, Any],
    aa_raw: dict[str, Any],
    provider_statuses: list[dict[str, Any]],
    prev_snapshot: dict[str, Any] | None,
) -> dict[str, Any]:
    """Combine all sources into a unified, delta-enriched daily report object."""
    boards = lmarena_raw.get("boards", {})
    prev_boards = (prev_snapshot or {}).get("boards", {})

    overall = _attach_deltas(
        boards.get("text_overall", {}).get("entries", []),
        prev_boards.get("text_overall", {}).get("entries") if prev_snapshot else None,
    )
    coding = _attach_deltas(
        boards.get("text_coding", {}).get("entries", []),
        prev_boards.get("text_coding", {}).get("entries") if prev_snapshot else None,
    )
    agent = _attach_deltas(
        boards.get("agent_capability", {}).get("entries", []),
        prev_boards.get("agent_capability", {}).get("entries") if prev_snapshot else None,
    )
    webdev = _attach_deltas(
        boards.get("webdev", {}).get("entries", []),
        prev_boards.get("webdev", {}).get("entries") if prev_snapshot else None,
    )
    vision = _attach_deltas(
        boards.get("vision", {}).get("entries", []),
        prev_boards.get("vision", {}).get("entries") if prev_snapshot else None,
    )

    watched_cards = _match_watched_models(cfg, overall, coding, agent, webdev, vision)
    headline, insights = _generate_insights(
        overall,
        coding,
        agent,
        webdev,
        swebench_raw,
        provider_statuses,
        has_prev=prev_snapshot is not None,
    )

    title = cfg.title_template.format(date=report_date, headline=headline)
    # Keep WeChat title within 64 chars limit
    if len(title) > 64:
        title = title[:63] + "…"

    return {
        "report_date": report_date,
        "prev_snapshot_date": (prev_snapshot or {}).get("report_date"),
        "title": title,
        "headline": headline,
        "account_name": cfg.account_name,
        "author": cfg.author,
        "tagline": cfg.tagline,
        "insights": insights,
        "watched_models": watched_cards,
        "boards": {
            "text_overall": {
                "title": "综合智能总榜（LMArena Text Overall）",
                "publish_date": boards.get("text_overall", {}).get("publish_date", ""),
                "total_models": boards.get("text_overall", {}).get("total_models", len(overall)),
                "entries": overall,
            },
            "text_coding": {
                "title": "编程能力专项榜（LMArena Coding）",
                "publish_date": boards.get("text_coding", {}).get("publish_date", ""),
                "total_models": boards.get("text_coding", {}).get("total_models", len(coding)),
                "entries": coding,
            },
            "agent_capability": {
                "title": "Agent 智能体能力榜（LMArena Agent）",
                "publish_date": boards.get("agent_capability", {}).get("publish_date", ""),
                "total_models": boards.get("agent_capability", {}).get("total_models", len(agent)),
                "entries": agent,
            },
            "webdev": {
                "title": "Web 开发实战榜（LMArena WebDev）",
                "publish_date": boards.get("webdev", {}).get("publish_date", ""),
                "total_models": boards.get("webdev", {}).get("total_models", len(webdev)),
                "entries": webdev,
            },
            "vision": {
                "title": "多模态视觉榜（LMArena Vision）",
                "publish_date": boards.get("vision", {}).get("publish_date", ""),
                "total_models": boards.get("vision", {}).get("total_models", len(vision)),
                "entries": vision,
            },
        },
        "swebench": swebench_raw,
        "artificial_analysis": aa_raw,
        "provider_statuses": provider_statuses,
        "errors": list(lmarena_raw.get("errors", [])),
    }
