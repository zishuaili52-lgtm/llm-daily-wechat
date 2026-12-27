"""Live official provider API health & incident monitor."""

from __future__ import annotations

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {"User-Agent": "llm-daily-wechat/1.0"}

STATUSPAGE_PROVIDERS = [
    ("OpenAI", "https://status.openai.com/api/v2/summary.json", "https://status.openai.com"),
    ("Anthropic (Claude)", "https://status.anthropic.com/api/v2/summary.json", "https://status.anthropic.com"),
    ("Mistral AI", "https://status.mistral.ai/api/v2/summary.json", "https://status.mistral.ai"),
    ("Groq", "https://groqstatus.com/api/v2/summary.json", "https://groqstatus.com"),
]

INDICATOR_LABELS = {
    "none": ("正常", "operational"),
    "minor": ("轻微波动", "degraded"),
    "major": ("部分故障", "major"),
    "critical": ("严重故障", "critical"),
    "maintenance": ("维护中", "maintenance"),
}


def _fetch_statuspage(name: str, api_url: str, page_url: str, timeout: int = 10) -> dict[str, Any]:
    resp = requests.get(api_url, headers=DEFAULT_HEADERS, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    status_obj = data.get("status") or {}
    indicator = str(status_obj.get("indicator") or "none").lower()
    description = str(status_obj.get("description") or "Unknown")
    label_zh, level = INDICATOR_LABELS.get(indicator, ("未知", "unknown"))

    active_incidents = [
        str(inc.get("name") or "")
        for inc in (data.get("incidents") or [])
        if str(inc.get("status") or "").lower() not in {"resolved", "postmortem"}
    ]
    degraded_components = [
        str(c.get("name") or "")
        for c in (data.get("components") or [])
        if str(c.get("status") or "").lower() != "operational"
    ]

    return {
        "provider": name,
        "status_zh": label_zh,
        "level": level,
        "description": description,
        "active_incidents": active_incidents[:3],
        "degraded_components": degraded_components[:4],
        "url": page_url,
    }


def _fetch_google_cloud_ai_status(timeout: int = 10) -> dict[str, Any]:
    """Check Google Cloud incidents feed specifically for Vertex AI / Gemini API incidents."""
    url = "https://status.cloud.google.com/incidents.json"
    resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    resp.raise_for_status()
    incidents = resp.json()
    active_ai: list[str] = []
    for inc in incidents:
        if inc.get("end"):
            continue
        title = str(inc.get("external_desc") or inc.get("service_name") or "")
        affected = " ".join(
            str(p.get("title") or "") for p in (inc.get("affected_products") or [])
        )
        combined = f"{title} {affected}".lower()
        if any(k in combined for k in ("vertex", "gemini", "generative", "ai studio")):
            active_ai.append(title[:80])

    if active_ai:
        return {
            "provider": "Google (Gemini / Vertex)",
            "status_zh": "轻微波动",
            "level": "degraded",
            "description": f"{len(active_ai)} 个进行中事件",
            "active_incidents": active_ai[:3],
            "degraded_components": [],
            "url": "https://status.cloud.google.com",
        }
    return {
        "provider": "Google (Gemini / Vertex)",
        "status_zh": "正常",
        "level": "operational",
        "description": "All AI Services Operational",
        "active_incidents": [],
        "degraded_components": [],
        "url": "https://status.cloud.google.com",
    }


def fetch_provider_statuses(timeout: int = 10) -> list[dict[str, Any]]:
    """Fetch official operational status across major LLM API providers."""
    statuses: list[dict[str, Any]] = []
    for name, api_url, page_url in STATUSPAGE_PROVIDERS:
        try:
            statuses.append(_fetch_statuspage(name, api_url, page_url, timeout=timeout))
        except Exception as exc:
            logger.warning("Status check failed for %s: %s", name, exc)
            statuses.append(
                {
                    "provider": name,
                    "status_zh": "暂不可达",
                    "level": "unknown",
                    "description": str(exc)[:60],
                    "active_incidents": [],
                    "degraded_components": [],
                    "url": page_url,
                }
            )

    try:
        statuses.insert(2, _fetch_google_cloud_ai_status(timeout=timeout))
    except Exception as exc:
        logger.warning("Status check failed for Google Cloud AI: %s", exc)
        statuses.insert(
            2,
            {
                "provider": "Google (Gemini / Vertex)",
                "status_zh": "暂不可达",
                "level": "unknown",
                "description": str(exc)[:60],
                "active_incidents": [],
                "degraded_components": [],
                "url": "https://status.cloud.google.com",
            },
        )

    return statuses
