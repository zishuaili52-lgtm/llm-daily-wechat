"""Fetcher for official SWE-bench Verified coding benchmark leaderboard."""

from __future__ import annotations

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)

SWEBENCH_URLS = [
    "https://cdn.jsdelivr.net/gh/SWE-bench/swe-bench.github.io@master/data/leaderboards.json",
    "https://raw.githubusercontent.com/SWE-bench/swe-bench.github.io/master/data/leaderboards.json",
]
DEFAULT_HEADERS = {"User-Agent": "llm-daily-wechat/1.0"}


def fetch_swebench_verified(limit: int = 15, timeout: int = 20) -> dict[str, Any]:
    """Fetch the SWE-bench Verified leaderboard and return top unique models."""
    last_error = ""
    payload: dict[str, Any] | None = None

    for url in SWEBENCH_URLS:
        try:
            resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
            break
        except Exception as exc:
            last_error = f"{url}: {exc}"
            logger.warning("SWE-bench fetch failed via %s: %s", url, exc)

    if not payload:
        return {
            "source": "SWE-bench Verified",
            "publish_date": "",
            "entries": [],
            "error": last_error or "Unable to fetch SWE-bench data",
        }

    verified_results: list[dict[str, Any]] = []
    for board in payload.get("leaderboards", []):
        if str(board.get("name", "")).lower() == "verified":
            verified_results = board.get("results", [])
            break

    # Deduplicate by model_display/name keeping highest resolved %
    best_by_name: dict[str, dict[str, Any]] = {}
    latest_date = ""
    for item in verified_results:
        resolved = item.get("resolved")
        if resolved is None:
            continue
        score = round(float(resolved), 2)
        name = str(item.get("name") or item.get("model_display") or "").strip()
        if not name:
            continue
        date_str = str(item.get("date") or "")
        if date_str > latest_date:
            latest_date = date_str
        key = name.lower()
        prev = best_by_name.get(key)
        if prev is None or score > prev["score"]:
            best_by_name[key] = {
                "model_name": name,
                "model_display": str(item.get("model_display") or name),
                "organization": str(item.get("model_org") or item.get("agent_org") or "Unknown"),
                "score": score,
                "date": date_str,
                "open_source_model": bool(item.get("os_model", False)),
            }

    ranked = sorted(best_by_name.values(), key=lambda x: (-x["score"], x["model_name"]))
    entries = []
    for idx, entry in enumerate(ranked[:limit], start=1):
        entry["rank"] = idx
        entries.append(entry)

    logger.info("Fetched SWE-bench Verified: %d top entries (latest=%s)", len(entries), latest_date)
    return {
        "source": "SWE-bench Verified",
        "publish_date": latest_date,
        "total_submissions": len(verified_results),
        "entries": entries,
    }
