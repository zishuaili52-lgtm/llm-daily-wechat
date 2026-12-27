"""Fetcher for the official LMArena leaderboard dataset via Hugging Face Datasets Server."""

from __future__ import annotations

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)

HF_FILTER_URL = "https://datasets-server.huggingface.co/filter"
DATASET_ID = "lmarena-ai/leaderboard-dataset"
DEFAULT_HEADERS = {"User-Agent": "llm-daily-wechat/1.0"}


def _fetch_board(
    config: str,
    category: str = "overall",
    limit: int = 100,
    timeout: int = 20,
) -> dict[str, Any]:
    """Fetch ranked entries from a single LMArena leaderboard config and category."""
    entries: list[dict[str, Any]] = []
    publish_date = ""
    total_models = 0

    page_size = min(limit, 100)
    offset = 0
    while len(entries) < limit:
        params = {
            "dataset": DATASET_ID,
            "config": config,
            "split": "latest",
            "where": f"\"category\"='{category}'",
            "offset": offset,
            "length": min(page_size, limit - len(entries)),
        }
        resp = requests.get(
            HF_FILTER_URL, params=params, headers=DEFAULT_HEADERS, timeout=timeout
        )
        resp.raise_for_status()
        payload = resp.json()
        total_models = int(payload.get("num_rows_total") or 0)
        rows = payload.get("rows", [])
        if not rows:
            break

        for item in rows:
            row = item.get("row", {})
            score = row.get("rating")
            if score is None:
                score = row.get("index_score")
            if score is None:
                continue

            ci_lower = row.get("rating_lower", row.get("index_score_ci_lower"))
            ci_upper = row.get("rating_upper", row.get("index_score_ci_upper"))
            votes = row.get("vote_count", row.get("session_count"))
            pub_date = str(row.get("leaderboard_publish_date") or "")
            if pub_date and not publish_date:
                publish_date = pub_date

            entries.append(
                {
                    "rank": int(round(float(row.get("rank") or (len(entries) + 1)))),
                    "model_name": str(row.get("model_name") or "").strip(),
                    "organization": str(row.get("organization") or "unknown").strip(),
                    "license": str(row.get("license") or "Unknown").strip(),
                    "score": round(float(score), 1),
                    "ci_lower": round(float(ci_lower), 1) if ci_lower is not None else None,
                    "ci_upper": round(float(ci_upper), 1) if ci_upper is not None else None,
                    "votes": int(round(float(votes))) if votes is not None else None,
                    "publish_date": pub_date,
                }
            )

        if len(rows) < page_size:
            break
        offset += len(rows)

    entries.sort(key=lambda x: (x["rank"], -x["score"]))
    return {
        "source": "LMArena",
        "config": config,
        "category": category,
        "publish_date": publish_date,
        "total_models": total_models or len(entries),
        "entries": entries,
    }


def fetch_all_lmarena(timeout: int = 20) -> dict[str, Any]:
    """Fetch key LMArena leaderboards: text overall, text coding, agent, webdev, vision."""
    board_specs = [
        ("text_overall", "text", "overall", 200),
        ("text_coding", "text", "coding", 100),
        ("agent_capability", "agent_capability", "overall", 80),
        ("webdev", "webdev", "overall", 80),
        ("vision", "vision", "overall", 80),
    ]
    results: dict[str, Any] = {}
    errors: list[str] = []

    for key, cfg, cat, limit in board_specs:
        try:
            results[key] = _fetch_board(cfg, cat, limit=limit, timeout=timeout)
            logger.info(
                "Fetched LMArena %s: %d entries (date=%s)",
                key,
                len(results[key]["entries"]),
                results[key]["publish_date"],
            )
        except Exception as exc:
            msg = f"LMArena {key} fetch failed: {exc}"
            logger.warning(msg)
            errors.append(msg)
            results[key] = {
                "source": "LMArena",
                "config": cfg,
                "category": cat,
                "publish_date": "",
                "total_models": 0,
                "entries": [],
                "error": str(exc),
            }

    return {"boards": results, "errors": errors}
