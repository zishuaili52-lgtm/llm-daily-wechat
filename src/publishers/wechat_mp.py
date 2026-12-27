"""Official WeChat Official Account (微信公众号) Draft Box & Media API publisher."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

WECHAT_ERROR_HINTS = {
    48001: (
        "当前公众号无草稿箱 API 权限（errcode=48001）。"
        "微信仅向「已认证」的订阅号或服务号开放 draft/add 接口；"
        "若你是个人未认证订阅号，请直接打开生成的 preview.html 点击「一键复制公众号正文」粘贴发稿。"
    ),
    40164: (
        "当前出口 IP 未加入公众号白名单（errcode=40164）。"
        "请登录 mp.weixin.qq.com → 设置与开发 → 基本配置 → IP白名单，将报错中的 IP 加入白名单；"
        "如在 GitHub Actions 运行，可配置固定 IP 出口代理（WECHAT_API_BASE）或改用本地 Windows 定时任务。"
    ),
    40001: "AppSecret 无效或 access_token 已失效（errcode=40001），请核对 WECHAT_APP_SECRET。",
    40013: "AppID 无效（errcode=40013），请核对 WECHAT_APP_ID。",
    40125: "AppSecret 错误（errcode=40125），请在公众号后台重新核对或重置 AppSecret。",
    45009: "今日接口调用次数超过上限（errcode=45009）。",
}


class WeChatAPIError(RuntimeError):
    """Structured error raised when WeChat MP API returns a non-zero errcode."""

    def __init__(self, errcode: int, errmsg: str) -> None:
        self.errcode = errcode
        self.errmsg = errmsg
        hint = WECHAT_ERROR_HINTS.get(errcode, "")
        detail = f"WeChat API error {errcode}: {errmsg}"
        if hint:
            detail = f"{detail}\n提示：{hint}"
        super().__init__(detail)


class WeChatMPPublisher:
    """Minimal, self-contained client for WeChat Official Account media & draft APIs."""

    def __init__(
        self,
        app_id: str,
        app_secret: str,
        api_base: str = "https://api.weixin.qq.com",
        use_stable_token: bool = True,
        timeout: int = 25,
    ) -> None:
        self.app_id = app_id.strip()
        self.app_secret = app_secret.strip()
        self.api_base = api_base.rstrip("/")
        self.use_stable_token = use_stable_token
        self.timeout = timeout
        self._access_token: str | None = None

    @staticmethod
    def _check_response(resp: requests.Response) -> dict[str, Any]:
        resp.raise_for_status()
        data = resp.json()
        errcode = int(data.get("errcode", 0) or 0)
        if errcode != 0:
            raise WeChatAPIError(errcode, str(data.get("errmsg", "unknown error")))
        return data

    def get_access_token(self) -> str:
        """Obtain an access_token via WeChat stable_token (with classic token fallback)."""
        if self._access_token:
            return self._access_token
        if not self.app_id or not self.app_secret:
            raise ValueError("WECHAT_APP_ID 和 WECHAT_APP_SECRET 未配置，无法调用微信接口。")

        if self.use_stable_token:
            url = f"{self.api_base}/cgi-bin/stable_token"
            payload = {
                "grant_type": "client_credential",
                "appid": self.app_id,
                "secret": self.app_secret,
                "force_refresh": False,
            }
            resp = requests.post(url, json=payload, timeout=self.timeout)
            data = self._check_response(resp)
        else:
            url = f"{self.api_base}/cgi-bin/token"
            params = {
                "grant_type": "client_credential",
                "appid": self.app_id,
                "secret": self.app_secret,
            }
            resp = requests.get(url, params=params, timeout=self.timeout)
            data = self._check_response(resp)

        token = str(data.get("access_token") or "")
        if not token:
            raise WeChatAPIError(-1, "Empty access_token returned")
        self._access_token = token
        return token

    def upload_cover_material(self, image_path: Path) -> str:
        """Upload a permanent image material and return its media_id for thumb_media_id."""
        token = self.get_access_token()
        url = f"{self.api_base}/cgi-bin/material/add_material"
        with image_path.open("rb") as fh:
            files = {"media": (image_path.name, fh, "image/png")}
            resp = requests.post(
                url,
                params={"access_token": token, "type": "image"},
                files=files,
                timeout=self.timeout,
            )
        data = self._check_response(resp)
        media_id = str(data.get("media_id") or "")
        logger.info("Uploaded WeChat cover material: media_id=%s", media_id)
        return media_id

    def upload_inline_image(self, image_path: Path) -> str:
        """Upload an article body image (uploadimg) and return its WeChat CDN URL."""
        token = self.get_access_token()
        url = f"{self.api_base}/cgi-bin/media/uploadimg"
        with image_path.open("rb") as fh:
            files = {"media": (image_path.name, fh, "image/png")}
            resp = requests.post(
                url,
                params={"access_token": token},
                files=files,
                timeout=self.timeout,
            )
        data = self._check_response(resp)
        img_url = str(data.get("url") or "")
        logger.info("Uploaded WeChat inline image: url=%s", img_url)
        return img_url

    def create_draft(
        self,
        title: str,
        author: str,
        digest: str,
        content_html: str,
        thumb_media_id: str,
        need_open_comment: int = 1,
        only_fans_can_comment: int = 0,
    ) -> str:
        """Create a draft article in WeChat Official Account Draft Box (draft/add)."""
        token = self.get_access_token()
        url = f"{self.api_base}/cgi-bin/draft/add"
        article = {
            "title": title[:64],
            "author": author[:8],
            "digest": digest[:120],
            "content": content_html,
            "thumb_media_id": thumb_media_id,
            "need_open_comment": int(need_open_comment),
            "only_fans_can_comment": int(only_fans_can_comment),
        }
        # CRITICAL: ensure_ascii=False UTF-8 bytes so WeChat does not render \uXXXX escapes
        body = json.dumps({"articles": [article]}, ensure_ascii=False).encode("utf-8")
        resp = requests.post(
            url,
            params={"access_token": token},
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=self.timeout,
        )
        data = self._check_response(resp)
        media_id = str(data.get("media_id") or "")
        logger.info("Created WeChat draft successfully: media_id=%s", media_id)
        return media_id

    def submit_freepublish(self, draft_media_id: str) -> dict[str, Any]:
        """Submit an existing draft for WeChat freepublish (note: does not consume mass-send quota)."""
        token = self.get_access_token()
        url = f"{self.api_base}/cgi-bin/freepublish/submit"
        body = json.dumps({"media_id": draft_media_id}, ensure_ascii=False).encode("utf-8")
        resp = requests.post(
            url,
            params={"access_token": token},
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=self.timeout,
        )
        data = self._check_response(resp)
        logger.info("Submitted WeChat freepublish: publish_id=%s", data.get("publish_id"))
        return data
