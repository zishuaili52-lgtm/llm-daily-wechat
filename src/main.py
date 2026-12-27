"""CLI entrypoint for the WeChat Official Account daily LLM intelligence report pipeline."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from pathlib import Path

from src.analyzer import build_daily_report_data, load_previous_snapshot, save_snapshot
from src.charts import generate_cover_image, generate_top10_chart
from src.config import PROJECT_ROOT, AppConfig
from src.fetchers.artificial_analysis import fetch_artificial_analysis
from src.fetchers.lmarena import fetch_all_lmarena
from src.fetchers.provider_status import fetch_provider_statuses
from src.fetchers.swebench import fetch_swebench_verified
from src.publishers.notify import send_notifications
from src.publishers.wechat_mp import WeChatAPIError, WeChatMPPublisher
from src.renderer import (
    render_markdown,
    render_preview_page,
    render_wechat_html,
    update_output_index,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("llm_daily")


def _today_beijing() -> str:
    tz_cn = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz_cn).strftime("%Y-%m-%d")


def run_pipeline(args: argparse.Namespace) -> int:
    cfg = AppConfig.load(Path(args.config) if args.config else None)
    report_date = args.date or _today_beijing()

    snapshots_dir = PROJECT_ROOT / "data" / "snapshots"
    output_root = PROJECT_ROOT / "output"
    day_dir = output_root / report_date
    day_dir.mkdir(parents=True, exist_ok=True)

    logger.info("=== Running Daily LLM Intelligence Pipeline for %s ===", report_date)

    # 1. Fetch live data from all sources
    lmarena_raw = fetch_all_lmarena()
    swebench_raw = (
        fetch_swebench_verified(limit=max(cfg.top_n_subboard * 2, 10))
        if cfg.include_swebench
        else {"source": "SWE-bench Verified", "entries": []}
    )
    aa_raw = fetch_artificial_analysis(cfg.artificial_analysis_api_key)
    statuses = fetch_provider_statuses() if cfg.include_provider_status else []

    # 2. Analyze against previous snapshot & compute deltas
    prev_snapshot = load_previous_snapshot(snapshots_dir, report_date)
    report_data = build_daily_report_data(
        cfg=cfg,
        report_date=report_date,
        lmarena_raw=lmarena_raw,
        swebench_raw=swebench_raw,
        aa_raw=aa_raw,
        provider_statuses=statuses,
        prev_snapshot=prev_snapshot,
    )

    # Save snapshot & daily structured data
    save_snapshot(snapshots_dir, report_date, report_data)
    (day_dir / "data.json").write_text(
        json.dumps(report_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. Generate cover banner & Top-10 chart PNG
    cover_path: Path | None = None
    chart_path: Path | None = None
    if cfg.enable_charts and not args.no_charts:
        cover_path = generate_cover_image(report_data, day_dir / "cover.png")
        chart_path = generate_top10_chart(
            report_data, day_dir / "chart_top10.png", top_n=cfg.top_n_overall
        )

    # 4. Render local HTML (with local chart path), preview page, and Markdown
    local_chart_src = "chart_top10.png" if chart_path else None
    article_html_local = render_wechat_html(
        report_data,
        top_n_overall=cfg.top_n_overall,
        top_n_subboard=cfg.top_n_subboard,
        chart_src=local_chart_src,
    )
    (day_dir / "wechat_article.html").write_text(article_html_local, encoding="utf-8")

    preview_html = render_preview_page(
        report_data,
        article_html_local,
        has_cover=cover_path is not None,
        has_chart=chart_path is not None,
    )
    (day_dir / "preview.html").write_text(preview_html, encoding="utf-8")

    md_text = render_markdown(
        report_data,
        top_n_overall=cfg.top_n_overall,
        top_n_subboard=cfg.top_n_subboard,
    )
    (day_dir / "report.md").write_text(md_text, encoding="utf-8")
    update_output_index(output_root)

    logger.info("Generated daily assets in %s", day_dir)

    # 5. Optional push to WeChat Official Account Draft Box
    wechat_status = "已生成本地排版文件（未配置微信推送或处于 dry-run 模式）"
    has_wechat_creds = bool(cfg.wechat_app_id and cfg.wechat_app_secret)
    should_push = (args.push_wechat or has_wechat_creds) and not args.dry_run

    if should_push:
        if not has_wechat_creds:
            logger.error("已指定 --push-wechat，但未配置 WECHAT_APP_ID / WECHAT_APP_SECRET。")
            return 2
        if not cover_path or not cover_path.exists():
            cover_path = generate_cover_image(report_data, day_dir / "cover.png")

        publisher = WeChatMPPublisher(
            app_id=cfg.wechat_app_id,
            app_secret=cfg.wechat_app_secret,
            api_base=cfg.wechat_api_base,
            use_stable_token=cfg.wechat_use_stable_token,
        )
        try:
            thumb_media_id = publisher.upload_cover_material(cover_path)
            wx_chart_url: str | None = None
            if chart_path and chart_path.exists():
                wx_chart_url = publisher.upload_inline_image(chart_path)

            article_html_wx = render_wechat_html(
                report_data,
                top_n_overall=cfg.top_n_overall,
                top_n_subboard=cfg.top_n_subboard,
                chart_src=wx_chart_url,
            )
            digest = (
                report_data["insights"][0][:118]
                if report_data.get("insights")
                else cfg.tagline[:118]
            )
            draft_id = publisher.create_draft(
                title=report_data["title"],
                author=cfg.author,
                digest=digest,
                content_html=article_html_wx,
                thumb_media_id=thumb_media_id,
                need_open_comment=cfg.wechat_need_open_comment,
                only_fans_can_comment=cfg.wechat_only_fans_can_comment,
            )
            wechat_status = f"已推送至微信公众号草稿箱（media_id={draft_id}）"

            if args.publish or cfg.wechat_auto_publish:
                pub_res = publisher.submit_freepublish(draft_id)
                wechat_status += f"，并已提交发布（publish_id={pub_res.get('publish_id')}）"
        except WeChatAPIError as exc:
            logger.error("微信公众号推送失败：%s", exc)
            wechat_status = f"微信 API 推送失败（errcode={exc.errcode}），请使用 preview.html 一键复制发稿"
            if args.strict_wechat:
                return 3

    # 6. Optional morning reminder notifications
    if not args.dry_run:
        channels = send_notifications(cfg, report_data, wechat_status)
        if channels:
            logger.info("Sent notifications via: %s", ", ".join(channels))

    print("\n" + "=" * 60)
    print(f"日报标题：{report_data['title']}")
    print(f"生成目录：{day_dir}")
    print(f"排版预览：{day_dir / 'preview.html'}")
    print(f"微信状态：{wechat_status}")
    print("=" * 60)
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="微信公众号「大模型智能指数日报」自动抓取、排版与推送工具"
    )
    parser.add_argument("--config", type=str, default="", help="自定义 config.json 路径")
    parser.add_argument("--date", type=str, default="", help="指定日报日期（YYYY-MM-DD，默认北京时间今日）")
    parser.add_argument("--dry-run", action="store_true", help="仅抓取数据并生成本地文件，不调用微信或通知接口")
    parser.add_argument("--push-wechat", action="store_true", help="将生成的图文推送至微信公众号草稿箱")
    parser.add_argument("--publish", action="store_true", help="创建草稿后立即提交发布（需已认证账号）")
    parser.add_argument("--strict-wechat", action="store_true", help="微信接口报错时以非 0 退出码结束")
    parser.add_argument("--no-charts", action="store_true", help="跳过 PNG 图表生成")
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(run_pipeline(parse_args()))
