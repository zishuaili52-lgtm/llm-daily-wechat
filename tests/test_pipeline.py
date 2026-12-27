"""Automated unit tests for the daily LLM WeChat report pipeline."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.analyzer import build_daily_report_data, load_previous_snapshot, save_snapshot
from src.charts import generate_cover_image, generate_top10_chart
from src.config import AppConfig
from src.publishers.wechat_mp import WeChatAPIError, WeChatMPPublisher
from src.renderer import render_markdown, render_preview_page, render_wechat_html


def _sample_config() -> AppConfig:
    return AppConfig(
        account_name="大模型智能日报",
        author="AI观察",
        tagline="每日追踪主流大模型智商与官方状态",
        title_template="大模型智能指数日报（{date}）| {headline}",
        top_n_overall=10,
        top_n_subboard=5,
        enable_charts=True,
        include_swebench=True,
        include_provider_status=True,
        watched_models=[
            {"label": "OpenAI 旗舰", "organization": "openai", "keywords": ["GPT"]},
            {"label": "Google 旗舰", "organization": "google", "keywords": ["Gemini"]},
        ],
    )


def _sample_lmarena(gpt_score: float = 1550.0, gemini_score: float = 1540.0) -> dict:
    return {
        "boards": {
            "text_overall": {
                "publish_date": "2026-12-24",
                "total_models": 436,
                "entries": [
                    {"rank": 1, "model_name": "GPT-6.3 Astra (Max)", "organization": "openai", "license": "Proprietary", "score": gpt_score},
                    {"rank": 2, "model_name": "Gemini 4 Carbon (High)", "organization": "google", "license": "Proprietary", "score": gemini_score},
                    {"rank": 3, "model_name": "Claude Fable 5.1 (Max)", "organization": "anthropic", "license": "Proprietary", "score": 1511.1},
                ],
            },
            "text_coding": {
                "publish_date": "2026-12-24",
                "total_models": 430,
                "entries": [
                    {"rank": 1, "model_name": "GPT-6.3 Astra (Max)", "organization": "openai", "license": "Proprietary", "score": 1569.1},
                ],
            },
            "agent_capability": {
                "publish_date": "2026-12-23",
                "total_models": 81,
                "entries": [
                    {"rank": 1, "model_name": "Claude Fable 5.2 (Max)", "organization": "anthropic", "license": "Proprietary", "score": 1449.0},
                ],
            },
            "webdev": {"publish_date": "2026-12-23", "total_models": 177, "entries": []},
            "vision": {"publish_date": "2026-12-23", "total_models": 180, "entries": []},
        },
        "errors": [],
    }


class TestPipeline(unittest.TestCase):
    def test_delta_computation_and_snapshots(self) -> None:
        cfg = _sample_config()
        with tempfile.TemporaryDirectory() as tmp:
            snap_dir = Path(tmp)
            day1 = build_daily_report_data(
                cfg,
                "2026-12-26",
                _sample_lmarena(gpt_score=1545.0, gemini_score=1540.0),
                {"source": "SWE-bench Verified", "entries": [{"rank": 1, "model_name": "Claude 4.5 Opus", "score": 79.2}]},
                {"enabled": False, "entries": []},
                [{"provider": "OpenAI", "status_zh": "正常", "level": "operational", "description": "OK", "active_incidents": []}],
                prev_snapshot=None,
            )
            save_snapshot(snap_dir, "2026-12-26", day1)

            prev = load_previous_snapshot(snap_dir, "2026-12-27")
            self.assertIsNotNone(prev)

            day2 = build_daily_report_data(
                cfg,
                "2026-12-27",
                _sample_lmarena(gpt_score=1550.0, gemini_score=1540.0),
                {"source": "SWE-bench Verified", "entries": [{"rank": 1, "model_name": "Claude 4.5 Opus", "score": 79.2}]},
                {"enabled": False, "entries": []},
                [{"provider": "OpenAI", "status_zh": "正常", "level": "operational", "description": "OK", "active_incidents": []}],
                prev_snapshot=prev,
            )
            top1 = day2["boards"]["text_overall"]["entries"][0]
            self.assertEqual(top1["score_delta"], 5.0)
            self.assertEqual(top1["rank_delta"], 0)
            self.assertEqual(len(day2["watched_models"]), 2)
            self.assertLessEqual(len(day2["title"]), 64)

    def test_rendering_and_charts(self) -> None:
        cfg = _sample_config()
        data = build_daily_report_data(
            cfg,
            "2026-12-27",
            _sample_lmarena(),
            {"source": "SWE-bench Verified", "entries": [{"rank": 1, "model_name": "Claude 4.5 Opus", "score": 79.2}]},
            {"enabled": False, "entries": []},
            [{"provider": "OpenAI", "status_zh": "正常", "level": "operational", "description": "OK", "active_incidents": []}],
            prev_snapshot=None,
        )
        html_out = render_wechat_html(data, chart_src="chart_top10.png")
        self.assertIn("GPT-6.3 Astra (Max)", html_out)
        self.assertNotIn("<script", html_out)
        self.assertNotIn("<style", html_out)

        preview_out = render_preview_page(data, html_out)
        self.assertIn("一键复制公众号正文", preview_out)

        md_out = render_markdown(data)
        self.assertIn("# 大模型智能指数日报", md_out)

        with tempfile.TemporaryDirectory() as tmp:
            cover = generate_cover_image(data, Path(tmp) / "cover.png")
            chart = generate_top10_chart(data, Path(tmp) / "chart.png", top_n=3)
            self.assertTrue(cover.exists() and cover.stat().st_size > 1000)
            self.assertIsNotNone(chart)
            self.assertTrue(chart.exists() and chart.stat().st_size > 1000)

    def test_wechat_utf8_draft_and_error_hints(self) -> None:
        pub = WeChatMPPublisher("wx123", "secret456")
        pub._access_token = "mock_token"

        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {"media_id": "DRAFT_999"}

        with patch("src.publishers.wechat_mp.requests.post", return_value=mock_resp) as mock_post:
            media_id = pub.create_draft(
                title="大模型智能指数日报",
                author="AI观察",
                digest="今日速览",
                content_html="<section>测试</section>",
                thumb_media_id="THUMB_1",
            )
            self.assertEqual(media_id, "DRAFT_999")
            sent_bytes = mock_post.call_args.kwargs["data"]
            decoded = sent_bytes.decode("utf-8")
            self.assertIn("大模型智能指数日报", decoded)
            self.assertNotIn("\\u5927", decoded)

        err_resp = MagicMock()
        err_resp.raise_for_status.return_value = None
        err_resp.json.return_value = {"errcode": 48001, "errmsg": "api unauthorized"}
        with patch("src.publishers.wechat_mp.requests.post", return_value=err_resp):
            with self.assertRaises(WeChatAPIError) as ctx:
                pub.create_draft("标题", "作者", "摘要", "<p>正文</p>", "THUMB_1")
            self.assertEqual(ctx.exception.errcode, 48001)
            self.assertIn("preview.html", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
