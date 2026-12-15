# Changelog

所有版本的变更记录均在此文档。
格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

---

## [Unreleased]
### Added
### Changed
### Fixed
### Breaking

---

## [v1.8.0] - 2026-12-15

### Added
- 新增仓库级解耦工作流契约 [`workflows/PIPELINE.md`](workflows/PIPELINE.md)，将公众号推文全流程正式拆解为 **6 个高内聚、低耦合的独立阶段（Stage 1 – Stage 6）**，每阶段明确定义输入、执行动作、输出物与强制验收标准，支持任意 AI 独立切入任一阶段或一键跑通闭环。
- 正式收录高清工作流架构图 [`docs/assets/wechat_skill_workflow.png`](docs/assets/wechat_skill_workflow.png) 及其 HTML 源码，并直接嵌入 `README.md`。

### Changed
- **Stage 3 → Stage 4 强制连贯双图交付**：在 `workflows/PIPELINE.md` 与 `skills/wechat-article-writer/SKILL.md` 中固化规则——保存公众号草稿后必须紧接着投递「① 草稿保存验收截图 + ② 微信官方手机扫码预览二维码」，杜绝遗漏官方预览环节。
- **投递通道两级解耦**：扫码与验收截图投递不再强绑定单机脚本——已接入微信小号协作工具（如 `tashan-ai-secretary`）时优先自动发至协作群，未接入时自动降级为直接在当前 AI 对话窗呈现。

---

## [v1.7.0] - 2026-12-12

### Added
- `skills/wechat-article-writer/SKILL.md` 新增「自动进微信公众号后台排版、官方预览与扫码协作」完整闭环规范：涵盖登录、填齐标题/封面图（2.35:1 裁剪）/摘要/原文链接、macOS 原生 `NSPasteboard` 清空后写 `public.html` 粘贴进 ProseMirror 并核验 `mmbiz.qpic.cn` 图片转存、保存草稿、打开官方预览二维码、以及所有扫码验证环节优先推送协作群聊的约定。

### Changed
- `scripts/build_preview.py` 增强：`--publish` 自动在远端无 `rsync` 时回退 `tar`-over-SSH；预览包同时附带 `article-selfcontained.html` 供单文件下载。

---

## [v1.6.0] - 2026-12-12

### Added
- `skills/wechat-article-writer/scripts/build_preview.py`：新增在线网页预览与「一键复制正文」打包脚本。支持手机（375px）/ 微信宽屏（677px）视口切换、仅复制 `#wechat-article` 的一键复制按钮、自动拆离 base64/本地图片为独立静态文件、`--serve` 本地预览，以及通过环境变量（`WECHAT_PREVIEW_SSH_HOST` / `WECHAT_PREVIEW_REMOTE_DIR` / `WECHAT_PREVIEW_BASE_URL`）可选 `--publish` 推送到自有 HTTPS 预览站（或导出静态目录部署 GitHub Pages / Cloudflare Pages / Vercel）。

### Changed
- 更新 `wechat-article-writer/SKILL.md`、`document-pipeline/SKILL.md`、`微信公众号发布手册.md` 与 `README.md`，补充多图文章在线预览与一键复制流程说明。

---

## [v1.5.0] - 2026-12-12

### Added
- `skills/wechat-article-writer/references/published_html/`：**52 篇分类历史推送定稿 HTML 参考库** + `INDEX.md`（按「科教与深度长文 / 活动预告与会议通知 / 赛事与招募通知 / 新闻稿与活动回顾 / 产品与社区发布」5 类整理，正文大图替换为保留原 `<img>` 标签与内联样式的轻量 SVG 占位图，尾部 Logo/二维码直链 `assets/tashan_footer/`）。
- `skills/wechat-article-writer/assets/tashan_footer/footer_template.html`、`gif.gif` 与 `skills/wechat-article-writer/scripts/add_footer.py`：协会通用尾部模板真源、完整素材与一键 base64 注入脚本（默认 `--mode none` 不编造署名，支持 `--signature-line` / `--mode personal|team`）。

### Changed
- `wechat-article-writer` 与 `document-pipeline` 升级至双入口架构：新增 `mode=wechat_convert`（已有完整 Word/MD 文稿忠实转微信 HTML + 拼接协会通用尾部，不擅自改词或编造署名）与 `mode=article`（撰写/实质改写走 8 阶段流水线，审稿可选）分流。
- 同步更新 `微信公众号发布手册.md` §4.1 / §6，去掉未随仓发布的旧路径占位，全部指向仓内自包含的尾部模板、脚本与定稿参考库。

---

## [v1.4.0] - 2026-07-02

### Added
- 新增 `team-collab` skill：通用团队异步协作规范 + 记忆层（「文件即消息」的 `团队协作记录/` 频道、发帖/回帖/决策留痕、找谁负责、工作日志、会话归档与「对话树」）。**仓库无关**——可落地到任意 git 项目（含新仓库 bootstrap 说明）。自带 `scripts/`（对话树/归档/校验，多数带 self-test）。
- 该 skill 由 AI_PaperWriter 项目通用化而来，去除项目专属绑定。

### Changed
- 仓库定位从「公众号 skill 集」扩展为「他山团队通用 skill 集」（写作 + 抓取 + 协作），skill 数 8 → 9。

---

## [v1.3.0] - 2026-07-02

### Added
- 新增 `wechat-article-crawler` skill：抓取 / 归档微信公众号文章。汇总 6 种抓取方案（官方 API / 手动链接 / mitmproxy / werss RSS / 搜狗 / 无头浏览器）与「环境异常」绕过策略，自带单篇抓取脚本 `scripts/fetch_wechat.py`。
- 随该 skill 收录他山学科交叉公众号 14 篇**自有**文章存档（`references/他山文章存档/` + `存档索引.md`），作为写作样本 / 风格对照。第三方媒体全文因版权不入仓库。

### Changed
- 仓库范围从「发文链路」扩展为「公众号 skill 集：发文 + 抓取归档」（skill 数 7 → 8）。

---

## [v1.2.0] - 2026-07-02

### Added
- `docs/assets/tashan.svg`：他山统一 Logo。

### Changed
- README 按他山《01_README 写作规范》整改：新增固定 Logo 头部（居中可点击、宽 280、链 tashan.ac.cn）、标题中英双行、快速导航条、MIT badge、一行定位语、项目简介两段式、生态位置节。
- README 双语命名对齐规范：`README.md` 为中文主版本，英文版改名为 `README.en.md`；移除原 `README.zh-CN.md`。

---

## [v1.1.0] - 2026-07-02

### Changed
- 明确**核心用法**：把已有手稿（word/md/txt）排版并导出为微信 HTML（含加内容摘要、完善引用规范、套底部模板）；`.docx` 先抽取为 markdown 再进流程。
- **审稿改为可选**：`wechat-article-writer`、`document-pipeline`（Stage 7 + R8）、`article-proofreading` 及发布手册核查清单中，审稿由「强制门控」调整为「可选、按需触发」；排版导出类任务默认跳过审稿。
- 入口 `wechat-article-writer` 执行模式新增「排版导出模式」为首要路径；触发词补「排版 / 转 HTML / 导出 HTML」。

---

## [v1.0.0] - 2026-07-02

### Added
- 首次发布他山公众号写作 skill 包，含 7 个 skill：`wechat-article-writer`、`document-pipeline`、`article-proofreading`、`ai-image-generator`、`article-image-angles`、`article-image-styles`、`article-review-tracker`。
- 每个 skill 自包含：`references/`（微信公众号发布手册、写作习惯与风格手册、配图风格库）、`assets/tashan_footer/`（底部模板图）、`templates/`（审稿意见 / 配图索引模板）随各自 skill 目录发布。
- 使用与更新指南（`docs/`）、一键安装脚本（`scripts/install.sh`）、`manifest.yml`。

### Changed
- 由内部 Cursor 工作区适配为通用可分发 skill 包：路径从工作区绝对路径改为「相对各 skill 目录」的自包含引用（`references/`、`assets/`、`templates/`）。
- `document-pipeline` 的 research / 内部经验（开发规范）模式分支标注为默认不启用（面向公众号发文链路）。

### Fixed / Security
- 移除 `document-pipeline` 中一枚硬编码的 DMXAPI 密钥，改为读环境变量。
- 清理随附排版手册中的内部路径与「凭据位置」指引；所有外部服务密钥统一走环境变量。
