# 微信公众号「大模型智能指数日报」自动化系统

每天自动抓取主流大模型官方评测数据与服务状态，计算排名/分数涨跌，生成 2.35:1 公众号封面图、高分辨率排行榜图与内联排版文章；支持**已认证公众号全自动推送至草稿箱**，也支持**个人未认证订阅号通过「一键复制排版预览页」30 秒发稿**。

开发完成后**全程无需 AI 助手中间参与**，可托管在 GitHub Actions 每天定时无人值守运行，或用 Windows 任务计划程序本地定时运行。

## 核心数据源（全部免费、免爬虫直连官方接口）

| 数据源 | 维度 | 需要 Key？ |
| --- | --- | --- |
| **LMArena Official Dataset**（Hugging Face Datasets Server） | 综合智能（Text Overall）、代码（Coding）、Agent 能力、WebDev、视觉 | 否 |
| **SWE-bench Verified** | 真实 GitHub 工程 Issue 修复率 | 否 |
| **各大厂商官方 Status API** | OpenAI、Anthropic、Google (Gemini/Vertex)、Mistral、Groq 实时服务状态 | 否 |
| **Artificial Analysis v2 Free API**（可选增强） | 智能指数、生成速度（tok/s）、每百万 Token 价格 | 可选免费 Key |

## 快速开始（本地运行）

```powershell
# 1. 安装依赖（Python 3.10+）
pip install -r requirements.txt

# 2. 复制环境变量模板（首次仅预览可不填）
copy .env.example .env

# 3. 立即生成今日日报（不调用微信接口）
python -m src.main --dry-run
```

运行完成后，在 `output/YYYY-MM-DD/` 目录会生成：

- `preview.html`：带「复制标题」「一键复制公众号正文」「下载封面图」按钮的可视化预览页
- `wechat_article.html`：100% 内联 CSS 的微信公众号正文 HTML
- `cover.png`：900×383（2.35:1）公众号封面图
- `chart_top10.png`：全球主流大模型 Top 10 横向排行图
- `report.md` / `data.json`：Markdown 归档与原始结构化数据

## 自定义关注的模型

编辑 [`config.json`](config.json)：

- `watched_models`：按厂商与关键词自动锁定最新主力型号（无需随模型发版手动改名）
- `pinned_exact_models`：精确置顶任意特定模型名（如 `["DeepSeek-V4", "Qwen3.8-Max"]`）
- `account`：自定义你的公众号名称、作者名与标语

## 两种微信公众号接入模式

### 模式 A：已认证订阅号 / 服务号（全自动写入草稿箱）

1. 登录 [微信公众平台](https://mp.weixin.qq.com) → **设置与开发 → 基本配置**，获取 `AppID` 与 `AppSecret`，并将运行机器的公网 IP 加入 **IP 白名单**。
2. 将 `WECHAT_APP_ID` 和 `WECHAT_APP_SECRET` 填入 `.env`（或 GitHub 仓库的 `Settings → Secrets and variables → Actions`）。
3. 运行：

```powershell
python -m src.main --push-wechat
```

程序会自动上传封面图与正文图表到微信素材库，替换图片 CDN 链接，并将完整排版文章写入你的公众号草稿箱。如需自动发布（不消耗群发次数），可附加 `--publish`。

> **关于 IP 白名单**：微信官方强制校验调用者出口 IP。如果你用本地电脑或固定 IP 服务器跑定时任务，直接填本机公网 IP 即可；如果用 GitHub Actions 跑全自动推送草稿箱，请配合一个固定 IP 的反向代理并设置 `WECHAT_API_BASE`。

### 模式 B：个人未认证订阅号（零限制、免认证、每日自动生成 + 一键复制）

微信官方限制未认证个人订阅号调用 `draft/add` 接口（返回 `48001`）。推荐流程：

1. 将本项目推送到你的 GitHub 仓库，并在仓库 `Settings → Pages` 中将 Source 设为 **GitHub Actions**。
2. 工作流 `.github/workflows/daily_report.yml` 每天 **北京时间 08:00** 自动运行，生成当天日报并发布到你的专属 GitHub Pages 预览站。
3. （可选）在 GitHub Secrets 中配置 `PUSHPLUS_TOKEN` / `SERVERCHAN_SENDKEY` / `WECOM_WEBHOOK_URL` 和 `PREVIEW_BASE_URL`，每天早上 8 点微信自动收到今日日报预览链接。
4. 点开链接 → 点击**「一键复制公众号正文」** → 粘贴进公众号后台并上传 `cover.png` → 群发完成。

## Windows 本地每天定时运行

可使用 PowerShell 快捷脚本配合 Windows 任务计划程序：

```powershell
.\scripts\run_daily.ps1
```

## 运行单元测试

```powershell
python -m unittest discover -s tests -v
```
