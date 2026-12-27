"""Render WeChat-editor-safe inline-CSS HTML, Markdown, and a 1-click copy preview page."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def _esc(text: Any) -> str:
    return html.escape(str(text if text is not None else ""))


def _delta_badge_html(rank_delta: int | None, score_delta: float | None, is_new: bool) -> str:
    if is_new:
        return (
            '<span style="display:inline-block;padding:1px 6px;border-radius:4px;'
            'background:#DBEAFE;color:#1D4ED8;font-size:11px;font-weight:600;">新上榜</span>'
        )
    if rank_delta is not None and rank_delta > 0:
        return (
            f'<span style="color:#059669;font-size:12px;font-weight:600;">▲{rank_delta}</span>'
        )
    if rank_delta is not None and rank_delta < 0:
        return (
            f'<span style="color:#DC2626;font-size:12px;font-weight:600;">▼{abs(rank_delta)}</span>'
        )
    if score_delta is not None and score_delta != 0:
        color = "#059669" if score_delta > 0 else "#DC2626"
        sign = "+" if score_delta > 0 else ""
        return f'<span style="color:{color};font-size:11px;">{sign}{score_delta:.1f}</span>'
    return '<span style="color:#94A3B8;font-size:12px;">—</span>'


def _section_heading_html(num: str, title: str, subtitle: str = "") -> str:
    sub_html = (
        f'<p style="margin:4px 0 0 0;font-size:12px;color:#64748B;">{_esc(subtitle)}</p>'
        if subtitle
        else ""
    )
    return (
        '<section style="margin:26px 0 12px 0;padding-left:12px;border-left:4px solid #0D9488;">'
        f'<p style="margin:0;font-size:17px;font-weight:700;color:#0F172A;line-height:1.4;">'
        f'<span style="color:#0D9488;margin-right:6px;">{num}</span>{_esc(title)}</p>'
        f"{sub_html}"
        "</section>"
    )


def _status_pill_html(level: str, label: str) -> str:
    palette = {
        "operational": ("#DCFCE7", "#166534"),
        "degraded": ("#FEF3C7", "#92400E"),
        "major": ("#FEE2E2", "#991B1B"),
        "critical": ("#FEE2E2", "#991B1B"),
        "maintenance": ("#E0E7FF", "#3730A3"),
    }
    bg, fg = palette.get(level, ("#F1F5F9", "#475569"))
    return (
        f'<span style="display:inline-block;padding:2px 8px;border-radius:10px;'
        f'background:{bg};color:{fg};font-size:12px;font-weight:600;">{_esc(label)}</span>'
    )


def render_wechat_html(
    report_data: dict[str, Any],
    top_n_overall: int = 10,
    top_n_subboard: int = 5,
    chart_src: str | None = None,
) -> str:
    """Render 100% inline-styled HTML compatible with WeChat Official Account editor & Draft API."""
    report_date = report_data.get("report_date", "")
    account_name = report_data.get("account_name", "大模型智能日报")
    tagline = report_data.get("tagline", "")
    insights = report_data.get("insights", [])
    watched = report_data.get("watched_models", [])
    boards = report_data.get("boards", {})
    swebench = report_data.get("swebench", {})
    aa = report_data.get("artificial_analysis", {})
    statuses = report_data.get("provider_statuses", [])

    parts: list[str] = []
    parts.append(
        '<section style="font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\','
        '\'Hiragino Sans GB\',\'Microsoft YaHei\',sans-serif;font-size:15px;'
        'line-height:1.75;color:#1E293B;letter-spacing:0.3px;">'
    )

    # Top editorial masthead card
    parts.append(
        '<section style="background:#0F172A;border-radius:10px;padding:18px 18px 16px 18px;margin-bottom:20px;">'
        f'<p style="margin:0 0 6px 0;font-size:12px;color:#34D399;font-weight:700;letter-spacing:1px;">'
        f'AI INTELLIGENCE DAILY · {_esc(report_date)}</p>'
        f'<p style="margin:0 0 6px 0;font-size:19px;font-weight:700;color:#F8FAFC;line-height:1.35;">'
        f'{_esc(report_data.get("title", ""))}</p>'
        f'<p style="margin:0;font-size:13px;color:#94A3B8;line-height:1.5;">{_esc(tagline)}</p>'
        "</section>"
    )

    # Section 01: Executive Insights
    if insights:
        parts.append(_section_heading_html("01", "今日核心速览", "30 秒看懂今天全球大模型智商与格局"))
        parts.append(
            '<section style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:14px 16px;">'
        )
        for item in insights:
            parts.append(
                f'<p style="margin:0 0 8px 0;font-size:14px;color:#1E293B;line-height:1.65;">'
                f'<span style="color:#0D9488;font-weight:700;margin-right:6px;">▸</span>{_esc(item)}</p>'
            )
        parts.append("</section>")

    # Section 02: Watched Flagship Models Matrix
    if watched:
        parts.append(
            _section_heading_html(
                "02",
                "重点关注模型每日体检",
                "按厂商自动锁定当前最强主力型号，追踪综合、代码与 Agent 位次",
            )
        )
        parts.append(
            '<table style="width:100%;border-collapse:collapse;font-size:13px;margin:8px 0 12px 0;">'
            '<thead><tr style="background:#F1F5F9;color:#334155;">'
            '<th style="padding:8px 6px;text-align:left;border-bottom:2px solid #CBD5E1;">系列 / 模型</th>'
            '<th style="padding:8px 6px;text-align:center;border-bottom:2px solid #CBD5E1;">综合</th>'
            '<th style="padding:8px 6px;text-align:center;border-bottom:2px solid #CBD5E1;">代码</th>'
            '<th style="padding:8px 6px;text-align:center;border-bottom:2px solid #CBD5E1;">Agent</th>'
            "</tr></thead><tbody>"
        )
        for idx, card in enumerate(watched):
            bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
            coding_txt = f"#{card['coding_rank']}" if card.get("coding_rank") else "—"
            agent_txt = f"#{card['agent_rank']}" if card.get("agent_rank") else "—"
            delta_html = _delta_badge_html(
                card.get("rank_delta"), card.get("score_delta"), card.get("is_new", False)
            )
            parts.append(
                f'<tr style="background:{bg};border-bottom:1px solid #E2E8F0;">'
                f'<td style="padding:9px 6px;vertical-align:middle;">'
                f'<div style="font-weight:700;color:#0F172A;font-size:13px;">{_esc(card["model_name"])}</div>'
                f'<div style="font-size:11px;color:#64748B;">{_esc(card["label"])} · {delta_html}</div>'
                f"</td>"
                f'<td style="padding:9px 4px;text-align:center;vertical-align:middle;">'
                f'<div style="font-weight:700;color:#0D9488;">#{card["overall_rank"]}</div>'
                f'<div style="font-size:11px;color:#475569;">{card["overall_score"]:.0f}</div>'
                f"</td>"
                f'<td style="padding:9px 4px;text-align:center;vertical-align:middle;font-weight:600;color:#334155;">'
                f"{coding_txt}</td>"
                f'<td style="padding:9px 4px;text-align:center;vertical-align:middle;font-weight:600;color:#334155;">'
                f"{agent_txt}</td>"
                "</tr>"
            )
        parts.append("</tbody></table>")

    # Section 03: Overall Leaderboard + Chart
    overall_board = boards.get("text_overall", {})
    overall_entries = overall_board.get("entries", [])[:top_n_overall]
    if overall_entries:
        pub = overall_board.get("publish_date") or report_date
        parts.append(
            _section_heading_html(
                "03",
                f"全球大模型综合智能榜 Top {len(overall_entries)}",
                f"来源：LMArena 官方 Text Overall 榜单（快照日期 {pub}，共评测 {overall_board.get('total_models', len(overall_entries))} 款模型）",
            )
        )
        if chart_src:
            parts.append(
                '<section style="margin:12px 0 14px 0;text-align:center;">'
                f'<img src="{_esc(chart_src)}" alt="主流大模型综合智能榜 Top {len(overall_entries)}" '
                'style="width:100%;max-width:100%;height:auto;border-radius:8px;border:1px solid #E2E8F0;display:block;"/>'
                "</section>"
            )

        parts.append(
            '<table style="width:100%;border-collapse:collapse;font-size:13px;margin:6px 0 12px 0;">'
            '<thead><tr style="background:#0F172A;color:#F8FAFC;">'
            '<th style="padding:8px 6px;text-align:center;width:44px;">排名</th>'
            '<th style="padding:8px 6px;text-align:left;">模型名称</th>'
            '<th style="padding:8px 6px;text-align:left;">厂商</th>'
            '<th style="padding:8px 6px;text-align:right;">ELO</th>'
            '<th style="padding:8px 6px;text-align:center;">变化</th>'
            "</tr></thead><tbody>"
        )
        for idx, e in enumerate(overall_entries):
            bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
            rank_color = "#D97706" if e["rank"] <= 3 else "#475569"
            delta_html = _delta_badge_html(
                e.get("rank_delta"), e.get("score_delta"), e.get("is_new", False)
            )
            parts.append(
                f'<tr style="background:{bg};border-bottom:1px solid #E2E8F0;">'
                f'<td style="padding:8px 6px;text-align:center;font-weight:700;color:{rank_color};">#{e["rank"]}</td>'
                f'<td style="padding:8px 6px;font-weight:600;color:#0F172A;">{_esc(e["model_name"])}</td>'
                f'<td style="padding:8px 6px;color:#475569;">{_esc(e.get("org_zh", e["organization"]))}</td>'
                f'<td style="padding:8px 6px;text-align:right;font-weight:700;color:#0D9488;">{e["score"]:.1f}</td>'
                f'<td style="padding:8px 6px;text-align:center;">{delta_html}</td>'
                "</tr>"
            )
        parts.append("</tbody></table>")

    # Section 04: Sub-leaderboards (Coding, Agent, WebDev, SWE-bench)
    sub_boards = [
        ("编程专项榜（LMArena Coding）", boards.get("text_coding", {}).get("entries", [])[:top_n_subboard], "ELO"),
        ("Agent 智能体榜（LMArena Agent）", boards.get("agent_capability", {}).get("entries", [])[:top_n_subboard], "指数"),
        ("Web 开发实战榜（LMArena WebDev）", boards.get("webdev", {}).get("entries", [])[:top_n_subboard], "ELO"),
    ]
    if any(b[1] for b in sub_boards) or (swebench.get("entries")):
        parts.append(
            _section_heading_html(
                "04",
                "专项能力榜：代码 / Agent / 工程修 Bug",
                "面向开发者与 AI 编程场景的细分实力排行",
            )
        )
        for b_title, entries, unit in sub_boards:
            if not entries:
                continue
            parts.append(
                '<section style="margin:10px 0 14px 0;padding:12px 14px;background:#F8FAFC;'
                'border:1px solid #E2E8F0;border-radius:8px;">'
                f'<p style="margin:0 0 8px 0;font-size:14px;font-weight:700;color:#0F172A;">{_esc(b_title)}</p>'
            )
            for e in entries:
                parts.append(
                    '<p style="margin:0 0 5px 0;font-size:13px;color:#334155;line-height:1.6;">'
                    f'<strong style="color:#0D9488;margin-right:6px;">#{e["rank"]}</strong>'
                    f'<strong>{_esc(e["model_name"])}</strong>'
                    f'<span style="color:#64748B;">（{_esc(e.get("org_zh", e["organization"]))}）</span>'
                    f'<span style="float:right;font-weight:700;color:#0F172A;">{e["score"]:.1f} {unit}</span>'
                    "</p>"
                )
            parts.append("</section>")

        swe_entries = (swebench.get("entries") or [])[:top_n_subboard]
        if swe_entries:
            parts.append(
                '<section style="margin:10px 0 14px 0;padding:12px 14px;background:#FFFBEB;'
                'border:1px solid #FDE68A;border-radius:8px;">'
                '<p style="margin:0 0 8px 0;font-size:14px;font-weight:700;color:#92400E;">'
                'SWE-bench Verified（真实 GitHub Issue 修复率）</p>'
            )
            for e in swe_entries:
                parts.append(
                    '<p style="margin:0 0 5px 0;font-size:13px;color:#334155;line-height:1.6;">'
                    f'<strong style="color:#B45309;margin-right:6px;">#{e["rank"]}</strong>'
                    f'<strong>{_esc(e["model_name"])}</strong>'
                    f'<span style="float:right;font-weight:700;color:#92400E;">{e["score"]:.1f}%</span>'
                    "</p>"
                )
            parts.append("</section>")

    # Optional Section: Artificial Analysis Intelligence Index (when API key is configured)
    aa_entries = (aa.get("entries") or [])[:top_n_subboard]
    if aa.get("enabled") and aa_entries:
        parts.append(
            _section_heading_html(
                "05",
                "Artificial Analysis 综合智能与速度榜",
                "结合智商指数、生成速度与每百万 Token 价格的性价比参考",
            )
        )
        parts.append(
            '<table style="width:100%;border-collapse:collapse;font-size:13px;margin:6px 0 12px 0;">'
            '<thead><tr style="background:#F1F5F9;color:#334155;">'
            '<th style="padding:7px 6px;text-align:left;border-bottom:2px solid #CBD5E1;">模型</th>'
            '<th style="padding:7px 6px;text-align:right;border-bottom:2px solid #CBD5E1;">智能指数</th>'
            '<th style="padding:7px 6px;text-align:right;border-bottom:2px solid #CBD5E1;">速度(tok/s)</th>'
            "</tr></thead><tbody>"
        )
        for e in aa_entries:
            tps = f"{e['tokens_per_sec']:.0f}" if e.get("tokens_per_sec") else "—"
            parts.append(
                '<tr style="border-bottom:1px solid #E2E8F0;">'
                f'<td style="padding:7px 6px;font-weight:600;color:#0F172A;">{_esc(e["model_name"])}</td>'
                f'<td style="padding:7px 6px;text-align:right;font-weight:700;color:#0D9488;">{e["intelligence_index"]:.1f}</td>'
                f'<td style="padding:7px 6px;text-align:right;color:#475569;">{tps}</td>'
                "</tr>"
            )
        parts.append("</tbody></table>")

    # Provider Status Monitor
    if statuses:
        sec_num = "06" if (aa.get("enabled") and aa_entries) else "05"
        parts.append(
            _section_heading_html(
                sec_num,
                "主流大模型官方服务实时状态",
                "直接拉取各厂商官方 Statuspage / Cloud Status 接口",
            )
        )
        parts.append(
            '<table style="width:100%;border-collapse:collapse;font-size:13px;margin:6px 0 12px 0;"><tbody>'
        )
        for s in statuses:
            pill = _status_pill_html(s.get("level", "unknown"), s.get("status_zh", "未知"))
            note = ""
            if s.get("active_incidents"):
                note = f'<div style="font-size:11px;color:#B45309;margin-top:2px;">{_esc(s["active_incidents"][0])}</div>'
            parts.append(
                '<tr style="border-bottom:1px solid #E2E8F0;">'
                f'<td style="padding:8px 6px;font-weight:600;color:#0F172A;">{_esc(s["provider"])}{note}</td>'
                f'<td style="padding:8px 6px;text-align:right;">{pill}</td>'
                "</tr>"
            )
        parts.append("</tbody></table>")

    # Footer
    parts.append(
        '<section style="margin-top:24px;padding:14px 16px;background:#F1F5F9;border-radius:8px;'
        'font-size:12px;color:#64748B;line-height:1.7;">'
        f'<p style="margin:0 0 4px 0;font-weight:700;color:#334155;">关于「{_esc(account_name)}」</p>'
        '<p style="margin:0;">本日报由自动化数据管道每日定时抓取 LMArena 官方数据集、SWE-bench Verified 及各大厂商官方状态页生成。'
        '欢迎转发给一起用 AI 编程的朋友，留言告诉我们你最想追踪的模型！</p>'
        "</section>"
    )
    parts.append("</section>")
    return "\n".join(parts)


def render_markdown(report_data: dict[str, Any], top_n_overall: int = 10, top_n_subboard: int = 5) -> str:
    """Render a clean Markdown edition of the daily LLM report."""
    lines: list[str] = [
        f"# {report_data.get('title', '')}",
        "",
        f"> 生成日期：{report_data.get('report_date', '')}  |  公众号：{report_data.get('account_name', '')}",
        "",
        "## 一、今日核心速览",
        "",
    ]
    for item in report_data.get("insights", []):
        lines.append(f"- {item}")

    watched = report_data.get("watched_models", [])
    if watched:
        lines += [
            "",
            "## 二、重点关注模型每日体检",
            "",
            "| 关注系列 | 当前主力模型 | 综合排名 | 综合 ELO | 代码排名 | Agent 排名 |",
            "| --- | --- | :---: | :---: | :---: | :---: |",
        ]
        for c in watched:
            cr = f"#{c['coding_rank']}" if c.get("coding_rank") else "—"
            ar = f"#{c['agent_rank']}" if c.get("agent_rank") else "—"
            lines.append(
                f"| {c['label']} | {c['model_name']} | #{c['overall_rank']} | {c['overall_score']:.1f} | {cr} | {ar} |"
            )

    overall = report_data.get("boards", {}).get("text_overall", {}).get("entries", [])[:top_n_overall]
    if overall:
        lines += [
            "",
            f"## 三、全球大模型综合智能榜 Top {len(overall)}（LMArena）",
            "",
            "| 排名 | 模型 | 厂商 | ELO 分数 |",
            "| :---: | --- | --- | :---: |",
        ]
        for e in overall:
            lines.append(
                f"| #{e['rank']} | {e['model_name']} | {e.get('org_zh', e['organization'])} | {e['score']:.1f} |"
            )

    for key, label in [
        ("text_coding", "编程专项榜（LMArena Coding）"),
        ("agent_capability", "Agent 智能体能力榜（LMArena Agent）"),
        ("webdev", "Web 开发实战榜（LMArena WebDev）"),
    ]:
        entries = report_data.get("boards", {}).get(key, {}).get("entries", [])[:top_n_subboard]
        if entries:
            lines += ["", f"### {label}", ""]
            for e in entries:
                lines.append(
                    f"{e['rank']}. **{e['model_name']}**（{e.get('org_zh', e['organization'])}）— `{e['score']:.1f}`"
                )

    swe = (report_data.get("swebench", {}).get("entries") or [])[:top_n_subboard]
    if swe:
        lines += ["", "### SWE-bench Verified（真实工程修 Bug）", ""]
        for e in swe:
            lines.append(f"{e['rank']}. **{e['model_name']}** — `{e['score']:.1f}%`")

    statuses = report_data.get("provider_statuses", [])
    if statuses:
        lines += ["", "## 四、主流厂商官方服务状态", ""]
        for s in statuses:
            lines.append(f"- **{s['provider']}**：{s['status_zh']}（{s['description']}）")

    lines.append("")
    return "\n".join(lines)


def render_preview_page(
    report_data: dict[str, Any],
    wechat_article_html: str,
    has_cover: bool = True,
    has_chart: bool = True,
) -> str:
    """Wrap the WeChat article in a polished browser preview with 1-click rich-text copy."""
    title = _esc(report_data.get("title", ""))
    report_date = _esc(report_data.get("report_date", ""))
    cover_block = (
        '<div class="asset-card">'
        '<div class="asset-label">公众号封面图（900×383 · 2.35:1 标准比例）</div>'
        '<img src="cover.png" alt="Cover" style="width:100%;border-radius:8px;border:1px solid #E2E8F0;"/>'
        '<a class="btn-secondary" href="cover.png" download="cover_' + report_date + '.png">下载封面图</a>'
        "</div>"
        if has_cover
        else ""
    )
    chart_btn = (
        '<a class="btn-secondary" href="chart_top10.png" download="chart_' + report_date + '.png">下载排行榜图</a>'
        if has_chart
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: #F1F5F9;
      color: #0F172A;
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 20;
      background: rgba(15, 23, 42, 0.96);
      backdrop-filter: blur(8px);
      color: #F8FAFC;
      padding: 12px 20px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      justify-content: space-between;
      box-shadow: 0 2px 10px rgba(15,23,42,0.18);
    }}
    .topbar-title {{
      font-size: 14px;
      font-weight: 700;
    }}
    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    button, .btn-secondary {{
      border: none;
      cursor: pointer;
      font-size: 13px;
      font-weight: 600;
      padding: 8px 14px;
      border-radius: 7px;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      transition: transform 0.1s ease, opacity 0.15s ease;
    }}
    button:active {{ transform: scale(0.98); }}
    .btn-primary {{
      background: #10B981;
      color: #06281E;
    }}
    .btn-outline {{
      background: #1E293B;
      color: #E2E8F0;
      border: 1px solid #334155;
    }}
    .btn-secondary {{
      background: #E2E8F0;
      color: #0F172A;
      margin-top: 8px;
    }}
    .toast {{
      position: fixed;
      bottom: 24px;
      left: 50%;
      transform: translateX(-50%);
      background: #0F172A;
      color: #34D399;
      padding: 10px 18px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.2s ease;
      box-shadow: 0 8px 24px rgba(0,0,0,0.22);
    }}
    .toast.show {{ opacity: 1; }}
    .layout {{
      max-width: 960px;
      margin: 24px auto 48px auto;
      padding: 0 16px;
      display: grid;
      grid-template-columns: 1fr 290px;
      gap: 20px;
      align-items: start;
    }}
    @media (max-width: 820px) {{
      .layout {{ grid-template-columns: 1fr; }}
    }}
    .phone-frame {{
      background: #FFFFFF;
      border-radius: 14px;
      padding: 22px 20px 28px 20px;
      box-shadow: 0 8px 28px rgba(15, 23, 42, 0.08);
      border: 1px solid #E2E8F0;
    }}
    .sidebar {{
      display: flex;
      flex-direction: column;
      gap: 14px;
    }}
    .asset-card {{
      background: #FFFFFF;
      border-radius: 12px;
      padding: 14px;
      border: 1px solid #E2E8F0;
      font-size: 13px;
    }}
    .asset-label {{
      font-weight: 700;
      color: #334155;
      margin-bottom: 8px;
    }}
    .tip {{
      color: #475569;
      line-height: 1.65;
      margin: 0;
    }}
  </style>
</head>
<body>
  <div class="topbar">
    <div class="topbar-title">公众号排版预览 · {report_date}</div>
    <div class="actions">
      <button class="btn-outline" onclick="copyTitle()">复制标题</button>
      <button class="btn-primary" onclick="copyArticle()">一键复制公众号正文</button>
    </div>
  </div>

  <div class="layout">
    <main class="phone-frame">
      <div id="wechat-content">
        {wechat_article_html}
      </div>
    </main>

    <aside class="sidebar">
      {cover_block}
      <div class="asset-card">
        <div class="asset-label">个人未认证公众号发稿 3 步</div>
        <p class="tip">
          1. 点击顶部「复制标题」粘贴到公众号标题栏；<br/>
          2. 点击「一键复制公众号正文」，在微信公众平台正文区直接 <b>Ctrl+V</b>；<br/>
          3. 上传左侧封面图并确认文中图表，点击群发即可。
        </p>
        {chart_btn}
      </div>
    </aside>
  </div>

  <div id="toast" class="toast">已复制到剪贴板</div>

  <script>
    const ARTICLE_TITLE = {json.dumps(report_data.get("title", ""), ensure_ascii=False)};

    function showToast(msg) {{
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.classList.add("show");
      setTimeout(() => el.classList.remove("show"), 2200);
    }}

    async function copyTitle() {{
      await navigator.clipboard.writeText(ARTICLE_TITLE);
      showToast("已复制文章标题");
    }}

    async function copyArticle() {{
      const node = document.getElementById("wechat-content");
      try {{
        if (window.ClipboardItem && navigator.clipboard && navigator.clipboard.write) {{
          const blobHtml = new Blob([node.innerHTML], {{ type: "text/html" }});
          const blobText = new Blob([node.innerText], {{ type: "text/plain" }});
          await navigator.clipboard.write([
            new ClipboardItem({{ "text/html": blobHtml, "text/plain": blobText }})
          ]);
          showToast("已复制排版正文，可直接粘贴到公众号编辑器！");
          return;
        }}
      }} catch (e) {{}}
      const range = document.createRange();
      range.selectNodeContents(node);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      document.execCommand("copy");
      sel.removeAllRanges();
      showToast("已复制排版正文，可直接粘贴到公众号编辑器！");
    }}
  </script>
</body>
</html>
"""


def update_output_index(output_root: Path) -> Path:
    """Generate output/index.html linking all daily reports (ready for GitHub Pages)."""
    dates = sorted(
        (p.name for p in output_root.iterdir() if p.is_dir() and (p / "preview.html").exists()),
        reverse=True,
    )
    items_html = []
    for d in dates:
        items_html.append(
            f'<li><a href="{d}/preview.html"><strong>{d}</strong> · 打开公众号排版预览（支持一键复制）</a>'
            f' &nbsp;|&nbsp; <a href="{d}/report.md">Markdown</a></li>'
        )
    latest_redirect = (
        f'<p><a class="cta" href="{dates[0]}/preview.html">立即打开最新一期（{dates[0]}）→</a></p>'
        if dates
        else "<p>暂无已生成的日报。</p>"
    )
    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>大模型智能指数日报归档</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
      max-width: 760px; margin: 40px auto; padding: 0 20px; color: #0F172A; background: #F8FAFC; }}
    .card {{ background: #fff; border: 1px solid #E2E8F0; border-radius: 12px; padding: 24px; }}
    .cta {{ display: inline-block; background: #0D9488; color: #fff; padding: 10px 18px;
      border-radius: 8px; text-decoration: none; font-weight: 700; }}
    ul {{ padding-left: 20px; line-height: 2; }}
    a {{ color: #0F766E; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>大模型智能指数日报 · 公众号发稿中心</h1>
    {latest_redirect}
    <h3>历史期数</h3>
    <ul>{"".join(items_html)}</ul>
  </div>
</body>
</html>
"""
    index_path = output_root / "index.html"
    index_path.write_text(html_doc, encoding="utf-8")
    return index_path
