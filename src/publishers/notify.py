"""Optional notification channels (PushPlus, ServerChan, WeCom webhook) for daily run alerts."""

from __future__ import annotations

import logging
from typing import Any

import requests

from src.config import AppConfig

logger = logging.getLogger(__name__)


def send_notifications(
    cfg: AppConfig,
    report_data: dict[str, Any],
    wechat_status: str,
) -> list[str]:
    """Send a concise daily readiness alert to any configured personal notification channel."""
    sent: list[str] = []
    date_str = report_data.get("report_date", "")
    title = report_data.get("title", f"大模型智能日报 {date_str}")
    insights = report_data.get("insights", [])[:3]
    preview_url = (
        f"{cfg.preview_base_url}/{date_str}/preview.html"
        if cfg.preview_base_url
        else ""
    )

    lines = [
        f"日期：{date_str}",
        f"公众号状态：{wechat_status}",
        "",
        "今日速览：",
        *[f"- {b}" for b in insights],
    ]
    if preview_url:
        lines += ["", f"一键复制排版预览：{preview_url}"]
    body_md = "\n".join(lines)

    # 1. PushPlus
    if cfg.pushplus_token:
        try:
            r = requests.post(
                "https://www.pushplus.plus/send",
                json={
                    "token": cfg.pushplus_token,
                    "title": title,
                    "content": body_md,
                    "template": "markdown",
                },
                timeout=15,
            )
            r.raise_for_status()
            sent.append("PushPlus")
        except Exception as exc:
            logger.warning("PushPlus notify failed: %s", exc)

    # 2. ServerChan (Server酱)
    if cfg.serverchan_sendkey:
        try:
            r = requests.post(
                f"https://sctapi.ftqq.com/{cfg.serverchan_sendkey}.send",
                data={"title": title, "desp": body_md},
                timeout=15,
            )
            r.raise_for_status()
            sent.append("ServerChan")
        except Exception as exc:
            logger.warning("ServerChan notify failed: %s", exc)

    # 3. WeCom Bot Webhook (企业微信群机器人)
    if cfg.wecom_webhook_url:
        try:
            r = requests.post(
                cfg.wecom_webhook_url,
                json={"msgtype": "markdown", "markdown": {"content": f"### {title}\n{body_md}"}},
                timeout=15,
            )
            r.raise_for_status()
            sent.append("WeCom")
        except Exception as exc:
            logger.warning("WeCom notify failed: %s", exc)

    return sent
