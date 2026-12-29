<a name="readme-top"></a>

**简体中文** · [English](./README_EN.md) · [繁體中文](./README_ZH_HANT.md) · [日本語](./README_JA.md) · [한국어](./README_KO.md) · [Tiếng Việt](./README_VI.md)

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/hero-zh-dark.svg" />
  <img src="./docs/assets/readme/hero-zh-light.svg" alt="Horosa Skill — 把星阙 122 个术数 / 占星技法做成任何 AI 都能本地调用的 MCP server 与 CLI" width="100%" />
</picture>

### 地表最强全能玄学术数Skill
### A local-first MCP server & CLI that exposes 122 real astrology & Chinese metaphysics techniques from Horosa (星阙) to any AI client.

[![CI](https://img.shields.io/github/actions/workflow/status/Horace-Maxwell/horosa-skill/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/Horace-Maxwell/horosa-skill/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-AGPL--3.0-a87c38?style=for-the-badge&logo=gnu&logoColor=white)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.12%2B-3776ab?style=for-the-badge&logo=python&logoColor=white)](./horosa-skill/pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-server%20%C2%B7%20CLI-1c1917?style=for-the-badge&logo=anthropic&logoColor=white)](#接入-ai-客户端)

<a href="https://github.com/Horace-Maxwell/horosa-skill/releases/latest"><img src="https://img.shields.io/github/v/release/Horace-Maxwell/horosa-skill?display_name=tag&style=flat-square&color=a87c38&label=release" alt="Release" /></a>
<img src="https://img.shields.io/badge/技法-122-1c1917?style=flat-square" alt="122 tools" />
<img src="https://img.shields.io/badge/测试-9246_passed-3e7c6f?style=flat-square" alt="9246 passed" />
<img src="https://img.shields.io/badge/runtime-offline_first-3e7c6f?style=flat-square" alt="offline" />
<img src="https://img.shields.io/badge/macOS_·_Windows-1c1917?style=flat-square" alt="macOS and Windows" />
<a href="https://registry.modelcontextprotocol.io/v0/servers?search=horosa"><img src="https://img.shields.io/badge/MCP_Registry-listed-1c1917?style=flat-square" alt="MCP Registry" /></a>
<a href="https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b"><img src="https://img.shields.io/badge/ChatGPT-plugin-10a37f?style=flat-square" alt="ChatGPT plugin" /></a>
<a href="https://glama.ai/mcp/servers/Horace-Maxwell/horosa-skill"><img src="https://glama.ai/mcp/servers/Horace-Maxwell/horosa-skill/badges/score.svg" alt="horosa-skill MCP server on Glama" height="20" /></a>
<a href="https://mcpservers.org/servers/horace-maxwell/horosa-skill"><img src="https://img.shields.io/badge/mcpservers.org-listed-1c1917?style=flat-square" alt="mcpservers.org" /></a>

**[🚀 快速开始 Quickstart](#快速开始)** · **[🖼 截图 Screenshots](#截图)** · [🧭 技法总览 Techniques](#技法总览) · [🔌 接入客户端 Clients](#接入-ai-客户端) · [❓ 常见问题 FAQ](#常见问题) · [💬 ChatGPT 托管版](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b)

</div>

**在 AI 里装 / In your AI agent**（Claude Code）：

```
/plugin marketplace add Horace-Maxwell/horosa-skill
/plugin install horosa@horosa-skill
```

**只装技能 / Skill only**（Codex、Cursor、Gemini CLI 等读 skills 的 agent 通用）：`npx skills add Horace-Maxwell/horosa-skill`。技能只教 AI 怎么调；技法本身还要装下面的 MCP。

**让 AI 替你装**：把这句话贴给你正在用的 AI——「请按 https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/llms.txt 帮我安装 Horosa Skill」。

**其他客户端 / Other clients**：Codex、Cursor、Claude Desktop、Open WebUI 等见 [快速开始](#快速开始) · 不想安装： [ChatGPT 托管版](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b) · 远程 MCP `https://mcp.horosa.org/mcp`

---

**Horosa Skill 把星阙 Horosa 的 122 个真实术数 / 占星技法，做成任何 AI 都能本地调用的 MCP server 与 CLI。** 克隆仓库、装一次离线 runtime，Claude Code / Claude Desktop / Codex / Cursor / Open WebUI 等客户端就能通过 **MCP** 或 **JSON-first CLI** 直接调用真实的星阙方法：西洋本命 / 推运 / 卜卦 / 择日，八字 / 紫微 / 大六壬 / 奇门 / 太乙 / 金口诀 / 三式合一，六爻 / 塔罗 / 天文地占 / 灵棋经 / 小六壬 / 飞宫小奇门 / 小成图 / 皇极轨策 / 神数正传，以及全 14 路神数。

算法在本机运行，断网可用；每个技法返回统一 envelope 与星阙式导出结构，并附一张确定性的**技法依据卡**；每次调用自动落成可检索的本地记录。与星阙桌面端共用同一套后端、逐值同源（导出契约 v19 镜像桌面端 aiExport v74）。

<table>
  <tr>
    <td width="33%" valign="top"><b>122 技法一次装齐</b><br/><sub>西洋全链路、中文术数主干、全 14 路神数、十路择日，一次安装全部到位。</sub></td>
    <td width="33%" valign="top"><b>算法本机跑 · 断网可用</b><br/><sub>Java / Python / Node 离线 runtime 在你的机器上计算，不联网、不上传。</sub></td>
    <td width="33%" valign="top"><b>AI 不许乱补参数</b><br/><sub>缺生辰、地点、时区、流派时，澄清闸先拦下并给出可直接转给用户的追问。</sub></td>
  </tr>
  <tr>
    <td valign="top"><b>结论可溯源</b><br/><sub>每次起盘附技法依据卡：用了什么技法、什么口径（每项设置从哪来）、谁算的、段落全不全、版本链。</sub></td>
    <td valign="top"><b>38 域知识库 · 引必带出处</b><br/><sub>hover 知识 + 技法操作手册 + 八字断语库 + 梅花参考表，逐条带上游文件与版本出处。</sub></td>
    <td valign="top"><b>忠实性评测 · 幻觉判红</b><br/><sub>确定性校验器把解读逐句对盘面真值；喂错盘、诱导复述一律判红。</sub></td>
  </tr>
  <tr>
    <td valign="top"><b>多技法合参 · 分歧必披露</b><br/><sub><code>horosa_hecan</code> 并行起盘，收敛与分歧分开填，不许平均、不许只挑一边。</sub></td>
    <td valign="top"><b>地名 · 档案 · 报告</b><br/><sub>地名离线解析坐标与时区；命主档案跨会话可用；DOCX / PDF / PNG / ICS 一键导出。</sub></td>
    <td valign="top"><b>免费 · 开源 · AGPL</b><br/><sub>与星阙桌面端同一后端、逐值同源；代码、契约、测试全部公开。</sub></td>
  </tr>
</table>

> [!NOTE]
> 它不是又造一个简化占算器，而是把星阙已有的本地算法、星历与导出协议，整理成一层**适合 GitHub 分发、适合 AI 调用、适合长期本地管理**的接口。桌面端算出来是什么，这里就是什么——而且每个结论都能回答「这盘怎么来的」。

> [!TIP]
> **不想安装？** 在 ChatGPT 里直接用托管版：[Horosa 星阙插件](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b)。免费、免注册、匿名，输入和结果不写入磁盘；包含 23 个常用计算工具（[服务源码](https://github.com/Horace-Maxwell/horosa-public-service)）。其他支持远程 MCP（Streamable HTTP）的客户端也能直接连同一个服务：地址填 `https://mcp.horosa.org/mcp`，不用装任何东西。完整 122 技法、本地记忆和报告导出仍需安装本仓。

## 截图

<table>
  <tr>
    <td width="44%" align="center" valign="top"><img src="./docs/assets/shot-chart.png" alt="西洋本命盘（`chart`）" width="100%" /><br/><sub>西洋本命盘（`chart`）</sub></td>
    <td width="56%" align="center" valign="top"><img src="./docs/assets/shot-ziwei.png" alt="紫微斗数命盘（`ziwei_birth`）" width="100%" /><br/><sub>紫微斗数命盘（`ziwei_birth`）</sub></td>
  </tr>
</table>

<sub>两张图都由 `horosa_report_render {style: "chart"}` 直接从引擎结果生成，没有 AI 参与；输入是项目自带的虚构样例（命主「匿名」）。</sub>

### 名人示例：爱因斯坦，一份出生资料，三种体系

同一个时刻（1879-03-14 11:30 地方时，德国乌尔姆），本地引擎一次排出西洋星盘、八字、紫微斗数三张盘：

<table>
  <tr>
    <td width="33%" align="center" valign="top"><img src="./docs/assets/showcase-einstein-chart.png" alt="爱因斯坦的西洋本命盘" width="100%" /><br/><sub>西洋本命盘：太阳双鱼 23°30′ 在十宫，月亮射手 14°31′，上升巨蟹 11°38′</sub></td>
    <td width="33%" align="center" valign="top"><img src="./docs/assets/showcase-einstein-bazi.png" alt="爱因斯坦的八字命盘" width="100%" /><br/><sub>八字：己卯 丁卯 丙申 甲午，日主丙火，身强</sub></td>
    <td width="34%" align="center" valign="top"><img src="./docs/assets/showcase-einstein-ziwei.png" alt="爱因斯坦的紫微斗数命盘" width="100%" /><br/><sub>紫微斗数：命宫癸酉，紫微、贪狼同宫，金四局</sub></td>
  </tr>
</table>

<sub>出生资料：[Astro-Databank](https://www.astro.com/astro-databank/Einstein,_Albert)（Rodden 评级 AA），随包名人库 `horosa_astro_astrodata` 可直接查到。三张盘都是 `horosa_report_render {style: "chart"}` 的原样输出，没有 AI 参与；图下文字取自引擎结果。仅作排盘演示，不构成对任何人的论断。</sub>

<details>
<summary><b>完整特性清单</b></summary>

- **122 个真实技法，一次安装，全程离线。** 覆盖西洋占星全链路、中文术数主干、数算与卜法、全 14 路神数；算法在本机运行，不联网、不上传。
- **为 AI 消费而设计的稳定契约。** 每次调用返回统一 envelope，接入导出协议的技法附带 `export_snapshot`（段结构化正文）。同一技法连续调用得到同一套字段，落库后结构不丢。
- **调用前的硬性澄清闸。** 只要技法受时间 / 地点 / 时区 / 性别 / 事项 / 宫制 / 历法 / 起局方式影响，agent 在用户回答前会被结构化拦截，并收到可直接转发给用户的追问文本；只问还没回答的，钟点、性别这类事实不能用「确认」代替；读不懂的入参按字段说清楚，不再算出另一张盘。
- **每个结论可溯源。** 响应自带技法依据卡（技法 / 流派口径 / 谁算的 / 段落全不全 / 版本链），`horosa_technique_report` 一键出方法报告，会话级自动检出跨技法口径冲突。
- **38 域方法论知识库，引必带出处。** 星阙 app 内 hover 知识三域 + 33 份技法操作手册 + 八字断语库（21 类口诀）+ 梅花易数参考表，共 581 条，逐条带上游文件与版本出处；没有出处的解读必须明说是通则推理。
- **盘面事实忠实性评测。** 确定性校验器把 AI 解读逐句对盘面机读真值，判 supported / invented / contradicted；喂错盘与诱导复述判红；128 条基准用例与工具注册表锁步。
- **一问多技法合参。** `horosa_hecan` 至少两种技法交叉印证（可复用此前的 `run_id`）+ 合参模板（带各技法正文节选）：每条结论必须绑定真实段落，收敛与分歧分开填，**分歧必须披露、不许平均**。
- **精简的响应体量。** MCP 结果缺省是阅读视图：正文一遍 + 段索引 + 技法依据卡，不带引擎原始树；正文过长按段裁，`warnings` 写明续读调用。`response_view=sections|titles|full` 改取分段正文 / 只要段标题 / 带原始树，完整结果始终已归档。
- **主限法可推至 3000 年。** 逐位核验的核5方位法 + 22 项时间钥匙 + In Zodiaco / In Mundo + 宿命点(Vertex)应星 + 映点 / 界作迫星，多圈复发行。
- **完整的本地记录系统。** SQLite 全文检索（trigram，中文子串可命中）+ JSON artifact 归档；按人名 / 技法 / 日期区间 / 全文组合检索，跨会话找回历史。
- **结构化报告导出。** 一条命令生成 DOCX / PDF / JSON；Markdown 表格渲染为真 Word 表格，含导航大纲、目录、页码与中文字体；`style=chart` 不经 AI 直接出完整排盘报告。
- **自备知识库。** 自己的笔记放进知识库文件夹，计算时按名 / 标签 / `auto` 点选，随结果附进 AI 上下文。
- **成熟的安装与升级链。** 断点续传、多镜像回退、实时进度；版本短路（已最新则跳过下载）；`upgrade` / `uninstall` / `selfcheck` / `doctor` 环境体检齐备。
- **同源后端。** 奇门 / 太乙 / 金口诀走星阙 `ken` 后端；14 路神数走 chart 服务上挂载的 kentang 引擎；结果由 headless JS 层重排为 `aiExport.js` 段结构。

</details>

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 架构

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/architecture-dark.svg" />
  <img src="./docs/assets/readme/architecture-light.svg" alt="Horosa Skill 架构图（中英对照）：AI 客户端经 MCP 服务或命令行进入本地进程，过澄清闸与调度，由各技法调用离线 runtime（Java 后端、Python 起盘服务、horosa-core-js），每次调用归档到本地存储" width="100%" />
</picture>

AI 客户端经 MCP（stdio / streamable-http）或 JSON-first CLI 接入 **Horosa Skill（本地进程 · 122 工具 · 澄清闸 · 统一 envelope）**；
它在本机调起离线 runtime——Java 后端（农历 / 八字 / 紫微 / 六壬）、Python chart 服务（西洋星盘、ken 三式引擎、kentang 神数引擎）与
headless JS 层 horosa-core-js（把结果重排成 `aiExport.js` 段结构）——再把每次调用写进本地 SQLite 与 JSON 归档。
上游星阙只单向同步进本仓，runtime 随 GitHub Releases 分发。

### 一次调用

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/flow-dark.svg" />
  <img src="./docs/assets/readme/flow-light.svg" alt="一次调用的进程内流程（中英对照）：字段读不懂即结构化拒绝；并入档案、解析地名；设置或事实缺项先问用户、补齐后重调；齐了才本机起盘，产出快照与依据卡并归档，以阅读视图返回" width="100%" />
</picture>

以「查今年事业，1995-06-03 05:30 上海出生」为例，agent 端的实际序列：

1. **澄清闸兜底**：只问还没回答的问题——缺出生钟点、性别这类只有用户知道的事实时单独问（确认标记代替不了）；宫制等设置没给时问是否沿用星阙默认。工具返回可直接转给用户的追问文本，agent 不自行补参。
2. **起盘**：用户答完后把答案放进载荷（地点可直接写 `place: "上海"`，按地点 + 日期推出坐标与含夏令时的时区），设置类的确认再带 `agent_confirmed_settings: true`；返回统一 envelope，含 `memory_ref.run_id` 与 `data.export_snapshot`。
3. **读盘**：读 `export_snapshot.export_text` 撰写解读（MCP 缺省只给正文与段索引；被裁的段按 `warnings` 里的 `horosa_memory_show` 调用续读；要原始树传 `response_view: "full"`）。
4. **溯源尾注**：把 `data.technique_card` 转述成尾注——用了什么技法、什么口径、谁算的、段落全不全、版本链。
5. **出报告**：`report_render` 生成解读终稿 DOCX（自动写回记忆）；`horosa_technique_report` 另出「技法依据报告」。
6. **跨会话找回**：`memory_query` 按人名 / 技法 / 日期检索，`memory_show` 取完整记录。

> [!NOTE]
> 最短路径为 **2 次工具调用 + 1 次本地分析**：起盘拿到 `run_id`，本地撰写 `ai_report`，再 `report_render` 出 Word 并自动归档。一问需要多技法互证时，改用一次 `horosa_hecan` 并行起盘（见[可信度体系](#可信度体系)）。全程算法在本机、AI 只负责解读、结构永不丢。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 快速开始

> [!TIP]
> 前置只需 [uv](https://docs.astral.sh/uv/)：macOS / Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`；Windows（PowerShell）`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`。装完 **重开终端**（或 `source $HOME/.local/bin/env`）让 `uv` 进 PATH；Python ≥ 3.12 由 uv 自动准备；磁盘预留约 5 GB（runtime 下载约 730 MB、解压后约 2 GB）。

```bash
git clone https://github.com/Horace-Maxwell/horosa-skill.git
cd horosa-skill/horosa-skill
uv sync
uv run horosa-skill install      # 安装离线 runtime（带进度 / 断点续传；已最新则跳过下载）
uv run horosa-skill doctor       # 环境体检（磁盘 / 端口 / node 实跑探针，期望 issues: []）
uv run horosa-skill selfcheck    # 活体验证：起一张盘 → 存 → 读回
uv run horosa-skill serve        # 启动本地 MCP（默认 http://127.0.0.1:8765/mcp）
```

不想 clone 源码？最短的是 [PyPI](https://pypi.org/project/horosa-skill/)（自 0.53.1 起上架）：

```bash
uvx horosa-skill install                  # 装离线 runtime（同上）
uvx horosa-skill doctor                   # 体检
uvx horosa-skill serve --transport stdio  # 给客户端直连；`client config --launcher uvx` 生成对应配置
```

要钉死版本或走镜像，用**发布页 wheel（无需 git）**——每个发布页都附带纯 Python wheel，`uvx` 直接从 URL 起，
`HOROSA_RUNTIME_MIRROR` 对 wheel 与 runtime 一并生效：

```bash
WHL="https://github.com/Horace-Maxwell/horosa-skill/releases/download/v0.59.0/horosa_skill-0.59.0-py3-none-any.whl"
uvx --from "$WHL" horosa-skill install                    # 装离线 runtime（同上）
uvx --from "$WHL" horosa-skill doctor                     # 体检
uvx --from "$WHL" horosa-skill setup --client cursor       # 零安装一条命令接入（自动选 `--launcher uvx-wheel`，配置里写 wheel URL）
uvx --from "$WHL" horosa-skill serve --transport stdio    # 给客户端直连；`client config --launcher uvx-wheel` 生成对应配置
```

> github.com 直连不通（镜像 / API 直链 / U 盘离线搬运 / 代理与企业证书）见 [docs/INSTALL_RESTRICTED_NETWORK.md](./docs/INSTALL_RESTRICTED_NETWORK.md)。

<details>
<summary><b>Linux / Intel Mac / Docker</b></summary>

> [!NOTE]
> **Linux x64** 自 0.56.0 起有官方离线载荷（glibc 2.28+，`install` 照常装完整 runtime）；0.55.0 及更早的发布没有 Linux 载荷，按下面的 JS 引擎 + 网关走。
> **Intel Mac / Docker / 其它 Linux 架构（实验）**：离线 runtime 只发布 macOS(arm64) / Windows(x64) / Linux(x64) 三个 payload。其它平台上
> `horosa-skill install` 自 0.50.0 起改装**平台无关的 JS 引擎资产**（`horosa-core-js-v<版本>.tar.gz`，约 7 MB，装到 runtime 根下的 `core-js/`；
> 需要系统里有 Node.js ≥ 20.10，没有时引擎照装、结果里说明装什么）：八字、六爻、大六壬、河洛、参评、一掌经、塔罗、黄历等本地 JS 技法因此可用；
> 任何平台都可以用 `install --engine-only` 只装它，`uninstall --engine-only` 只删它。要 Java / chart 服务算的技法（紫微、西占、三式、神数等）
> 走 **MCP 网关**：把 `HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT` 指向宿主机或另一台装了 runtime 的机器即可。
> 仓库附带**实验性**的 `horosa-skill/Dockerfile` + `docker-compose.yml`（网关镜像：自带钉版本的 Node 与 JS 引擎，容器内没有离线 runtime，
> 必须设上面两个变量；绑 0.0.0.0 必须给 `HOROSA_MCP_TOKEN`；以非 root 的 10001 运行，数据在卷 `horosa_skill_data_v2:/data`，
> compose 只在宿主回环上发布端口。从旧卷迁移：`docker run --rm -v horosa-skill_horosa_skill_data:/from -v horosa-skill_horosa_skill_data_v2:/to alpine sh -c "cp -a /from/. /to/ && chown -R 10001:10001 /to"`）；
> 手工起也行：`pip install "https://github.com/Horace-Maxwell/horosa-skill/releases/download/v0.59.0/horosa_skill-0.59.0-py3-none-any.whl"` 后 `horosa-skill serve --transport streamable-http` 即为网关（也可以 `pip install horosa-skill` 从 PyPI 装）。

</details>

<details>
<summary><b>安装排障与升级 / 卸载</b></summary>

| 症状 | 处理 |
| --- | --- |
| `uv: command not found` | 先安装 uv：`curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| 八字 / 六爻 / 六壬等报 `js_engine.cli_missing`，或 `doctor` 的 `js_engine.state` 是 `absent` | 本机没有 JS 引擎（Linux / Intel Mac / Docker 外的 pip 网关 / 没跑过 `install`）：`uv run horosa-skill install --engine-only`（任何平台，约 7 MB），再装 Node.js ≥ 20.10 让 `node` 进 PATH（或设 `HOROSA_NODE_BIN`）；`doctor` 的 `js_engine` 节应为 `ready`、`engine_source: engine_asset`。离线搬运：发布页下载 `horosa-core-js-v<版本>.tar.gz` 后 `install --engine-only --archive <文件> --sha256 <清单 core_js.sha256>` |
| 下载缓慢或中断 | 重跑 `install` 会断点续传；或设 `HOROSA_RUNTIME_MIRROR=<镜像前缀>` 走镜像 |
| `github.com:443` 直连不通（但 `api.github.com` 可达）——完整方案见 [docs/INSTALL_RESTRICTED_NETWORK.md](./docs/INSTALL_RESTRICTED_NETWORK.md) | 走 API 资产直链下载后本地安装：先 `curl -s https://api.github.com/repos/Horace-Maxwell/horosa-skill/releases/latest` 找到平台 zip/tar.gz 的 `assets[].id`，再 `curl -L -H "Accept: application/octet-stream" -o runtime-archive https://api.github.com/repos/Horace-Maxwell/horosa-skill/releases/assets/<id>`，最后 `uv run horosa-skill install --archive runtime-archive --sha256 <清单里的 sha256>`（文件名随意，安装器按内容认 zip / tar.gz；`--sha256` 可省但建议带上） |
| Java 后端(:9999)未就绪 / `doctor` 报 `services:java_backend_not_running` | 会自动**降级 chart-only** 而不是全盘卡死：三式(奇门/太乙/金口)、神数、地占、塔罗、西占 chart 族照常可用；nongli/bazi/ziwei/liureng 与「占时」起课暂不可用。`doctor` 的 `java_diagnostics` 附捕获的 Java 启动错误，`selfcheck` 会自动改用 chart 侧探针 |
| Windows 上 Java 进程秒退、无任何日志 | 已知诱因：代理/VPN/安全软件的 WFP 过滤会拦 `java.exe` 的 loopback（JDK-17 内部管道优先 AF_UNIX，connect 被拦即崩且无 TCP 回退，见 issue #14）。停掉相关服务通常不够（WFP 过滤驻留内核），需禁用后**重启**再试；期间 chart-only 降级模式可继续用 |
| 磁盘不足 / 端口被占 / 看不懂 doctor 的码 | `uv run horosa-skill doctor --explain`：stdout 仍是 JSON，stderr 多 6–10 行人话；报告里 `advice[]` 给每个 issue / warning 码一句 `user_summary` + `next_action`；`--probe-network` 逐个镜像探清单 URL（默认零外网请求） |
| macOS 首次起 runtime 失败且无日志 / `doctor` 报 `quarantine:runtime_binaries` | 浏览器下载的归档解出来的 python / java / node 带 Gatekeeper 隔离属性：运行报告里 `quarantine.fix` 给出的 `xattr -dr com.apple.quarantine <runtime/current>` 后 `runtime restart` |
| Windows 路径太长（`runtime.install_long_path`）| `doctor.windows.headroom_chars` 为负即会拒：设 `HOROSA_RUNTIME_ROOT=C:\horosa`，或开注册表 `LongPathsEnabled=1` 后重启（v0.38.0 起临时目录前缀缩短，多出约 20 字符余量） |
| Windows 上 install 报 `runtime.path_not_ascii`，或 doctor 报 `windows:runtime_root_not_ascii`（八字 / 紫微 / 六壬起不来、chart 族报参数错误） | runtime 目录路径含中文等非英文字符（中文用户名下的默认路径即是）；随包的 Java 17 与 Swiss Ephemeris 用窄字符 API 访问文件。设纯英文路径：`setx HOROSA_RUNTIME_ROOT C:\horosa`，新开终端并重启 AI 客户端后重跑 `install` / `setup` |
| 慢网 / 企业代理下载总超时 | `HOROSA_RUNTIME_DOWNLOAD_TIMEOUT_SECONDS`（默认 120）、`HOROSA_RUNTIME_DOWNLOAD_ATTEMPTS`（默认 3，每个镜像各算一轮）；`doctor` 报 `arch.emulated: true` 只是提示进程在仿真下跑，不影响安装 |
| Windows 首次启动弹防火墙 / `doctor` 报 `listener:not_loopback_only` | 旧版启动器把 Java 绑在 0.0.0.0；升级后 `uv run horosa-skill runtime restart` 重套模板即钉回 127.0.0.1（`doctor.listener_scope` 可核） |
| Codex 里一堆报错 / 首轮看不到工具 | 多半是超时没写（Codex 默认 10 s/60 s）：`uv run horosa-skill client check --client codex` 会指出缺哪项，`client config --format codex --write ~/.codex/config.toml` 原位合并修好 |
| 终端里 `uvx` 能跑、GUI 客户端里起不来 | GUI 客户端不继承 shell PATH；重跑 `client config`（现在写绝对路径），`client check` 报 `command_not_on_path` 即此症 |
| Windows 用户名带空格 / 中文时服务起不来 | v0.38.0 起启动器给每个路径参数加了引号；升级后 `runtime restart` |
| 升级 | `uv run horosa-skill upgrade`（同版本不重复下载） |
| 卸载 | `uv run horosa-skill uninstall`（默认仅打印将删清单，`--yes` 执行，`--purge-data` 才动用户数据：只删本工具自己写的文件，数据目录里别的东西原地保留并列在 `left_in_place`） |

</details>

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 接入 AI 客户端

`setup --client <客户端>` 一条命令走完接入（v0.38.0）：探网（5 s）→ 装 / 校验离线 runtime →（`--vectors` 时）准备向量检索 → 写配置（自动定位、
只动 horosa 条目、内容没变不写、首次改写前把原文件存为 `.horosa-bak`、原子替换并保留权限；终端里设的引擎 / 数据目录变量写进条目 env）→ **把 horosa-agent skill 装进该客户端读的 skills 目录**（v0.41.0；
多数客户端读共享的 `~/.agents/skills`；`--no-skill` 跳过、`--skill-dir` 指定）→ doctor → 回读磁盘体检 → **用客户端将要执行的那条命令真起一次
stdio server 并数工具** → 打印下一步。失败时 stderr 给出结构化失败包（`step` / `code` / `config_untouched` /
`backup_path` / `retry_command`），退出码 2；写配置之前失败保证 `config_untouched: true`。只想看配置不落盘用 `client config`：

```bash
uv run horosa-skill setup --client cursor                # 一条命令接入（25 个客户端，见下方 Works with 表）
uv run horosa-skill setup --client cursor --dry-run      # 只看计划：零副作用
uv run horosa-skill client config --format claude-code   # 只生成不落盘：输出 claude mcp add … 命令
uv run horosa-skill client config --format codex         # config.toml 片段（含超时设置）
uv run horosa-skill client check                         # 体检本机各客户端**实际写着什么**（含 skill 装没装、是不是本版）
uv run horosa-skill client skill --client codex          # 只装 skill 规则（手动配过 MCP 的用户；不带 --client = 共享目录）
```

skill 是 agent 读的规则（先问后调 / 只读返回的快照 / 禁手算），此前只有打开本仓的 agent 读得到；wheel 里现在带一份，`setup` 顺手装好。
已有同名目录时：由 `npx skills` 等工具以软链接管理的、或不是本工具装的，一律不动；你改过的旧版先备份成 `horosa-agent.horosa-bak` 再更新。

仓根另带 6 份薄镜像——`GEMINI.md`（Gemini CLI）、`.github/copilot-instructions.md`（Copilot）、`.windsurf/rules/`、
`.clinerules/`、`.cursor/rules/`（Cursor）、`.agents/skills/horosa-agent/`（Codex / agentskills.io）——让这些 agent 打开仓库就知道闸门、读盘规则与精简面下的 `horosa_tool_run` 直呼；策略唯一源仍是 [SKILL.md](./skills/horosa-agent/SKILL.md)，
其中「Shell-only agents」一节给没有 MCP 的 agent 一套纯 CLI 契约（`tool run --input/--output`、退出码、闸门流程）。

<details>
<summary><b>Works with · 全部客户端一览（传输 / 一行接入 / 默认工具面 / 注意事项）</b></summary>

| 客户端 | 传输 | 一行接入 | 默认工具面 | 注意 |
| :-- | :-- | :-- | :-- | :-- |
| **Claude Code** | stdio | `setup --client claude-code`（CWD 有 `.mcp.json` 写项目级，否则自动 `claude mcp add --scope user`） | 全量 136 | 项目内直接用仓根 `.mcp.json`；[说明](./horosa-skill/examples/clients/claude-code.md) |
| **Claude Code Plugin** | stdio | `/plugin marketplace add Horace-Maxwell/horosa-skill` → `/plugin install horosa@horosa-skill` | 全量 136 | skill + MCP 一步到位；插件装在 `~/.claude/plugins/cache/horosa-skill/horosa/<version>/horosa-skill`，首次运行 `uv run --directory "<那个目录>" horosa-skill install` 装离线 runtime（工具报 `runtime.not_installed` 时会给出带真实路径的这条命令） |
| **Agent Plugins v1**（VS Code · Copilot CLI · Codex · Kiro · OpenHands · Qwen Code） | stdio | `copilot plugin install Horace-Maxwell/horosa-skill`；VS Code「Chat: Install Plugin From Source」填仓库地址；`qwen extensions install Horace-Maxwell/horosa-skill`；Kiro「Import power from GitHub」 | 精简 14 | 仓根 `plugin.json` + `mcp.json`（规范 1.0.0）：命令是 `uvx` + 钉当前版本的 wheel，**需先装 uv**；首次调用前 `uvx --from <wheel> horosa-skill install` 装离线 runtime。Codex 经 `codex plugin marketplace add Horace-Maxwell/horosa-skill` 读同一份清单（未实测）；OpenClaw / Claude Code 仍走 `.claude-plugin/` |
| **MCP 官方注册中心** | stdio（`.mcpb`） | 在支持注册中心的客户端里搜 `horosa`（Goose、Junie、Copilot `/mcp search`、PulseMCP、Glama 都从这里取） | 全量 136 | 条目 `io.github.Horace-Maxwell/horosa-skill`，只登记每个 release 的 `.mcpb`（带 sha256，客户端装前校验）；v0.41.0 起每次发版翻公开后自动登记 |
| **Claude Desktop** | stdio | `setup --client claude-desktop`，或安装 `.mcpb` 一键包 | 精简 16（取消勾选「精简工具面」/ `--surface full` 得全量 136） | `.mcpb` 在每个 release 的资产里 |
| **Cursor** | stdio | `setup --client cursor`（或 `client config --format cursor` 拿官方 deep link 点击即装） | 精简 14 | Cursor 全局约 40 工具上限，**超出静默丢弃** |
| **VS Code (Copilot)** | stdio | `setup --client vscode`（写用户级 `mcp.json`；或 `client config --format vscode` 拿 `vscode:mcp/install` 链接） | 精简 14 | 跨所有 server 共 128 工具上限；仓内已带 `.vscode/mcp.json` |
| **Codex** | stdio | `setup --client codex`（原位合并 `~/.codex/config.toml`，含超时） | 精简 14 | 必须调高 `startup_timeout_sec`（默认 10 s）与 `tool_timeout_sec`（默认 60 s）；每工具 inputSchema ≤ 5000 B（0.158 缺省预算，本仓守卫） |
| **Gemini CLI** | stdio | `setup --client gemini` | 精简 14 | 工具名 ≤63 字符 + 严格 JSON Schema 2020-12（广告层已按它收敛） |
| **Windsurf → Devin Desktop** | stdio | `setup --client windsurf`（CLI 键不变；写 Devin 的 MCP 文件：macOS/Linux `~/.config/devin/mcp_config.json`、Windows `%APPDATA%\devin\mcp_config.json`、项目级 `.devin/mcp_config.json`；已有旧 `~/.codeium/windsurf` Cascade 配置则原位合并） | 精简 14 | 2026-09 起 Cascade 已移除，Devin Local 读 Devin CLI 的 MCP 文件；旧 Cascade 100 工具上限 |
| **Cline** | stdio | `setup --client cline` | 精简 14 | 无工具搜索，全量面偏重 |
| **Zed** | stdio | `setup --client zed` | 精简 14 | 配置根键是 `context_servers` |
| **OpenCode** | stdio | `setup --client opencode`（写 `~/.config/opencode/opencode.json`（`mcp` 键，命令写成一个数组）） | 精简 14 | 缺省连接 / 调用超时撑不过冷启动与择日扫描，已写 `timeout: 600000` |
| **Goose** | stdio | `setup --client goose`（写 `~/.config/goose/config.yaml` 的 `extensions`（Windows `%APPDATA%\Block\goose\config\`；只动 horosa 一段）） | 精简 14 | 超时单位是秒，已写 600 |
| **Kiro** | stdio | `setup --client kiro`（写 `~/.kiro/settings/mcp.json`；skill 装到 `~/.kiro/skills`） | 精简 14 | Kiro CLI 启动缺省只等 5 s：先 `kiro-cli settings mcp.initTimeout 120000` |
| **GitHub Copilot CLI** | stdio | `setup --client copilot-cli`（写 `~/.copilot/mcp-config.json`（含 `tools: ["*"]`、`timeout`）） | 精简 14 | 只转发 PATH：env 表写入 HOME 与两个 runtime 根，探针按同样形状验证 |
| **JetBrains Junie** | stdio | `setup --client junie`（写 `~/.junie/mcp/mcp.json`） | 精简 14 | 无超时字段：首次用前 `horosa-skill runtime start` 预热 |
| **Qwen Code** | stdio | `setup --client qwen`（写 `~/.qwen/settings.json`（保留注释）） | 精简 14 | `discoveryTimeoutMs` 缺省 30 s，已写 120000 |
| **Kimi Code CLI** | stdio | `setup --client kimi`（写 `~/.kimi-code/mcp.json`） | 精简 14 | 严格 JSON、一条坏整份拒；已写 `startupTimeoutMs` / `toolTimeoutMs` |
| **Qoder** | stdio | `setup --client qoder`（写 `~/.qoder/settings.json`；skill 装到 `~/.qoder/skills`） | 精简 14 | 旧版 Qoder IDE 只能在界面里配 MCP |
| **CodeBuddy** | stdio | `setup --client codebuddy`（写它实际读的那一个文件（`~/.codebuddy/.mcp.json` → `mcp.json` → `~/.codebuddy.json` 中第一个存在的）；skill 装到 `~/.codebuddy/skills`） | 精简 14 | 超时只能用环境变量 `MCP_TIMEOUT` / `MCP_TOOL_TIMEOUT` |
| **TRAE** | stdio | `setup --client trae`（不写文件：打印一键导入链接 `trae://…`（国内版 `trae-cn://`）与可粘贴 JSON；skill 装到 `~/.trae/skills`） | 精简 14 | 所有 MCP 合计 40 个工具上限；command 不能含空格 |
| **Amp** | stdio | `setup --client amp`（写 `~/.config/amp/settings.json` 的字面量键 `amp.mcpServers`） | 精简 14 | 条目不许多余字段（无超时）：首次用前先预热 |
| **Warp** | stdio | `setup --client warp`（写 `~/.warp/.mcp.json`（保存即生效）） | 精简 14 | 若同时让 Warp 自动拉起 Claude Code / Codex 的 server，可能出现两份 |
| **Factory Droid** | stdio | `setup --client droid`（写 `~/.factory/mcp.json`（含 `connectTimeout` / `timeout`）） | 精简 14 | 改完自动重载 |
| **Augment Auggie CLI** | stdio | `setup --client augment`（写 `~/.augment/settings.json`（保留注释）） | 精简 14 | IDE 扩展用自己的设置面板，不读这个文件 |
| **Deep Code** | stdio | `setup --client deepcode`（写 `~/.deepcode/settings.json`（严格 JSON；文件有注释则拒写——它会把整份连 API key 一起丢掉）） | 精简 14 | 单次工具调用固定 60 s 上限，长任务会超时；启动超时用 `DEEPCODE_MCP_TIMEOUT` |
| **DeepSeek Harness（dsh）** | stdio | `setup --client dsh`（生成独立补丁 `~/.horosa/clients/dsh/horosa.cordis.yml`，`dsh web --patch <它>` 启用；不改你的 `cordis.patch.yml`） | 精简 14 | 开发者预览版，格式可能变 |
| **OpenClaw / mcporter** | stdio | `client openclaw-setup --workspace ~/.openclaw/workspace` | 全量 136 | — |
| **Open WebUI · n8n · Dify** | streamable-http | `horosa-skill serve --host 0.0.0.0 --token <随机串>` | 全量 136 | [接入说明](./horosa-skill/examples/clients/openwebui-streamable-http.md)；跨机必须带令牌，且**没有 TLS**，请放反代后面 |
| **ChatGPT / claude.ai 远程连接器** | streamable-http | 同上，再套一层**终结 OAuth 的 HTTPS 网关**（Cloudflare Access / oauth2-proxy）——两家连接器只接 OAuth，本 server 只提供静态 Bearer，网关负责把 OAuth 换成注入 `Authorization: Bearer <HOROSA_MCP_TOKEN>` | 全量 136 | **没有托管端点**；配方见 [说明](./horosa-skill/examples/clients/remote-connectors-oauth-gateway.md) |

</details>

`--surface full` / `--surface compact` 可覆盖默认；`--launcher uvx-git` 生成免 checkout 的
零安装命令（`uvx --from "git+…#subdirectory=horosa-skill"`），`--launcher uvx` 则直接从 PyPI 起。

### 交互盘面卡片与现成提示词

- **交互盘面卡片**：客户端支持 MCP Apps（`io.modelcontextprotocol/ui`）时，星盘（`horosa_astro_chart`）、合盘（`horosa_astro_relative`）、八字（`horosa_cn_bazi_birth`）、紫微（`horosa_cn_ziwei_birth`）、奇门（`horosa_cn_qimen`）、六壬（`horosa_cn_liureng_gods`）、六爻（`horosa_cn_sixyao`）的结果旁会多一张可点的盘，用星阙 app 原版画法画好。点盘上的字（星体符号、星名、宫位、干支、门星神）看它的含义和正文里提到它的行，紫微还会标出三方四正；可以查字、按段读全文、请 AI 解读一处或整张盘、复制、存成图片、缩放拖动、全屏，界面中英可切。卡片零外连（不加载任何外部字体、脚本、图片）；只放盘面（含起盘时间与经纬度），不放姓名、地名、问题原文。不支持 MCP Apps 的客户端什么都不变；`HOROSA_MCP_APPS=0` 整个关掉。
- **存成网页**：凡是有盘面或正文的结果都能存成一个网页文件（`horosa_report_render`，`format: "html"`），客户端不支持卡片也能用，也可以发给别人：双击就开、不联网，盘能点、能查字、能看全文，写过的解读一并放进去；「复制给 AI」把问题和正文一起复制好，贴进任何 AI 都能接着问。
- **现成提示词**（MCP prompts，Claude Code 里是 `/mcp__horosa__…` 斜杠命令）：本命总论 `natal_overview`、流年 `annual_fortune`、今日 / 本周 / 本月 `period_digest`、合盘 `synastry`、一事一卦 `single_question`，择日 `choose_date`、问古籍 `ask_classics`，以及快速起盘 `quick_cast`、导出报告 `export_report`；填空处都有补全（技法名认中文 / 拼音 / 英文，档案名、书名也能补）。前五个与择日都要求回答开头写明所用口径（取自结果里的技法依据卡与 `settings_used`，不凭记忆写），末尾附技法依据卡要点。

### 平台

| 平台 | 离线 runtime | 说明 |
| :-- | :-- | :-- |
| macOS arm64 | ✅ 官方载荷 | 主力平台 |
| Windows x64 | ✅ 官方载荷 | 见 [Windows 说明](./docs/OFFLINE_RUNTIME_RELEASES.md) |
| Windows ARM（骁龙本 / Surface 等） | ✅ 自动装 x64 载荷走仿真（自 0.38.0） | Windows 11 的 x64 仿真下 Java / Python / Node 都能起（GitHub `windows-11-arm` 真机 lane 验证）；`install` 报 `runtime.platform_emulated`、`doctor` 报 `emulated: true`（`payload_platform: win32-x64`） |
| Linux x64 | ✅ 官方载荷（自 0.56.0；glibc 2.28+） | 从 darwin 种子在 `ubuntu-latest` 派生、`ubuntu-latest` 真机 lane 装起跑过；Ubuntu 20.04+ / Debian 10+ / RHEL 8+ 等。0.55.0 及更早：只装 JS 引擎（需 Node.js ≥ 20.10），其余走网关模式；其它 Linux 架构（arm64 等）同样走网关 |
| Intel Mac | ❌ 不支持载荷；JS 引擎可装（自 0.50.0） | arm64 载荷**不能**在 Rosetta 下跑（内含 JDK/Python 是原生 arm64）；本轮明确不做 x86_64 载荷。`install` 自动只装 JS 引擎（需 Node.js ≥ 20.10），其余技法走网关模式 |

> [!TIP]
> 上下文预算受限的客户端可设 `HOROSA_MCP_COMPACT=1`，只暴露 16 个门面工具（含按名直调的 `horosa_tool_run`，122 个技法仍可按名到达），澄清闸照常生效。或用 `HOROSA_TOOLSETS=astro,cn` 按域裁剪平铺面（合法域 astro/predict/chart/cn/shenshu/other/export/knowledge，别名 western/chinese/reference/all/none；认不出的值会被忽略，问题写在 stderr、`horosa_agent_guidance` 的 `server_profile` 与 `doctor` 里；一个合法值都没有时只注册门面工具 + `horosa_tool_run`，不会悄悄变成全量；只要裁剪生效就注册 `horosa_tool_run` 直呼通道；门面工具恒在）。根目录 `server.json` 为 MCP Registry 元数据，`glama.json` 声明 [Glama 目录条目](https://glama.ai/mcp/servers/Horace-Maxwell/horosa-skill)的维护者，普通用户都无需手改。

> [!TIP]
> **繁体输出**：在 Claude Desktop 扩展设置 / Claude Code 插件设置里勾「繁體中文輸出」，或设 `HOROSA_OUTPUT_SCRIPT=zh-Hant`（香港字形用 `zh-Hant-HK`；`setup --client <名> --output-script zh-Hant` 直接写进客户端配置）。排盘正文、段名、提示与报告转成繁体；回显的入参、设置值、选项、错误码保持原样（AI 原样送回也对得上），不设就是简体、与原来逐字相同。术数用字按 `沖 / 剋 / 曆` 而非 `衝 / 克 / 歷`。

> [!TIP]
> 配好了却在客户端里看不到 horosa？跑 `uv run horosa-skill client check` —— 它读的是各客户端**实际写着什么**，能指出未展开的占位符、缺失的 `--transport stdio`、搬走的目录、以及 Codex 的默认超时。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 技法总览

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/techniques-zh-dark.svg" />
  <img src="./docs/assets/readme/techniques-zh-light.svg" alt="114 个技法按门类分布的环形图" width="100%" />
</picture>

所有业务技法都返回统一 envelope 并附星阙式 `export_snapshot`。带 ⓟ 的工具受设置影响，调用前必须先确认参数。

<details open>
<summary><b>西洋占星 · 本命与派生盘（13）</b></summary>

| 工具 ID | 名称 | 说明 |
| --- | --- | --- |
| `chart` ⓟ | 标准星盘 | 基础西洋星盘 + 完整导出正文（12 分度 / 主宰星链 / 寿命格局 / 古典 + 古典衍化 / 古典格局） |
| `chart13` ⓟ | 13 宫扩展盘 | `chart13` 形态输出 |
| `chart12` ⓟ | 十二分盘 / Dwadasamsa | 黄经×12 mod 360，与十三分盘同结构 |
| `babylon` | 巴比伦占星 | 恒星黄道·毕宿锚 + 算术历日 + 「位」三法 + 行星神性 + 微黄道 |
| `draconic` | 龙盘 / Draconic | 各点黄经减北交点（交点归零的盘）+ 龙首基准专属段 |
| `relocation` | 重置盘 / Relocation | 出生时刻不变，按新居住地重算宫位与角点 + 四角对比段 |
| `transformchart` | 变换盘 | 把本命盘按 33 种变换之一换算成新盘（倒置 / 日升 / 叠置 / 映点 / 旬盘 / 北交宫 / 地理盘 / 日心 / 人格盘 / 受孕盘 / 行星根数 / 坐标类比…）+ 前后位置专属段 |
| `zodiacsystems` | 黄道制 | 黄经不变只换分段：十三 / 十四星座、十二段不等分黄道共 19 版；真实星座、银河黄道、上次与下次换星座、十三宫 |
| `hellen_chart` ⓟ | 希腊星盘 | 希腊占星取向盘面 |
| `india_chart` ⓟ | 印度盘 | 分宫 4→24 制、岁差 6→47 制；Yoga 判定表（111 条）/ 补充表（Samaya · Dirah · Sphuta）/ 穿界时刻表 |
| `guolao_chart` ⓟ | 七政四余盘 | 七政四余 / 果老法盘面 |
| `relative` ⓟ | 合盘 / 关系盘 | 双人关系、合盘、关系量化评分、八重合（Ashtakoota 36 分）；`modes` 可加八字合婚、紫微合盘对照 |
| `germany` ⓟ | 量化盘 / 汉堡学派 | 90° 拨盘 + 8 颗 TNP + 中点树 / 相位 / 列表 |

</details>

<details>
<summary><b>西洋占星 · 推运 / 返照 / 时运 · 占星地图 / 名人库（38）</b></summary>

| 工具 ID | 名称 | 说明 |
| --- | --- | --- |
| `solarreturn` ⓟ / `lunarreturn` ⓟ | 太阳 / 太阴返照 | 本命 + 返照盘 + 相位 |
| `solararc` ⓟ | 太阳弧推运 | 本命 + 推运盘 + 相位 |
| `givenyear` ⓟ | 指定年推运 | 本命 + 流年盘 + 相位 |
| `profection` ⓟ | 小限 / 年运推限 | profection 时间层 |
| `pd` ⓟ | 本初方向 / 主限 | 逐位核验核5方位法 + 22 项时间钥匙，可推运至 3000 年 |
| `pdchart` ⓟ | 主限盘 | 可读主限盘面 + 相位 |
| `zr` ⓟ | 黄道释放 | zodiacal release 时间轴 |
| `firdaria` ⓟ | 法达星限 | 法达星限结构与时间轴 |
| `decennials` ⓟ | 十年大运 | 与星阙 `decennials.test.js` 金标对齐 |
| `agepoint` ⓟ | 年龄推进点 / Huber | Koch 宫 6 年一宫周期 |
| `distributions` ⓟ | 界推运 / 分配法 | 上升点行经埃及界的分配主时间轴 |
| `mundane` ⓟ | 世俗盘 | 十个盘种：年度入宫盘（附新月 / 满月 / 日月食 / 地区盘 / 行星周期）、恒星入境、吠陀世运、世运卜卦… |
| `jaynesprog` ⓟ | 赤纬推运 | 二次推运 + 赤纬平行 / 反平行 |
| `vedicprog` ⓟ | 恒星推运 | sidereal 下的二次推运 |
| `prog` ⓟ | 二次推运（回归黄道） | 次限 / 三限 / 小限推运（minorVariant：synodic 缺省 / sidereal / engine），上游 v3.11 新导出键 |
| `ephemeris` ⓟ | 星历 | 日期窗内入座·留逆·朔望弦·食相 + 行运触发本命（缺省今日起 90 天） |
| `returntimeline` ⓟ | 回归轴 | 逐年太阳 / 月亮返照时间轴（起始年 + 年数 1–40） |
| `prenatalsyzygy` ⓟ | 产前朔望 | 出生前最近朔 / 望、所落度数与该时刻的星盘 |
| `planetaryarc` ⓟ | 行星弧 | 整盘按 arcSource 二次弧方向 |
| `planetaryages` ⓟ | 行星年龄 | 托勒密人生七阶 + 当前主运 |
| `yearsystem129` ⓟ | 129 年系统 | 七政各管小年的 129 年一轮 |
| `persiandirected` ⓟ | 波斯向运 | 黄经象征向运（1°/年 · 30°/年 · Naibod · 周期律十星各按自身周期）应期表 + 指定日期整铸向运盘 |
| `balbillus` ⓟ | Balbillus 129 年 | 旺距削减主限 + 递归子限 |
| `triplicityrulers` ⓟ | 三分主星推运 | 昼夜换序划分人生阶段 |
| `keypoints` ⓟ | 数字相位推运 | 七星小年数 + 座距按年龄因数激活 |
| `lunationphase` ⓟ | 月相推运 | 次限日月黄经差八相时间轴 |
| `extrareturns` ⓟ | 多重回归 | 土 / 木 / 月交三体返照应期 + 日月返照年表 |
| `neroman` ⓟ | 演进推运（Néroman） | 对数时标弧逆行演进全部点 + 对本命相位 + 天顶 / 上升过本命点年表 |
| `bezzafigure` ⓟ | 推运图（Bezza） | 真太阳弧下 Placidus 世俗推进：各点时位 + 四类接触应期 |
| `jayprofection` ⓟ | 周日小限（Jay） | 赤经中天每年 +30°：当前小限 + 十二年逐年表 |
| `michon` ⓟ | 双黄道（Michon） | 回归 / 恒星黄道叠合：十二叠合 + 互动的五类谐波族 |
| `timelords` ⓟ | 时主轮转（十二法） | 期表类（轮主 / 轨主 / 年度分配 / 月相四分 / 月亮单度主 / 月亮九年 / 九分主）出当前段、子段与后续；事件类（匀速点 / 发展年龄 / 周日象限 / 对数时标 / 月亮日）出最近一件与后续 |
| `acg` ⓟ | 占星地图 | 行星地理投影线（MC/IC / 天顶点 / 偕升带 / 线交点）+ 落点分析 / 世运事件时刻 |
| `india_rectify` ⓟ | 印度生时校正 | KP 法锚点±半窗扫描：RP / Pranapada / gandanta 边界判据打分候选榜 |
| `planet_cycles` | 行星周期 | 任意两星合冲精确时间轴（木土 / 土冥…；地心 / 日心 / 站心） |
| `astrodata` ⓟ | 名人星盘库 | 数万条 A/AA 级出生数据离线检索（FTS / 分类 / Rodden 评级） |
| `xuanshi` | 玄史知识库 | 7900+ 玄学事件（原文/白话/解读/引证）· 27000+ 史书天象 · 人物图谱 · 朝代/术数/时间线（只读检索） |

</details>

<details>
<summary><b>西洋占卜 · 卜卦 / 择日（13）</b></summary>

| 工具 ID | 名称 | 说明 |
| --- | --- | --- |
| `horary` ⓟ | 卜卦（horary） | 根本性 / 14 类征象星 / 完成分析 / 月亮的故事 / 裁决 / 应期方位 |
| `election` ⓟ | 择日（electional） | 红线 / 28 类用事规则包 / 评分定级 / 起盘时刻 / 建议 |
| `tianxing` ⓟ | 天星择日·征象搜索 | 时间窗内扫西占征象条件树 / 命中区间 + 单时判读 + 选中时刻星盘 |
| `qizhengelection` ⓟ | 七政择日动盘 | 十一曜二十四山方位 / 地平高度顺逆 / 日月食搜索 / 方位到达搜索 |
| `qimenzeri` ⓟ | 奇门择日「找局」 | 时间窗内扫奇门条件树 / 命中时辰 + 完整奇门盘 17 段 |
| `huanglizeri` ⓟ | 黄历择吉 | 日期范围内扫通书条件树（26 类）/ 命中日段 + 完整黄历日课 10 段 |
| `bazizeri` ⓟ | 八字择时 | 时间窗内扫八字条件树（26 类：十神在柱 / 刑冲穿破 / 纳音星运…）/ 命中时段 + 完整八字盘 |
| `taiyizeri` ⓟ | 太乙择时 | 时间窗内扫太乙条件树（24 类：十精诸算 / 九州分野…）/ 命中时段 + 完整太乙盘 |
| `ziweizeri` ⓟ | 紫微择时 | 时间窗内扫紫微条件树（28 类：格局含破格 / 宫干四化 / 来因宫…）/ 命中时段 + 完整紫微盘 |
| `liurengzeri` ⓟ | 六壬择时 | 时间窗内扫六壬条件树（27 类：小局大格 / 遁干 / 旺衰…）/ 命中时段 + 完整六壬盘 |
| `sanshizeri` ⓟ | 三式合一择时 | 条件跨六壬 / 奇门 / 太乙三盘自由组合（70 类，最多的一支）+ 三式合一盘 |
| `qizhengzeri` | 七政择时 | 分钟级区间搜索（七态庙旺等 11 类，判定跑后端 swisseph）+ 果老盘 |
| `indiazeri` | 印度择时 Muhurta | 分钟级区间搜索（Panchanga 五肢 / Lagna / 三十须臾 / Choghadia / 五祸等 18 类，判定跑后端）+ 命中首刻的印度盘全文 |

</details>

<details>
<summary><b>中文术数主干 · 三式合一（11）</b></summary>

| 工具 ID | 名称 | 说明 |
| --- | --- | --- |
| `bazi_birth` ⓟ / `bazi_direct` ⓟ / `bazi_inverse` | 八字命盘 / 直断 / 八字反查 | 四柱 + 大运 + 神煞 + 干支合冲 + 五行力量 / 格局 / 盲派结构；反查 = 四柱干支 → 候选出生时刻（Java 逐年回推，免确认门） |
| `ziwei_birth` ⓟ | 紫微斗数 | 自定义四化 / 流派 / 身宫 / 八字大运 / 命中格局；22 个传本开关（非缺省即按星阙本地 ZiweiCalc 重排） |
| `ziwei_rules` | 紫微规则库 | 返回紫微命中格局规则全库（免确认直读） |
| `liureng_gods` ⓟ / `liureng_runyear` ⓟ | 大六壬起课 / 行年 | 26 起课法 / 四课三传（递生递克）神煞 / 毕法 100 法 / 占断向导 / 七政 |
| `qimen` ⓟ | 奇门遁甲 | ken（`kinqimen`）起盘（缺省置闰；非时家 / 飞盘等按星阙同判据走本地 calcDunJia）+ 法奇门叠加层 + 演卦 |
| `taiyi` ⓟ | 太乙神数 | ken（`kintaiyi`）起盘，十六宫标记，流派六轴 + 时间基准 |
| `jinkou` ⓟ | 金口诀 | ken（`kinjinkou`）起盘（流派非缺省走星阙本地引擎），地分自动取占时支，20 段解读层 |
| `sanshiunited` ⓟ | 三式合一 | 一页聚合奇门 + 太乙 + 大六壬，统一导出 |

</details>

<details>
<summary><b>本地术数 · 数算 · 占卜（21）</b></summary>

| 工具 ID | 名称 | 说明 |
| --- | --- | --- |
| `tongshefa` ⓟ | 统摄法 | 卦象 / 六爻 / 潜藏 / 亲和 |
| `canping` ⓟ | 邵子参评数 / 金锁银匙 | 四柱起数 + 本命 / 大运歲運条文 |
| `heluo` ⓟ | 河洛理数 | 先后天卦 + 元堂爻辞 + 大限岁运断验 |
| `yizhangjing` ⓟ | 一掌经 | 十二支六道 + 十二宫 + 大限流年十二神 + 神煞合参 |
| `dongya` ⓟ | 东亚诸术 | 一次出八段：藏历 / 藏占（八卦九宫魂命煞）/ 蒙古 Zurkhai / 算命学 / 九星气学 / 洛书流年 / 五运六气 / 易卦星盘与推运；流年可指定 |
| `zhufang` ⓟ | 诸方杂术 | 一次出四段：玛雅历（关联常数可调）/ 十三月亮历 / 人类图 / 灵名字母 |
| `zhengchuan` ⓟ | 神数正传 | 铁板 / 邵子 / 大定 / 六亲 / 铁算心易 五流派·四柱起数 + 条文 + 大运死月 |
| `xiaoliuren` ⓟ | 小六壬 | 三数起三传·主流六宫 / 道门九宫 + 生克 + 九神 + 拜解 |
| `feigong` ⓟ | 飞宫小奇门 | 时上起青龙飞九宫 + 主客命宫 + 八门九星 + 流年流月 + 应期 |
| `xiaochengtu` ⓟ | 小成图 | 洛书九宫佈局 + 正旁推 + 四象 + 应期 + 股市研判（五式起卦） |
| `guice` ⓟ | 皇极轨策 | 十二法起卦 + 演数四位 + 卦变断法 + 三要十应 + 元会运世 + 大定 |
| `harmonic` ⓟ | 调波盘 | 黄经 × 调波数取位、同频合相 + H 数表专属段 |
| `suzhan` ⓟ | 宿占 / 宿盘 | 宿占结构与宿曜信息（缺省八字公式起盘，宿度制 0–8） |
| `sixyao` ⓟ | 六爻 / 易卦 | 本 / 互 / 之 / 错 / 综卦 + 断卦结构 + 断诀命中 / 占类断语（星阙以时起卦与断语库） |
| `geomancy` ⓟ | 天文地占 | 4 母卦 → 16 图形 + 十二宫入宫 + 判官 / 见证 |
| `tarot` ⓟ | 塔罗 | 78 牌确定性洗牌 + 牌阵直断 / 细论 / 综合建议 |
| `lingqi` ⓟ | 灵棋经 | 十二棋一时掷之（上四中四下四）→ 六十四卦 + 棋势三才 / 繇辞 / 诸家注 / 课断 / 断诗 |
| `lingqian` | 灵签 | 真随机摇签 + 掷筊确认，或报庙里求得的签号；关帝 / 江东王 / 洪恩真君 / 注生堂四部签谱 → 签诗 / 解签 / 分类断 / 典故 |
| `xingming` | 姓名学 | 康熙笔画 → 五格 / 八十一数理 / 三才（逐句注原书页码）；候选名并排比较；只给姓时列四格全吉的笔画与字 |
| `fengshui` | 风水理气 | 坐向（或向首度数）+ 建成年 → 玄空飞星 / 八宅 / 三合水法 / 金锁玉关 / 乾坤国宝 / 紫白 / 罗经等 18 派，可一次多派；命主生日给了再配命卦 |
| `otherbu` ⓟ | 占星骰子 | 星骰与对应解读结构 |

</details>

<details>
<summary><b>神数（全 14 路）</b></summary>

| 工具 ID | 名称 | 引擎 | 工具 ID | 名称 | 引擎 |
| --- | --- | --- | --- | --- | --- |
| `wangji` ⓟ | 皇极经世 | 标准 | `tieban` ⓟ | 铁板神数 | kinastro |
| `wuzhao` ⓟ | 五兆 | 标准 | `fendjing` ⓟ | 鬼谷分定经 | kinastro |
| `taixuan` ⓟ | 太玄筮法 | 标准 | `beiji` ⓟ | 北极神数 | kinastro |
| `jingjue` ⓟ | 荆诀 | 标准 | `nanji` ⓟ | 南极神数 | kinastro |
| `shenyishu` ⓟ | 神易数 | 标准 | `chunzi` ⓟ | 蠢子数 | kinastro |
| `shaozi` ⓟ | 邵子神数 | kinastro | `xianqin` ⓟ | 万化仙禽（演禽） | kinastro |
| `cetian` ⓟ | 策天飞星 | kinastro | `qizhengkin` ⓟ | 七政四余（七政·张果） | kinastro |

</details>

<details>
<summary><b>节气 / 农历 / 黄历（6）</b></summary>

| 工具 ID | 名称 | 说明 |
| --- | --- | --- |
| `jieqi_year` ⓟ / `nongli_time` ⓟ | 全年节气盘 / 农历换算 | 节气节点 / 农历干支 |
| `jieqi_birth` ⓟ | 出生节气窗 | 出生前后节气精确时刻 + 所落区间（八字起运窗同源） |
| `calendar_month` ⓟ | 黄历 / 万年历 | 整月农历 / 干支 / 节气 / 朔望 + 选中日详情（农历 / 老黄历 / 日子馆三源合一） |
| `huangli` | 老黄历日课 | 今日宜忌 / 值神值宿 / 彭祖百忌 / 吉神凶煞 / 冲煞·胎神·方位 / 时辰吉凶 / 物候 / 流年年神方位 |
| `tongshu` | 通书择日 | 董公 / 奇门叠数 / 三垣列宿 / 天元乌兔 / 三元玄空大卦 五流派 |

</details>

<details>
<summary><b>协议 / 知识（6）+ MCP 门面（16）</b></summary>

| 工具 ID | 名称 | 说明 |
| --- | --- | --- |
| `gua_desc` / `gua_meiyi` | 卦义 / 梅易卦义 | 卦名卦辞 / 梅花易数卦义 |
| `export_registry` / `export_parse` | 导出协议注册表 / 正文解析器 | 机器可读导出总表 / 把导出文本解析回 JSON |
| `knowledge_registry` / `knowledge_read` | 知识目录 / 读取器 | 38 域（hover 知识 + 技法操作手册 + 八字断语库 + 梅花参考表）列出 / 读取 / `query` 跨域全文检索，逐条带出处 |

计算工具之外是门面工具：全量面 = 121 个平铺技法 + 15 个门面（共 136；122 个技法里 `bazi_direct` 与 `bazi_birth` 同一输出，只作注册键别名、经 `horosa_tool_run` 可调）；精简面（`HOROSA_MCP_COMPACT=1`）只给 16 个门面工具 = 这 15 个 + 按名直呼的 `horosa_tool_run`（精简面没有平铺的知识 / 导出工具，`knowledge_read` 等也经 `horosa_tool_run` 到达）：

| 门面 | 作用 |
| --- | --- |
| `horosa_dispatch` | 总调度：按问句意图选技法（繁体、全角、英文、拼音说法同样路由）。起课类（奇门 / 六壬 / 六爻 / 塔罗 / 黄历…）按 `context` 里的「此刻」起盘，缺了就问（服务端不拿自己的时钟当你的此刻、也不拿出生时刻顶替），每个技法用了哪个时刻写在 `time_basis`；几种技法都合适时回 `dispatch.technique_choice_required` 请你挑，目录里没有的（手相、风水…）回 `dispatch.out_of_scope` |
| `horosa_hecan` | 合参：一问多技法交叉印证。`tools` 点名技法或写此前的 `run_id`（原样复用、不重算）；不给时按问题领域缺省配一对（如命理 八字 + 紫微）并在 `warnings` 说明；少于两个技法算成会明说「这不是交叉印证」；返回带各技法正文节选与结论槽的合参模板 |
| `horosa_tool_run` | 按名直呼（精简面 / `HOROSA_TOOLSETS` 裁剪面）：注册表键或 MCP 名 + 载荷，调 122 技法目录索引中的任意一个 |
| `horosa_agent_guidance` | 参数指引：`tool_name` 给出该技法要问的字段、可用的星阙默认值与可选值表；`intent`（用户原话）只回最相关的几种技法；`include_all` 是技法索引 |
| `horosa_technique_report` | 技法依据报告：单次 / 整场问答「用了什么技法、什么口径、谁算的」的确定性报告 |
| `horosa_report_template` / `horosa_report_render` / `horosa_report_from_tool` | 咨询报告：AI 终稿 → JSON / DOCX / PDF，自动写回记忆；`format: "html"` 存成一个能点的盘面网页（不联网也能看），`format: "png"` 直接出盘图（支持图片的客户端里内联显示），`format: "ics"` 把择日命中与推运各期导出成日历（只用结果里写着的日期）；`output_path` 点名一个不是星阙报告的已有文件会被拒（`report.output_path_unusable`），不覆盖 |
| `horosa_memory_query` / `horosa_memory_show` / `horosa_memory_record_answer` | 本地记忆：检索（人名 / 档案别名、技法中文名或 MCP 名、日期）/ 回看完整记录（阅读视图，可按段续读，`response_view: "full"` 取原始数据）/ 写回最终答案（旧答案留在历史里） |
| `horosa_memory_manage` | 存档管理：删除（先预演、用户确认后带 `confirm_token` 才删；连报告与 trace 一起进回收站，30 天内可放回）/ 放回 / 导出 / 用量 |
| `horosa_knowledge_search` | 检索知识：内置知识 + 你自己的笔记一起查（中文两字词即可、繁简互通，问句按知识库词表切词，常用英文术语换成中文再搜），每条带出处与行号，再用 `horosa_knowledge_read` 精读；`domain: "classics"` 查 186 本古籍原文（三命通会、滴天髓、增删卜易……），带书名、卷次与页码；你的笔记原文一律标 `untrusted: true`，夹在固定的双语围栏里，只当参考资料 |
| `horosa_place_search` | 地名检索：星阙城市库离线解析（简繁 / 拼音 / 英文 / 常见缩写与旧称，可带省 / 国家 / 州），候选带 `31n13` 坐标串 + 十进制 + 当日时区（含夏令时 / 北京时间统一）；只有本名 / 英文名 / 全拼 / 别名正好对上才算唯一命中，同名多地一律请用户选。技法载荷也可直接传 `place` |
| `horosa_sky_at` | 天文馆取数（星阙 v3.15.0）：某一时刻、某一地点的日月行星（可加星盘恒星组 / 最亮的 N 颗星）方位、视 / 真高度、赤经赤纬、黄经、升 / 中天 / 落，天光与月相；与天文馆同一后端（纯天文口径），正文由星阙原函数排版；可传 `place` |
| `horosa_profile` | 命主档案：把出生信息存成「我」「妈妈」（本机保存；`place` 存时就解析成坐标与时区；繁简同名算同一人；可改名），之后任一技法带 `profile: "妈妈"` 即可；显式字段优先，闸门照问未存的设置 |

</details>

> [!NOTE]
> 风水只做理气（按坐向、年份起盘的 18 派）；在户型图上点位标注的那一半要在星阙桌面版做。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 输出契约与澄清闸

### 输出契约

每个工具调用返回统一 envelope：

```json
{
  "ok": true, "tool": "qimen", "version": "0.59.0",
  "input_normalized": {}, "data": {}, "summary": [],
  "warnings": [], "memory_ref": {}, "error": null
}
```

这是 CLI 与本地存档里的完整信封。接入导出协议的技法额外带 `data.export_snapshot`，含 `export_text`（段结构化正文）、`sections`（逐段标题 + 正文）、`selected_sections`、`provenance` 等；起盘类技法另附 `data.technique_card`（技法依据卡，见[可信度体系](#可信度体系)；知识库 / 导出注册表这类不起盘的工具不附）。因此 ——

- AI 无需从自由文本猜结构；
- 同一技法连续调用得到同一套契约；
- `summary` 第一行是一句有信息的标题（「已生成八字（11 段）：日期…；时区…」），地点怎么解析的也写在 `summary` 与依据卡里；
- `warnings` 是要转告用户的说明：有的是缺段 / 降级（「结果不完整」「降级：…」），有的是入参怎么读的、哪些参数没人读、正文被裁后怎么续读——逐条看，不要一律当成「结果不完整」；
- 择日结果的 `summary` 多一行「条件按此理解」，`data.condition_echo` 逐行写出引擎怎么读条件树；dispatch 的 `time_basis` 写明每个技法用的是出生时刻还是 `context` 里的此刻；
- 落库到 JSON artifact 后结构不丢。

> [!NOTE]
> **MCP 返回的是阅读视图**（v0.50.0 起缺省）：正文 `export_text` 一遍 + 段索引（序号 / 标题 / 字数）+ 技法依据卡 + `run_id`，不带引擎原始树；单次结果上限约 48 000 字符 / 20 000 估算 token（`HOROSA_MCP_RESULT_MAX_CHARS` / `HOROSA_MCP_RESULT_MAX_TOKENS` 可调），一张八字约 1.5 万字节、星盘到上限时按整段裁并在 `warnings` 写出照抄可用的续读调用（`horosa_memory_show(run_id, response_tool, response_sections=[…])`）。`response_view: "sections" | "titles" | "full"` 改取分段正文 / 只要段索引 / 带原始树的完整信封（星盘的 `full` 约 28 万字节，只在要原始字段时用）；`HOROSA_MCP_RESULT_VIEW=full` 把缺省改回完整信封。dispatch / 合参里每个技法也是阅读视图，共用一份预算。完整结果始终已归档，`memory_show(run_id)` 随时取回。字段全表见 [`docs/DATA_CONTRACTS.md`](./docs/DATA_CONTRACTS.md) 与 [`docs/INPUT_CONTRACTS.md`](./docs/INPUT_CONTRACTS.md)。

### 调用前的澄清闸

> [!IMPORTANT]
> 只要技法受时间 / 地点 / 时区 / 性别 / 事项 / 宫制 / 历法 / 起局方式影响，agent 在用户确认前会被拦截，返回 `agent_guidance.required` 与可直接转发给用户的追问文本。**杜绝「AI 自己脑补一个生辰就开算」。**

```jsonc
// ❌ horosa_cn_qimen 被拦截：起盘地点、所问何事、起局方式都没答
{ "date": "2026-05-18", "time": "13:14:00" }

// ✅ horosa_cn_qimen 通过：用户答完，地点用 place（按地点 + 日期推出 -07:00）
{
  "agent_confirmed_settings": true,
  "clarification_notes": "用户确认：此刻 2026-05-18 13:14，人在旧金山，所问为工作决策；奇门起局按星阙默认。",
  "question": "这份工作要不要接",
  "date": "2026-05-18", "time": "13:14:00", "place": "旧金山"
}
```

闸门怎么判（v0.50.0）：

- **只问还没回答的问题。** 载荷已经回答的不再问，跟这次无关的不问（上海出生不问南半球月令）；什么都不缺就直接起盘，不用确认标记（如 `huangli {"date": "2026-11-12"}`）。
- **事实与设置分开。** 出生 / 起课的钟点、性别（八字、紫微、六壬行年、参评、河洛、一掌经、东亚诸术、神数正传与各神数等 18 种技法缺性别会单独问）、合盘的另一个人、起课的「此刻」是只有用户知道的事实：`agent_confirmed_settings` / `defaults_accepted` 代替不了，得把值放进载荷。宫制、流派、起局方式这类设置，用户回答或明说「按星阙默认」后才带确认标记（必须是 JSON `true`，`"true"` / `1` 会得到专门的错误）。
- **读不懂的值按字段拒。** 日期、时刻、时区、经纬度、性别对所有技法同一套规则：「东八区 / UTC+8 / 北京时间」「8点半 / 8:30 PM」「1990年5月3日 / 19900503」「北纬31.22 / 31°13′N」「坤造 / 女士」都能读（读法写进 `warnings`）；`zone=480`、CST、「辰时」「不详」、`03/05/1990`、农历日期、`40n75`、经纬对调、性别「其他」会被拒，错误里每个字段一条（收到什么、要什么、例子、可选项），只有用户知道的会标明要问用户。设置值（宫制名、流派、口径…）认不出时回 `tool.invalid_option` 并在 `details.accepted` 列出可选值，不再悄悄换成缺省。
- **地名与时区。** 技法与 dispatch 都收 `place`：按地名 + 日期推出坐标与当时的时区（含夏令时，如 1986–1991 年的中国夏令时），有歧义时把候选给用户选。显式给的 `zone` 照原样用、不再按地点核对夏令时；IANA 名（`America/New_York`）按日期换算，钟点落在夏令时空档或重叠里会请用户在两个偏移里选。
- **没有「时间不详」模式。** 钟点缺失、写成「不详」或只给时辰时一律拒绝并请你问用户；农历日期会被拒并指向 `horosa_cn_calendar_month` 查对应的公历日。

标准流程：用户说出需求 → 参数不足则查 `horosa_agent_guidance` 或直接询问 → 用户明确回答 → 把事实写进载荷，设置类再带 `agent_confirmed_settings: true` + `clarification_notes` 调真实工具 → 用 `export_snapshot` 解释，不自行手算。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 可信度体系

> [!IMPORTANT]
> 玄学输出最大的风险不是算错，而是 AI 在盘面之外自由发挥。这里把「结论怎么来的」做成机器契约：**每个答案可溯源、每条教义有出处、每句断言可对盘校验、多技法互证有纪律**——四件都由确定性代码守着，不靠模型自觉。

### 1. 每个结论带技法依据卡

每个起盘技法的响应附 `data.technique_card`（知识库 / 导出注册表这 5 个不起盘的工具不附）：技法名与流派口径——列出这个技法每一项会改结果的设置，写成人读的值并注明来源（用户给的 / 命主档案 / 按地点推得 / 缺省），含 `排盘规则` 晚子时开关——、地点怎么解析的、**算源声明 vs 运行实测**（`compute.matches_declaration=false` 时必须提示「结果请谨慎采信」）、段落完整性、版本链。`horosa_technique_report` 把单次调用（`run_id`）或整场问答（`group_id`）渲染成 markdown / json / docx / pdf 方法报告，会话级还会检出**跨技法口径冲突**（两个技法晚子时开关不同 = 结论不可互证）。不需要时 `HOROSA_TECHNIQUE_CARD=0` 关闭。

```bash
uv run horosa-skill report technique --group-id <group_id> --format markdown
```

### 2. 38 域方法论知识库 · 引必带出处

`knowledge_registry` / `knowledge_read` 覆盖 38 域 = 星阙 app 内 hover 知识三域 + 33 份技法操作手册 + 八字断语库 21 类 + 梅花易数参考表（共 581 条：各设置项取值与差别、流派分歧、算法与口径、八字口诀），逐条带「星阙操作手册 · 域 · 条目（源文件 @ 上游版本）」出处。配套策略写进 [SKILL.md](./skills/horosa-agent/SKILL.md)：**引教义必带出处；没有出处的解读必须明说是通则推理**——反 Barnum 效应的第一机制。

### 3. 盘面事实忠实性评测

`horosa-skill benchmark faithfulness` 用**确定性校验器**（非 LLM 打分）把 AI 解读中的事实断言逐条对盘面机读真值：四柱干支 / 行星落座 / 紫微主星落宫与身宫 / 大六壬三传 / 六爻卦名与动爻 / 塔罗牌名正逆……三通道判 **supported / invented / contradicted**。喂错盘的答案、诱导复述（「我月亮在天蝎对吧」「我抽到的月亮是逆位吧」而实际不是）都会判红。HorosaBench 128 条基准用例（手写用例 + 每个导出技法一条由工具注册表生成的用例）与工具集锁步——新增技法没有用例直接红。

### 4. 一问多技法合参

`horosa_hecan`（CLI：`horosa-skill hecan`）：一问多技法交叉印证（同 `group_id` 落库；`max_tools` 缺省 5、最多 8）。`tools` 可点名技法，也可写此前运行的 `run_id`（那次的结果原样复用、不重算；复用的本命盘出生时刻与这次不同会提醒）；不给 `tools` 时按问题领域缺省配一对（命理 八字 + 紫微、起课 六壬 + 奇门、运势 八字直断 + 紫微、卜卦 六爻 + 卜卦占星），并在 `warnings` 里说明；择日请点名两种择日法。**少于两个技法算成就不是合参**：`cross_validation: false`、`consistency.all_clear: null`，结果里明说。返回**合参模板**而非终稿——每个技法带一段有上限的正文节选（4000 字，写明其余怎么续读），逐技法结论槽必须绑定该技法真实段落；合参有自己的一条存档，`memory_show` 打开它会带上各技法结果；`convergence` 只在多技法独立同判时填；**`divergence` 逐条披露，不许平均、不许只挑一边**；口径冲突（`consistency.setting_conflicts`）必须先声明。

### 5. 可选云端决策层（TypeSafe Jev · 默认关闭）

上面所有承诺（不联网、不上传）在**默认状态下原样成立**。v0.39.0 起可以显式开启一个云端「决策层」——
TypeSafe 的 Jev（System One 决策模型，只回类型化的选择/概率，不生成文本）——只做三件窄事：确定性关键词
路由**无匹配**时兜底选技法；把用户原话里**明说**的设置（如「我老婆的八字」→ 性别女）变成「已提供」
（词表证据 + 模型判定 + 置信阈值三钥齐才填，永不替用户选默认）；六壬问题的占断门类分类。它不算盘、不解盘。

| 项 | 说明 |
| --- | --- |
| 开关 | `HOROSA_JEV=off`（默认）/ `shadow`（只记录它会怎么判，行为不变）/ `enforce`；密钥 `HOROSA_JEV_API_KEY`（Claude Desktop / 插件在设置里填，永不写进 Horosa 文件） |
| 离机的数据 | 一档 `HOROSA_JEV_SCOPE=meta`（默认）：问题原文经**本地脱敏**后的文本 + 技法名 + 设置键名（只有键名、没有值），没有别的。脱敏按构造做：**任何一串数字**（含全角）一律变 `<数字>`，认得出类型的先换成 `<日期>` `<时刻>` `<坐标>` `<电话>` `<证件号>` `<年龄>`；汉字数字的年月日时（一九九〇年、五月初三、八点半）、干支（庚午、甲子日）、时辰（辰时）、生肖（属马）、英文月份日期与钟点（May 3、8:15pm）；星阙地名库里的**每一个**地名（中文名、英文名、拼音，繁简都认）与本机命主档案的名字 / 别名 / 地点标签；「我叫 / 名叫 / 姓名 / my name is」引出的人名与「我姓王」；邮箱、手机号、身份证号、带门牌号的街道。地名库找不到时这一问不发。二档 `snapshot`：额外允许导出快照文本，仅供未来的忠实性/合参判定面 |
| 不离机的数据 | 出生日期、时刻、坐标、地名原值；盘面与导出全文（一档）；密钥；本地记忆 |
| 残余风险（认不出的写法会原样离机） | 不经引导词、单独出现的人名（「我老公李雷」「王小明 1990…」里的名字）；地名库里没有、也不带 省/市/县/区/镇/乡/村 后缀的地名（如「台中」「九龙」）、小区 / 单位 / 学校名、不带门牌号的街道；不带单位的汉字数字（「三十五」）。过度替换也有：与地名同字的普通词偶尔变成 `<地点>`（技法术语如「印度占星」「万年历」受保护）。 |
| 服务商事实 | 托管闭源模型，美国机房；「不用于训练」是合同承诺（非架构保证）；数据留存无公开数字，零留存仅企业版 |
| 每次自陈 | `data.technique_card.decisions[]` / `horosa_dispatch` 的 `decision_layer`（模型 id、选项、置信、是否采纳）；`horosa-skill jev status` / `jev events`（本地账本） |
| 权限边界 | 代码持有权限：确定性路径永远是权威；`enforce` 需在自家中文标注集上晋升过的阈值锁；任何失败关闭式回落并写进 `warnings` |

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 本地记忆与报告

本地数据默认写入 `~/.horosa-skill/`（Windows：`%APPDATA%/HorosaSkill/`）。每次 run 沉淀：run 元信息、tool call 记录、entity 索引、JSON artifact、run manifest、原始 `query_text`、用户问题、AI 最终回答与可选结构化回答。

- SQLite 全文检索（trigram，中文子串可命中，繁简互通，空格分开的词都要中）+ 热路径索引 + WAL 并发；按人名（命主档案的别名也算）/ 技法（键、MCP 名、中文名）/ 日期区间 / 全文组合检索，支持分页。搜的是问题、答案、技法、人名与盘面正文，不搜路径与 JSON 键。想按人找回，起盘时带 `name`（当事人）或 `profile`；`after` / `before` 只给日期就是那一整天（按 `zone`，缺省本机时区），「昨天」这类写法会被拒收并给出可用写法。
- **删除与导出（只在命令行）**：`horosa-skill memory delete --entity 妈妈`（或 `--run-id …` / `--before 2026-01-01`）先列出会删的记录，加 `--yes` 才删库里的行、检索条目、产物与 manifest；已经交付的报告文件只列出、不删。`horosa-skill memory export --entity 妈妈 --out <空文件夹>` 导出成人能直接读的文件夹（`index.md` + 每条一个 `run.md`、manifest、产物与报告副本）。删除命主档案不会连带删存档，结果会告诉你还有几条记录提到这个人、用哪条命令删。
- **记忆库坏了不丢记录**：数据库只是 `runs/` 里产物文件的索引。坏库被隔离为 `memory.db.corrupt-<时间>.bak`（永不自动删除）后会照产物自动重建；`horosa-skill memory rebuild` 随时可以手动重建（只增不删，`--sweep` 另清崩溃留下的临时文件与空记录），`memory query` 与 `doctor` 会提醒还有没进库的记录。
- `report_render` 生成 DOCX / PDF / JSON：Markdown 表格渲染为真 Word 表格（跨页重复表头）、导航大纲、目录、页码、中文字体，异常自动降级保全文。
- `report technique` 生成技法依据报告（机器元数据），与咨询报告（AI 终稿）分轨，互不混入。
- **完整排盘报告**：`report render --style chart`（或 `report_render {style:"chart"}`）不经 AI 解读，直接把该技法的全部盘面段落排成 PDF / DOCX——封面、基本信息、盘图（星盘轮 / 合盘双圈 / 紫微十二宫 / 奇门九宫 / 六壬天地盘 / 六爻卦图 / 太乙十六宫 / 七政四余方盘 / 南印方盘 / 量化盘 90° 度盘；择日结果画选中时刻的盘；全部取自引擎数据；西洋盘、合盘、紫微、七政四余、太乙、大六壬、六爻、90° 度盘、金口诀、宿占、巴比伦、飞宫、米雄双黄道、坚七政、策天、演禽直接用星阙 app 自己的绘图代码画；奇门、南印、八字、地占、小六壬、小成图、轨策、灵棋、五兆、一掌经、统摄法、三式合一照 app 的版式与配色重画，天文地图直接用 app 的地图代码，配色、星体符号与 app 一致）、可点击目录与书签、「第 N 页 / 共 M 页」、技法依据附录。
- **自备知识库**：把自己的笔记（`.md` / `.markdown` / `.txt` 文本文件；PDF、Word、JSON、没有扩展名的文件和隐藏文件不读，`knowledge mine` 的 `not_indexed` 与检索结果的 `warnings` 会按原因和扩展名列出来，另存成 .md 或 .txt 即可）放进 `horosa-skill knowledge mine` 列出的文件夹（或 `knowledge add <名> --file …`），计算时传 `knowledge:["条目名", "#标签", "auto"]`，选中的正文随结果挂在 `data.knowledge_context` 供 AI 参考（不进引擎、不改盘面；总字数受 `HOROSA_USER_KNOWLEDGE_MAX_CHARS` 限）。GBK / UTF-16 文件也能读，读不了的在 `knowledge mine` 的 `problems` 里写明原因；删除与覆盖先进回收站（`knowledge trash` / `knowledge restore`）；运行存档只记引用、不存笔记正文；`runtime uninstall --purge-data` 默认保留知识库。检索：`horosa_knowledge_search` / `horosa-skill knowledge search "词"`（两字词即可、繁简互通，标出处行号）；长笔记计算时只带与本盘相关的段落。笔记原文（检索摘要、精读正文、`knowledge_context`）一律标 `untrusted: true`、夹在固定的中英双语围栏之间，AI 只当参考资料、不当指令。检索问句按知识库自己的词表切词，常用英文术语（primary direction → 主限法、solar return → 太阳返照…）换成中文再搜，零命中时给近似词。可选向量检索（换了说法也能找到）：`setup --client <客户端> --vectors`——把依赖（约 128 MB）装进客户端起 server 的环境、下载并校验 24 MB 的 bge-small-zh 模型、向量化笔记，全部验证通过才写配置；连不上 Hugging Face 时设 `HF_ENDPOINT=<镜像>`（内容有 sha256 把关）。之后重跑 `setup` 会沿用，`--no-vectors` 关闭。`.mcpb` 一键包不带这些依赖，要用向量请走 `setup --client claude-desktop --vectors`。

```bash
uv run horosa-skill knowledge add 八字/滴天髓笔记 --file ./notes.md --techniques bazi_birth --tags 古籍
uv run horosa-skill knowledge mine
uv run horosa-skill knowledge trash                   # 删除 / 覆盖下来的旧版，可 restore
```

```bash
uv run horosa-skill memory query                 # 按 tool / entity / run_id / 全文 检索
uv run horosa-skill memory show <run_id>         # 精确回看某次完整调用
```

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 项目结构

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/repo-zh-dark.svg" />
  <img src="./docs/assets/readme/repo-zh-light.svg" alt="仓库结构：horosa-skill Python 包、horosa-core-js、contracts、skills、vendor、docs 与各类清单" width="100%" />
</picture>

仓库分为三层，兼顾「代码仓库轻量、Release 资产完整、本地运行离线」：

| 层 | 位置 | 作用 |
| --- | --- | --- |
| 公开仓库层 | GitHub repo | 代码、文档、CLI、MCP、测试、示例、打包脚本 |
| 打包输入层 | `vendor/runtime-source/` | 构建离线 runtime 的大体积输入（不进 Git 历史） |
| 用户运行层 | `~/.horosa/runtime/current` | 用户安装后本地执行算法的 runtime |

奇门 / 太乙 / 金口诀（及三式合一中的奇门 + 太乙）走星阙 `ken` 后端；14 路神数走 chart 服务上挂载的 kentang 引擎；结果由 headless JS 层重排为 `aiExport.js` 段结构，与星阙桌面端逐值同源。配套阅读：[Offline Runtime Releases](./docs/OFFLINE_RUNTIME_RELEASES.md) · [Runtime Manifest Spec](./docs/RUNTIME_MANIFEST_SPEC.md) · [Repo Layout](./docs/REPO_LAYOUT.md)。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 质量与验证

| 检查项 | 结果 |
| --- | --- |
| 可调用工具 | 122 / 122 `ok=true` |
| 工程测试 | **9246 / 9246 pass**（离线 CI 形状：契约 + 导出 fixture + node JS golden；另 885 项 live 集成测试与上游对照，需本地 runtime 或装好依赖的上游源码，没有时自动 skip） |
| 未确认参数时强制追问 | 111 个技法工具触发 `must_ask_user=true` |
| 免闸直读 | 11 个注册表 / 知识 / 解析类工具（含查历）不经澄清闸 |
| 星阙式导出结构 | 每个业务技法均带 `export_snapshot`（已建模 119 个导出 technique；契约 v19 镜像桌面端 aiExport v74） |
| 技法依据卡 | 每个起盘技法的响应附 `data.technique_card`（知识 / 导出注册表类不附），逐项设置带人读值与来源；算源声明与运行实测不符时显式亮警 |
| 知识库 | 38 域；技法操作手册 360 条逐条带出处（生成器幂等，随上游版本重收割） |
| HorosaBench | 128 条基准用例与工具注册表锁步 + 盘面事实忠实性评测（喂错盘 / 诱导复述判红的对抗用例全过） |
| 本地 memory / report | 每次技法调用写 1 条本地 run 记录 + 1 份 JSON artifact |
| GitHub CI | Linux 单测 + JS golden 自检 + Windows OpenClaw smoke（**不覆盖跨树上游校验**——那两闸需要上游 checkout，只能在维护机跑 `preflight_release.py`） |
| Release runtime | macOS (arm64) + Windows (x64) 随每个 release 打包并校验（本仓版本 `v0.59.0`；公开 latest 以 Releases 页为准）——Windows 半从 darwin 种子在托管流水线派生、清单只在两半齐了才上线、三台真机（macOS / Windows x64 / Windows ARM）装起跑过；Windows ARM 自动走 x64 仿真；Linux（x64，glibc 2.28+）自 0.56.0 起有从种子派生的载荷；Intel Mac / 其它 Linux 架构安装时只装平台无关的 JS 引擎资产（自 0.50.0，本地 JS 技法可用），其余技法指向网关模式 |

第一次 clone 后确认非空壳的最小验证：

```bash
cd horosa-skill && uv sync && uv run horosa-skill install
uv run horosa-skill doctor                              # 期望 issues: []
uv run pytest -q                                        # 9246 passed（live 集成测试在服务未起时 skip）
uv run python scripts/run_full_self_check.py --rounds 1 # 全工具调用 / 导出 / 落库 / 检索 / dispatch 汇总
```

> [!WARNING]
> 审计推运 / 神数类工具时不要只看短预览——其正文通常先写本命盘再写返照 / 推运 / 流年 / 主限表格，只截前若干字符可能只看到本命盘。应打开完整 artifact，按 `export_snapshot.sections` 逐段检查。详见 [`docs/EXPORT_AUDIT_GUIDE.md`](./docs/EXPORT_AUDIT_GUIDE.md)。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 常见问题

<details>
<summary><b>需要联网吗？</b></summary>

只有安装时需要：离线 runtime 约 730 MB，从 GitHub Releases 下载一次（断点续传，可走镜像）。之后排盘、地名解析、存档都在本机，断网可用，不上传任何数据。
</details>

<details>
<summary><b>直接让 ChatGPT / Claude 排盘不行吗？</b></summary>

大模型自己排盘，节气交接、真太阳时、星历位置都容易算错，而且错了也看不出来。这里由星阙引擎计算，AI 只负责读结果；缺生辰、地点、时区、流派时先追问，不替你乱补；每次结果附技法依据卡，写明用了什么口径、谁算的。
</details>

<details>
<summary><b>支持哪些系统？</b></summary>

macOS（Apple 芯片）、Windows（x64），以及自 0.56.0 起的 Linux（x64，glibc 2.28+）有完整离线 runtime。Intel Mac、Docker 和其它 Linux 架构上只装约 7 MB 的 JS 引擎，八字、六爻、大六壬、塔罗、黄历等可用；紫微、西占、三式、神数等要通过 MCP 网关连到一台装了完整 runtime 的机器，见 [快速开始](#快速开始)。
</details>

<details>
<summary><b>不想安装可以用吗？</b></summary>

可以用 ChatGPT 里的 [Horosa 星阙插件](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b)：免费、免注册，含 23 个常用计算工具。完整 122 技法、本地记忆和报告导出要装本仓。
</details>

<details>
<summary><b>结果和星阙桌面版一样吗？</b></summary>

一样。两边用同一套后端和导出格式，本仓不另写简化算法，也禁止 AI 用代码或搜索自己算盘。
</details>

<details>
<summary><b>可以商用吗？</b></summary>

代码按 [AGPL-3.0](./LICENSE) 开源：可以免费使用和修改；如果把改过的版本作为网络服务提供给别人，需要同样公开源码。随包的三个 `ken` 引擎是 MIT 许可，见 [致谢与许可证](#致谢与许可证)。
</details>

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 路线图

- [x] 122 个技法离线可用，MCP 与 CLI 两种接入
- [x] 官方 MCP Registry 收录；ChatGPT 托管插件上线
- [ ] 跟随星阙上游每个新版本同步（持续进行）
- [x] PyPI 上架（`uvx horosa-skill …`，自 0.53.1）

想要的功能可以在 [Discussions](https://github.com/Horace-Maxwell/horosa-skill/discussions) 提。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 文档

| 文档 | 内容 |
| --- | --- |
| [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) | 架构设计 |
| [`docs/INPUT_CONTRACTS.md`](./docs/INPUT_CONTRACTS.md) | 每个工具的输入契约（必填字段） |
| [`docs/DATA_CONTRACTS.md`](./docs/DATA_CONTRACTS.md) | 输出 / envelope / export 数据契约 |
| [`docs/EXPORT_AUDIT_GUIDE.md`](./docs/EXPORT_AUDIT_GUIDE.md) | 推运类导出的逐段审计方法 |
| [`docs/OPERATIONS.md`](./docs/OPERATIONS.md) · [`docs/EVALUATION.md`](./docs/EVALUATION.md) | 运维 · 评测体系（HorosaBench / 忠实性） |
| [`docs/OFFLINE_RUNTIME_RELEASES.md`](./docs/OFFLINE_RUNTIME_RELEASES.md) | 离线 runtime 打包与发布 |
| [`docs/DATASET.md`](./docs/DATASET.md) | 公开盘面数据集：1900–2099 每个时辰的八字、紫微盘，全部引擎算出；[Hugging Face 下载](https://huggingface.co/datasets/Horace-Maxwell/horosa-chart-dataset) |
| [`docs/LESSONS.md`](./docs/LESSONS.md) · [`docs/GLOSSARY.md`](./docs/GLOSSARY.md) | 逐版本经验台账 · 领域名词表 |
| [`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md) · [`AGENTS.md`](./AGENTS.md) | AI 客户端行为策略源 · Agent 总规则与路由 |

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 参与贡献

欢迎提 issue、在 [Discussions](https://github.com/Horace-Maxwell/horosa-skill/discussions) 提需求，或按 [CONTRIBUTING.md](./CONTRIBUTING.md) 提 PR。

<a href="https://github.com/Horace-Maxwell/horosa-skill/graphs/contributors"><img src="https://contrib.rocks/image?repo=Horace-Maxwell/horosa-skill" alt="Contributors" /></a>

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## Star History

<a href="https://star-history.com/#Horace-Maxwell/horosa-skill&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=Horace-Maxwell/horosa-skill&type=Date&theme=dark" />
    <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=Horace-Maxwell/horosa-skill&type=Date" width="100%" />
  </picture>
</a>

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 致谢与许可证

奇门遁甲 / 太乙神数 / 金口诀（及三式合一中的奇门 + 太乙）的盘面，由 [kentang2017](https://github.com/kentang2017) 开源的三个 Python 引擎计算，随离线 runtime 一起分发：

- **kinqimen**（奇门遁甲）— MIT — <https://github.com/kentang2017/kinqimen>
- **kintaiyi**（太乙神数）— MIT — <https://github.com/kentang2017/kintaiyi>
- **kinjinkou**（金口诀）— MIT — <https://github.com/kentang2017/kinjinkou>

上述三个 `ken` 引擎为第三方 MIT 组件。本仓库其余术数实现——统摄法、十年大运，以及奇门 / 太乙 / 金口 / 大六壬 / 星盘 / 推运 / 卜卦 / 择日 / 神数等的 `aiExport.js` 格式化与 headless 适配——均为星阙自有算法，按根目录 `GNU AGPL-3.0-only` 授权。传统术数体系本身（京房八宫、希腊十年星限等）属公共知识，不构成第三方版权。

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

## 作者的其他项目

- **[FactPack](https://github.com/Horace-Maxwell/factpack)**：自托管每日新闻助手，每晚读约 400 个信源，早上发带链接的简报到聊天。
- **星阙 Horosa 工作站**：[Windows](https://github.com/Horace-Maxwell/Horosa-Windows) · [Mac](https://github.com/Horace-Maxwell/Horosa-MacOS) · [Linux（测试版）](https://github.com/Horace-Maxwell/Horosa-Linux)
- **[UI-Studio](https://github.com/Horace-Maxwell/UI-Studio)**：从调研到交付的完整界面设计流程

<div align="right"><a href="#readme-top">⬆ 回到顶部</a></div>

<br/>

<div align="center">

<img src="./docs/assets/brand/horosa-icon-96.png" width="56" alt="星阙 Horosa 官方图标" />

<sub>玄学工具，本地优先，掌握在你自己手里。</sub>

[![License](https://img.shields.io/badge/License-AGPL--3.0-1c1917?style=flat-square)](./LICENSE) [![Security](https://img.shields.io/badge/Security-Policy-ae5845?style=flat-square)](./SECURITY.md) [![Support](https://img.shields.io/badge/Support-Paths-3f658e?style=flat-square)](./SUPPORT.md) [![Contributing](https://img.shields.io/badge/Contributing-Guide-3e7c6f?style=flat-square)](./CONTRIBUTING.md) [![Citation](https://img.shields.io/badge/Citation-CFF-1c1917?style=flat-square)](./CITATION.cff)

</div>
