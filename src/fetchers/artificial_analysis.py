"""Optional fetcher for the official Artificial Analysis Intelligence Index v2 free API."""

from __future__ import annotations

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)

AA_FREE_URL = "https://artificialanalysis.ai/api/v2/language/models/free"


def fetch_artificial_analysis(api_key: str, limit: int = 30, timeout: int = 20) -> dict[str, Any]:
    """Fetch Artificial Analysis Intelligence Index, speed, and pricing when API key is provided."""
    if not api_key:
        return {
            "source": "Artificial Analysis",
            "enabled": False,
            "entries": [],
        }

    headers = {
        "x-api-key": api_key,
        "User-Agent": "llm-daily-wechat/1.0",
    }
    try:
        resp = requests.get(AA_FREE_URL, headers=headers, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.warning("Artificial Analysis API fetch failed: %s", exc)
        return {
            "source": "Artificial Analysis",
            "enabled": True,
            "entries": [],
            "error": str(exc),
        }

    models = payload.get("data", [])
    cleaned: list[dict[str, Any]] = []
    for item in models:
        evals = item.get("evaluations") or {}
        idx_score = evals.get("artificial_analysis_intelligence_index")
        if idx_score is None:
            continue
        pricing = item.get("pricing") or {}
        perf = item.get("performance_v3") or item.get("performance") or {}
        creator = item.get("model_creator") or {}
        cleaned.append(
            {
                "model_name": str(item.get("name") or item.get("slug") or "").strip(),
                "organization": str(creator.get("name") or "Unknown"),
                "intelligence_index": round(float(idx_score), 1),
                "coding_index": evals.get("artificial_analysis_coding_index"),
                "math_index": evals.get("artificial_analysis_math_index"),
                "price_input_1m": pricing.get("price_1m_input_tokens"),
                "price_output_1m": pricing.get("price_1m_output_tokens"),
                "tokens_per_sec": perf.get("mean_output_tokens_per_second"),
            }
        )

    cleaned.sort(key=lambda x: -x["intelligence_index"])
    for i, entry in enumerate(cleaned[:limit], start=1):
        entry["rank"] = i

    logger.info("Fetched Artificial Analysis: %d ranked models", min(len(cleaned), limit))
    return {
        "source": "Artificial Analysis",
        "enabled": True,
        "index_version": payload.get("intelligence_index_version"),
        "entries": cleaned[:limit],
    }
