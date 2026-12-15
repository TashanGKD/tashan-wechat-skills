<!-- Logo -->
<p align="center">
  <a href="https://tashan.ac.cn" target="_blank" rel="noopener noreferrer">
    <img src="docs/assets/tashan.svg" alt="他山 Logo" width="280" />
  </a>
</p>

<!-- 标题 -->
<p align="center">
  <strong>他山公众号写作技能包</strong><br>
  <em>Tashan WeChat Publishing Skills</em>
</p>

<!-- 快速导航 -->
<p align="center">
  <a href="#项目简介">项目简介</a> •
  <a href="#包含的-skill">包含的 skill</a> •
  <a href="#快速开始">快速开始</a> •
  <a href="#如何更新">更新</a> •
  <a href="#生态位置">生态位置</a> •
  <a href="#贡献">贡献</a> •
  <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT" /></a>
</p>

> **核心用法**：支持双入口——① **现成文稿纯转换（`mode=wechat_convert`）**：把已有 Word / MD / HTML 忠实转为可复制到公众号编辑器的微信 HTML，对照 **52 篇分类定稿 HTML 参考库**排版并一键拼接协会通用尾部（不改词、不编造署名）；② **撰写与补全（`mode=article`）**：从零写作、改写、配图与引用规范检查；**审稿为可选**。

---

## 项目简介

他山围绕「跨学科交流 × AI for Science」持续对外输出内容。本项目是他山**内容生产 / 公众号宣发**环节的智能体工具层：把研究者或团队写好的手稿，稳定地转成符合「他山学科交叉」公众号排版与写作规范的成品，压掉从「写完」到「能发」之间的人工排版成本。

**核心思想**

- **手稿即输入**：核心用法是排版导出——给 word/md/txt，出微信 HTML，逐段保留原文措辞。
- **规范即真源**：排版、写作、配图规范以随附 `references/` 手册为准，全链路产出风格统一。
- **自包含分发**：每个 skill 自带 `references/`、`assets/`、`templates/`，复制目录即用，不依赖外部路径。

**适合场景与读者**

- 协会宣发 / 他山 AI 宣讲团：把科教稿、活动稿快速排成公众号 HTML
- 使用 Claude Code / Cursor 的智能体：clone 后即可调用整条链
- 需要复刻他山公众号统一风格的合作方

---

## 包含的 skill

共 **10 个**：公众号发文链路 + 抓取归档 + 通用团队协作 + 记忆召回。

| Skill | 目录 | 作用 |
|---|---|---|
| **wechat-article-writer** | [`skills/wechat-article-writer`](skills/wechat-article-writer/SKILL.md) | **入口**：双入口（`mode=wechat_convert` 忠实排版导出 / `mode=article` 写作改写），内置 52 篇分类历史定稿 HTML 参考库、协会通用尾部资产、`scripts/add_footer.py` 与 `scripts/build_preview.py`（在线预览与一键复制） |
| **document-pipeline** | [`skills/document-pipeline`](skills/document-pipeline/SKILL.md) | **引擎**：研究→草稿→逻辑自检→真实性校对→画图→（可选）审稿→引用规范→格式转换 |
| **article-proofreading** | [`skills/article-proofreading`](skills/article-proofreading/SKILL.md) | 审稿（可选）：AI 腔 / 标题 4 类错误 / 绝对表达 / 结构 / 结语 |
| **ai-image-generator** | [`skills/ai-image-generator`](skills/ai-image-generator/SKILL.md) | 配图能力层：模型选择、DashScope 调用、多视角、风格库、配图索引 |
| **article-image-angles** | [`skills/article-image-angles`](skills/article-image-angles/SKILL.md) | 配图多视角分析，给候选提示词 |
| **article-image-styles** | [`skills/article-image-styles`](skills/article-image-styles/SKILL.md) | 配图风格库管理（S01–S10 等） |
| **article-review-tracker** | [`skills/article-review-tracker`](skills/article-review-tracker/SKILL.md) | 审稿意见结构化追踪、逐条落实 |
| **wechat-article-crawler** | [`skills/wechat-article-crawler`](skills/wechat-article-crawler/SKILL.md) | 抓取/归档公众号文章（6 种方案 + 脚本），随附他山自有文章存档；发文链路的上游语料 |
| **team-collab** | [`skills/team-collab`](skills/team-collab/SKILL.md) | 通用团队异步协作 + 记忆层（「文件即消息」发帖/决策留痕、工作日志、会话归档/对话树）；也是记忆召回的**引擎 + 数据**（建对话树/向量库、`scripts/` 里的检索脚本）；**仓库无关**，可落地任意 git 项目 |
| **recall-memory** | [`skills/recall-memory`](skills/recall-memory/SKILL.md) | 记忆召回的**触发壳**：让 AI 在「上次那个脚本/网页/决定在哪个会话」时主动语义召回过去对话、并教它发散式读法；自己不带脚本，是 team-collab 检索引擎的一层薄前端 |

**调用链与 6 阶段解耦工作流（v1.8.0）**

> 完整阶段契约（每步输入/输出/强制验收标准 + 两级解耦投递通道）见 **[`workflows/PIPELINE.md`](workflows/PIPELINE.md)**。任意 AI 既可一键串联跑完全流程，也可按需仅单独调用任一 Stage（如仅排版 / 仅公网预览 / 仅建草稿 / 仅发官方预览码）。

<p align="center">
  <img src="docs/assets/wechat_skill_workflow.png" alt="他山公众号编辑排版与发布 Skill 完整工作流 v1.8.0" width="900" />
</p>

```mermaid
flowchart TD
    IN["用户输入：Word / MD / HTML / 公众号链接 / 写作主题"] --> ROUTE["wechat-article-writer v1.8.0 双入口路由"]

    ROUTE -->|"已有完整文稿，只转排版/发推送"| MODE_A["Stage 1（模式 A）：mode=wechat_convert（忠实转换快通道）"]
    ROUTE -->|"新写 / 改写 / 补全 / 深度长文"| MODE_B["Stage 1（模式 B）：mode=article → document-pipeline"]

    MODE_A --> A3["提取原文与原图 → 对照 52 篇参考库 → 生成微信纯内联 HTML + add_footer.py 注入协会通用尾部"]
    MODE_B --> B5["调研起草 → 逻辑/事实核对 → 可选配图/审稿 → 引用核查 → add_footer.py 注入协会通用尾部"]

    A3 --> PREVIEW["Stage 2：公网在线预览与一键复制（scripts/build_preview.py）\n手机 375px / 微信 677px 切换 + 自动拆图转 HTTPS + 单文件下载"]
    B5 --> PREVIEW

    PREVIEW -->|"仅需本地/网页交付"| OUT_LOCAL["交付：在线预览链接 + 单文件 Base64 HTML"]
    PREVIEW -->|"需要直接操作公众号后台"| MP1["Stage 3：公众号后台登录与建草稿（mp.weixin.qq.com）\n核对账号 → 填全元信息 → 无损粘贴正文去重标题 → 核验全图转存 mmbiz.qpic.cn → 选封面裁剪 → 保存草稿"]
    MP1 --> MP2["Stage 4：草稿验收与官方手机预览（⚠️ 与 Stage 3 强制连贯）\n① 发草稿保存验收截图；② 立刻点「预览」发官方「使用微信扫码预览」二维码"]
    MP2 -->|"确认无误，明确授权发表"| MP3["Stage 5–6：授权后正式发表 →（可选）社群批量转发\n点「发表」投递管理员验证二维码；发布后可插拔对接 tashan-ai-secretary 批量转发"]
```

**核心功能一览**

| 模块 | 核心功能 | 对应路径 / 能力 |
|---|---|---|
| **双模式内容生产** | 已有文稿忠实排版（不改词、不编造署名）vs 从零撰写、逻辑/事实核查、可选配图与五轮审稿 | `skills/wechat-article-writer` + `skills/document-pipeline` |
| **定稿风格参考库** | 5 大类共 **52 篇**他山真实推送定稿 HTML，按文章类型直接复用版式与样式 | `skills/wechat-article-writer/references/published_html/INDEX.md` |
| **协会通用尾部** | 一键 base64 嵌入 TA SHAN Logo、协会简介、公众号二维码与官网文案，幂等替换、不编造署名 | `assets/tashan_footer/` + `scripts/add_footer.py` |
| **在线预览与多图拆离** | 手机/宽屏双视图 +「一键复制正文」+ 自动拆出 HTTPS 独立图（解决多图粘贴失败）+ 防收录静态预览 | `scripts/build_preview.py`（支持 `--serve` / `--publish` / Pages） |
| **公众号后台自动编排** | 自动填标题/封面图（2.35:1 裁剪）/摘要/原文链接、原生剪贴板无损粘贴富文本、核验图片转存与草稿保存 | `wechat-article-writer` 浏览器闭环 SOP |
| **扫码协作约定** | 登录、微信官方预览、最终群发验证等所有扫码环节，优先裁剪清晰二维码推送至团队协作群由负责人扫码确认 | `wechat-article-writer` + 团队微信协作工具 |

**上游**：`wechat-article-crawler` 抓取/归档公众号文章（含他山自有存档），为写作提供样本与语料。

**记忆层配对（引擎 ↔ 触发壳）**：`team-collab`（**引擎 + 数据**：建对话树、建向量库、`scripts/` 里的 `build_memory_index.py`/`query_memory.py`/`memory_daemon.py`）↔ `recall-memory`（**触发壳 + 协议**：让 AI 在「回忆过去做过什么」时主动去检索，并教它发散式读法）。依赖单向——装 `recall-memory` 必须一起装 `team-collab`；`team-collab` 可独立用。

> 每个 skill **自包含**：`SKILL.md` 里的 `references/…`、`assets/…`、`templates/…` 都相对该 skill 目录解析，整目录复制/软链即可用。

---

## 快速开始

### 1. 克隆

```bash
git clone https://github.com/TashanGKD/tashan-wechat-skills.git
cd tashan-wechat-skills
```

### 2. 安装到智能体 skill 目录

```bash
# Claude Code · 项目级（推荐）
mkdir -p <你的项目>/.claude/skills && cp -R skills/* <你的项目>/.claude/skills/
# Claude Code · 全局：cp -R skills/* ~/.claude/skills/
# Cursor：       cp -R skills/* <你的项目>/.cursor/skills/
# 或一键：       bash scripts/install.sh <目标目录>   # 默认 ./.claude/skills，--force 覆盖同名
```

> ⚠️ skill 在会话启动时扫描，装好后需**新开一个会话**才能被发现调用。

### 3. 触发（核心用法）

把手稿交给智能体，说「**按他山公众号格式把这篇排版成 HTML**」或「帮我排版/转 HTML/导出 HTML」：

- 输入可为 word(.docx) / md / txt / 粘贴全文；`.docx` 会先抽取为 markdown。
- 自动：加栏目前缀、内容摘要框、章节 H2、关键词加粗、封面/配图、底部模板，并完善引用规范。
- **审稿为可选**：想复核时再说「审稿 / review 一下」触发 `article-proofreading`。

### 4. 配图需要 API key

`ai-image-generator` 直连阿里云 DashScope：`export DASHSCOPE_API_KEY=...`（或 `AI_GENERATION_API_KEY`）。不设则只有配图步骤跳过，写作/排版/HTML 不受影响。⛔ 勿把密钥写进 skill 或提交仓库，见 [SECURITY.md](SECURITY.md)。

---

## 代码结构

```
tashan-wechat-skills/
├── docs/
│   ├── assets/tashan.svg     # 统一 Logo
│   └── 使用与更新指南.md      # 面向智能体的详细用法
├── skills/                   # 10 个自包含 skill（SKILL.md + references/ + assets/ + templates/）
├── scripts/install.sh        # 安装到 skill 目录
├── manifest.yml              # skill 清单
├── CHANGELOG.md              # 版本变更（SemVer）
├── CONTRIBUTING.md           # 贡献 / 更新回流规范
├── SECURITY.md               # 密钥与安全策略
├── LICENSE                   # MIT
├── README.md                 # 中文说明（本文件）
└── README.en.md              # English
```

---

## 如何更新

```bash
cd tashan-wechat-skills && git pull
```

- **复制安装**：`git pull` 后重跑 `bash scripts/install.sh <目标> --force`（或重新 `cp -R`）。
- **软链安装**：`git pull` 即生效。
- 更新前看 [CHANGELOG.md](CHANGELOG.md)：SemVer，**MAJOR = 破坏性变更**，读迁移说明。
- 想改进：按 [CONTRIBUTING.md](CONTRIBUTING.md) 开分支 → conventional commit → PR，改动回流本仓库，避免各处副本漂移。

---

## 生态位置

本项目是他山（TashanGKD）开源生态中的**内容生产 / 宣发工具**层，与科研 skill 集、讨论平台并列。

| 仓库 | 定位 | 链接 |
|---|---|---|
| **tashan-wechat-skills** | 公众号写作 / 排版 skill（本仓库） | 当前 |
| tashan-research-skills | 学术科研 skill 集（文献/写作/图表/审稿） | [TashanGKD/tashan-research-skills](https://github.com/TashanGKD/tashan-research-skills) |
| Tashan-TopicLab | 多专家圆桌讨论平台 | [TashanGKD/Tashan-TopicLab](https://github.com/TashanGKD/Tashan-TopicLab) |
| 他山官网 | 协会主页 | [tashan.ac.cn](https://tashan.ac.cn) |

---

## 贡献

欢迎贡献！详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

- **skill 改进**：保持自包含（资源放各自 `references/`/`assets/`/`templates/`），不硬编码密钥。
- **文档贡献**：改进 README 或补充 `docs/`。

---

## 更新日志

版本变更见 [CHANGELOG.md](CHANGELOG.md)。

---

## 许可证

MIT License. See [LICENSE](LICENSE) for details.

出品：中国科学院大学他山学科交叉创新协会 · 他山 AI 宣讲团。
