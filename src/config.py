"""Configuration and .env loader with zero extra dependencies."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(env_path: Path | None = None) -> None:
    """Parse a simple .env file into os.environ without overriding existing vars."""
    path = env_path or (PROJECT_ROOT / ".env")
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass
class AppConfig:
    account_name: str
    author: str
    tagline: str
    title_template: str
    top_n_overall: int
    top_n_subboard: int
    enable_charts: bool
    include_swebench: bool
    include_provider_status: bool
    watched_models: list[dict[str, Any]] = field(default_factory=list)
    pinned_exact_models: list[str] = field(default_factory=list)
    wechat_need_open_comment: int = 1
    wechat_only_fans_can_comment: int = 0
    wechat_auto_publish: bool = False
    wechat_use_stable_token: bool = True

    # Environment-backed secrets / endpoints
    wechat_app_id: str = ""
    wechat_app_secret: str = ""
    wechat_api_base: str = "https://api.weixin.qq.com"
    artificial_analysis_api_key: str = ""
    pushplus_token: str = ""
    serverchan_sendkey: str = ""
    wecom_webhook_url: str = ""
    preview_base_url: str = ""

    @classmethod
    def load(cls, config_path: Path | None = None) -> "AppConfig":
        load_dotenv()
        path = config_path or (PROJECT_ROOT / "config.json")
        raw = json.loads(path.read_text(encoding="utf-8"))
        acct = raw.get("account", {})
        rep = raw.get("report", {})
        wx = raw.get("wechat", {})
        return cls(
            account_name=acct.get("name", "大模型智能日报"),
            author=acct.get("author", "AI 指数观察"),
            tagline=acct.get("tagline", ""),
            title_template=rep.get(
                "title_template", "大模型智能指数日报（{date}）| {headline}"
            ),
            top_n_overall=int(rep.get("top_n_overall", 10)),
            top_n_subboard=int(rep.get("top_n_subboard", 5)),
            enable_charts=bool(rep.get("enable_charts", True)),
            include_swebench=bool(rep.get("include_swebench", True)),
            include_provider_status=bool(rep.get("include_provider_status", True)),
            watched_models=list(raw.get("watched_models", [])),
            pinned_exact_models=list(raw.get("pinned_exact_models", [])),
            wechat_need_open_comment=int(wx.get("need_open_comment", 1)),
            wechat_only_fans_can_comment=int(wx.get("only_fans_can_comment", 0)),
            wechat_auto_publish=bool(wx.get("auto_publish", False)),
            wechat_use_stable_token=bool(wx.get("use_stable_token", True)),
            wechat_app_id=os.getenv("WECHAT_APP_ID", "").strip(),
            wechat_app_secret=os.getenv("WECHAT_APP_SECRET", "").strip(),
            wechat_api_base=os.getenv(
                "WECHAT_API_BASE", "https://api.weixin.qq.com"
            ).rstrip("/"),
            artificial_analysis_api_key=os.getenv(
                "ARTIFICIAL_ANALYSIS_API_KEY", ""
            ).strip(),
            pushplus_token=os.getenv("PUSHPLUS_TOKEN", "").strip(),
            serverchan_sendkey=os.getenv("SERVERCHAN_SENDKEY", "").strip(),
            wecom_webhook_url=os.getenv("WECOM_WEBHOOK_URL", "").strip(),
            preview_base_url=os.getenv("PREVIEW_BASE_URL", "").strip().rstrip("/"),
        )
