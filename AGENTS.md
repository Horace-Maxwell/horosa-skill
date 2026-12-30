# Horosa Skill — Agent Rules

These rules are for every agent connected to this repository or its MCP server — Claude Code / Claude Desktop, Codex,
Cursor, VS Code, Zed, Gemini CLI, Devin Desktop (ex-Windsurf), Cline, OpenClaw, Open WebUI … (the current client matrix
lives in README「接入 AI 客户端」; do not re-list it here).

**本文件只记「现行真相」（current truth），按主题组织。** 逐版本教训原文在
[`docs/LESSONS.md`](./docs/LESSONS.md)（只增台账）；领域名词在 [`docs/GLOSSARY.md`](./docs/GLOSSARY.md)；
Claude Code 的薄入口是根 [`CLAUDE.md`](./CLAUDE.md)（与本文 §0 路由一致）。

目录：§0 定向路由 · §1 铁律 · §2 🔴问题记录协议 v3 · §3 AI 客户端行为（指针） · §4 计算模型 ·
§5 新增技法/re-vendor · §6 打包不变量 · §7 发布协议 · §8 本地验证与症状速查 · §9 Stability invariants ·
§10 上游镜像注记 · §11 MIT 义务 · §12 经验台账

---

## 0. 30 秒定向与路由

Horosa Skill 把星阙（Horosa）的 **122 个**术数/占星技法打包成 local-first 的 **MCP server + CLI**：
算法跑在本机离线 runtime（Java 聚合层 `:9999` + Python chart 服务 `:8899`（含 ken/kentang 引擎）+
bundled Node headless 引擎 `horosa-core-js`），每个技法输出统一 envelope + 星阙式
`export_snapshot`/`export_format`；仓库保持轻量，重 runtime 走 GitHub Releases 分发。
本仓是星阙的**下游**（sync 方向：星阙 → skill，永不反向）。

| 你要做什么 | 去哪里 |
| --- | --- |
| 作为 AI 客户端调用技法 / 出报告 / 解释结果 | [`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md)（客户端行为唯一策略源）+ 其 `references/` |
| 理解仓库结构与一次调用的完整链路 | [`docs/REPO_LAYOUT.md`](./docs/REPO_LAYOUT.md) · [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) |
| 改代码 / 新增技法 / re-vendor 引擎 | 本文 §4–§5 + [`docs/EXPORT_AUDIT_GUIDE.md`](./docs/EXPORT_AUDIT_GUIDE.md) |
| 打包 runtime / 发版 / 修发布事故 | 本文 §6–§7 + [`docs/OFFLINE_RUNTIME_RELEASES.md`](./docs/OFFLINE_RUNTIME_RELEASES.md) + [`docs/WINDOWS_RELEASE_BUILD_PROMPT.md`](./docs/WINDOWS_RELEASE_BUILD_PROMPT.md) |
| 本地验证 / 按症状排障 | 本文 §8（含症状速查表） |
| 查某条规则的历史来龙去脉 | [`docs/LESSONS.md`](./docs/LESSONS.md) |
| 查名词（ken/kentang/命盘·事盘/pin-forward…） | [`docs/GLOSSARY.md`](./docs/GLOSSARY.md) |

## 1. 铁律（六条，违者必出事故）

1. **禁手算**：任何星阙技法结果一律走 Horosa MCP/CLI 工具，禁止用 Python/JS/shell/网搜公式重造
   （手算会绕过输入归一化、真太阳时、星阙默认值、runtime 各层、导出契约与 memory——细则见 SKILL.md）。
2. **先问后调**：会改变结果的设置缺失时先问用户；运行时闸门 `agent_guidance.required` 会强制拦截（细则见 SKILL.md）。
3. **vendor/参照唯一来源 = 开源仓 Horosa-Public**（`HOROSA_SOURCE_ROOT=/Users/horacedong/Desktop/Horosa-Public`，
   sync 脚本默认根不对，必须显式传）。上游星阙工作树**只读**；skill 仓的教训**永不**写进上游树。
4. **🔴 问题记录协议 v3**（§2）：踩坑必记——台账原文 + 蒸馏规则 + CHANGELOG + 机器守卫 + **文档实时更新**（DOC_MAP / 第三方事实账本 /
   生成件），五件套同一 change 完成；文档是否跟上由 `verify_docs_sync.py` 裁定，不靠记忆。
5. **发布不信绿灯**：release-completeness guard 绿 ≠ 完整——它只巡检**已公开**的 latest，草稿期看不到（v0.38.0 起它会拒清单 URL
   钉到别的 tag 的 pin-forward）；发版期 `sync_windows_release.py --check [--tag vX --draft]` 的 `[GAP]` 才是权威（§7）。
6. **文档同步交给 CI**：`scripts/verify_docs_sync.py` 强制版本号锁步 × 工具/测试/知识计数真值 × 链接有效 × SKILL frontmatter ×
   无冲突标记 × **DOC_MAP 全覆盖 × LESSONS 蒸馏 × 镜像=生成件 × 第三方事实账本**。改文档/发版时跑它，别靠肉眼；
   每周一 `docs-currency.yml` 再把账本里超龄的事实开成 issue。

## 2. 🔴 MANDATORY：问题记录协议 v3（every session, read this）

**This is an enforced rule, not advice.** 任何 agent/维护者在本仓踩到问题、gotcha、意外行为、错误假设，或修掉一个 bug，
必须在**同一个 change** 里完成五件事，工作才算完成——no exception is too small; if it bit you, it will bite the next agent：

1. **台账落原文**：在 [`docs/LESSONS.md`](./docs/LESSONS.md)「台账正文」最上方加一条（`### vX.Y.Z / YYYY-MM-DD — 主题`），
   写清 **symptom → root cause → fix/guard**，并在文件顶部的索引表加一行。守卫 `check_lessons_distilled`：没有索引行即红。
2. **蒸馏进现行规则**：把「今后应该怎么做」写进本文对应主题章节（§4–§10），**替换**被取代的旧文本——本文不做叠层叙事
   （不留「以前 X 现在改成 Y」），历史归台账。守卫：最新三个版本的台账条目必须在本文出现其版本号。教训影响 AI **客户端**
   调用方式（payload 字段 / 闸门 / section 契约）时，同步 [`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md)
   及其 `references/`；影响 30 秒摘要时改 `horosa-skill/scripts/gen_agent_mirrors.py` 的模板并重跑（四份薄镜像是**生成件**，
   守卫 `check_agent_mirrors_generated`：手改镜像即红）。两文档永不互相矛盾。
3. **CHANGELOG**：任何代码/行为/构建/CI 变化在 `CHANGELOG.md` `[Unreleased]` 加条目（本地 gitignored 文件，随发布转正）。
4. **机器守卫**：凡脚本或 CI 能断言的，加代码级 guard（`verify_*` 检查 / CI step / schema 约束 / `require_path`），并先用
   负向对照证明它能抓——对可断言的问题，只写文档**不算完成**。
5. **文档实时更新**（v0.40.0 起制度化，账本见 [`docs/DOC_MAP.md`](./docs/DOC_MAP.md)）：
   - 新增 / 删除任何指导性文档 → DOC_MAP 加/删行（用途 · 更新触发 · 守卫）。守卫 `check_doc_map`。
   - 改了任何**第三方事实**（客户端配置路径 / 超时 / 预算 / SDK API / CI 运行时 / 平台镜像）→ 更新
     `horosa-skill/contracts/third_party_facts.json` 对应条目的 `fact` 与 `verified_on`，并同步 `affects` 里列出的代码与文档。
     守卫 `check_third_party_facts`：来源必须是 https、日期合法、路径存在、每个必需主题有条目；超过 `max_age_days`（120 天）
     的条目在 CI 是 `::warning`，每周一 `.github/workflows/docs-currency.yml` 以 `--strict-staleness` 跑一遍并开 / 刷新 issue。
     **复核 = 重读 source_url，事实没变也要更新日期**——「上次核对是什么时候」本身就是事实。
     对**真台账**的断言一律拿真实日期判（`dt.date.today()`，与 CLI 同）：测试把「今天」冻结在写测试那天，任何一次复核（`verified_on` 往后挪）都会被判「in the future」（v0.40.0 加第一条新事实时撞上）；固定日期只给合成样本用。
   - 数字（版本 / 工具 / 测试 / 知识 / 镜像份数）永远只写一次真值来源，其余由 `verify_docs_sync.py` 锁定：改数字先改真值。
     版本号用 `horosa-skill/scripts/bump_version.py <new>`（站点一处清单 `SITES`）；工具数用 `bump_version.py --tool-counts`，它只改判官（`verify_docs_sync.COUNT_DOCS`）读得到的形状。
   - 会话交接：多会话 / 多模型接力的工作，用 [`docs/templates/HANDOFF_TEMPLATE.md`](./docs/templates/HANDOFF_TEMPLATE.md)
     生成 `HANDOFF-<主题>.local.md`（gitignored），会话开始先读、结束前更新；本机 memory 的索引行同步。
   - 并行批次（多个 worktree 各改一块）**各自全绿不等于合起来全绿**：合并后必须在集成分支上重跑全量门禁，交叉处按「同一事实只有一份」收口——
     同一判断（如哪些技法缺性别就拒）、同一错误码、同一错误详情键（可选值一律 `accepted`）、闸门与执行看同一份归一化载荷；量预算的守卫按线上真发的形状量。
     v0.50.0-dev 九批合并时撞出七处（台账 2026-11-12「并行九批合并的衔接坑」）。

**Self-audit gate（每次发布 + 每次 "check for bugs"）**：重读本文各主题章节，确认每条仍成立、本轮所学已按五件套落盘；
跑 `scripts/verify_docs_sync.py`（含四把文档制度守卫）。未记录的复发问题按回归对待。
**Compaction gate（每次发布）**：本文任何章节若出现矛盾或被取代文本，当场归并；任何 `##` 章节超过 ~120 行必须按主题分 `###` 子标题，
叙事移去台账，只留规则（§9 已按六个主题分节）。
（v1 协议只增不减，曾把本文喂到 900+ 行；v2 用这道门保持可读；v3 把「文档是否跟上」从记忆变成守卫。）
**Scope rule**：所有教训只进本仓（`AGENTS.md` / `docs/LESSONS.md` / `SKILL.md`）；**never** 写进上游星阙树。

## 3. AI 客户端行为（属主 = SKILL.md，本节只留一行版）

客户端行为规则的**唯一策略源**是 [`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md)
（分册：`references/{techniques,payloads,late-zi,predictive,chinese-methods,reports,troubleshooting}.md`）。速查：

- 禁手算 / 禁 `Exec` / 禁网搜公式；只从返回的 `export_snapshot.export_text` + `export_format.sections` +
  `summary` 解释，缺什么就说本地未返回该段，不发明依赖。
- 结果敏感设置缺失 → 先问（给具体选项）；用户说「当前时间」可直接取本地时间；只有用户明说
  「默认 / 按星阙 / 快速起盘 / 你来决定」才可用默认并声明用了默认。
- 闸门协议：被 `agent_guidance.required` 或 `*.invalid_payload` + `details.agent_recovery`（`must_ask_user: true`）拦下 →
  用 `agent_recovery.prompt_to_user` 问用户；答后带 `agent_confirmed_settings: true`（接受默认则
  `defaults_accepted: true`）+ `clarification_notes`；**绝不自己置 true 蒙混**，不换工具绕行。记忆 / 报告门面的缺参是
  调用方自己的字段（`run_id` / `ai_answer` / `format`），recovery 回 `must_ask_user: false` + `fix_fields`——自己补，不问用户
  （`agent_guidance.AGENT_OWNED_OPERATIONS`）。
- 技法名两种写法都收（`chart` / `horosa_astro_chart`）：`engine/registry.resolve_tool_name` 是唯一解析点，CLI `tool run`、
  `horosa_tool_run`、`report_from_tool`、hecan `tools`、澄清闸、input contract 全走它；**闸门必须先解析再判**（闸门只拦已登记的名字，
  只在执行层认 MCP 名就等于换个写法绕过闸门）。唯一的中文名 / 同义词（`八字` / `小六壬` / `七政四余`）由
  `agent_guidance.resolve_technique` 在它外面一层认（审计 S-10：精简面原本只认键，最自然的第一调 `tool_name:"八字"` 就是 tool.unknown）：
  整词唯一命中才用、warnings 写明按哪个键跑；两个以上同名（`邵子`）不替用户挑，`tool.unknown` 的 `details.candidates` 给 ≤5 个带中文名的候选，
  `details.catalog` 是 `{域: {键: 中文名}}`。dispatch / hecan 收顶层平铺的出生信息（`DispatchInput._lift_flat_birth`）。
- **闸门逐题判定（v0.50.0）**：每个问题由 `agent_guidance/questions.py` 解析成「哪些键回答它（伪名展开、逐技法覆盖）+ 谓词 +
  是否事实」。未确认：只拦开着的问题，全答了就放行（`mode: nothing_to_confirm`）；确认 / 接受默认只回答**设置**，回答不了
  **事实**（结果依赖的性别、起课时刻、第二个人、目标年、卦名）——事实缺就拦并逐条点名。新问题必须有英文
  （`data/gate_questions_en.json`）且回答键是该技法字段（`tests/test_gate_questions.py`）；有几个合法取值的设置仍须确认或明确接受默认。
- **dispatch / hecan 载荷按时间角色规划（v0.50.0）**：新技法必须在 `engine/time_roles.py` 登记角色；起课类只读 `context`，
  出生数据永不顶替、服务端不拿自己的钟当用户的此刻；路由先归一（`normalize_query`）再匹配，路由表只写归一形态；没点名技法
  按意图类分流（`engine/intents.py`），缺省选中的技法必须在 warnings 披露，出生数据不参与选技法。语料
  `contracts/dispatch_intent_corpus.json` 全部必过。闸门先路由再取选中技法问题并集（`agent_guidance/dispatch_gate.py`）。
- 每个技法的 `input_contract.example_payload` 都有（`tool list` / guidance 里）：手写的预测族 9 个之外取 `testing_payloads`
  的 live 样例；样例要保持 live 可跑（section_harness 每次发布前跑全 110）。精简面的 server instructions 有独立变体
  （`_server_instructions(compact=True)`），两态都锁 ≤ 2048 字节。
- **示例即契约（v0.50.0）**：SKILL.md 与 references 里的调用示例只写在 ```call 块（一行 `<工具名> <JSON>`，`<run_id>` 占位），
  `tests/test_skill_examples.py` 离线逐条对工具面 / 广告 schema / 字段名 / 逐字段校验 / 闸门；新示例先对共享引擎真跑。SKILL.md 给最弱的客户端读：
  维护者与安装材料不进正文（进 references 或 README），长度只减不增。
- 大六壬默认 `guirengType: 2`（星占法贵人）；0/1 需用户明说或既有案例指定。
- 预测类光有本命数据不够：必须有目标 `datetime` / `dirZone` / `dirLat` / `dirLon` / PD 方法设置
  （逐工具契约表：`references/predictive.md`）。
- 禁幻觉依赖：没有当前 `doctor` / `openclaw-check` 证据，永不说「需要 MongoDB / 7897 / 星阙桌面端 / 远程库」。
- **每次给出结论后附技法尾注**：把 `data.technique_card`（技法/口径/算源/段落健康度/版本链）原样转述，
  不得改写或省略口径行；`matches_declaration: false` 必须明说。要文件调 `horosa_technique_report`
  （`run_id` 单次 / `group_id` 整场，后者另检出跨技法口径冲突）。它与咨询报告是两种文档，不混。
  **卡上的设置全表（v0.50.0）只从闸门指引表推出**（`technique_card.result_setting_specs`：`ask_if_missing` 带选项的问题 + `safe_defaults`），
  每项 `{label, value, text, source}`（source = user / profile / place / default，run_tool 标）；新问题 / 新缺省进指引表，卡自动跟上，
  `tests/test_technique_card_settings.py` 整表守。性别是否适用只认 `questions.gender_required`。知识库 / 导出域不挂卡（`CARDLESS_DOMAINS`）。
- **择日条件的含义从上游注册表生成**（v0.50.0，`data/zeri_condition_meanings.json` 是生成件：`scripts/gen_zeri_condition_meanings.py`，re-vendor 后重跑）：
  guidance `condition_types` 每类一行中英说明 + negate 规则（自带判法 + negate = 双重否定）；十个择日结果都带 `data.condition_echo` 与摘要一行
  「条件按此理解」（引擎读法，horosa-core-js `zeri_conditions`）。不手写条件说明。
- **没有 MCP 的 agent 走同一契约**（v0.38.0 B5）：SKILL.md「Shell-only agents (no MCP)」——`tool run --input/--output`
  文件（Windows PowerShell 5.1 管道会重编码）、退出码 0 = 信封已写（看 `ok`）/ 2 = 起跑前被拒（stderr JSON `code`），闸门
  `agent_guidance.required` 在 stderr；两节里每条命令由 `tests/test_skill_shell_contract.py` 对到 Click 命令树。四家客户端
  先读的薄镜像（`GEMINI.md` / `.github/copilot-instructions.md` / `.windsurf/rules/` / `.clinerules/`，各 ≤ 30 行）只许
  指针 + 闸门 + 读盘 + `setup --client`，`verify_docs_sync.check_agent_mirrors` 锁；不加 Roo（不在 Works-with 矩阵）。
- **引教义必带出处**（v0.28.0）：口径/流派/方法论先 `knowledge_read`（38 域，逐条 citation 落到
  上游组件文件），没有的按通则推理并明说无出处；多技法互证走 `horosa_hecan`——它产**模板**不产
  终稿，分歧必须披露不许平均（铁律在模板 instructions 里，不靠自觉）。**合参（v0.50.0）**：选技法只有 `engine/hecan_select.py` 一份
  （闸门与服务共用）——没点名按意图类缺省配一对（`IntentClass.hecan_pair`，披露），择日不配对；`tools` 可混写 run_id（复用存档、不重算）；
  算成少于两个 = `cross_validation: false` + `all_clear: null`，绝不把一个技法说成合参；每个技法带有上限的正文节选；合参有自己的 run
  （`hecan_result` + `child_runs`），memory_show 接上复用的子结果。

## 4. 计算模型铁律（compute model）

### 4.1 算权：ken 后端、本地路由与端点登记

**ken 是唯一算权，JS 只格式化。** `qimen` / `taiyi` / `jinkou`（及 `sanshiunited` 的奇门+太乙腿）由星阙
**ken 后端**（`kinqimen` / `kintaiyi` / `kinjinkou`，挂在 chart 服务 `:8899` 的 `/qimen/pan` ·
`/taiyi/pan` · `/jinkou/pan`）计算，与星阙桌面端逐值同源。`service/runners/sanshi.py::_run_{qimen,taiyi,jinkou}_tool`
先取 JS 脚手架前置（qimen 要 nongli+jieqi，jinkou 要 liureng），`_call_remote` 打 ken 端点，再把
`ken_response` 交给 `js_client.run(...)`；`horosa-core-js` 的 `tools/{qimen,taiyi,jinkou}.js` 用星阙的
`normalizeKinqimenData` / `normalizeBackendPan` / `normalizeKinjinkouData` 把 ken 响应叠到本地脚手架，
`build*SnapshotText` 产出 `export_snapshot` 段。JS 本地脚手架只在 `ken_response` 缺失/畸形时兜底
（graceful，非正常路径）。健康结果带 `pan.source == "kinqimen"/"kintaiyi"`、`jinkou.source == "kinjinkou"`。
**例外 = 上游同判据的本地路由（v0.40.0 起）**：上游 `isQimenLocalRoute`（非时家/转盘、飞盘/混合、报数、七组本地口径任一非缺省）
走本地 `calcDunJia`，金口诀五项流派任一非缺省走本地 `buildJinKouData`——这是上游**本来的**算法选择，不是回退：
runner 不打 ken、`data.route.local=true`、`compute_sources` 标 `local_route_calcDunJia` / `local_route_buildJinKouData`
（`technique_provenance.json` 已声明）。Python 与 JS 路由判定不一致即 `tool.qimen_route_check_failed`；ken 失败被静默回退
的老形态仍由 `_require_ken_pan` 抓（那条路径不带 local_route_* 标记）。

**⚠️ ken 端点失败也回 HTTP 200 — 只认 `source`，永不信状态码。** chart 服务的 `web{qimen,taiyi,jinkou}srv.py`
把一切异常包成 `{"ResultCode": -1/1, "Result": "<engine> ... failed"}`（字符串 `Result`）照样 200 返回；
`_call_remote` 不 raise、`_unwrap_result` 原样放行，转给 JS 后 formatter guard（`ken.selected || ken.raw`）
为假 → **静默回退本地旧引擎 = 错结果无报错**。守卫：`service/remote.py::_require_ken_pan` 在每次 ken
`_call_remote` 后断言 `ken_response.get("source") == engine`，否则 raise `tool.ken_compute_failed`。
**新增 ken-backed 技法必须同样调 `_require_ken_pan`。**
🔴 **同族第二例（v0.26.0）：`/electionscan/scan`。** 它把失败包成
`{"ResultCode": -1, "Result": {"err": …}}`，而 `HorosaPlainJsonClient` 只看**顶层** `err` → 不加守卫时
`span_too_large`/`invalid_conditions` 会**静默退化成「零命中」**：一个看起来完全合理的空结果。
守卫 = `service/remote.py::_require_electionscan_ok`。凡「200 也回失败信封」的端点，一律照此办理。
同类静默失败还有一种形状：**传错数据结构不报错、只是匹配不到**——`scanQimen` 吃的是**编译后**的条件树
（`{type:'all', conditions}`），传 UI 树（`{kind:'group', joiner, children}`）安静地产出零命中。
真机跑一遍才能发现，离线桩不会。
回归测试：
`tests/test_service.py::test_qimen_fails_loudly_when_ken_returns_failure_envelope`（连带要求 ken 端点的
测试 fake 返回带正确 `source` 的 body，见 `FakeClient`）。

**端点注册法则：任何打 chart 服务的 `_call_remote(endpoint)` 必须把 endpoint 加进
`service/endpoints.py::_PYTHON_CHART_ENDPOINTS`。** chart 服务族 = `/chart` · `/predict/*` · `/astroextra/*` ·
`/india/*` · `/germany/*` · `/jieqi/*` · `/*/pan`（ken + 14 神数）等。漏登记 → 请求落到 Java `:9999`
通路（500，或读 `_java_runtime_ready` 触发二次探针，直接打挂 `test_service_*runtime*`）。判据：进了该 set
才复用 `_chart_runtime_ready` 缓存、首调后不再探针。

### 4.2 算源普查（每个技法由谁算）与算源标注

**`lunar-javascript` 的年缓存由 `src/shared/lunarYearCache.js` 撑大（v0.47.2-dev）**：库只缓存一个 LunarYear、构造一次重算 31 个节气，而 `buildSmallDirection` 每起一盘逐年排约百年流年表；容量必须大于一次横扫（LRU 小于横扫长度命中率恒为 0，第一版 32 实测没快）。`tools/index.js` 第一行引入；太乙 / 三式择时一周 30 秒 → 4.8 秒，320 条引擎请求修前修后逐字节相同。

**工具算源普查**（决定改哪一层）：

- **ken-fed**：qimen / taiyi / jinkou（+ sanshiunited 两腿）——ken 算，JS 排版。
- **原生·非 ken 数算**：canping（邵子参评数）/ heluo（河洛理数）——在 `horosa-core-js` 进程内经 vendored
  bazi 链（`src/vendor/bazi/` → npm `lunar-javascript`）起四柱，再自行起数/起卦 + 条文查表；不打 chart 服务。
  canping / heluo / yizhangjing 的 `timeAlg` 缺省 **0**（真太阳时，经度+均时差；`1` = 钟表时）、日界缺省 1/1——v0.40.0 更正：
  星阙页面的 `fieldVal(f,'timeAlg',1)` 读的是**恒被预置为 0** 的全局字段（models/astro.js:375-377、newChartSeeds.js:43），
  字面 1 的兜底从不触发；无头路径 `record.timeAlg ?? 0`（aiAnalysisContext.js:603）与挂载齿轮缺省 0 同口径。
  找缺省要追字段的**种子**，不是 getter 的兜底值（此前据兜底值写成缺省 1，钟表时出盘多个版本）。
- **backend predict/astroextra 型**：harmonic / agepoint / distributions / jaynesprog / vedicprog /
  planetaryarc 等——Python `_call_remote` + Python snapshot builder。推运图族四法（neroman / bezzafigure / jayprofection / michon，
  v0.47.0）后端 `/astroextra/<接口>` 算、vendored 上游 `AstroDirectedFigures.snapshotText` 排版（progextra）。
- **上游无头路径是「请求型」**（builder 自己 fetch，如 `buildDirectedFigureSnapshotText`）时，请求体只能由 Python 手算——这是一份
  手抄件。让 JS 工具用 vendored 上游函数把同一份设置重算成 `request_fields` 回传，runner 与自己发出的逐键比对，不一致即报错
  （`tool.directed_request_mismatch`；v0.47.0）——值错了后端照样算出一张「合理」的盘，没有这一步漂移零信号。
- **三式合一（v0.40.0 起）**：Python 只取数（一份三式 nongli + 展示真太阳时 + `/chart` hsys 1 + 奇门/太乙 runner），
  整段快照由 vendored 上游 `buildSanShiUnitedSnapshotText`（`tools/sanshiUnited.js` 按上游 `performRecalcByNongli` 装配）产出；
  六壬层用 SanShiUnitedMain 自带三函数、占时取奇门盘时柱（随 `timeAlg`），不再另起 `/liureng/gods` 子盘。
- **复合型**：mundane（**盘种定时刻**：入宫 / 之前最近的朔望或日月食 / 恒星入境 / 地区建置 / 问事时刻，Python 求出那一刻再起 `/chart`；
  正文整份由 JS `tools/mundaneCards.js` 调上游 `buildMundaneAiSnapshotParts` 出，每个盘种必出哪些段钉在
  `tests/test_sync311_mundane_election.py::MUST_HAVE`）、
  sanshiunited、extrareturns（Python 循环逐体拉 `/astroextra/planetreturn` 拼段）。**请求型 builder 一律归
  Python——JS 层不发 HTTP。**
- **纯 headless JS**：tongshefa（无 ken 引擎）。headless 对齐：卦的五行取**京房本宫**
  （五行取京房本宫，来自 vendored 上游 `getHexElem`——`tools/tongshefa.js` 读 `model.leftElem/rightElem`，skill 不再自维护表），非上卦——32/64 卦两者不同；
  `hexElem(hex)` 用于 `left_elem`/`right_elem`/`main_relation`；aiExport 契约只有 本卦/六爻/潜藏/亲和 四段，
  星阙的 najia/六合/升降 UI 细节**故意**不进导出。
- **Python port**：`engine/decennials.py`（十年大运，星阙 `utils/decennials.js` 的移植）——JS `Math.round`
  是 half-up，Python `round` 是银行家舍入；每个 JS `Math.round` 用 `_js_round`（=`floor(x+0.5)`），L1 计数用
  `math.ceil`；动周期数学必对星阙 `decennials.test.js` 金标（`tests/test_decennials.py`）。v0.46.0 起出生时刻按上游
  `zonedBirthMomentOfChart(…, '+08:00')`（此前误作 +00:00）、时刻走 civil 轴，公元前 / 1582 前儒略历与上游逐值相同。
- **命盘日期一律经 `horosa_skill/civil_calendar.py`（v0.46.0）**：上游 v3.12.0 把日期收口到 civilCalendar / civilMoment /
  dateStrSafe（1582-10-15 前儒略历、无 0 年、公元前前导负号、1–6 位年）；Python `datetime` 只认外推格里历 1–9999 年。禁止对命盘
  日期新写 `strptime` / `fromisoformat` / `datetime + timedelta` / `[:4]` / `replace("-", "/")` / `len()==10`——公元前会被 try 吞成
  「无数据」，1500 年静默差一天；派生请求的 `ad` 随时刻本身（chartAtMoment；技法内部再调技法的展示盘也一样，见 `zeri._ad_of_date` 三处）。值对拍用上游源在 node 里跑（`tests/test_sync313_historical.py`）。
  **调用方给的目标日 / 区间日也算（v0.47.0）**：`PredictiveRunners._astroextra_date` 曾是四位年正则 + `datetime()`，公元前本命盘一给
  targetDate / 星历区间就报「不是合法日期」，区间先后又是字符串比较（`'-0400…' < '-0500…'`）——校验用 `_civil_ymd_exists`、输出
  `_format_signed_date`、比较用 `_civil_jdn`（`tests/test_sync3131_civil_dates.py`）。
- **frontend-读数型 Python 移植**：planetaryages（读 `chart.objects`+`params.birth`）/ yearsystem129
  / persiandirected 等——读已算好的 chart（yearsystem129 / agepoint / distributions v0.46.0 起改为 vendored 上游 JS 出文本：上游删了
  后端 yearsystem129.py，`/chart` 不再回 `predictives.yearsystem129`）
  对象再排版。**镜像上游文字用 `predictive_text`（上游单字名表 AstroTxtMsg + AstroMsg 回落），不用 `_astro_msg`**
  （后者是全名表，v0.40.0 前这几路因此印「太阳/子嗣点」）。persiandirected 应期日期原有的「≤1 天」偏差已消：
  根因是 moment `add(x,'days')` 把小数天四舍五入到整天，移植成 `timedelta(days=float)`；现按 `js_round` 取整天；v0.46.0 起
  日期走 `civilDateAfterDays`（公元前 / 1500 年与上游逐值相同）。

**恒星黄道/岁差标注**：`ASTRO_MSG` 不许硬编码岁差名——西占读 `chart.siderealAyanamsa`、印占读
`chart.siderealModeKey`+`ayanamsaValue`（**字段名不同**）；`chart.zodiacal` 是本地化字符串（"恒星黄道"），
不许 `== 1` 判断；nakshatras 在 `response.chart.nakshatras`，非顶层。

🔴 **`execution` 不是算源（v0.27.0）。** `ToolDefinition.execution`（`local`/`remote`）说的是「runner
在哪跑」，**不是**「谁算的」——`qimen` 是 `execution="local"` 而整盘由 ken 后端算。算源的唯一机读来源是
`contracts/technique_provenance.json`（七分类逐工具声明，本节这份普查的机读版），由
`verify_technique_provenance.py` 守：**新增技法不声明算源即红**；声明 `ken_backed` 的必须真调过
`_require_ken_pan`（反之亦然）；算盘端点必须已在 `_PYTHON_CHART_ENDPOINTS`。
**运行期实测优先于声明**：`data.technique_card` 以 `pan.source` / `jinkou.source` / `compute_sources`
为准，与声明不符时标 `matches_declaration: false`——ken 端点失败也回 200，静默回退正是这个形状。

### 4.3 知识包与上游同步守卫

**知识包（v0.28.0 起，v0.35.0 收紧）**：方法论手册域由 `scripts/gen_knowledge_packs.py` 从上游 HelpDoc 收割
（33 域/360 条，逐条带出处；幂等 = generated_at 取上游 commit 时间；**正文读上游 HEAD blob、不读工作区**，
出处与正文同源）；store 按 schema `horosa.knowledge.helpdoc.v1` 自动发现，**新增域零代码**。
**上游每一册 `*HelpDoc.js` 要么进 `HELPDOC_DOMAINS`、要么进 `EXCLUDED_HELPDOCS`（逐册写理由），
第三种状态生成器直接 FAIL**——同步新技法时把它的手册一并收进来（v0.35.0 之前六册已上架技法的手册三个版本
没收）。上游改 HelpDoc 后重跑生成器即同步；hover 三域（astro/liureng/qimen）保持专用渲染分支不动。
**修生成的东西，就修生成器**：hover 三包的 `source` 曾在 v0.38.1 A16 手改产物成相对路径，生成器照写绝对路径，
v0.40.0 重跑即复发；现在 `build_hover_knowledge_bundle.mjs` 写相对上游根的 posix 路径 + 上游提交时间（同 commit 重跑逐字节一致）。

**同步守卫三层（缺一层就会静默漂）**：① `verify_upstream_sync.py` = vendored ↔ **上游 HEAD**
（版本恒等 + 哨兵 sha256 + core-js 逐文件；无上游树时 skipped 而非绿，release 链用 `--require-upstream`）；
② `verify_export_contract_mirror.py` = skill 常量 ↔ vendored（版本 + 技法键；v0.51.1-dev 起 CI 也跑——无 vendored 树时读钉住的公开上游，
preflight / Windows 构建带 `--require-vendored` 验随包那份；以前只有 preflight 跑，审计新加的 `ziwei_rules` 到发版才红）；
③ `verify_export_section_baseline.py` = **段级欠账棘轮**，基线在 `contracts/export_section_debt.json`
（受 git 跟踪，新增欠账 fail、还清也 fail 提示 `--update-baseline`）。
**`MIRRORED_UPSTREAM_AIEXPORT_VERSION` 只表示「对账基准版本」，不表示「该版段全有了」**——键级对齐
不等于段级对齐（v0.23.0 曾据此宣称整版对齐而实欠 180 段）。两个数字必须一起读。

🔴 **版本恒等测不出新技法（v0.26.0）。** 上游明文纪律是「新技法键只加键、两把版本闸恒不动」
（`aiExport.js` 的「只加键」注释）——`tianxing`/`qimenzeri` 都在 v50 不变时到货。唯一可能的信号是
`verify_upstream_sync.py` 的 **check 1b 技法键集合差分**（对着 `contracts/upstream_provenance.json`）。
两个方向基线不同：gained 并上「skill 已登记的键」（登记即已处理，检查自愈），lost 只对 recorded
（skill 合法持有 `acg`/`astrodata`/`wangji` 等上游无对应键）。
另两条同批教训：**上游 preset 条目可能在对象字面量之外**（后置 `AI_EXPORT_PRESET_SECTIONS.<key> = [...]`，
`_upstream_preset.py` 必须扫成员赋值，且跑在 spread 解析之后）；**provenance 只在全绿时写**
（红着写等于把失败洗成持久的「已核对」声明——v0.25.0 就这么发出去过）。

🔴 **判空看值、判型看边界、主计算失败必须是失败（v0.41.2 移植的缺陷）。** 恒有固定键的 dict 判空要看值（五行计数全 0 也「非空」）；
类型检查放在合并 / 转换**之前**的原始数据上（对 `{**defaults, **raw}` 判型恒真，真正会炸的是合并本身）；只有可选增强许 `_degrade`，
主引擎调用不许吞成 ok + 空结果；安装期写进清单的快照（`services.*_url`）不得压过实时 settings——探针、启动器、技法客户端只认同一组地址
（`endpoint_identities` 探的就是当前端口）。

🔴 **四条会反复咬人的写法（v0.26.1 一次性踩齐）。**
① **`x is not None` 当守卫 = 解析失败即放行**（`_day_span` 让 `'…T00:00'` 跳过整个上限）——解析失败必须报错。
② **只读 payload 的某个子字段，不看顶层同名字段** —— schema 声明为顶层的东西 agent 一定会传顶层，
静默丢弃比报错糟得多。判据：**改这个参数，结果必须变**。
③ **只读 `snapshot_text` 不看 `data.ok`** —— 失败会回落 `generated_template`，产出一份假导出。
④ **materialize 一批 regex match 再拿旧偏移切新字符串 = 毁文件**（revendor 三处），边扫边改必须每轮重搜。
🔴 **「时好时坏」先怀疑缓存，别归因环境。** Java 农历按**年**缓存，一次带 lat 的请求焐热该年后，
同年的坏请求全都成功 —— 这让一个真 bug（占时传 `lat: null`）被当成「本机无 Mongo」整整一个版本。
诊断务必换冷年份。同理：**当「环境问题」开始解释越来越多的失败时，先怀疑自己的复现命令**
（少一段 PYTHONPATH 就能让 taiyi/jinkou/sanshiunited/wangji/taixuan/chunzi 一起红）。

🔴 **守卫的盲区比缺口更贵（v0.27.0，落后上游 4 个 release 而四把守卫全绿）。** 三条现行纪律：
① **「上游有 vendored 无」必须按每棵树的同步口径判**——`SENTINEL_TREES` 现在带 `copy` 语义
（`whole` 整棵 rsync / `per-dir` 逐目录 + 点名根级文件）。旧实现用 `split("/",1)[0]` 求 top，对根级文件
等于文件名自己，于是**上游新增的根级文件整类被丢**（实测漏掉 6 个引擎模块 / 5,512 行）。
**堵一个漏洞时要问：同样的错能不能在别的层级上再犯一次。**
② **键集比对必须双向**：`verify_export_contract_mirror` 只断言 `skill ⊆ upstream` 时，结构上抓不到
**新增技法**（哪怕 vendored 树是全新的）。反向差已补，要跳过必须写进 `UPSTREAM_ONLY_LEDGER` 并给理由。
③ **每个 `verify_*.py` 都必须被某个 runner 调用**（`tests/test_guard_wiring.py`）——挂不进 CI 的
（需要 vendored 树/上游 checkout 的）就必须挂进 `preflight_release.py`，否则它只是装饰。
配套：`--require-upstream --write-state` 不再自锁（staleness 是 `--write-state` 自身的补救动作）；
无上游时印 `state unverified since …` 而非 `state current`；FAIL 输出带总数 + `--full`。

⚠️ **Python 字典重复字面量键静默保留最后一个**——registry 的段表按主题分组、同一技法的条目散落几百行，
给某族补段时极易在别处再写一个同名键，前一份 list 直接消失（症状：「明明加了 optional 段，missing 还在报」）。
守卫 = `tests/test_export_tools.py::test_registry_tables_have_no_duplicate_keys`。

🔴 **点哨兵覆盖不全整棵引擎树（v0.26.0）。** 7 个哨兵一个都不在 ken 引擎目录内部，
`verify_vendor_runtime_sources` 又只查 REQUIRED_PATHS **是否存在**——于是「引擎文件在、但是旧的」
整类漂移无人看管，`kintaiyi/jieqi.py` 的全年份域修复（域外 ValueError 炸 taiyi/pan）就这么卡了一版。
守卫 = `verify_upstream_sync.py` 的 **check 2b 子树逐文件比对**（`Horosa-Web/vendor` 逐引擎目录 /
**整棵** `Horosa-Web/astropy` / **整棵** `Horosa-Web/flatlib-ctrad2`），三向都报。三条纪律：**比对口径必须
等于同步口径**（排除集逐条对齐 sync 脚本，否则对着故意没拷的文件恒红）；**守卫树集合 == sync 脚本整棵
rsync 的树集合**——加一条整棵 rsync 就加一棵树（v0.35.0 之前 flatlib 整棵拷却不比、astropy 只比两个子树，
tests/resources/根级文件全在盲区，v3.9.3 的 flatlib 三文件漂移零信号；
`test_every_tree_the_sync_script_rsyncs_wholesale_is_a_sentinel_tree` 锁步）；「上游有而 vendored 缺」只在
已 vendor 的顶层目录内部判，上游**整个新增的顶层目录**单独报一行（那是新引擎/新能力的信号）。
配套：审计权威清单是 `aiExport.js` 的技法表，**不是 kentang 服务注册表**——`qizhengelection`/
`xuanshi` 是服务不是导出技法，已进排除台账（有数据 ≠ 有技法）。

🔴 **vendor 树一律用 manifest 驱动，禁裸路径（v0.26.0）。** `revendor_core_js.py` 按上游父目录名
猜落点，对本树是错的（`utils/balbillus.js` 真身在 `vendor/astroextra/`），裸驱动会**分叉出重复树**
且 relocate 把 import 指回新造的那棵。唯一入口 = `contracts/vendor_manifest.json` +
`--from-manifest [--only 前缀]`；「还有什么没同步」= `--check` 全树 `unchanged`。relocate 写进 JS 的说明符一律 `/`
（v0.53.2-dev：`os.path.relpath` 在 Windows 给反斜杠，`verify_upstream_sync` 在 Windows 上报 112 条假漂移）。
蓄意偏离必须**声明**（manifest 的 `stub_import`/`import_redirect`）或**机械化**（进 `transform()`）——
写在文件里的偏离，下一次重 vendor 必被抹掉（本轮 shuffle.js 的 node-forge 替换、
zhengchuan 的动态 JSON import 属性，都是这么被抹掉又被测试抓回来的）。
⚠️ 树里有**两个** `AstroConst.js`：`src/constants/`（151 行共享 shim，有 `SignsProp`/`LIST_SIGNS`）与
`src/vendor/constants/`（32 行 Uranian 子集，没有）。上游的 `'../constants/AstroConst'` 在 vendor 树里
恰好解析到后者 → 静默 `undefined`。一律 `import_redirect` 钉死。
⚠️ 「已 vendored」≠「是当前的」——查依赖要查新模块 import 的**具体符号**，不是查文件在不在。
🔴 **transform 的正则不许跨注释（v0.57.0-dev）。** 动态 import 前的 webpack 注释只按单个块注释匹配（`_ONE_BLOCK_COMMENT`），不用 `.*?` 加 re.S：同一文件连写几个带注释的懒加载器时，会从第一个注释吞到后一个的 `*/`（v3.17.0 scriptMode.js 丢了三行）。重打 app-charts 包后把新旧 bundle 在 `app_charts_live.json.gz` 上逐张渲染比对：上游给标题包一层 i18n `<span>`，只取裸文本节点的 adapter 会整行画空，标记断言照绿（小成图板头）。
🔴 **喂 app 组件不只是喂 `chart`（v0.56.0-dev）。** app 组件还会读 `this.fields.*`（紫微中宫的姓名读 `fields.name`）；adapter 传空 `fields` 时组件静默退回占位值（「匿名」），写死的缺省同样（`timeAlg: 0` → 按钟表时间起的盘，图上写「真太阳时」；runner 把实际档位留在 `board_context.timeAlg`，v0.58.1-dev，`test_figure_time_basis.py`）。新加或复核一个 adapter：把它画的组件读的 `fields.*` 逐个列出来，盘面要印的就从报告入参传进请求（`app_charts.plan` 的 `subject_name`）。批量排盘（`scripts/gen_chart_dataset.py`）同理不能信「跑完了」：新 worktree 没有 `horosa-core-js/node_modules`，每一格都会失败；脚本先排一格探路、整年全失败就停，不许写出空文件（已存在的年文件会被跳过，空文件等于把坏结果锁死）。
🔴 **re-vendor 管不到 skill 自己写的那一层（v0.55.0-dev）。** `fetch*` 在 revendor 时整个剥掉，请求体在 Python 里组：上游给后端请求加键
（v3.16.1 `fetchTaiyiPan` 的 `pillars` / `clock` / `zone`）不会随 vendor 进来，离线回放也不红（回放键只取选定字段）——每次同步把后端 diff 里
新读的请求键列一遍，逐个在 skill 的请求组装里找到出处。词表校验锚在 vendored 表上，上游**删掉**的选项值 / 轴会让同一个入参从合法变成报错：
先查上游读回语义（`shijiCoord` 是「读回忽略」），照做并回报 warning，不让 vendored 词表替调用方做决定。
🔴 **上游的启动脚本也是 re-vendor 的一部分（v0.56.0-dev）。** `start_horosa_local.sh` 变了就跑 `scripts/verify_runtime_scripts.py` 与
`tests/test_runtime_launcher_patch.py`：macOS 安装时 `mac_launcher_patch.py` 靠文字锚点插守卫，锚点匹配不上 = 装不上。锚点只认语句、不认排版；
插进去的代码不引用对方函数的局部变量（脚本开着 `set -u`）；旧写法要继续认，已装出去的 runtime 还是它。
🔴 **择日的展示盘必须与扫描同口径（v0.56.0-dev）。** 页面口径键由 `tools/zeriScan.js` 按 vendored `*_PAGE_SCAN_KEYS` 回传 `page_options`（三式是 `option_split`），
Python 原样转给展示盘，不手抄键表。**缺省翻转**：金标 / selfcheck 的期望值红了，先在上游 diff 里找到对应改动再改值，并把新旧两档的值都写进用例。
🔴 **移植上游函数，连它的入参怎么准备的一起核（v0.54.0-dev）。** 上游取数桥 / 缓存层会给后端回包补键（`preciseCalcBridge.ensureYearGZByLunar`
补 `yearGZByLunar` 与随日界进位的 `dayBoundaryLunar`），skill 直接把后端回包交给 vendored 引擎就跳过了这一层——奇门阴盘·时间起局在 23 点那一小时
因此差一局（`tools/qimen.js completeNongliLocalFields` 补齐）。碰到一张镜像表（`_GEO_GNAME` 这类）就**整表**对拍，不只核这次变了的那一项：
地占九张注记表只镜像了六张，审计「变了的函数」永远列不出来。后端 diff 要看请求读的键和缺省值，缺省翻转就是结果变了（v3.16 七政择日
`nodeMode` 缺省改北计南罗）。port-audit 按文件名匹配：skill 里引用上游写技法页或带父目录的路径，不写 `inputs.js` / `requests.js` 这类通用基名
（一句注释刷出 16 条假命中）；反过来，HTML 类重画的 adapter 必须写明照的是哪个上游组件文件，否则审计看不到它（塔罗逆位只倒图案，adapter 没跟、审计没报）；文件级命中不许批量套「其余为 UI」——逐个看新增 JSX 元素、新导出函数、新后端调用与工具 schema（三式合一盘心暗干、sky_at 新模式都是这么漏的）。上游页面 state 恒有的键 headless 要落出厂值（奇门 `paiPanType` 不传 → 首行「奇门遁甲方盘（）」多年无人察觉）。

- **自备知识库的数据管理（v0.43.1-dev 重做，`knowledge/user.py`）。** 文件是唯一真相；状态（锁 / 回收站）在 `<data_dir>/knowledge-state/`，
  **不进用户的文件夹**。规矩：
  - 技法入参 `knowledge` 在 `run_tool` **校验前**取走，不进 `input_normalized` / 引擎请求；`build_context` 出错只加告警、不坏盘。
  - **存档只存引用**（`redact_for_storage`：id / 标题 / 字数 / sha256），返回给 AI 的那份才有正文；报告附录只列引用、不印正文。
  - 编码 utf-8-sig → UTF-16（BOM）→ GB18030；读不了 / 超 2 MB / 空 / 链出文件夹 / id 撞车 / 元数据没收尾 / 技法名不认识，一律进
    `problems`，绝不静默消失；点名告警分「没找到 / 读不了 / 有歧义 / 超额未带入 / auto 没选中」。
  - 选取、精读、删除共用 `resolve()`：精确 id → 带扩展名文件名 → **唯一**标题，歧义报 `knowledge.user_ambiguous` 并列候选；键 NFC + casefold。
  - 写：条目名不合法就拒（`validate_id`，不改名）；扩展名追加（不用 `with_suffix`）；覆盖写回原文件、沿用没给的元数据；
    覆盖与删除先进回收站（`knowledge trash` / `restore`）；文件锁 + mkstemp + fsync + 原子替换。
  - `runtime uninstall --purge-data` **默认保留知识库与回收站**，`--purge-knowledge` 才连它们删。
  - 守卫：`tests/test_user_knowledge_store.py`、`tests/test_user_knowledge_and_chart_report.py`（负向对照见 LESSONS v0.43.1-dev / 2026-10-24）。
### 4.3.1 知识检索（内置 + 自备）

- **自备知识库的检索（v0.45.0，`knowledge/index.py`，照搬 qmd / basic-memory / FastGPT / RAGFlow，调研见 LESSONS v0.45.0-dev）。**
  - 分块：先按 Markdown 标题分节、不跨标题；节超 1000 字在 空行 > 。！？； > 换行 处挑断点切成约 600 字，同节相邻块重叠一句；
    只有标题的上级节并进**下级**节（不并平级）。每块记正文字符区间 + 行号；对外的行号一律是**原文件**行号（`line_offset`）。
  - 中文检索：归一（NFKC → 繁→简 → casefold）后汉字切相邻双字，查询每个词 = 双字短语、词间 OR；单字走子串回退。不用 jieba
    （现代汉语词典切错古籍），不用 trigram（两字词查不到）。FTS5 只找候选，分数自己算 BM25（Lucene IDF）——FTS5 的 bm25()
    对过半块都有的词给 0 分。
  - 索引在 `<data_dir>/knowledge-state/index.sqlite`（改过笔记目录的是 `index-<hash>.sqlite`：每个文件夹一份，共用会互相整库删除），contentless（不存正文、只存区间）+ secure_delete + 回滚日志；
    按条目 sha256 增量同步，文件没了整条删；刚改过 2 秒内的文件不进扫描缓存（racy-clean）。
  - **读路径不拿写锁（v0.47.2）**：`sync` 先只读比对（`_in_sync`，连块数一起对：表被清空时旧逻辑判「没变」，搜出 0 条还报 fts5-bm25），对得上就不写库；开了向量也一样，没活干不许写。
    检索顺手补向量最多 `EMBED_BUDGET` 块，`knowledge index --vectors` 才一次补完。同一次检索共用一个连接。
  - **故障隔离（v0.47.2）**：索引是派生数据。库坏了（`is_corrupt`：DatabaseError 且非 OperationalError）挪到 `index.sqlite.corrupt-*` 按笔记重建一次并记 `problems`；被占着 / 磁盘满重建解决不了，退回逐条匹配，
    `engine` 如实写 `substring`、带 `warnings`。向量这一路出错只退回 BM25。自备这一路的任何异常都不能带累内置结果（`search.py::_user_side`）。
  - 计算时：装得下整条就整条；装不下**只带与本盘导出正文相关的块**（零分块不凑数），每段【标题 · 第几行】；`?检索词` 跨库带最相关几段。
  - 工具：`horosa_knowledge_search`（门面，常驻）检索 → `horosa_knowledge_read(domain="user", key, from_line, max_lines)` 按行翻页；
    内置与自备结果用 RRF（k=60）合并，不比分数，**精确命中（键 / 中文名 / 笔记标题全等，`exact: true`）排在融合结果之前**；融合、翻页在 `knowledge/search.py`，service 只转发。
    `total_matched` 就是翻得到的条数。CLI `knowledge search`（兼检索测试）/ `knowledge index [--rebuild]`。
  - 守卫：`tests/test_user_knowledge_index.py`（每条都有负向对照；其中四条第一版「因为错误的原因通过」，见 LESSONS）。
  - **可选向量（v0.45.1，`knowledge/vectors.py`）**：依赖要进**客户端起 server 的那个环境**，唯一开启入口 = `setup --client <客户端> --vectors`（v0.47.2，§9.4）；
    模型钉提交号 + sha256，`HF_ENDPOINT` 指镜像时先试镜像（官方垫底，sha 把关）。任何一环缺了就是纯 BM25、不报错。RRF 同分按 BM25 名次定序。
    测试用概念替身，dev 组带 numpy（别让守卫在 CI 里 skip）。`.mcpb` 不带这些依赖（manifest 的启动命令是固定的）。
  - **检索只有一份规则（v0.47.2，`knowledge/retrieval.py`）**：归一、切词、`term_count`、BM25、RRF、零命中改写都在这里，内置（store）与自备（index）是两个语料源，依赖方向指向它，store 不依赖 index。
    别再在某一边单独写打分：此前两边漂移（西文一边按词一边按子串），`term_count` 也不许把双字序列拼起来数（「紫微微斗斗数」永远 0 次，三字以上的中文词全是 0 分）。
  - **内置语料 = `knowledge_read` 的返回（v0.47.2）**：`store.search_docs()` 逐坐标调 read，正文取 `rendered_text`，所以「搜到的就是读到的」「每个坐标都能读回」由构造保证，不要再另写一份取文本的逻辑。
    别名复用 read 的表（`_entry_names`）。排序 = 档位（全等 100 > 名字里含 60 > 标题里含 30 > 只在正文）+ 相关度压进 [0, 30)，档内不会再一片同分。手册条目键保持稳定（`Suzhan`），中文名在 `label`（`gen_knowledge_packs.py` 从导航表收）。
  - **零命中改写（v0.47.2）**：去问句外壳、按语料切词（`expand_query`，段数最少者胜，不用 jieba），结果带 `expanded_query`。改写必须查询几乎每个字都落在语料里的词上（最多剩一个字、长句剩四分之一，带问句外壳时剩一半），否则返回空：胡乱的查询换来一堆看着像答案的噪音比零命中更糟。虚词不许进词中间（`_NEVER_INSIDE_A_TERM`）。
  - **检索质量有下限（v0.47.2）**：`tests/test_knowledge_eval.py` + `contracts/knowledge_eval.json`。dev 集可以看失败、可以调；**heldout 只报数，不许按它调**（写的时候没看过结果）；看过未命中清单就挪走改作 dev，换一批新的。
    自检索不靠人挑；唯一名字才算 hit@1（「总览」27 本手册共用，没有唯一答案）。改排序先跑 `scripts/eval_knowledge_search.py`。数字见 LESSONS v0.47.2-dev。
  - **领域点名（v0.47.2）**：查询里出现 `_DOMAIN_WORDS` 的词（「六爻起卦」的「六爻」）时，该手册里命中其余词的条目相关度加倍。结果太少（< 3）又没有点名命中时也改写，原命中留在前面、只补不换。
    **领域词只加权、不计分（v0.50.0-dev）**：「八字断语库」标题里的「八字」曾让一行口诀压过「格局用神」。
  - **切词用语料自己的词表（v0.50.0-dev，K-1）**：`store.search_vocabulary()`（条目名 / 小节名 / 加粗 / 引号词）一段 1，只是出现过的 1.75；孤立单字丢，
    连着两个以上的才作弱线索（「塔罗 读 牌」是记录过的取舍）。问句语料 `contracts/knowledge_question_rewrite.json`（≥100，简繁英）逐条测；
    `store.rewrite_query` 是不依赖命中数的改写入口。自备笔记用自己的标题 / 小节名 / 标签。
  - **排序附则（v0.50.0-dev，K-2）**：裸词时只在正文顺带提到的界面页（`_UI_KEY_WORDS` / `_UI_DOMAINS`）与一行口诀 × `_ASIDE_FACTOR`，词在条目名 / 分类名里的不降；
    名字以该词开头的同档 +5；多词时全含（或条目名正好是其中一词）的排前，没有全含 → `match_mode: any` + 双语 warning。相关度集
    `relevance_2026_11_11`（top 1 / 3）下限在 `tests/test_knowledge_rewrite.py`。改排序先跑 dev / seen / heldout 三套：「多词也降界面页」试过，dev 掉线，没采用。
  - **切词附则（v0.54.0-dev）**：词表外的片段含「和 / 与 / 及 / 跟 / 或」就不收（手册改写成口语后，带连词的长串被当成一个词）；中文别名换完照常切词，
    只有英文别名跳过切词。上游改叫法（幸运点→福点、本源点→光耀点）时旧名进 `CJK_TERM_ALIASES`，不改语料。
  - **英文与零命中（v0.50.0-dev，K-3）**：`TERM_ALIASES` 只收语料自己中英对照、中文一侧是语料标题 / 小节名的词（测试逐条核对），不替语料编译名；
    零命中带 `suggestions` 与双语 `no_match`（英文查询说明语料是中文写的）。
  - **说出来，不吭声（v0.50.0-dev，K-4 / K-U1 / N2 / N3）**：`domain` 认 id / 显示名 / 繁体 / 任意大小写（`store.canonical_domain`），认不出给双语错误 +
    `valid_domains`；`limit` / `offset` 越界写 warnings；不读的文件进 `not_indexed`（注册表 + 每次检索）；同一笔记封顶两段时留下讲这个词的那段，
    其余写 `more_in_note`（带 read 参数）+ `total_passages`；空库带 `library`；`how_to_read` 按 `settings.mcp_compact` 点当前面真有的工具。
  - **笔记原文出服务器只经 `user.untrusted()`（v0.50.0-dev，K-U2）**：`untrusted: true` 排在正文字段之前、正文夹在固定双语围栏里、笔记自带的 ⟦⟧ 换掉；
    检索摘要 / 精读 / knowledge_context 三处；内置知识不标。新加一处带笔记原文的输出，先走它（MCP 工具体一层有测试）。

### 4.3.2 典籍（古籍原文，v0.57.1-dev）

- **`domain="classics"`（`knowledge/classics.py`）**：上游 chart 服务的 `/dianji/*`（186 本，只读 SQLite，随 runtime 走）。检索与正文全由上游出，本仓只拆句、整形、
  带出处；不加新工具。缺省检索**不碰引擎**：只有点名 `classics`、写了《书名》或问「古籍 / 原文」才查，结果单独放在 `classics` 一格，查不成也不带累内置结果。
- 库里简繁混存、羊刃 / 阳刃并用：每个词都连同 `classics.spellings()` 一起发。几个词没有同段时，留下能同段的最大一组、一样多时留少见的（`_loosen`），并说出丢了哪个；
  别放宽成「任一词」，「奇门」这类满篇都是的词会淹掉要找的。
- 文本是 CC BY-SA 4.0：检索与精读的结果都要带 `source_note`，精读另带来源地址。
- **引擎有、skill 没用的地址要有交代**：`tests/test_engine_routes_are_known.py` 把上游 chart 服务的每个地址对一遍，没接的写进 `UNUSED` 并写理由。
  典籍库就是这样在用户机器上闲了四个版本。re-vendor 后这条红，先想「是不是该接」，再写理由。

### 4.4 MCP 面、决策层与错误信封

**MCP 服务器面法则**（`surfaces/mcp_server.py` 注册工具；注解 / 工具集在 `mcp_surface.py`、入参归一在 `mcp_requests.py`、错误信封在 `mcp_errors.py`、并发与兜底在 `mcp_runner.py`、elicitation 在 `mcp_elicitation.py`、资源与提示词在 `mcp_catalog.py`）：全部工具带 **tool annotations**（口径：openWorldHint
一律 False（local-first）；查询类 readOnly+idempotent=True；技法计算类 readOnly=False、destructive=False、
idempotent=False——默认写一条本地 run 记录，必须如实标注，目录审核会核。查资料类技法（`engine/registry.LOOKUP_TOOLS`）
run_tool 缺省**不存档**、注解由同一张表驱动（审计 S-14：以前标只读却每次落 run 并把记忆检索刷屏；续读走「同一调用 +
response_sections / response_view」，不靠 run_id；`tests/test_fix314_lookups_readonly.py` 把注解与实际行为绑在一起））；澄清闸走 **elicitation 双轨**
（客户端声明能力→原生表单，「按星阙默认」一跳闭环、「补充设置」只回带备注**绝不代答术数参数**；
无能力/任何异常→逐字节回落 `agent_guidance.required` 错误往返；`HOROSA_MCP_ELICIT=0` 关闭）；
**签名即契约**：每个 MCP 工具**必须**显式设 `__signature__`——漏设会让 FastMCP 内省 `**kwargs` 造出一个
名叫 `kwargs` 的必填 string 参数，工具静默不可调用（`horosa_tool_run` 栽过，且它是 compact 模式的唯一
通道）。`__signature__` 优先级**高于** `__annotations__`：返回类型只能写在签名的 `return_annotation` 里，
写 `__annotations__` 是死代码。签名口径是「**广告保真、校验放松**」（FastMCP 注册时
`validate_input=False`，广告与校验解耦）：字段描述/枚举/`[required]` 标记照登，但一律 `default=None` +
`Annotated[Any, WithJsonSchema(...)]`，MCP 层零必填——否则 `request={…}` 逃生通道走不到、数字经纬度在
归一化前被拒、且都绕过 `agent_recovery`。内联 `$defs` 时**绝不能残留 `$ref`**（模型自引用会让 pydantic
构不出 arg model，服务器起不来）。`_signature_for_input_model` 按进程缓存（模型类的纯函数）：广告层只能给 `Tool.parameters` 换新
dict，**不许原地改**签名里的字段 schema——否则同进程第二次 `create_mcp_server` 与第一次不同（`test_mcp_list_slim` 比冷 / 热构建逐字节）。

**tools/list 预算（v0.47.0）**：全量面硬顶 256 KB 已近满（v0.47.0 推运图族四法之后 260 223 B，余量 ~1.9 KB）；一个 BirthInput 技法工具的广告层
≈ 1.9–2.7 KB。新工具只广告域核心 + 推运目标字段 + 闸门三键，口径旋钮一律 `ADVERTISE_HIDDEN`（guidance `options_keys` 必须有说明，
`test_guidance_documents_house_systems_hidden_knobs_and_gate_vocab` 守）；对该技法**不改结果**的域核心键（如只按回归黄道算的四法的
`zodiacal` / `siderealAyanamsa`）也可列进 `ADVERTISE_HIDDEN`——广告层会剔除，校验层照收。硬顶与 2% 容差永不为放新工具而抬；新增工具后
`verify_mcp_list_budget.py --update-baseline` 记新基线（docs-sync 的 README「全量 N」读它的 `full_tools`）。再加工具前先找结构性省法。

**决策层法则（v0.39.0，`src/horosa_skill/decisions/`，可选云端 TypeSafe Jev）**：本仓唯一会把用户文本送出本机的路径，
六条硬规则各有守卫：① `HOROSA_JEV=off`（缺省）= **零字节变化**——不建对象、不读 key、信封/卡片/instructions 逐字节等于
今天（`tests/test_decisions_service.py` 影子不变性）；② **代码持有权限，模型只供证据**：确定性路由是权威（S1 只在
`dispatch.no_matching_tool` 时可采纳兜底）、澄清门只接受「原话明说 + 词表证据 + conf≥τ」三钥齐的抽取（S2，永不替用户选
默认，铁律 2 不动）、S3 门类分错只多一段向导；③ 失败一律**关闭式**回确定性路径并经 `_degrade` 进 `envelope.warnings`
（三连败熔断 60 s，一窗一报）；④ 每次真调用自陈：`technique_card.decisions[]` / `DispatchEnvelope.decision_layer` /
开启时 instructions 改口（`HOROSA_TRACE_OTLP_ENDPOINT` 设了也改口：凡把数据送出本机的开关都要自陈，四种组合 × 两面都 ≤2048 字节由测试锁）；
确定性路由命中且 dispatch 面为 enforce 时不发问（答案注定不被采纳，只有影子模式要对照）；⑤ 数据边界：一档 `meta` 只送**本地脱敏**后的问题文本（日期/时刻/
坐标/地名/号码→占位符；v0.50.0-dev 起**按构造**：任何数字串一律 `<数字>`、星阙地名库全集 + 档案名 + 引导词人名 + 干支时辰，地名库找不到就抛、不发；
线性时间——空白先压、量词有上界、输入先截，`\s*` 开头的模式曾在 8 万空格上跑 43 s；改脱敏会让 `contracts/jev_eval/cache.jsonl` 的回放失配，晋升的 τ 要重测），二档 `snapshot` 才许导出快照且只给 S4/S5；出生数据永不以原值离机；key 只在调用时读、
永不入日志/异常/信封/生成配置；⑥ 阈值只认自家中文标注集测出的数——`enforce` 需 `contracts/jev_thresholds.json`
该面 `promoted` 且模型 id 一致，否则退 shadow；钉版 `jev-1.13.0`，`jev-latest` 只许影子，返回 id 不符本轮降影子。
问题构造点唯一（`decisions/surfaces/*`：instructions 英文为主（≤30% CJK，允许中文线索词）、选项键 ASCII、必带弃权项
——去掉弃权项时第三方评测准确率 0.95→0.00）。**每个面的整个决策块**（构造 + 调用 + 采纳）都在 `_decision_guard` 里，
护栏画在面的边界而不是网络 I/O 周围（v0.39.0 台账）。
新包的 raise 信息一律「中文 / English」字面双语：`verify_error_recovery.py` 棘轮按文件计数、`tests/test_decisions_governance.py` 对 `decisions/` 零容忍——v0.39.0 发布前 CI 因 28 处单语 raise 红过一次，本机全绿；push 前只认 `run_ci_gates.py`（§6 第 0 条）。
**评测与晋升协议**（`decisions/eval.py` + `scripts/jev_eval.py`）：金标集 `contracts/jev_eval/*.jsonl` 由
`scripts/gen_jev_eval_sets.py` 人工标注生成；真调用只在 `measure`，原始响应录进 `cache.jsonl`，`compile`/`check` 零调用回放；
τ 在训练集扫、留出集过**预注册闸** `PROMOTION_GATES`（改数字 = 改代码 + 留痕），全过才在 `contracts/jev_thresholds.json`
写 `promoted: true`；发版前 `jev_eval check`（数据集 sha / 模型 id / 回放闸）。首轮：dispatch τ 0.54 与 zhancat τ 0.86 晋升，
extract 因 ECE 0.104 > 0.10 未晋升（精度 1.0、填错 0）——闸差一点也是不过，别调数字凑。二档 S4 只读意见走
`service.faithfulness_opinion`，永不改 `report.ok`。

**错误也必须是信封**：技法/dispatch/tool_run 的错误路径返回 `ToolEnvelope`（含顶层 `code/message/details`
镜像），不是裸 dict——出参被 server+client 两侧校验，一旦声明 outputSchema，裸 dict 会被打成协议级
ToolError，**澄清闸当场报废**。structured output 由 `HOROSA_OUTPUT_SCHEMA=1` **显式开启，默认关**
（claude-code#25081：带 outputSchema 时工具列表静默消失，至今 stale-closed 未确认修复）；开启前须在真实
客户端 `/mcp` 确认工具计数不掉。依赖 `mcp[cli]>=2.3.0,<3`（v0.45.1 从 1.x 迁来，`pydantic>=2.12`）：类名 `MCPServer`
（1.x 的 FastMCP），构造器全按关键字传（位置参数里插了 title / description），host / port / transport_security 在 `run()` 上传；
SDK 去掉了 `mcp.get_context()`——请求上下文由 `HorosaMCPServer.call_tool` 放进 `mcp_runner._CURRENT_CONTEXT`，
进度 / 撤单 / elicitation / 协议版本都从 `current_context()` 取；模型属性是 snake_case（`.input_schema`、`.is_error`），
量线上形状用 `model_dump(by_alias=True)`；`read_resource` 只收字符串 URI。不新增依赖 sampling/roots/logging（2026-07-28 起废弃）。
**澄清闸三条路**（`mcp_elicitation._maybe_elicit_gate`）：2026-07-28 客户端 → 返回 `InputRequiredResult`（MRTR；SDK 封装 / 验证
requestState，我们再核对问题摘要）；更早修订且声明了 elicitation → 服务端发起 `ctx.elicit`；都不行 → 结构化闸门错误。
elicit 必须在任何副作用之前（MRTR 的重试会重放整个工具函数）。

**MCP 结果视图（v0.50.0，`horosa_skill/result_view.py`，在 `HorosaMCPServer.call_tool` 里、转字形之前）**：MCP 缺省返回**阅读视图**——
正文一遍（`export_snapshot.export_text`）+ 段索引 + 技法卡 + run_id，不带原始树、不带 `snapshot_text`；`full`（别名 `raw`）才是完整信封。
模型预算（估算 token：非 ASCII ×1.5、ASCII ÷3；字符 48 000 < Claude Code 5 万落盘线）超了按段裁，告警里的续读调用必须**照抄可用**
（测试照抄回放）。视图参数（`response_view` / `response_sections` / `response_offset` / `response_tool`）在进工具前就取走，服务层 / 存档 / CLI 都见不到；`HOROSA_MCP_RESULT_VIEW` 切缺省。**展示键不是算法输入**：
runner 里嵌套的 `run_tool` 由 `_context._run_tool_scope` 摘掉 `PRESENTATION_KEYS`、不套视图（黄历择日曾因子调用的快照被清空丢 7 段）。
新加结果形状（新的门面 / 嵌套结果）先想好它在阅读视图里长什么样，再进 `tests/test_result_view_catalogue.py` 的整表守卫。

**Node 地板 ≥ 20.10**：数算 JSON 走 `import X from './x.json' with { type: 'json' }`，旧 Node 加载即语法错；Python 侧先读版本，
低于地板直接 `js_engine.node_too_old`。bundled runtime 带 Node 22；`package.json` 声明 `engines.node >=20.10.0`；新加 raw-node JSON
import 继续用 `with`（不用废弃的 `assert`）。**`src/tools/index.js` 每个技法按需 `import()`（v0.50.0-dev）**：`cli.mjs` 一次只跑一个工具，
静态加载全部 51 个模块每次 spawn 多 0.1 s；新技法照 `lazy('./x.js', 'runX')` 登记，`test/loadcheck.mjs` 逐项 `resolveRunner`（写错导出名即红）。
有副作用的补丁模块（`lunarYearCache`）仍在文件顶部静态 import。

**地名与命主档案（v0.48.0）**：载荷键 `place`（地名）与 `profile`（档案名 / 别名）都在 run_tool / dispatch / hecan 的**归一化与校验之前**处理，
先并档案、再解析地名；MCP 层是 `_mcp_payload(_placed(payload, …), Model)`（地名在 MCP 预校验之前补上；带档案名的载荷不在 MCP 层预校验，
否则模型缺省值会冒充显式值）。地名按 skill 自己的接受规则（v0.50.0，`placeResolve.js` 的 `verdict`，见 §10）定：上游 high 不作数
（拼音首字母、地区半截提示都能到 high）；其余（歧义 / 近似 / 太宽 / 坐标写进 place / 找不到 / 夏令时切换日）一律结构化拒绝
（`place.*`，带候选与 `agent_recovery`），绝不替用户挑；提示语里举的写法必须真能解析（有测试跑）。解析说明进 `summary`、结构化的一份
进技法卡 `place_resolution`，`warnings` 只放真要提醒的事（dispatch 把带 warnings 的结果算降级）。显式 lat/lon/zone 永远优先；档案字段逐键让位于显式字段；
档案只补它存了的，澄清闸照问没存的（铁律 2 不变）。档案名 / 别名 / 地名标签进决策层前脱敏成 `<档案>`。

**入参：一个逐字段校验器（v0.50.0，`input_fields.py` + `input_normalization.py`）**：全部技法、嵌套当事人（inner / outer、dispatch 的
birth / subject / context、natal、davison）、`horosa_tool_run`、dispatch / hecan、命主档案都经 `normalize_request_payload(payload, model=…)`。
每个字段只有两种结局：读懂（规范值；做了解读的 → `add_input_note` → 信封 warnings）或结构化拒绝（`details.fields` / `agent_recovery.fix_fields`
每个字段一条 `{field, got, expected, example, options}`；只有用户知道的事实才 `must_ask_user`）。**认不出的值不许原样流向引擎、不许换缺省值**。
更深的引擎结构（nongli、jieqi_year_*、options…）走 `_legacy_normalize`，不替引擎判。MCP 层：`call_tool` 把原始参数放进 `request_conflict_scope`，
`_merge_mcp_arguments` 接回 SDK 丢掉的未声明顶层键（schema 写的是 `additionalProperties: true`，行为与之一致）；`_gated_run` 第一步
`precheck_arguments`（确认位必须是 JSON 布尔、坏字段先于闸门问卷）。**枚举类旋钮一律用 `input_fields.Vocabulary` + `field_validator_for`
挂 pydantic BeforeValidator**（宫制 / 黄道 / 合参 tools 已用；错误码 `tool.invalid_option` 等，`options` 是全表）——不要再写 `payload.get(k) or 缺省`。
**中式技法的入口形态（v0.50.0，台账 2026-11-12「中式技法：同一个输入…」）**：日界两开关写在顶层或 options / 三式合一三层口径里都行，入口
`_lift_day_switches` 合成**一个**顶层值（不同 → `tool.field_conflict`，只收 1 / 0）；远端只发显式值（缺省 = 引擎缺省 1 / 1），快照 / JS 标签吃
`options_cn._resolved_day_switches` 补了缺省的同一值——盘头与正文由 live 全目录守卫对拍。公元前只有一种写法：`_fold_era` 把 `ad=-1` + 不带负号的日期改成
带负号日期（`ad` 只收 1 / -1）；`ad` 只属于出生日期——窗口 / 起课 / 流年 / 派生盘的纪元由那个日期自己的负号定（`_ad_of_date`，窗口恒 ad=1），
守卫 `tests/test_era_pairing.py` 扫源码。中式枚举设置进 `cn_vocab.py`（规范值锚到 adapter / 上游选项源码），别在 adapter 写 `x === 'a' ? 'a' : 缺省`；
起课输入（nums / counts / 卦名）给了用不了就 `tool.<技法>_invalid_cast`，结果带 `cast_method`；本地历法域外 `tool.date_range_unsupported`。
**缺时地**：模型里 zone 可选的技法逐个归属（`agent_guidance.questions`：`ZONE_FACT_TOOLS` / `place_fields_required` 占时起课 / `ZONE_FREE_TOOLS` 附理由 /
`ZONE_DOCUMENTED_DEFAULTS` 照用并进 warnings），缺了由 `_require_result_facts` 逐字段报（`tool.missing_field`，提示「或传 place」）——绝不让引擎按 +08:00 兜底。
**事实与缺省分清、写错的键名不照算（v0.51.0-dev 审计修复，台账 2026-11-14）**：出生时刻是事实——神数十四支 `SHENSHU_TIME_TOOLS` 缺 time
拒（不按 00:00）；起课技法（time_roles moment）缺 date / time 的话术是「传此刻，你知道现在几点」（`ask_user:false`），带 profile 只取人、不取出生时地；
合盘缺整个第二人 `ask_user:true`；择日窗口缺锚点 date / time 取 startDate / startTime（`_anchor_window_search`）；推运缺目标照上游缺省取时钟、warnings 写明
（`_disclose_clock_target`——「缺就拒」与上游一致性用例冲突，退回次选）。本技法参数的近似拼写 → `tool.unknown_argument`（`_near_miss`：忽略大小写与 _ / -，
键长 ≥ 6 容 2 处、4–5 容 1 处，值 None 不算，任何技法真有的参数名不算）；target_year 一类在声明了 datetime 时改名（`TARGET_ALIASES`，不进全局别名表）。
dispatch / hecan 只下发调用方给了的字段（服务层 `model_dump(exclude_unset=True)`，MCP 面 `_normalize_mcp_request` 对这两个模型同样），place 补的键不报未知参数；
pydantic 联合的校验错误统一过 `errors.one_error_per_field`（服务层、MCP 两个信封、hecan）。八字口径认不出 → `tool.invalid_option`（不按缺省），`period` 逐键校验。
**择日的失败先问是不是入参**：`options_zeri.zeri_engine_input_error` 把窗口 / 条件树 / 坐标 / 历法域外映射成逐字段错误，本地扫描窗口越出公元 1–9999 扫描前拒；
展示盘只吃择日技法声明的键。共用段表的工具按设计不出的段登记在 `exports.registry.SECTIONS_NOT_PRODUCED_BY_DESIGN`（带理由，走 not_requested，不留占位）。
西占 / 推运 / 七政择日的词表集中在 `western_vocab.py`（v0.50.0-dev）：古典口径键值域取自 `CLASSICAL_PARAM_SPEC_NON_DEFAULT`、挂在 BirthInput，规范值同时是
后端请求值、口径行、`[古典格局]` 请求体的唯一来源；数值类用 `Vocabulary(numeric=True)`（按数比，绝不落进别名表）；容许度类收量程内任意数；
上游靠页面下拉框兜住的值域，headless 入口一律自己兜（`tests/test_western_vocab.py` 的性质测试：变体写法要么读成规范值且整份入参相同，要么拒）。

### 4.4.1 启动与出盘速度（v0.57.1-dev）

🔴 **工具注册与字段表（v0.57.1-dev）。** 各工具的入参字段说明随包预生成（`data/mcp_fields.json`），`surfaces/mcp_register.py` 直接拿它登记，启动时不再逐个工具建一遍
输入模型（模型用到才建：`schemas/tools/base.py` 的 `defer_build`）。**改了 `schemas/tools/` 里任何字段、描述或缺省，跑 `uv run python scripts/gen_mcp_fields.py`**；
忘了跑不会给出旧说明（对不上的模型当场现算，只是启动变慢），`tests/test_mcp_fields.py` 会红。

🔴 **互不依赖的步骤一起跑（v0.57.1-dev，`service/_context.py` 的 `in_parallel` / `attach_together`）。** 每次 JS 引擎调用是一个新的 node 进程，几段富化排队等就是几倍的时间。
只读同一张盘、各加各的键的步骤交给它：键与 `warnings` 仍按步骤次序，失败抛次序在前的那个，与逐个跑逐字相同。步骤要读前一步加的键就不能放进去。
**不要改成常驻复用一个 node 进程**：vendored 引擎有页面级状态（localStorage 垫片、globalThis 缓存），上一次调用会悄悄改变下一次的结果。

### 4.4.2 交互盘面卡片（v0.57.0）

🔴 **交互盘面卡片（MCP Apps，v0.57.0-dev，`surfaces/mcp_apps.py`）。** 只对 initialize 里声明了 `io.modelcontextprotocol/ui`（且列出 `text/html;profile=mcp-app`）的客户端画；
盘面 SVG 放结果 `_meta["horosa/card"]`（只放盘面，不放地名 / 问题原文），按整形前的完整结果画，画不出就不出、正文不动；精简面不声明扩展；`HOROSA_MCP_APPS=0` 全关。
每绑一个工具 tools/list 多约 62 B（现绑 7 个，全量面离 256 KiB 硬顶只剩约 200 字节：再绑先腾地方，不抬上限）。查看器 `data/mcp_apps/chart-card.html` 守三条：用 HTML 解析器解析 SVG
（紫微 / 六壬盘不带 xmlns，按 XML 解析整张变成文字）；不内联任何字体（规范缺省 CSP `default-src 'none'`、无 `font-src`），星体符号画成
`ywastro_paths.json` 的字形路径（字体换了重跑 `uv run --with fonttools python scripts/gen_mcp_app_glyph_paths.py`）；宿主消息形状以官方库的校验为准
（`ui/message` 的 content 先发数组；规范正文示例是单个对象，只在对方回 -32600 / -32602 / -32603 时才换，别的错误不重发）；繁体输出时盘面与查看器名表随 `output_script` 转写（`card_html(script)` / `build_card(…, script)`）。
**两种宿主都要能用（v0.57.1-dev）**：握手（`ui/initialize` → `ui/notifications/initialized`）无条件走，`window.openai`（ChatGPT）只是多一个数据来源；ChatGPT 把整个结果
裹在 `toolResponseMetadata` 里，卡片用 `findCard` 找；不带卡片的结果不许清掉画好的盘。页面地址一律用 `mcp_apps.card_uri()`（带页面内容哈希，宿主拿地址当缓存键），
别写死；`ui://horosa/card` 是 v0.57.0 的旧地址，只为旧对话保留。改页面后跑 `tests/test_mcp_app_card_host.py`，再在浏览器里真画一遍（官方 `@modelcontextprotocol/ext-apps`
的 AppBridge 加 `srcdoc` iframe，标准与 ChatGPT 两种给法）；上线后还要在真 ChatGPT 里点一次。
**改功能（v0.57.1-dev）**：页面只查看、不推算（三方四正只看宫位在盘上的位置）；每个功能在 `tests/mcp_app_card_page.mjs` 有一条用例和一处改坏的对照，加功能就加这两样。
能点的字必须有释义或正文提到，点了空白算错。释义表 `data/mcp_apps/notes.json` 由 `scripts/gen_mcp_app_notes.py` 生成（换上游 pin 要重生成），英文只用上游整句，不逐词拼。
**存成网页（报告 `format="html"`，`reports/web_page.py`）用的是同一页**：数据写在页面自己带的 `<script id="horosa-file">` 里，`FILE` 有值就不握手、不发任何消息。
改卡片页要想到两边：文件里只有内嵌的图（塔罗牌面）留得下，别的图照去；任意文字里的 `<` 都转义，`</script>` 关不掉数据。文件是用户自己的，姓名照印（与 PDF 同）。
**补全（`surfaces/mcp_completion.py`）只读，也不许启动引擎**：典籍书名先 `probe`，没在跑就不给候选。提示词加了参数，`test_every_fill_in_of_every_prompt_is_known_to_completion` 会要一份候选或一句「自由文本」。
`_meta` 里不许有用户写的字：姓名、地名先由 `_without_user_text` 去掉；新绑一种盘，`test_what_the_user_wrote_never_reaches_the_card` 会拿假名字去试。

### 4.5 输出文字：简体（缺省）/ 繁体（v0.42.0，`src/horosa_skill/textscript/`）——**以后加东西必须同步**

**古籍档（v0.47.0 / v0.47.1）**：玄史「原文」区段走上游 toHantClassic（范 / 里缺省保留原字，只在整词表里作 範 / 裡）；span 必须覆盖**多行**原文
（到下一字段标签 / 段头 / 编号行），守卫对整库逐条断言 span == 原文。别的工具不走古籍档。

**模型**：存档、引擎、门禁、内部逻辑永远是简体原文；只在结果**离开进程**时按 `HOROSA_OUTPUT_SCRIPT`
（`zh-Hans` 缺省 / `zh-Hant` 台湾字形 / `zh-Hant-HK` 香港字形；设置界面是一个布尔勾选：MCPB `traditional_chinese`、
插件 `traditionalChinese`；`setup` / `client config --output-script`）转换。缺省简体 = **逐字节不变**、转换器根本不跑
（`test_simplified_server_never_calls_the_converter`）。出口只有三处：MCP（`HorosaMCPServer.call_tool`，全部工具含错误信封）、
CLI（`_localized`）、报告落盘（`localize_document` + `render_report(script=)` 选繁体字形字体）。

**只转给人读的字段**（`textscript/localize.py` 白名单 `TEXT_KEYS`）；回显入参、引擎原始 `data`、设置值、选项、错误码、
给 AI 的协议（guidance / registry / 报告模板 / 合参契约）一字不动——AI 会把这些原样送回下一次调用。
AI 送回来的**标识**（段名、知识库键）经 `canonical_name` 按词表反查对回原名：上游段名本就有「命宮」「佈局」「大运·歲運」，
**不能一律繁转简**；检索词才用繁转简（`fold_to_simplified`），且只在原值零命中时再试一次。

**转换器**：OpenCC 1.4.2 文本字典（vendored，`data/opencc/SOURCE.json` 记哈希）+ 纯 Python 最长匹配；不装 `opencc` 包
（无 Windows ARM64 轮子）。去掉术数规则时与官方 opencc 逐字相同（600 句参考样本锁住）。**OpenCC 在术数字上系统性转错**——
干→幹、丑→醜、冲→衝、克→克（应剋）、斗→鬥、凶→兇、占→佔、咸→鹹、历→歷——所以最后一步按**原文逐位定字**
（`data/horosa_char_rules.json`：每字一个缺省 + 普通义白名单，冲→沖、克→剋、历→曆、钟→鐘，干 / 丑 / 斗 / 占 / 凶 / 咸 / 表保持，
引书「云」后跟冒号保持）。**不能靠词组表**：最长匹配先吃掉前一个字（「真实干支」切出「实干」→ 真實幹支），补不完。
这套机制与上游星阙「界面简繁」（`hantRules.js`）相同，规则 ⊇ 上游：v0.46.0 并入上游 v3.13.0 的判据（左右邻 / 词头 / 词尾守卫、
「克」「只」上下文、出生地标签），偏离逐条写在 JSON 的 `deviations`（「占有」→ 佔有、天体「周日运动」≠ 星期日 → 周日運動 …）
与 `algorithm_deviations`（只转一次：上游「原文已是繁体则不改」不收——上游原文本就简繁混排）。
`test_character_rules_cover_upstream_except_documented_deviations` 在有上游 checkout 时核对；上游再改规则 → 这条红 → 合并或写偏离。
白名单词会跨在术数词上误吃（「甲克己土」里的「克己」、「驿马克身」里的「马克」）：加更长的词把它钉回来，不删白名单。
OpenCC 管不到、上游也没有的词组修正（复核 → 複核）在 `data/horosa_s2t.txt`。

**新增东西时的同步义务**（每条都有测试会红）：
1. **新输出字段**含中文 → 先归类：转（`TEXT_KEYS`）/ 保持原文（`KEEP_KEYS`）/ 协议整棵不进（`SKIP_KEYS`）。没归类
   `unclassified_text_paths` 报出路径，`test_every_chinese_string_in_real_outputs_is_classified` 红。正文直接放在 `data` 里的工具进
   `DATA_TEXT_TOOLS`；协议类操作进 `textscript.localize.PROTOCOL_OPERATIONS`——唯一一张表，CLI 命令函数同名，`mcp_runner.UNLOCALIZED_TOOLS`（MCP 名）。
2. **新 CLI 命令**打印结果 → 经 `_localized`，或进 `cli.UNLOCALIZED_COMMANDS` 并说明为什么（AST 守卫）。
3. **新报告格式 / 渲染路径** → 经 `localize_document` 后再落盘；PDF 字体候选在 `renderers._PDF_FONT_CANDIDATES`（简 / 繁各一组
   常规 + 粗体，`_register_pdf_fonts` 注册），新字体必须先核字形覆盖（简体用的 Songti SC 缺 966 个繁体字，直接拿来渲染繁体会出方块）。
   `data.knowledge_context`（用户自备知识库的原文）在 `data` 下、按规则不转——那是用户自己写的字，原样给 AI。
   报告文档走 `localize_document`（**黑名单**：除 `_DOCUMENT_MACHINE_KEYS` 外的字符串都转）——新加的位置 / 类型键（如盘图的 `branch`
   `gua`）必须登记进去，否则繁体报告里格位对不上（v0.43.1-dev）。
   渲染器自己写死的标签（目录 / 完整盘面 / 页脚…）一律包 `t()`（`renderers._labeler`）；**已转过的文字绝不再转**（不幂等：萬里 → 萬裡），
   所以技法依据报告交简体原文给 `render_report`，生成人读版 / markdown 后整体转一次（v0.43.0）。
4. **新技法 / 新术语** → 用 122 技法真实输出跑一遍残差（看术数字是否被转成普通义）：术数字的普通义例外进
   `horosa_char_rules.json` 该字的白名单（偏离上游要写 `deviations`），其余字的词组错进 `horosa_s2t.txt`，并补金样（`GOLDEN`）；
   `test_every_character_rule_is_well_formed_and_takes_effect` / `test_every_term_table_entry_is_well_formed_and_takes_effect` 保证每行都生效。
   **上游改了 `hantRules.js`** → 上游比对测试会红：把新规则并进来，或写进 `deviations` 说明为什么不跟。
5. **接受段名 / 键的新入参** → 用 `canonical_name(value, 该技法的词表)` 对回原名（`test_every_section_title_survives_a_round_trip`）。
6. **升级 OpenCC 字典** → 从新 sdist 原样拷贝、刷新 `SOURCE.json`、用官方 opencc 重生成 `tests/fixtures/textscript/opencc_reference.json`。

## 5. 新增技法 / re-vendor（集成决策树 + 布线清单）

### 5.1 同步健康判据与四分决策树

**同步健康的权威判据（v0.31.0 教训）**：`AI_EXPORT_SETTINGS_VERSION` 锁步**不可信**——上游可以加段
不 bump 版本（v3.9.5 给 horary +9 段、常量原地 56）。判断是否漂移只认两个：
`verify_upstream_sync.py --require-upstream`（sentinel sha256）与
`verify_export_section_baseline.py --source upstream --require-upstream`（段级、preflight 同款）；
裸跑默认参数在这类失败上**恒绿**。手工件（curated 子集 / 声明了 `derived_from` 的 bespoke 抽出件）不走
流水线，靠 `vendor_manifest.json` 里的**源 sha 戳**看守：上游源一动，`--from-manifest` 与
`verify_upstream_sync` check 3 即红，逐一与上游现函数对过文本后
`revendor_core_js.py <src> --restamp <条目>` 才灭（v3.9.4 六亲两格就是在没有这条边时静默滞留了四轮）。
「caller 旧于 vendored 依赖」是它们的专属漂移形态。

**手抄件不在清单里（v0.46.0 教训）**：vendor 清单只看守 `horosa-core-js/src/vendor` 的**文件**；skill 侧手抄的上游逻辑（Python
移植、`tools/*.js` 胶水、写死的缺省 / 文案 / 常量表）是第二份真相。重钉上游前必须
`HOROSA_SOURCE_ROOT=… uv run python scripts/audit_upstream_ports.py --scan --from <旧 pin> --to <新 pin>`：新旧上游之间代码变了、
且被 skill 提到的每个上游名字（扫 Python、core-js tools|shared，v0.53.0-dev 起含报告盘图 `app-charts/adapters`）都要在 `contracts/upstream_port_audit.json` 有结论（no_port / port_unchanged / ported / reviewed），
台账审到的 pin == 记录的上游 pin（preflight 硬闸）。**v0.47.0 起也按文件**：手抄常只写「照 utils/preciseCalcBridge.js 的 …」而不点出
改了的内部函数（v3.13.1 冬至日柱订正改在 `fillJieqiDayGanzhiFromLocal`，名字级扫描零信号），所以 `Horosa-Web/` 下（前端 / Python
后端 / Java / flatlib）两 pin 间改过、且文件名被 skill 引用的每个文件也是一条 `file:<路径>` 命中，同样要结论。扫描 0 hit 时先跑上一区间做对照（v0.47.2-dev），证明扫描器真在工作。**公开克隆不能 `--depth`**（`bazi_pithy` 的 `generated_at` 取文件历史，生成脚本已拒绝浅克隆），且缺 dist-file / node_modules：本地上游 == 公开远端时同步与 `--scan` 用本地。手抄表配逐值源码锚（`tests/test_sync313_ports_guard.py`），日期运算移植配
vendored JS 差分测试。**后端把算法挪到前端**（v3.13.0 删 `yearsystem129.py`）时，grep skill 里该字段的每个读者——照读旧字段
只会 ok=true 地返回「无数据」；优先整份 vendor 上游前端模块而不是重抄。手工件逐字搬了**多份**上游文件的，在条目上加
`also_derived_from {上游路径: sha256}`，每个源各自比戳（`--restamp` 一并重记）。

**v0.51.0-dev 补三条**：① 上游发布说明里每条「结果会变」都要能指到一条会因此变红（或本轮新增）的值级用例——verbatim 文件重渲染后
结果变了、基底零信号（九星值日改日紫白）是常态；② bespoke / curated 件 `--restamp` 前对每条声明的偏离问一句「上游这一版修了吗」，
修了就退役偏离（注释里「重抽时必须保留」会变成误导）；③ 派生键（`<x>zeri` 之类）换了基底，用「命中时刻在未来」的盘跑一次 live，
看基底有没有只在过去时刻才出的条件段（印度择日 [过运×大运联动]）。

🔴 **跟没跟上，以「直接跑上游的代码、逐段比」为准（v0.58.1-dev）。** 端口审计只看得见名字，看不见三样：写在页面组件里的请求缺省值、住在组件里的正文拼装函数、
上游在 Java 里对结果的再加工。`tests/upstream_run.mjs` 在 node 里直接跑上游模块，`test_upstream_mount_parity.py` / `test_upstream_page_parity.py`
拿两边对同一张盘的正文逐段比（要起 vendored 实例；怎么跑见 OPERATIONS「直接跑上游的代码，逐段对照」）。规矩：
- 页面与「AI 挂载」不一致时跟页面；上游自己的 bug 只上报，不偏离也不跟着崩。容许的差别写在 `tests/app_mount.py` 的名单里，每条带理由。
- 正文能由上游原函数出的就 vendor 原函数，别再手抄 Python；手抄一次，上游改一次就落后一次。
- 上游每个设置项都要在指引或入参说明里出现过（`test_upstream_options_are_told.py`）；对得上缺省不等于开关是活的，`app_mount.py --every` 把每个值各拨一次。
- 端口审计的结论写证据：哪条对照跑过它、还是逐字件、还是只撞了名字；没跑到的逐个看新旧代码再下结论。
- 比新旧盘图包时要用旧包的**真拷贝**：软链接会被 node 还原成真路径，两边其实都在用新包，33 张图「全同」就是这么来的。

**并行同步的合并纪律（v0.51.0-dev）**：不要擅自大规模并行派 agent（额度是用户的，断了所有批同时停在半途；v3.14.0 同步十二批全数
因 429 半途而废）；默认集成者串行做。确需多批时：`vendor_manifest.json` 冲突一律三方 JSON 合并（以 merge-base 判谁删了条目，
文本合并会把被删的条目加回来）；「两边都留」解冲突后立即 `ast.parse` 每个改过的 Python 文件（冲突块边界跨语句时会吞掉 `]` / `}`）；
每批合入后立即跑该批离线 + live 用例再合下一批；生成件（provenance、工具数、预算、镜像、语料基线）全部合完后统一重生成——
`bump_version.py --tool-counts` 从 README 正文认「旧数」，并按判官的登记表（`verify_docs_sync.claim_rows`）把技法 / 平铺 / 全量 / 知识库 / 基准用例数
一次改成真值（v0.57.1；之前从预算基线认旧数，先刷基线就一处都不改）。同一处上游改动被两批各移植一遍时留一份、另一份的守卫改指留下的名字。

**四分决策树**（新技法先归类，再动手）：

1. **后端已有 `/predict/*` · `/astroextra/*` 端点** → Python：`_call_remote` + Python snapshot builder；
   端点进 `_PYTHON_CHART_ENDPOINTS`。（端点是新版 runtime 才有 → 先 `sync_vendored_runtime_sources.sh`
   重同步 `vendor/runtime-source`；live 星阙实例先于 bundled runtime 可用是正常现象。）
2. **前端逻辑但只读已算好的 chart 数据** → Python 移植（复用 `_astro_msg` 等）。
3. **前端算法重 / 重推导风险高**（如 balbillus 247 行递归削减）→ **verbatim vendor JS**，import 指向
   shim/stub（如 `progConst.js` 仅 7 经典行星 + `LIST_SIGNS` + `AstroTxtMsg`，避免 vendor 1128 行
   AstroConst）；经 JS tool 按 `technique` → builder map 分发（`progextra` 模式）。
4. **整棵纯逻辑子树**（卜卦/择日 divination ~3200 行，无 React/antd、只有相对 import）→ 整树 vendor +
   一把正则给所有相对 import 补 `.js`（Node ESM 要显式扩展名）；薄 JS tool 调 `runHorary`/`runElection`；
   Python 铸 **traditional** chart（`tradition:1, predictive:0`）并把**整个** `/chart` 响应作为
   `payload.chart` 传入——`buildFacts(result)` 读 `result.chart.objects`/`result.objectMap`/`result.aspects`，
   只传 `chart.objects` 会崩。

### 5.2 vendoring 变换规则

**vendoring 变换规则**：

- **ken formatter 再同步**（dunjia/taiyi/jinkou）：拷星阙**全文件**，只做 headless 变换 = 兄弟 import 补
  `.js`；删 3 个后端 import（`request` / `{ServerRoot,ResultKey}` / `{buildKentangEndpoint}`）；**只**删
  `fetch*Pan` 网络 helper；**保留** `normalize*` 叠加函数。后端返回的「整段 sections」不许旧习惯性丢弃
  （taiyi 13 段解读曾被 `sections: undefined` 整体丢掉）——排查法：抓 `js_client.run` 实收的
  `ken_response` grep 段名，再决定透传还是重 vendor builder；透传段按「条件段双登记」处理。
- **数算 verbatim vendor**（canping/heluo）：整体照搬，仅两处改动 = 兄弟 import 指向 vendored 拷贝 +
  JSON import attribute（漏了 raw Node 报 `needs an import attribute of type: json`）。静态 / 动态相对 import 的 `.js` 与
  JSON 属性都由 transform 机械补齐（动态形态 v0.40.0 起；懒加载路径漏补时 loadcheck 恒绿、调用才空）。
- **闭包提取三陷阱**（六壬毕法/占断向导、政余格局这类纯模块级闭包，零 `this.`/React）：
  ① **常量引用与函数引用分开清点**——漏 `JiaZiList` / `ERFAN_SU_TO_BRANCH` 这类 module-level const →
  静默 `ReferenceError` 被 try/catch 吞掉 → 结果 null 无报错；② `SZConst.js` 在模块加载期读
  `localStorage` → **硬编码 no-op shim**（Node 25 实验性全局 localStorage 无 flag 会 throw，别探测
  `globalThis.localStorage`）；③ `AstroText.js` 的名称表用 `AstroConst.*` 常量做键 → shim 必须补齐闭包
  查到的每个 planet/node/point（含 `SignsProp` 这类表——v0.11/v0.13 两轮都栽在这）。draw-only import
  （GraphHelper/helper/LRShenJiangDoc）用 no-op stub 替换。vendor 后必须 `node -e "import('...')"`
  load-check **加**真数据整链跑（load 过 ≠ 真盘不崩；追 refCtx/三传是否真的非 null）。
- **stub 审计**（v0.40.0）：`stub_import` 之后，被 stub 掉的 import 绑定若仍被保留代码引用、且 stub 自身没定义同名
  绑定，`revendor --check` 即报 ⚠（`_stubbed_names_still_used`）——`LiuRengMain.js` 把 `ChuangChart` stub 成空，
  `buildSanChuanData` 的 `new ChuangChart` 抛 ReferenceError 被 try/catch 吞成 null，六壬择时对任何条件零命中。
  真不可达的引用（UI 草稿恢复链里的 `DateTime`）用「stub 定义同名、调到即抛明确错误」的类声明出来，不留空 stub。
- **curated 常量文件**（如 `vendor/liureng/LRConst.js`）：上游全文件 import 了 headless 不存在的路径时，
  **只追加新增的纯常量**，不整文件重 vendor；条目必须带 `upstream_sha256`，上游改了该文件就把子集里的每个
  值重新对一遍再 `--restamp`。**bespoke 抽出件同理声明 `derived_from`**（抽自哪份上游文件）——不声明它就
  对上游漂移永远失明（`zwLuckItems.js` 的干支年基准修正曾靠人读 release note 才补上）。
  **sha 看守不比内容**：`--restamp` 只证明「有人看过这一版上游」，不证明改动进了副本（v0.40.0：`SZConst.js`
  restamp 在 0604fa41 却仍是上游早已改掉的「魏」）。所以**能表达成「上游全文件 + 声明式 deviation」的手工件一律改
  verbatim**（truncate_before / stub_import / replace_text / import_redirect，`_reexport_required` 自动补调用方要的
  export）——`suzhan/SZConst.js`、`tongshefa/TongSheFaCore.js` 即此例；curated/bespoke 只留给真正的子集与重写件。
  **子集被新 vendor 的逐字件用 `import * as` 引用时**，取不到的成员只是 undefined、加载照样过（v0.53.0-dev：逐字的
  `utils/derivedAstroLabs.js` 用 `AstroConst.DESC / IC`，子集没有 → 重置盘四角对照只剩两行）。`npm test` 的 loadcheck 逐文件把
  `NS.名字` 对上目标模块的导出，缺了即红；补子集时按上游原序逐值抽取。
- **移植上游的一段正文逻辑时连同外层门一起读（v0.53.0-dev）**：量化盘 [虚星参考] 当初只抄了块内条件、漏了 buildHamburgLines 入口的 showHamburg 门，缺省调用多出一段。
- **家族共享的隐藏旋钮放 mixin，不进 `BirthInput`**：广告层以「不在 BirthInput」判定子类自有字段，塞进 BirthInput 的键会把各子类
  已广告的同名键静默踢出 tools/list（v0.40.0 `after23NewDay` 事故，见 LESSONS）；用 `_ChartDayBoundaryKnobs` 一类 mixin + `ADVERTISE_HIDDEN`。
- **vendored JSON 数据与 `.js` 同等登记**：`horosa-core-js/src/vendor/**` 下每个 `.js` / `.json` 都必须在
  `vendor_manifest.json` 有条目（verbatim 对 JSON 即逐字节比对上游）；`test_every_vendored_js_and_json_file_is_in_the_manifest`
  守。v0.40.0 前 32 份 JSON 只登记 1 份，上游 v3.11.0 改 `hellenisticData.json` 日/月中年（39.5→69.5/66.5）零信号滞留。
  Python 侧若手抄了同一张表（如 `predictive_text.PLANETARY_YEARS`），测试要与 vendored JSON 互锚。
- **重同步 `vendor/runtime-source`**：`sync_vendored_runtime_sources.sh` + 显式 `HOROSA_SOURCE_ROOT`
  （对上游 READ-ONLY）。脚本拷的是上游**工作树**、把 HEAD sha 写进 `contracts/upstream_python_requirements.txt` 首行；上游 HEAD 有未推送提交时 pin 不能前移（`--write-state` 的 `pin_to_record` 拒写），首行要改回记录的 pin（`test_requirements_provenance_header_names_the_recorded_upstream_pin`，v0.47.0）。**顶层共享件必须显式补**：上游把子逻辑上提为 vendor 根级单文件时（如
  v3.5.0 全年份域的 `Horosa-Web/vendor/kin_year_domain.py`，被 16 个 ken/神数 引擎懒 import），逐引擎
  目录枚举的 sync 清单会漏它 → 重同步后**域外（BC/远期）请求静默 500**。守卫 =
  `verify_vendor_runtime_sources.py` 断言该文件 + vendored aiExport `AI_EXPORT_SETTINGS_VERSION` **等于** `MIRRORED_UPSTREAM_AIEXPORT_VERSION`。
  上游 v3.12.0 起 `aiExport.js` / `aiAnalysisContext.js` 是**门面 + 同名目录**（版本号与预设段在 `aiExport/presets.js`）：读源码的脚本与测试
  一律读「本文件 + 该目录」（`scripts/_upstream_preset.read_aiexport_source`，测试里 `read_facade_source`），只读门面会读不到实现。
  vendored 的 `aiExport/` 整棵进 `verify_upstream_sync.SENTINEL_TREES` 逐文件比对（v0.46.1）——sync 脚本每加一条 rsync，守卫同一提交里加同一棵树。
  raw vendor 起 chart 服务**不再 hard-fail**：`kentang/registry.py` 现用 `_LazyMountedService`
  （默认 `HOROSA_KENTANG_LAZY=1`），缺引擎只在首请求时响亮 500 + 下次重试；18 个 mount 引擎均在
  vendored 集内，无需再手打 graceful-kentang-mount 补丁（打包脚本仍对 staged 拷贝保留该分支以防旧树）。

### 5.3 布线清单

**布线清单**（每个新技法照单走完）：

1. `schemas/tools/<族>.py` 输入模型（v0.41.1 起按技法族分模块，`__init__` 显式 re-export；神数用 split 年月日时分 + `options` passthrough 的 `ShenShuInput` 模式；
   `BirthInput` `extra="allow"`，声明字段主要为 discoverability + guidance）。
   枚举旋钮挂 `Vocabulary`（§4.4「入参」段）；date / time / zone / 经纬度 / 性别 用标准键名就自动进逐字段校验（`tests/test_input_fields.py`
   的全目录用例按 schema 推字段种类，新技法自动覆盖）；结果随性别而变的技法登记进 `api/tools.GENDER_DEPENDENT_TOOLS`。
2. `service/runners/<族>.py` 里加 `_run_<技法名>_tool(payload)`（mixin 方法；跨族只经 `self.` 调）。按这个名字写就会被 `_run_local_tool` 分派，不用改 `api/tools.py`；只有方法名或参数不同才进 `_LOCAL_RUNNER_OVERRIDES`（`tests/test_local_tool_dispatch.py` 把全部本地工具解析一遍）。远端端点进 `_PYTHON_CHART_ENDPOINTS`；ken-backed 加 `_require_ken_pan`。
3. `engine/registry.py` TOOL_DEFINITIONS 注册；`router.py` 分派词做互斥检查（**卜卦含「卦」字**：梅易/卦
   分支必须排除 卜卦/horary/起卦/占问 短语，否则「卜卦问婚姻」误路由 `gua_desc`——同类新词照此办理；「周日小限」含「小限」
   要从 profection 排除、`jay` 是 `jayne` 的前缀不能单列、「推运图」这类字面泛化的名字只在没有更具体命中时兜底，v0.47.0）。
   路由语料 `contracts/router_corpus.json` 每个新工具至少一中一英两例，`verify_router_corpus.py --update-baseline` 锁住。
4. 导出契约：`exports/registry.py` preset **逐工具**对齐 builder 实际产段（权威清单 = `aiExport.js` 的
   `EXPORT_TECHNIQUES` + `EXPORT_PRESET_SECTIONS`，不是组件目录；照抄会多列 UI-only 死条目、漏列真产段）。
5. **条件段双登记**：可能不出现的段**同时**进 preset（出现时不算 unknown）**和** `AI_EXPORT_OPTIONAL_SECTIONS`
   （缺席时不算 missing）——单进 optional 不够（`exports/parser.py` 的 optional 处理）。段名不一致走
   `map_legacy_section_title`，快照 byte-identical，不改 vendored builder。
   **按 spread 派生的键（择日十技法 `<x>zeri` = 基底段表 + 择时三段）optional 集必须与段表一起从
   基底继承**（`ZERI_DERIVED_KEYS` 一处定义、两处循环）——只继承段表会把基底的条件段升格成派生键的
   必出段，离线全绿、live 才报缺段（v0.34.0+ 台账）。
6. 离线 fakes：`FakeClient`（HTTP 桩，覆盖新端点）+ `FakeJsClient`（新 JS tool handler）返回**真内容**
   —— 禁裸 `无` 段、禁 `generated_template` 回退；段头从真 preset 取而**不手抄**（手抄段头是「桩比真实
   响应更简单」的亚型，段头一改桩就悄悄对不上而测试照绿）。桩管形状，值级真相归 selfcheck 金标。给桩加字段前先在真实例上确认这个键真的存在（v0.51.0-dev：地占桩多了 `questionTypeZh`，离线「事业」、真机「career」几个版本没人发现）。
7. 测试三层：离线契约（全技法可调、export clean）+ live `@requires_chart`/`@requires_runtime` + golden/
   export-fixture。kinastro-9 无 live 测试 → 离线 + in-process srv（**中立 CWD** 跑，别 `cd $HW`——
   本地 `astropy/__init__.py` 会 shadow PyPI astropy）。
8. 版本与文档：工具数、知识库计数、基准用例数都跑 `scripts/bump_version.py --tool-counts`（改写全部登记过的声明并重渲镜像；新写一处数字就登记进 `verify_docs_sync` 的声明表），再 `verify_mcp_list_budget.py --update-baseline`；README×2 全景表加行 + SKILL.md 工具路由加意图行
   （CI `verify_docs_sync.py` 因缺行而红）；「段补到既有工具 ≠ 新工具」——工具数徽章不动，测试数照更。
   README 的五张图（`docs/assets/readme/*.svg`，明暗两版；架构 / 一次调用是 `readme_dd.py` 画的中英同图，其余分中英）是**生成件**：技法 / 客户端 / 知识库数一变就跑
   `uv run python scripts/gen_readme_diagrams.py`（门类数取自 README.md 的技法分组表，加行进对的组）；不重跑则 `check_readme_diagrams_generated` 红。
   （v0.56.0）架构 / 一次调用两张按 diagram-design 版式画（`readme_dd.py`：≤ 9 节点、直角连线、标签遮罩离线 8 px、中文 ≥ 12 px）；改图时把它自带的
   两个检查脚本（self_check.py / verify_geometry.py，第三方、不进仓）拉到 scratch 跑，但后者不认 16 px 高的中文遮罩——这一条靠 `bilingual_problems` 测试兜。
   社交预览图 `docs/assets/social-preview.png` 与真实盘图 `docs/assets/shot-*.png` 是位图：源在 `docs/assets/src/`（`social.html` 在 COUNT_DOCS 里，数一变改源再跑
   `sh docs/assets/src/render.sh` 重渲，并提醒维护者重新上传社交预览）。用 `gh api markdown` 核 README 渲染时用 `mode: markdown`——`gfm` 是评论模式，软换行变 `<br>`。
9. **正文整份出自 JS 引擎的技法不降级**：`js_engine.*` 原样上抛，空正文走 `service/_context.py::require_js_snapshot` 报 `tool.<技法>_engine_failed`
   （v0.57.1：塔罗 / 择时曾回 ok=true + 一整份占位假报告）。`_degrade` 只给「盘还在、少一段」的附加段用。守卫 `tests/test_js_core_failure.py`。
   **勿静默回退**：解析失败一律 raise 结构化错误，不许换默认值蒙混（`zone` 认不出 = `tool.invalid_zone`，曾回落 +08:00）；快照失败要报错或记降级，
   不许裸 `except: pass`。同族陷阱：`f"{response.get('x')}"` 键缺失时产出字面 `"None"`（6 字符真值串）——
   先判空再格式化，`f"{... or ''}"` 只有显式 `or ''` 才安全。
10. **算源声明**：`contracts/technique_provenance.json` **只由** `scripts/gen_technique_provenance.py` 生成
    （契约 == 生成器输出，`--check` + `test_technique_provenance_generator.py` 守；别手改契约——经 helper 间接调用的
    证据写 `EXTRA_EVIDENCE`、逐工具说明写 `NOTE_OVERRIDES`，v0.40.0 前手改的条目重跑即丢）。
    `verify_technique_provenance.py` 不声明即红；ken-backed 必须真调 `_require_ken_pan`。技法依据卡按它标注「这盘是谁算的」。
    共享 runner 表 `SHARED_RUNNER` 写错名字 = 扫不到证据 = 被兜底成 `local_data`「不起盘」（v0.41.1 前 keypoints / lunationphase /
    triplicityrulers 就这样挂了两个月）；生成器现在对非空值断言存在，一行转发的 runner（如 balbillus）也要映射到真正干活的那个。
11. **导出键**：`TOOL_EXPORT_TECHNIQUE_MAP` 由注册表派生，导出键缺省就是工具名，新工具自动进 bench。只有导出键与工具名不同才进 `_EXPORT_TECHNIQUE_OVERRIDES`：漏写时键不在 `AI_EXPORT_TECHNIQUES`，解析抛 Unknown 被吞成 `export_snapshot=None`，`test_every_business_tool_is_in_export_technique_map` 守这一条。

12. **值级金标 + 边界纪律**（v0.33.1 · issue #15 家族，原文见 LESSONS）：**跨边界不改键**（原样透传是
    唯一被证明安全的形状；改键必在 `contracts/js_boundary_contracts.json` 留豁免与理由）。**每个本地 JS
    技法至少一条值级金标** —— 钉具体算出值而非段头/行数，期望值带权威来源注释，并附**负向对照**（把
    bug 改回去，金标必须红）；棘轮 `contracts/value_golden_debt.json`。金标块必须**调用**从 `src/tools/<名>.js` 导入的名字
    （标题、注释里出现技法名不算；只测 vendored 函数不算接线），无 runner 的辅助模块走 `covered_via`；`selfcheck.mjs` 的 async check
    放在哪都行（收尾前再等一次 pending）。参数接线**锚到引擎自带的词表**
    （`HORARY_PARAM_BY_KEY` / `ELECTION_PARAM_BY_KEY` / `BABYLON_SCHEMES`），不手抄会漂移的清单；认不出的
    键回执 `data.params_ignored`。**错误信号每上一层都要有人接**（JS 结构化错误 → Python enricher →
    `_warnings`）。统一判据：「改这个参数，结果必须变」。守卫 `verify_js_boundary_contracts.py` /
    `verify_value_goldens.py` / `verify_silent_returns.py` / `verify_schema_knob_wiring.py`——
    每把都要用**真 bug 注回去**验过：「守卫跑绿」≠「守卫抓得到它声称防的那个 bug」。

13. **re-vendor 抽壳纪律**（v0.34.0 · 上游把纯逻辑与 React 放同一文件时）：依赖闭包**按「已 vendored
    即停止节点」算**（天真闭包会把整个 UI 壳拉进来，数字差一个数量级，容易误判成「这支做不了」）；
    剥壳用 `truncate_before` 的**正则锚点**而非手抄（手抄件会静默落后 —— 仓里手抄的
    `buildSanChuanData` 比上游少一个参数）；截断必须跑在孤儿 import 清理**之前**（孤儿判据是
    「符号还用不用」，截断正是改变正文那一步；放后面则 UI 专用 import 全留下 → 加载即炸，
    而 re-vendor 看起来成功）。新技法接线后必查三处易漏：registry 的 `execution`
    （标 remote 会让通用远端路径抢先接管、runner 一次都不跑而工具照回 ok=true）、
    `AI_EXPORT_TECHNIQUES`（有 preset 不在表里 → parse 抛 Unknown 被吞成 export_snapshot=None）、
    provenance 分类（**兜底类别永远是「待人工确认」，不是「默认正确」**）。守卫报出的债务先问
    「是不是某笔已入账基底债务的继承」——解析器盲区造出的**假债务**会诱使人 `--update-baseline`，
    把常绿检查一次腌成永久噪声。

14. **手册随技法走**（v0.35.0）：上游每个技法页都有一册 `components/help/<X>HelpDoc.js`；技法上架的同一
    change 里把它加进 `gen_knowledge_packs.py::HELPDOC_DOMAINS` 并重跑生成器提交包——生成器对「既未收割
    也未明文排除」的手册 FAIL，`test_whitelist_and_packs_on_disk_are_the_same_set` 锁白名单与产物同步。

15. **新客户端 / 新传输的布线**（v0.37.0）：广告层默认**可移植**（每属性恰一个标量 type、array 必带
    items、无 `default/title/x-*`、不写 `additionalProperties: true`）—— 严格客户端见到违例是拒**整张
    工具表**，症状是「这个 server 在某某客户端里一个工具都没有」，不是「某个参数不好使」。
    每次 service 调用必须**卸载到工作线程**（FastMCP 1.x 不替你做，`async def` 里直接调同步体
    = 整个事件循环被占住）。分段循环必须 `_progress_tick`（既报进度也是取消检查点）。
    `maxSpanDays` 是**上限**不是旋钮，只能调低。上限承诺的窗口必须在墙钟内跑得完：本地区间扫描那一次 JS 调用包在
    `engine_timeout_at_least(天数 × _ZERI_SCAN_SECONDS_PER_DAY)` 里（只抬不降，封顶 540 秒，低于客户端配的 600 秒），
    改窗口上限或每天预算时拿最慢平台上最重技法的实测「秒 / 天」核一遍（v0.49.1-dev：三式合一 0.9 秒 / 天）。新增客户端格式时同批更新 README×2 的
    Works-with 矩阵，并在 `client check` 的 `_client_config_locations` 的路径表里登记它的配置文件位置（三个 OS 各一行，
    Devin 那样的改名旧路径留作候选）。（`tests/test_client_lockstep.py` 锁，见下条。）

16. **新客户端 = 一行事实 + 锁步（v0.41.0）**：v0.41.0 起新客户端写成 `clients_extra.EXTRA_CLIENTS` 的一行（路径 / 根键 / 条目字段名 /
    超时字段与单位 / 只能用环境变量设的超时进 `notes` / 只转发部分环境的进 `passthrough_env`），再在 `skill_install.CLIENT_SKILL_DIRS`
    **显式**登记它读的那一个 skills 目录；`tests/test_client_lockstep.py` 把每个键钉到 lane（`verify_runtime_live.CLIENTS`）、生成器各表、
    README×2 矩阵、示例索引、`setup --help`、第三方事实台账。只写**用户级**文件（项目级 `.mcp.json` 被多家共读，别家的字段会写进别人的配置）；
    没有文档化用户级文件的（TRAE）打印导入链接、不猜路径；文件里可能有用户别的内容且格式我们读不全的（dsh）只生成独立文件。
    原 9 家仍按下面的三件套维护。
16a. **新客户端 = 三件套（v0.38.1 B2；v0.41.1 起这些表与函数住在 `client_config/`——`locations` / `merge` / `audit` / `payload` / `openclaw`，命令仍在 cli.py）**：① `CLIENT_PLACEHOLDER_WHITELIST` 里登记它**真的会展开**的 `${…}` 变量（按它的官方文档，
    不按别家的），`client check` 只放行这一表；② `_client_config_locations` 的路径表（全局 + 项目级，按 `_project_root()` 而非裸 CWD；
    Windows / macOS / Linux 三形状 + 它自己的覆盖变量如 `CODEX_HOME`）；③ 它的 per-server 超时 / 环境转发规则写进生成器**并**写进
    `client check`（Codex `startup_timeout_sec`/`tool_timeout_sec` + env 表两个绝对根；Cline / Zed `timeout`（秒））；同时加进
    `verify_runtime_live.CLIENTS`（全部客户端——v0.41.0 起 25 家——在真机 lane 上 `setup` 一遍）与 README×2 矩阵行。配置文件允许注释的客户端（Zed / VS Code）
    走 `jsonc.upsert_server_entry`，绝不整文件重排。

**审计前置**（补「未同步技法」缺口前）：先 grep 仓内**明确排除项**，再确认候选的
`buildXxxSnapshotText` 是纯 `chart/data→text`（无 canvas/DOM/上传/点击依赖），过了 headless-readiness
闸再动手。上游有 engine 文件 ≠ 可进公开 skill。
**反过来也要查**：排除理由会过期。`fengshui` 因「户型图 + 点位」整技法排除了二十多个版本，其实那只是页面的一半；理气 18 派
（`computeLiqi` + `buildSnapshot`）是纯计算，上游自己的 AI 工具早就在无头调用它（v0.58.0 补上）。同步时把每条排除理由对着
上游 `utils/aiTools/tools/` 重读一遍：上游 AI 助手能调的，就是能 headless 的。工具里的**选项**也一样：合盘早有 `modes`（八字合婚 / 紫微合盘），
我们只接了西洋那门，路由还回「目录里没有」。

17. **re-vendor 前先对 pin，`src/shared/` 只放上游没有的东西（v0.40.0 复审）**：① `git -C <Horosa-Public> branch --contains <pin>` 为空 = 上游改写了
    历史（v3.11.2 把三个修复并进发布提交），逐文件核旧内容是否保留，别信 `diff pin..HEAD` 的文件数；② `horosa-core-js/src/shared/` 只许 allowlist 里
    的自写件（`tests/test_core_js_shared_provenance.py`），basename 与 manifest 里任何上游文件同名即红——`localNongliAdapter.js` 的近似公式在那里躲了 4 个月，
    revendor 的路径推断还会把上游 import「relocate」到它身上；③ 上游 HelpDoc / 数据改了就重收割知识包（`gen_knowledge_packs.py` 读 HEAD blob）。

### 5.3.1 问句里点名的东西必须到得了引擎（v0.58.0）

**只想先接上游几个新文件、整树不前移**：在 `vendor_manifest.json` 那几条上写 `ahead_ref: <公开提交>`（v0.58.0 灵签 / 姓名学 / 五运六气）。pin 前移到包含它时
对照会报错，把键删掉、`verify_export_contract_mirror.py` 白名单里对应的条目也删掉。**出生数据是用户本人的**：看别人的名字、给孩子起名时不许拿来填性别或姓名。

分派不止选技法，星、时段、卦、牌组、合盘门类都要写进入参（`engine/named_in_question.py`、
`dispatch_plan` 的 `query_window` / `_apply_luck_period` / `_apply_named_bodies` / `_apply_pair_modes`），并在 `warnings` 说明取自问句；
显式入参优先。表被截断要说到哪为止。嵌套进别段的小标题写 `· X`：`[X]` 与 `【X】` 都会被导出解析器切成并列段。
农历日子与节日（`engine/lunar_in_question.py`）、目的地城市（`places_in_question.py`）、史书与名人条件（`lookup_question.py`）同理。
检索库里存什么字形就按原词 / 简 / 繁三种查。**猜测性的路由规则（「X 的出生时间」= 名人）一律放在所有点名技法之后、`not selected` 才走**。
**schema 里标可不填的字段，要有一条不填的用例打到后端**：`nongli_time` 缺 `lat` 曾回 HTTP 500。后端回了 HTTP 错误码 = 它在运行，
恢复话术说「查入参」，不说「没起来」。条件段没触发就不出现（名单在 `absent_conditional_sections`），「未返回」只留给真失败。

🔴 **给了却没用上，一定要说（v0.58.1-dev）。** 自由对象（`options`、条件树、筛选）里的键和值不过 schema，最容易无声失效。三种情形各有去处：
读不懂 → 报错并列出可用值（`tool.<技法>_invalid_option` / `tool.invalid_option`）；写法不同但认得出（「唐朝」→「唐」、「或」→ `any`）→ 按库里的写法用并说明；
读得懂但本技法不用（给本命盘传 `datetime`、拼错的 `options` 键）→ `service/api/option_notes.py` 加一条说明。绝不取缺省值当作用户选的。
只给了细项、没给主项（风水只写某派的 `laiLong`）不算给过主项。

**起盘时刻、历法各在入口说清（v0.58.1-dev）。** 一个技法有几种盘就有几个时刻，判读段要取**那一种盘**的时刻（世俗盘十种，`MUST_HAVE` 钉每种必出的段）；
`ad: -1` 是公元前；出生晚于起课就没有行年，要说明而不是照给；多行所问先并成一行，否则正文里会多出一个伪段（`ONE_LINE_KEYS`）。

## 6. 打包不变量（offline runtime packaging — 每条都咬过人）

- **运行期要读的仓内数据文件必须随 wheel / MCPB 走，代码不许假定源码树布局（v0.40.0 审计 P1）**：`parents[3] / "contracts"` 在 wheel 安装后指向 site-packages 的父目录，Jev enforce 因此在 v0.39.0 出货版里永不生效、技法算源恒「未标注」。三件套：pyproject `force-include` 进包内副本（`horosa_skill/contracts/`）、`horosa_skill/contracts_locator.py` 先源码树后包内副本、`scripts/verify_wheel_contents.REQUIRED_ENTRIES` 锁条目；MCPB 的 `.mcpbignore` 写 `/contracts/*` 再反选文件（父目录整体忽略时反选无效）；Dockerfile 要 COPY force-include 的源路径（`tests/test_dockerfile_matches_wheel_includes.py` 守）。
- **排除集四处同加，SQLite 日志侧车不是源文件**（v0.35.0）：`*.sqlite-wal/-shm/-journal` 是上游进程打开库
  留下的运行期文件，git 不跟踪、磁盘上有；sync 脚本 RSYNC_FILTERS、`verify_upstream_sync` TREE_EXCLUDE_SUFFIXES、
  `package_runtime_payload.sh` 与 windows/linux builder 的 `rsync_copy` 排除集**必须同时**列出它们——只在
  一处排除，剩下三处要么对着干净树恒红、要么把侧车打进包（首版 v0.35.0 darwin 包就带过一对）。
  以后排除集加任何一项，都在这四处同加——外加 JS 引擎资产的 `build_core_js_asset.EXCLUDE_PATTERNS`（与 `RSYNC_FILTERS` 由
  `tests/test_core_js_asset.py` 锁步）。跨树比对/preflight 的输入一律用上游 **HEAD 的干净 checkout**。
- **flatlib 必须活过 strip**：`package_runtime_payload.sh` 保留 `flatlib-ctrad2/flatlib` 拷贝行，
  否则 bundled chart 服务 `ModuleNotFoundError: No module named 'flatlib'`。
- **python-strip 先 `-prune` `site-packages`** 再删 `test`/`tests` 目录：删了 `site-packages/astropy/tests`
  → kintaiyi `import astropy` 失败 → `/taiyi/pan` 挂载被**静默**跳过。
- **ken 依赖随包**：chart 服务在基础依赖外要 `bidict`(kinqimen)、`numpy`/`kerykeion`/`ephem`(kintaiyi)、
  `pendulum`(kinjinkou)；mac 内嵌 Python 已带，Windows `runtime/windows/bundle/wheels` 必须含。
- **`lunar-javascript` 随包**：两个 builder 都先在 `horosa-core-js` 跑 `npm install --omit=dev` 再拷贝
  （core-js 拷贝不排除 node_modules）；`verify_runtime_release.py` 两平台都必查
  `horosa-core-js/node_modules/lunar-javascript/package.json`。缺了 → canping/heluo 运行时才炸、其余照常
  启动（静默失败，只有 verifier 拦得住）。CI 同理：非 `@requires_runtime` 的 JS 测试要求 CI 先
  `npm ci --omit=dev`——新增此类测试时确认 CI 装齐了它的 node 依赖。
- **Windows `PYTHONPATH` 必含 `Horosa-Web/vendor`**（`start_horosa_local.ps1`）让 `import kinqimen/…`
  解析；两个 builder 都 bundle `Horosa-Web/vendor/{kinqimen,kintaiyi,kinjinkou}`。
- **graceful kentang mount（**仅旧树回退分支**；当前上游 registry 已自带）**：打包脚本 patch **staged** `kentang/registry.py`，跳过未 bundle 的引擎
  （`_load_service` 裸 `__import__`，缺引擎会 hard-fail 整个 chart 服务）。
- **verifier 查真文件**：`verify_runtime_release.py` 的目录性要求（`swefiles/`、`astropy/`、`vendor/kin*/`）
  必须有严格位于其内的真实文件才 pass——空目录条目不算（手工 zip 曾以空 `swefiles/` 蒙混过关）。
- **Windows builder 禁 POSIX-only 二进制**：in-payload 拷贝用
  `shutil.copytree(src, dst/src.name, ignore=ignore_patterns(*excludes), dirs_exist_ok=True)`；
  不许 `rsync`/`cp`/`tar` 回潮（`rsync_copy()` 曾让 Windows builder 第一步 `FileNotFoundError` 死掉）；
  `download()` 用 `curl`（Win10/11 自带）。
- **下载缓存跨重建保留，但必须「按解析后的 URL 键控 + `.part` 落地」**：win/linux builder 开头只清
  `PAYLOAD_ROOT`（旧代码清整个 `BUILD_ROOT`，连 `downloads/` 一起删 → 每次重建重下 JDK 180MB + Node +
  CPython，改个启动器模板也要等一小时）。缓存一旦长存，原先靠「每次删掉」白拿的两条性质必须补上：
  ① `download()` 写 `<dest>.url` sidecar，**只有 URL 完全相同才复用**——固定文件名会把首次下到的
  JDK/Node 永久钉死；② 先下到 `<dest>.part` 再 `replace`，中断的 curl 不会留下截断文件冒充缓存命中。
  故 `latest_temurin_jdk_url()` 要**解析重定向**返回带版本号的真实 URL（API URL 跨 GA 恒定，不可作缓存键）。
  回归：`tests/test_builder_download_cache.py`。
- **Windows 启动器只许用 `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` 起，禁 `DETACHED_PROCESS`**：
  DETACHED 让子进程完全没有控制台，`powershell -File` 的主机拿不到控制台就 exit 0 且不写一个字节 ——
  启动器从未运行，manager 只看到「已退出且未就绪」报 `runtime.start_timeout`，且 `launcher.log` 空、
  无任何诊断（v0.37.0+ 台账，真机隔离实验）。「活过父进程」在 Windows 上本就免费。
  guard = `test_windows_launcher_spawn_never_uses_detached_process`。
  其余 spawn 一律带 `winproc.NO_WINDOW`（v0.50.2-dev）：server 没有控制台时（pythonw / 宿主 DETACHED 起），node / powershell / netstat
  子进程各弹一个可见窗口；guard = `test_every_subprocess_spawn_passes_the_no_window_flag`（AST 扫全部 `subprocess.*`）。
  **推论**：改进程创建方式 / 启动器调用方式，CI 的 windows-smoke 验不到（它没装离线 runtime，走不到
  spawn 这一步）—— 必须在装了 runtime 的 Windows 机器上真起一次。
- **JDK 下载走 Adoptium API，禁 GitHub `releases/latest`**：temurin17-binaries 的 `releases/latest` 按
  tag 提交日期取，GA 刚打 tag 的窗口内平台二进制可能还没传完（jdk-17.0.20-ga 曾使 win/linux builder
  空手），`/releases` 列表顺序亦不可靠（老版本重发插队到最前）。下载 JDK 的 builder 一律用
  `api.adoptium.net/v3/binary/latest/17/ga/<os>/x64/jdk/hotspot/normal/eclipse`（**仅 vendor 回退 / `--resolve-latest` 路径**；种子派生的正式路径
  用 `contracts/runtime_toolchain.json` 钉死的 JDK URL + sha，构建里不解析 latest）（只指向已存在的最新 GA
  二进制，`curl -fL` 跟随 307）；guard = `verify_builder_parity.py` 断言 win/linux builder 含该 URL 且
  不再引用 `temurin17-binaries/releases/latest`。
- **kinastro 只 vendor 引擎**：`vendor/kinastro` 带 `--exclude=tools`（26MB cities 地理库对干支神数无用）
  + `--exclude={ui,frontend,docs,wiki,examples,tests,…}` → ~31MB；`ensure_kinastro_path()` 上 `sys.path`
  使 `import astro.shaozi` 解析（streamlit 已在 bundled site-packages，`@cache_data` 无 runtime 警告无害）。
- **runtime 瘦身红线**：`pyarrow`(119M)/`pandas`(40M) 是 astropy 依赖（kintaiyi 要 `astropy.units`）
  **不可删**；streamlit 被 `kinastro/astro/*` 全线 import 不可删；**只有 `plotly`(40M) 可安全 strip**
  （streamlit-only + 懒加载，headless 不触发；已验 streamlit import + cetian 快照 + astropy.units 全 OK）。
- **Windows 启动器（`runtime_templates/windows/{start,stop}_horosa_local.ps1`）保住这些加固**：
  PID-ownership 检查（期望 exe 路径必须 `[System.IO.Path]::GetFullPath(...)` 归一再比——`$RuntimeRoot`
  含字面 `..` 而 `Get-Process .Path` 是 OS 归一化的，raw `-ieq` **永不相等** → stop 变 no-op 还删 pid 文件
  → 进程泄漏；改这俩脚本后必测 stop 真杀掉双进程）、端口冲突 ~2s 快败、stale/already-running 标记
  （manager 键控的 `pid files already exist`）、**降级就绪门（issue #14）**：双活 → exit 0；chart 活 +
  java **进程已死** → 秒级 exit 0 降级并打 marker `java backend process exited` + java 日志尾（manager 靠
  该 marker 把等待截短到 ≤20s）；chart 活 + java 慢 → 300s 窗尽头 exit 0 降级（java 之后可能自愈，doctor
  会转绿）；chart 不活 → throw（真失败）。该契约与 `manager._run_start_command` 的 chart-only 降级判定
  **锁步——改一边必改另一边**。Java 带
  `-Dfile.encoding=UTF-8 -Dsun.jnu.encoding=UTF-8`（Temurin 17 pre-JEP-400，OS 代码页会 mojibake CJK jar 表）。
- **两个 `.ps1` 模板必须存成 UTF-8 with BOM，且非 ASCII 只许出现在注释行。** manager 用
  `powershell`（Windows PowerShell **5.1**）跑它们，5.1 对无 BOM 的 `.ps1` 按系统 ANSI 代码页解码：
  UTF-8 的 `—`(U+2014) 在 CP1252 下末字节解成 **U+201D**，而 PowerShell 词法分析器**认花引号作字符串
  定界符** → 字符串截断 → parse error → 启动器未跑先死（`runtime.start_failed`，v0.25.0 补建实炸）。
  注释里的非 ASCII 无害，字符串字面量里的致命。守卫三层：
  `tests/test_runtime_launcher_templates.py`（BOM + 非注释行纯 ASCII，全平台；Windows 上再用
  `[Parser]::ParseFile` 真解析，CI `windows-smoke` 跑）+ 发布闸
  `verify_runtime_release.py::_assert_windows_launchers_are_bom_encoded`（直接验 zip 里的前三字节）。
  **wheel 里的副本另守**：v0.36.0 起 wheel 用户（`uvx --from <wheel> horosa-skill`）的启动器来自 wheel 内 force-include 的副本
  （`horosa_skill/runtime/templates/windows/`），`scripts/verify_wheel_contents.py` 断言该副本前三字节仍是
  BOM——源码树的测试管不到 hatch 打包这一步。
- **Windows 启动器的三条网络/路径不变量（v0.38.0 B1）**：① `Start-Process -ArgumentList` 不替你加引号——每个路径元素写成
  `('"{0}"' -f $Var)`，`--key=value` 旗标保持裸；② Java 行必须带 `--server.address=127.0.0.1`（Spring Boot 默认 0.0.0.0 =
  防火墙弹窗 + 局域网暴露；上游 mac 启动器已钉，守卫同时盯两端）；③ 写进 Python bootstrap 的路径用 `$(ConvertTo-Json $X -Compress)`
  （JSON 字面量 ⊂ Python 字面量），不用 `r"$X"`。守卫 `scripts/verify_runtime_scripts.py::audit_windows_launcher`（`--self-test`
  四种坏法必红）+ `tests/test_runtime_launcher_templates.py`（`C:\Users\张 三\…` 真渲染）。改模板先想「用户名带空格会怎样」。
- **launcher「假失败」已收敛（issue #14 降级门之后）**：无 Mongo/Redis 机器上 Java 连库重试可超就绪窗——
  现在 chart 就绪即 exit 0（java 慢 = 降级 marker，之后自愈则 `doctor` 转绿）。launcher 仍 throw = chart
  半边真没起来，按真失败排查（看 astropy.stderr 日志），不再有「throw 但其实都起来了」的假阳。
- **邵子 `完整条文`「條文待補充」是上游忠实回退**（该 id 方案不在 6144 条 CSV 覆盖内），mac/win 一致；
  别造假条文；粗 grep `條文待補充` 会假阳——验 `基础条文` 是真条文即可。`gen_shaozi_tiaowen.py` 必须
  `newline="\n"` 写 LF（保两平台构建字节可复现）。

- **清单要自证：URL 钉 tag、带 size；平台集只写在 `contracts/release_platforms.json`（v0.38.0 A3）。** `generate_release_manifest.py
  --url-base …/releases/download/v<ver>` 出的清单光靠自己就能判 pin-forward；`verify_runtime_release.py --expect-platforms` 断言键集恰好
  相等、`size` 等于真实字节数；`release-completeness.yml` 与 `sync_windows_release.py --check`（可 `--tag vX --draft`）都按契约的
  `since` 门逐平台判、缺项点名成 `[GAP: …]`（wheel 自 0.38.0 起必需）；README×2 平台表每个契约项一行，`verify_docs_sync.check_platform_table` 锁。
- **Windows 半边 = 从 darwin 种子派生，不再有「构建机专属输入」（v0.38.0 A2）。** `build_runtime_release_windows.py --seed <darwin tar.gz>`
  在任何主机（含 GitHub `windows-latest`）产出 win32-x64 载荷；`vendor/runtime-source/runtime/windows` 与 `prepareruntime` 不再是
  发布输入（`verify_vendor_runtime_sources.py` 不再要求，preflight 那一闸回到硬闸）。vendor 模式保留为构建机回退。
- **托管派生（seed + derive）的四条不变量（v0.38.0 A1）**：① 只从通过 `verify_runtime_release` 闸的 darwin-arm64 种子派生
  （`runtime_seed.verify_seed` 复用 REQUIRED_ENTRIES + 内嵌清单检查）；② 依赖集 = `contracts/runtime_python_lock.json`——种子的
  dist 集逐名逐版（pure 逐字节复制、native 同版本重拉或在目标 runner 从 sdist 编：pyswisseph / sxtwl 没有 cp312 Windows wheel），
  不跑解析器、不加包，scipy/plotly 进锁即红（`verify_runtime_python_lock.py`）；③ 派生清单只继承种子的版本/注册表常量，绝不自己
  stamp `export_registry_version`；④ 每个原生二进制（python/java/node/numpy）解包后过 `assert_binary_arch`——x64 载荷里出现种子的
  arm64 二进制必红。第三方工具链只从 `contracts/runtime_toolchain.json` 取钉死的 URL + sha（jlink 模块表也在那里），构建里不解析
  `latest`。
- **Dockerfile 与 wheel 的输入清单必须同步。** pyproject `force-include` 每加一个源路径，`horosa-skill/Dockerfile` 就得多一条 `COPY`，
  否则镜像里 `uv pip install .` 直接失败（v0.38.0 B0 抓到 `scripts/runtime_templates/windows` 漏拷；守卫
  `tests/test_dockerfile_matches_wheel_includes.py`）。

- **JS 引擎另有一件平台无关的发布资产 `horosa-core-js-v<ver>.tar.gz`（v0.50.0-dev，E-02）。** 只能由 `scripts/build_core_js_asset.py` 产出：
  已跟踪树（须等于 HEAD）+ 锁里生产依赖闭包（node_modules 逐版本核对）、确定性归档；清单里只进顶层 `core_js`（`platforms` 键集是老安装器与
  `--expect-platforms` 的契约，永不放它）；`contracts/release_platforms.json` 的 `core_js` 段是唯一事实（since / 资产名 / node 下限 / 必需条目），
  安装器常量与 Dockerfile 的 Node 钉都按它锁步。改引擎的运行期文件布局 = 同改 `core_js.required_entries`。
- **horosa-core-js 的 npm 依赖集 = `package.json`（v0.48.0 加 tz-lookup 6.1.25，钉上游 package-lock 的版本与 integrity）。**
  `verify_builder_parity` 逐依赖要求两个 builder 都 `require_path`、三平台 `REQUIRED_ENTRIES` 都列出；JS 工具在 `tools/index.js` 一律按需加载，
  旧 runtime 缺依赖只坏用到它的工具（地名：`place.runtime_outdated`，带升级命令），其余照常加载。

### 6.1 linux-x64 载荷（v0.56.0 起正式发布）

从 darwin 种子派生（同 Windows），三件事不能省：① 启动器用自己的
`runtime_templates/linux/{start,stop}_horosa_local.sh`（`ss -Hltn`，无 ss 时读 `/proc/net/tcp{,6}`；只杀 `/proc/<pid>/exe` 指向自带
runtime 的 pid）——mac 启动器的 BSD `netstat -anv` / `stat -f%z` 在 GNU 上静默读错，端口永远「没在听」；② 没有 Linux wheel 的
sdist（pyswisseph / sxtwl）只用 `zig cc -target x86_64-linux-gnu.2.28` 编（宿主 gcc 会带上构建机的 `GLIBC_2.38`+），`audit_glibc`
扫全部 ELF（GLIBC ≤ `min_glibc` 2.28 = Node 22 自己的下限、GLIBCXX ≤ 3.4.25）不过就不打包；构建环境还要藏起系统库（`PKG_CONFIG_LIBDIR` 指空），否则 pyswisseph 会改用 runner 的 libsqlite3-dev；③ 派生拷贝也要过 180 字符路径闸门
（`streamlit/.agents` 裁掉）。契约 `release_platforms.json` 的 `min_glibc` 与 builder 的 `GLIBC_FLOOR` 由
`tests/test_linux_runtime_templates.py` 锁步；Linux 没有 `min_os`（安装器的 min_os 只读 macOS / Windows 版本）。
本机建：`uv run python scripts/build_runtime_release_linux.py --seed <darwin seed>`（只在 x86_64 Linux 上跑）；新 clone 跑 live 套件前
先 `cd horosa-core-js && npm ci --omit=dev`，否则一千多条 `ERR_MODULE_NOT_FOUND lunar-javascript` 跟载荷无关。
新平台的 `since` 只写**还没切版**的版本（合并前 `gh release list`：那一版已有草稿或正式版就往后挪）——#59 写 0.55.0 时 v0.55.0 已在发、
草稿里没有 Linux，照合会让 release-completeness 红到下一版；ci.yml 的「契约 vs 公开 latest」一步（`sync_windows_release.py --check`）在 PR 上兜公开后的那半。

## 7. 发布协议（release law）

### 7.1 版本、README 数字与构建锁步

- **版本 bump 只有一个入口**（代码站点 pyproject / `__init__.py` 只改版本赋值行，历史注释不许动——v0.40.1 误改过；bump 后逐行看 diff，v0.56.0 又改坏「及更早」类历史说明）：`horosa-skill/scripts/bump_version.py <new>`（`SITES` 清单：`pyproject.toml`、`__init__.py`、`uv.lock`、
  `manifest.json`（mcpb）、`horosa-core-js/package.json` + `package-lock.json`（含 `packages[""].version`）、`contracts/upstream_provenance.json`、
  `server.json`、`CITATION.cff`、`.claude-plugin/plugin.json`、仓根 Agent Plugins 的 `plugin.json` + `mcp.json`、`README.md` / `README_EN.md` /
  `skills/horosa-agent/SKILL.md`（及 wheel 内生成的 `agent_skill/horosa-agent/SKILL.md`）/ `docs/INSTALL_RESTRICTED_NETWORK.md` 的钉版本命令与
  「当前版本」行、`docs/runtime-manifest.example.json` + `docs/runtime-payload-manifest.example.json`；这里不写数量——
  `tests/test_bump_version_sites_documented.py` 锁「每个站点都在这条里点名」）；`--check` 断言全部站点同版本，CI 由 `verify_docs_sync.check_versions` 锁步。
  历史引用不是站点：脚本按 `HISTORY_MARKERS` 整行跳过，并逐处判（v0.52.0 起）——紧跟在 自 / since / from / before / pre- / as of / 左括号之后、或紧接 之前 / 以前 / 及以后 / 起 / on 之前的版本号不改（此前不带 v 的「自 0.50.0 起」「since 0.50.0」「(v0.41.0;」每次 bump 都被改成当前版本，v0.52.0 发版时恢复了十四处；`tests/test_bump_version_history.py` 对真站点模拟下一次 bump）；bump 后 `git grep -n "<OLD>"` 只应剩合法历史引用
  （CHANGELOG、台账、Windows 交接文档）。`docs/DATA_CONTRACTS.md` 的 `tool envelope: <ver>` 是**独立** schema 版本，不跟包版本连动。
  ⚠️ 两个 lock 只许字符串替换本包的版本串（脚本就是这么做的），禁 `json.dumps` 整文件重写——Python 默认把非 ASCII 转义成 `\uXXXX`，
  下次 `npm install` 又写回真 UTF-8，凭空造噪音 diff（v0.27.0 实踩）；core-js 的 lock 曾在锁步之外漏过一版（v0.26.0）。
- **README 里的数字只有两种合法形态**：能从代码断言的（工具数、导出 technique 数）→ 当场在
  `verify_docs_sync.py` 里加断言；推不出又没测试覆盖的手测计数（如「memory / report N / N」）→ 改写成
  **不含数字的结构性陈述**。绝不留「只能靠人记得更新」的计数。测试数属第三类（要真跑才知道），故只守
  「两份 README 所有提及必须同一个数」（`check_test_count_consistency`）。**双语文档的守卫正则必须覆盖
  两种语言的标签**——徽章正则曾只写 `badge/tools-`，中文首页的 `badge/技法-` 整个漏出射程，工具数在
  83 上停了两代而 CI 全绿（v0.25.1，台账有原文）。
- **两个 runtime builder 永远锁步**：mac `package_runtime_payload.sh` 每一步都要有
  `build_runtime_release_windows.py` 对应步；`verify_runtime_release.py` 的 REQUIRED_ENTRIES 两平台对称
  （v0.10.0 曾 mac 侧加 shaozi 条文生成 + 验证项而 Windows 侧漏，win 构建会静默出占位条文还照样过验）。
  数字常量（`schema_version` / `runtime_layout_version` / `export_registry_version`）由
  `verify_builder_parity.py` 对**全部 manifest-stamping 脚本**（mac/win/linux 三 builder +
  windows/linux 两 scaffold，`CONSTANT_STAMPERS` 清单）N 路交叉断言；**且 `export_registry_version`
  另行锚定到源头常量** `exports/registry.py::AI_EXPORT_SETTINGS_VERSION`（`ANCHORED_CONSTANTS`）——
  N 路互证只证明「彼此一致」，五个 stamper 可以一致地错（v0.26.0 就是：registry 11→12，五个 stamper
  全留在 11，守卫照绿）。**改 registry 版本常量 = 同一 change 里 bump 全部 stamper**（CI 常跑；v0.16.1 曾 mac 单边
  bump 6→7、v0.22.0 前 linux+scaffold 曾滞留 6，均为该检查射程外时的漏网）。
  改一个 builder / 加一个必需 artifact = 同一 change 里 grep 另一个 builder + 两份 REQUIRED_ENTRIES；
  **新增 manifest-stamping 脚本 = 同一 change 里进 `CONSTANT_STAMPERS`**。
- **每个上游新子树都要有真文件标记**：三把验证器（vendor 源 `REQUIRED_PATHS` / 发布归档
  `REQUIRED_ENTRIES` / parity `REQUIRED_ON_BOTH`）各点名一个该子树独有的文件（v3.5.1=`ifa_odu.json`、
  v0.32.0=xuanshi sqlite、v3.10.0=`astrostudy/{qizheng,india}_election_scan.py`）——没有标记的子树，
  陈旧树在版本恒等下照样绿（v0.34.0 补 Windows 半边时实测）。
- **git 身份与 origin 滞留由 preflight 机器闸拦，不再靠人记**（v0.27.0+，两条都真实咬过）：
  `preflight_release.py` 现在先跑 `git_gate_failures()`——① `user.name`/`user.email` 未配或 email 是
  `…@主机名.local` 占位串（git 只在 commit 那刻才猜，作者串错了 GitHub 不归属任何账号）→ 阻断；
  ② fetch 后 `HEAD..origin/main` 非空（另一台机器的工作会被本次发布落下；此闸首跑当天就抓到
  构建机推的一个 commit）→ 阻断，离线 fetch 失败只警告。`git branch -u origin/main` 保持配置。

### 7.2 发布流水线：draft → 托管派生 → 真机矩阵 → 公开

- **推送之后看 CI 结论；发布前 CI 必须绿（v0.38.0 教训：主干红了 19 个 commit 没人看）。** 本机全量门禁绿只证明「在维护机上绿」；
  `preflight_release.py` 的 CI 闸用 `gh run list --commit <HEAD>` 取 ci.yml 结论，非 success（红 / 未跑 / 进行中）即阻断，
  `publish_release.sh --draft` 同样先查。写新守卫时按三种 runner 的形状各想一遍：路径分隔符（`Path.as_posix()`）、行尾
  （Windows checkout 可能是 CRLF，守卫读 git 索引 blob 而不是工作树；`.gitattributes` 是仓库策略必须跟踪，曾被当本地配置 ignore 了
  一整年）、宿主 OS 决定的默认值（假归档要显式写全路径）、
  系统工具输出差异（托管 macOS 的 netstat 把别人的监听 socket 打成 CLOSED）。
- **发布 = draft → 托管派生 → 真机矩阵 → [OK] 才转公开（v0.38.0 A5）。** 维护机只做 seed：`scripts/publish_release.sh`
  （payload → **JS 引擎资产** → darwin manifest（本地校验用）→ **SBOM** → MCPB → **wheel** → SHA256SUMS → verify；`--draft` 把 seed / JS 引擎资产 /
  .mcpb / wheel / SBOM 放上 **draft** release，**永不上清单、永不建公开 release**；`--dispatch` 触发 `release-runtime.yml`）。
  流水线：`resolve`（draft 上有 seed；按契约 `since` 推出 `expect_platforms` / `expect_lanes`）→ `build-windows`（windows-latest `build_runtime_release_windows.py --seed`）
  ‖ `build-linux`（v0.56.0 起：ubuntu-latest `build_runtime_release_linux.py --seed`；早于 linux-x64 `since` 的版本跳过）→
  `assemble`（`verify_runtime_python_lock --seed`、双平台清单钉 tag + size + 从 draft 取回的 JS 引擎资产写 `core_js`、`verify_runtime_release --expect-platforms`、
  SHA256SUMS、SBOM、上 draft、`attest-build-provenance`）→ `matrix`（`runtime-matrix.yml` 真机装→起→四引擎→
  ——darwin / windows-latest / windows-11-arm，v0.56.0 起再加 ubuntu-latest（清单里没有 linux-x64 的老版本该 lane 自跳过）；各 lane **都阻断**，含 windows-11-arm（dry run #4 全绿后转阻断；`arm_nonblocking=true` 只是单次逃生口）→
  `setup` 全部客户端（v0.41.0 起 25 家）+ Claude Code user scope + HTTP 握手 + 挂着客户端不停 + restart/auto 端口→live pytest→停）→ `publish`（`sync_windows_release.py --check --tag vX --draft` 必 `[OK]` →
  `gh release edit --draft=false --latest` → `gh workflow run release-completeness.yml`（GITHUB_TOKEN 产生的 release 事件不触发任何
  workflow，publish job 因此显式 dispatch `release-completeness.yml` 与 release 模式 `runtime-matrix.yml`，PyPI 同理显式 dispatch `publish-pypi.yml --ref <tag>`）→ 再 `--check` 公开 latest）。**清单只在两平台齐了才上到 release**——「缺半」
  窗口从根上消灭；`dry_run=true` 以公开资产为 seed 走完全程不上传（流水线自己的验收）。形状锁
  `tests/test_release_pipeline_shape.py`（只手动触发 / 不 `gh release create` / publish 必 needs matrix / draft 不带清单）。
- **publish 必须与 matrix 同字节，且矩阵必须真下载（v0.38.1 R1/R5）。** `publish=true` 没有 `run_matrix=true` 在 resolve 直接 fail；
  publish job 不接受 skipped 的 matrix；翻公开前 `verify_matrix_digests.py` 把三条 lane 的 `installed_archive_sha256` 与 draft 资产的
  GitHub `digest`（退路 SHA256SUMS.txt）逐一比对。release / dispatch / schedule 模式的 lane 一律通过**公开清单 URL** 安装（安装器自己的
  下载链），lane-report 必须带 `download.bytes > 0`——「lane 传了 file:// 就以为验过下载」是 v0.38.1 复审抓到的盲区。翻公开后
  publish job 再 dispatch 一次 release 模式矩阵。
- **发布前对上游 pin，公开前 pin 必须在上游公开远端（v0.40.0）。** 每次发版先 `HOROSA_SOURCE_ROOT=… verify_upstream_sync.py --require-upstream`
  （CI 形状没有上游 checkout，这一步永远绿）；上游 HEAD 领先或 pin 不在任何分支 → 先同步（§5 第 17 条），再 `--write-state`。9cd9078f（v3.11.2）
  在维护机上尚未推送公开远端时，只能做 draft，不翻公开。上游说「已推」后先 `git -C <Horosa-Public> ls-remote origin main` 核实
  pin 真在远端再动发布（v0.40.0 发布当天，上游推送前又把已钉的 fd3b68f0 压进 v3.11.3 发布提交 f27c00a9，第三次改写）。
  **`--write-state` 只记公开远端取得到的提交（v0.40.1）**：本地上游 HEAD 未推送时，`pin_to_record` 退到最近的已推送祖先——前提是未推送的提交
  与工作树改动都没碰 `UPSTREAM_INPUT_ROOTS` / `UPSTREAM_INPUT_FILES`（Horosa-Web/、runtime/、scripts/、安装器 package.json），碰了就拒写；
  preflight 的「pin 在公开远端」排在全部闸之后，验最终的 pin，收尾只在 provenance 真变了才提示提交。守卫：`tests/test_verify_upstream_sync.py`
  （临时 git 仓 + 裸「公开远端」五种情形、读上游脚本的路径扫描、闸序）。v0.40.1 发布时 preflight 曾把本地未推送的 ecd742f6 写进 pin。
- **矩阵 lane 的预算按主机，超时必须留证据（v0.40.0；现值只看 `verify_runtime_live.PYTEST_BUDGET_SECONDS`）。** 预算按主机（Windows 在 live 套件上慢 4–5×；
  2026-09-28 的 schedule 跑两条 Windows lane 恰在 1500 s 被杀且无 pytest.log）；pytest 输出流式写 `pytest.log`，超时 step 带尾巴 40 行与 `budget_seconds`。
  树每长一截就回头看一次 Windows lane 的 pytest 秒数（lane-report `steps.pytest.seconds`）。
- **GitHub Actions 主版本跟 runner 的 Node（v0.40.0）。** 2026-09-23 起 runner 不再有 Node 20，node20 action 被强制跑在 Node 24 上；仓里 11 个 action
  已升到各自的 Node 24 主版本（checkout v5 / setup-python v6 / setup-node v5 / upload-artifact v6 / download-artifact v7 / cache v5 / setup-uv v7 /
  attest v3 / codeql v4 / dependency-review v5）。再升大版本前读它的 breaking 段：download-artifact v8 不再自动解压且哈希不符即错（publish job 的
  lane 产物比对会断），setup-uv v10 在 `release` 事件下关缓存。任何 action 升级只有跑过一次 draft 矩阵 + publish job 才算验过。
  同一 action 的几个子步骤（codeql-action init / analyze）必须钉同一提交：Dependabot 不分组时各提一个 PR 各升一半、两个都红（v0.53.1 后
  4.39.4 / 4.39.5 两轮）→ dependabot.yml `groups` 归一组，`test_codeql_steps_share_one_pin_and_one_dependabot_group` 守。
- **publish job 的每一步都要先在真 draft 上跑过（v0.38.1 发布期）。** draft 对 `GET releases/tags/<tag>` 返回 **404**——draft 期的一切
  API 读取走列表端点（`releases?per_page=100` + `--paginate` + `select(.tag_name == …)`）；completeness 里仍用 `releases/tags` 是对的，它只读已公开的 latest。
  job 级 `permissions:` **整块替换** workflow 级：publish job 翻公开后的 `gh workflow run`（completeness + release 模式矩阵）需要 `actions: write`
  ——v0.38.0 公开时这两步还不存在，它们第一次真跑就是 v0.38.1（这次两条后续 run 的 triggering actor 都是 `github-actions[bot]`，路径已证）。
  `test_release_pipeline_shape.py::test_publish_requires_the_matrix_and_the_same_bytes` 锁两条。**tag 只在 release 仍是 draft 时允许重指**
  （draft 矩阵抓到产品缺陷 → 修 → 删 tag 重打 → seed / .mcpb / wheel 从新 commit 重建，`server.json` 的 mcpb sha 回填来自同一次 `--draft`）；公开后永不移动。
- **schedule 首跑要观察（v0.38.1 R2）。** GitHub 的整点 cron 槽会延迟或丢弃（2026-09-14 的 03:00 槽 5.5 h 后才跑），矩阵 cron 放在
  `23 4 * * 1`，`release-completeness.yml`（6 小时一次、稳定）的 `weekly-matrix-kick` 在 6 天无矩阵运行时 dispatch 一次（判断在 `scripts/matrix_watch.py`）。README 平台表
  写「每周巡检」之前，先观察到一次 `schedule` 事件的 release 模式矩阵跑绿。
- **盯流水线只留一个 watcher、刷新放慢（v0.44.2）。** `gh run watch` 默认 3 秒刷新；`publish_release.sh --dispatch` 已在 watch 时再开 watch
  会撞 GitHub 二级限流（全部 `gh` 调用 403，core 额度还剩一大半）。脚本用 `--interval 60`（守卫 `test_publish_script_watches_the_pipeline_slowly`）；
  其他地方查进度用 `gh run view`，间隔 ≥ 2 分钟；撞了就停掉所有轮询，过几分钟再查。
  回填 mcpb sha 推上 main 之后、翻公开之前，main 的 server.json 写的是下一版：completeness 在这个窗口只出 notice（v0.57.1），
  server.json 最后一次改动 72 小时后还没公开才红（`verify_published_release.py mcpb`）。同版本 sha 不符照旧立刻红。
- **没分到机器的 lane 会自动补跑，真失败不会（v0.57.1）。** GitHub 的 macOS 机器排不上时 lane 以 `cancelled` 收场、零 step，标注写
  「not acquired by Runner」；五次每周定时跑里三次如此，旧 kick 却算「跑过了」。`matrix_watch.py` 每 6 小时看最新一次矩阵：没成功的 lane 全部
  带「没机器 / 失联」标注才 `gh run rerun --failed`，最多 4 次；有一条是真失败、超时或人手取消就整个不碰。`release-runtime` 不自动补跑
  （重跑可能走到 publish）：看过标注确认是机器问题后，由人执行 `gh run rerun <run> --failed`。
- **发布说明在翻公开之前写好（v0.59.0）。** `--draft` 建的说明是占位句，v0.57.0 / v0.58.0 就带着它公开了；`release-runtime` 的 resolve 现在见到
  占位句或空说明就拒绝 `publish=true`（守卫 `test_a_draft_with_placeholder_notes_is_not_published`）。
- **发布步骤只允许以脚本形态存在**（v0.27.0：SBOM 生成器一直在仓里、却因发布流程是手打清单而漏传）：
  维护机半边一律走 `scripts/publish_release.sh`（步骤见上；无参数是安全默认，只构建校验）。资产契约由
  `release-completeness.yml` 断言（manifest 双平台 + 两包可达 + **SBOM 在场** + **`.mcpb` 在场**）。
  `.mcpb` 是 Claude Desktop 的一键安装包（`scripts/build_mcpb.sh`：validate → pack → sha256），
  它的 sha 要回填进 `server.json` 的 mcpb package —— 那条 URL 必须指向**当前**版本的 tag，且 sha 必须来自**真正上传的那一次**
  `--draft` 构建（mcpb 打包不可复现；v0.38.0 首发漂过一次，`release-completeness.yml` 现在把发布上的 mcpb sha 与 main 的
  server.json 对齐），
  否则升级后客户端装到的还是旧包（`verify_server_json.py` 逐个 package 查，不只查第一个）。
  Windows 半边由流水线派生；构建机 vendor 模式 `sync_windows_release.py --upload` 只是托管路径不可用时的后手，
  判据始终是 `--check` 的 `[GAP]`/`[OK]`。

### 7.3 发布前检查与发布事故

- **发 tag 前必须在有上游 checkout 的机器上跑 `scripts/preflight_release.py`**（`HOROSA_SOURCE_ROOT`
  指向 Horosa-Public）。跨树两闸（`verify_upstream_sync --require-upstream`、
  `verify_export_section_baseline --source upstream --require-upstream`）**只有那里能做真**——
  `ci.yml` 里的同名 step 不带 `--require-upstream`，无上游 checkout 时自报 skipped。
  `release.yml` 曾挂在 `push: tags` 上号称覆盖这两闸，但仓库注册的 self-hosted runner 数是 **0**，
  v0.9.2→v0.25.0 的 **20 次 tag 触发全部排队 24h 后被自动 cancelled，零 step 执行**；该 workflow
  该 workflow 已删除（历史见台账）。preflight 成功会重写
  `contracts/upstream_provenance.json`（v0.26.0 起取代 vendor_sync_state.json，超集：另记上游 commit /
  应用版本 / preset 键集 / core-js 树摘要），**该 diff 就是跨树核对真发生过的 git 证据，随发布一起提交**。
  没跑 preflight 时，`verify_upstream_sync.py`（CI 里那次）会打 `::warning` 指出
  state 里的 `skill_mirrored_version` 已落后于 registry 常量——**看到这条 warning 就说明镜像在无跨树
  核对的情况下前进过**（v0.25.0/v0.25.1 就是这个状态：state 记 48、常量已 50）。
- **发布完整性三失效模式**（完整案例史：[`docs/LESSONS.md`](./docs/LESSONS.md)「发布完整性编年」）：
  1. **缺半**：`latest` 只有 darwin 半（v0.10.0–v0.16.0 每个 minor 都犯过；v0.10.0 连 manifest 都没有，
     双平台 install 全断）→ `release-completeness.yml`（release/schedule/dispatch 事件）会红，信它。
  2. **repack**：mac 侧重打 win zip 只换 embedded manifest（v0.16.1 首次双平台完整 latest 即此法）——
     仅当 release diff **无 payload-affecting 变化**（horosa-core-js / vendored 引擎 / wheels / launchers；
     skill 层 Python/docs 无妨）才合法；新版本出现可疑同尺寸 win zip 时，range-read 校 embedded manifest
     的 version + `export_registry_version` + 该 diff 条件后再信。
  3. **pin-forward（最隐蔽）**：新版 manifest 列了 `win32-x64` 但指向**上一版** zip（v0.17.0/v0.18.0 均
     钉回 v0.16.1）——当年 guard 绿、install 不炸、sha 也对，Windows 用户静默拿到落后 N 版的 runtime（v0.38.0 起
     release-completeness 会因 URL 钉到别的 tag 而红，但只在公开之后）。
     **检测**：`sync_windows_release.py --check` 找版本专属 `horosa-runtime-win32-x64-vX.Y.Z.zip`，
     缺 → `[GAP]`（**权威，无视 guard 颜色**）。
- **修复一律走托管流水线**：修 → 重新 `publish_release.sh --draft --dispatch` → 矩阵绿 + `--check --tag --draft [OK]` → `publish=true`。
  Windows 构建机的 vendor 模式（`sync_windows_release.py --upload` 收尾、永不手翻 `--latest`）只在托管路径不可用时用；
  「目录 mtime 判源树新旧」的坑与判据见台账 v0.27.0。
- **首诊命令**：`gh release view vX.Y.Z --json assets`（应见八件：darwin tar.gz + win32 zip + JS 引擎资产（≥ 0.50.0）+ wheel + `.mcpb` + `horosa-skill-sbom.json` +
  runtime-manifest.json + SHA256SUMS.txt）+ 确认 `releases/latest/download/runtime-manifest.json` 同时含
  `darwin-arm64` 与 `win32-x64`。
- **托管 runner 可以起 runtime——但只在 `release-runtime.yml` / `runtime-matrix.yml`，绝不在逐 push 的 `ci.yml`**
  （v0.38.0 A5 改写；此前的「CI 起不了 runtime」写于只有 Linux runner 的时代）。`ci.yml` 仍是离线 FakeClient 契约 +
  export-fixture 契约 + core-js JS golden，别在它里面造「boot runtime」job；真机证据来自矩阵三 lane
  （macos-latest / windows-latest / windows-11-arm，`scripts/verify_runtime_live.py`：chart-only 降级在任何 lane 都算失败，
  live pytest 的闸门 skip 理由不得出现）。**维护者本机 live 全套仍是 tag 前闸**（§8），矩阵是发布前的第二道、每周一次的第三道。
  pytest 预算按主机，仿真的 windows-11-arm 另加 `EMULATED_PYTEST_EXTRA_SECONDS`（v0.45.1 在 2700 s、v0.48.0
  在 3600 s 处零失败被杀——后者前两版已占 96–97% 没人看）；加完要装得进 job 超时（留 ≥15 分钟）。文档不抄秒数：v0.58.0 加过一次，这里还写着上一档。
  **v0.51.0（上游大同步）三 lane 同被杀**：v3.14.0 同步加了约 1000 条 live 值金标，整套慢一倍。**同步上游后、打 tag 前**本机 live 全套带
  `--junitxml` 跑一次（不设 `HOROSA_SOURCE_ROOT`，同 lane 的形状），交给 `scripts/estimate_lane_budget.py`（v0.51.1-dev）：逐条耗时 × 各 lane 实测倍率（`LANE_SLOWDOWN_VS_MAINTAINER_MAC`，本机 →
  darwin 与 linux 1.8× / windows-latest 4.1× / windows-11-arm 6.9×，按 v0.51.0 过的那次实测标定，偏保守）对照预算与 job 超时，超 85% 退出 1，不够先加；
  极圈盘（纬度 ≥66°）引擎每起一次盘 3–10 s，live 用例里别成批起。lane 跑的是从 macOS 录的金标：一律经 `tests/float_tree.py` 的
  `golden_diff` / `golden_text_diff` / `golden_text_contains` 比——只有 macOS 逐值（容差 1e-7；`VALUE_GOLDEN_HOST = sys.platform == "darwin"`），
  Windows 与 Linux 只比形状（v0.56.0：Linux 载荷 gcc/zig 编的同一份引擎同样差 ~1e-7、时刻差一秒，`os.name != "nt"` 曾把它当成录制主机）（键 / 长度 / 类型；正文去数字后同一组行、
  行序与行内列表项的次序都不论）。Windows 载荷是 MSVC 编的同一份引擎：速度百分比差到 ~4e-6、截到秒的时刻差一秒、近乎并列的行换序，没有哪个容差兜得住；
  值级真相由 darwin lane + 维护者本机守，别在用例里 `==` 全精度、也别为 Windows 调大容差。用例里「vendored 树缺席时退回」的写死值（如 `PD_SYNC_REV_FALLBACK`）lane 上就是真用的值，
  re-vendor 时一并推进（有守卫）。
  v0.49.0 把 nt 从 2700 提到 3600：windows-latest 在 v0.48.0 已用 93%，这版测试又多约 8%。发版前看上一版的 near-budget 注解，提前加。
  lane 超 85% 预算会打 `::warning title=lane pytest near its budget` 注解：**发版收尾读 run 的 ANNOTATIONS**，见到就在下一版前加时或查
  pytest.log 里的 `--durations` 榜。lane 脚本取自派发提交，不是 tag。
  **ci.yml 两个 job 同一阈值（v0.51.1-dev）**：首步记开始时间、末步 `scripts/ci_job_budget.py --job <id>` 读本 job 自己的 `timeout-minutes`，
  超 85% 打 `::warning title=ci job near its timeout` 注解（`tests/test_ci_job_budget.py` 守首末两步在场）。见到就加 timeout 或查哪步长了——
  v0.51.0 两个 job 都在 95–97% 才被取消时才发现。
- **合并后查冲突标记**：每次 fetch/ff 后 `git grep -nE '^(<<<<<<<|=======|>>>>>>>)'`（v0.11.0 曾把
  `>>>>>>> <sha>` 留上 main）；`verify_docs_sync.py` 在 CI 里也查。

## 8. 本地验证与排障

### 8.1 验证流程

- **Windows-only 的两类测试坑（v0.46.0）**：大载荷别进 node argv（Windows 命令行上限 32 767 字符，`esm_argv` 全平台拦
  > 24 000）——写临时文件传路径；`time.tzset` 是 POSIX 专有，用到它的测试带 `skipif(not hasattr(time, "tzset"))`。
- **并行 agent 的负向对照只回退自己那一处（v0.46.0）**：session scratchpad 是所有子 agent 共用的——同名 `negctl.py` 被覆盖后由另一个
  agent 误执行，「整文件备份 → 改 → 写回」会抹掉别人这几秒内的并发改动。脚本放各自子目录、起唯一名字；变异用就地字符串替换，
  跑完只把这一处改回来（并核对 diffstat 与变异前一致）。变异必须是**非空且唯一**的替换：`replace(new, old)` 式回退在 new 为空串时会把 old
  插到文件开头（v0.47.0 一次弄坏 `horosa_char_rules.json`）。zsh 不对 `$VAR` 做词拆分，`E="env A=1 B=2"; $E uv run …` 根本没跑测试——
  env 用 `export` 或逐个写出。
- **live 验本仓 JS 改动要钉 `HOROSA_CORE_JS_ROOT`（v0.47.0）**：探针里直接 `Settings(...)` 不带 env 时，js_client 优先用已安装的
  `~/.horosa/runtime/current/horosa-core-js`，比的是旧 JS。
- **tests/ 里起 node 的子进程必须 `encoding="utf-8"`（v0.40.0 首推 windows-smoke 红）**：`text=True` 在 Windows 按控制台代码页解，CJK 金标 JSON 直接 UnicodeDecodeError；`tests/test_subprocess_encoding.py` 的 node 扫描守着（负向对照），本机 macOS 复现不了，只有 Windows job 抓得到。起 node ESM 一律经 `tests/node_esm.py`（模块路径传 Path → `file://` URL；Windows 不认裸盘符路径 `ERR_UNSUPPORTED_ESM_URL_SCHEME`），别处不许再写 `--input-type=module`。
  往现写的 .mjs 里拼 import 说明符一律 `node_esm.module_url(...)`（v0.53.2-dev：五条 [upstream-checkout] 用例拼了裸盘符路径——只在有上游时跑，Windows 上从没跑过；守卫同文件）。
- **工作流 / 文档里的计数必须有真值文件（v0.40.0 首推 CI 红）**：ci.yml 的 stdio 探针工具数从 `contracts/mcp_list_budget.json` 读（`full_tools` / `compact_tools`），README 客户端表的「全量 N」由 `verify_docs_sync.check_full_surface_counts` 对同一契约锁；`run_ci_gates.py` 不跑「wheel 真起 stdio」两步，推之前核它们的断言值。
**验证流程**：

0. **push 前跑 `uv run python scripts/run_ci_gates.py`**——它解析 `.github/workflows/ci.yml` 的 `test` job，把同样的
   `uv run …` 门禁（pytest + 全部 verify_* + knowledge index + benchmark smoke）按 CI 形状在本机跑一遍。只跑 pytest +
   docs-sync 不算数（v0.38.0：主干红了 19 个 commit，本机每次都「全绿」）；push 之后再看 `gh run list` 的结论。
   🔴 **不要 `for g in scripts/verify_*.py` 裸跑全部脚本**（v0.38.1 发布后本机误跑过一次）：`verify_runtime_live.py` 是**真 lane**（下载 ~730 MB、
   起服务），`verify_matrix_digests.py` 需要 publish job 的输入。门禁的本机镜像只有 `run_ci_gates.py`；本机跑 lane 要显式传参、自己决定。
   `run_ci_gates.py` 不含 JS selfcheck（ci.yml 另一步 `npm test`）：改了 `horosa-core-js` 工具行为的提交同时跑 `(cd horosa-core-js && npm test)`
   （v0.53.0-dev：真随机提交只跑了 pytest，两条旧 selfcheck 红着进了提交）。门禁的 `HOROSA_SOURCE_ROOT` 不设（自取一份）或指向**没装 node_modules** 的检出
   （v0.58.1-dev：装过的那份让 3 条用例本机绿、CI 红）；用 `run_upstream` 的用例必须标 `@needs_upstream_run`，漏标当场失败（`tests/test_skip_tags.py`）。
1. venv 坏了先修（miniconda symlink 触 macOS library-validation on `pydantic_core`）：
   `uv venv --clear --python-preference only-managed --python 3.12 && uv sync`（uv-managed CPython 无
   library-validation）。
2. **live 验证必须打本仓 vendored 引擎实例，不是默认端口上恰好在跑的东西**——默认 `:8899`/`:9999` 上的
   常驻服务不保证与 vendored 引擎同版本，甚至可能**根本不是本仓的树**（v0.27.0 审计当天实测过一次，
   靠 lsof 偶然发现；从它读回的任何值都不可信）。两道制度化（v0.27.0+）：
   ① **起法只走脚本** `scripts/start_vendored_instance.sh`（封装三段
   `PYTHONPATH=<vendor>/Horosa-Web/{flatlib-ctrad2,astropy,vendor}` + **内嵌解释器**
   `runtime/mac/python/bin/python3` + 非默认端口 + 就绪判据 `kentang prewarm ready … failed=0`，
   不达标自动回收不留半死实例；`--with-java` 连 Java 一起起；打印可直接粘贴的 env 行）。
   停 = `stop_vendored_instance.sh`，只按 pidfile 的 PID。
   🔴 手打的历史坑仍然成立：少 `Horosa-Web/vendor` 那段 → ken/神数引擎全挂不上，
   taiyi/jinkou/sanshiunited/wangji/taixuan/chunzi 一起红，症状像「这些技法坏了」；裸 `python` → 缺
   9 个只装在内嵌 python 里的依赖。v0.26.0 整轮误判正是栽在手打命令上——所以起法收进了脚本。
   ② **live 门禁只认显式点名的实例**：`HOROSA_CHART_SERVER_ROOT`/`HOROSA_SERVER_ROOT` 未设时
   live 测试一律 skip 并给出起法指引，**连 TCP 都不去碰默认端口**（对来源不明的栈连「在不在听」
   都不该问）。java 只起半边时把 `HOROSA_SERVER_ROOT` 显式指向不可达地址，别留空。
3. **防陈旧闸**：chart 心跳 `GET /` 回显 `pdSyncRev`，断言 == 当前 rev（当前 `pd_method_sync_v15`，见 tests 的 PD_SYNC_REV 常量）再信
   结果——陈旧引擎会把未知时间钥匙**静默按 Ptolemy 算**。钥匙分叉探针用每盘真算的 Kepler，别用 Kündig
   （静态标度 1.0 与 Ptolemy 同日期，探不出分叉）。**kentang 懒挂载**：`registry.py` 用
   `_LazyMountedService`（`HOROSA_KENTANG_LAZY=1`），缺引擎/坏引擎不再启动即炸，改为**首请求**才 500 —
   所以启动后必须**逐 mount 打一次真请求**（至少 `/geomancy/reading` `/taiyi/pan` `/shaozi/pan` +
   任一新端点）强制加载，确认无 `KentangServiceLoadError`，替代旧「启动即知」信号。
4. `uv run pytest`：`@requires_runtime` / `@requires_chart` 集成测试在服务 down 时 **skip**——带 skip 的
   全绿**不是完整验证**；服务全起时 0 skipped 才是最强信号。验收 = 各技法产出 aiExport 段 + 干净导出契约
   （`missing_selected_sections == []` 且 `unknown_detected_sections == []`；election 等条件段技法按
   optional 白名单放宽）。`section_harness.py` 的 clean 另要求依据卡 `matches_declaration` 不为 false（算源声明在
   `gen_technique_provenance.py` 的 `ENGINE_OVERRIDES` / `EXTRA_EVIDENCE` 修，不手改契约）。**service 层绿 ≠ agent 走得通**（v0.40.2 表面审计）：
   闸门、技法名写法、参数形状、CLI 退出码、HTTP 鉴权只存在于表面层，发版前另跑 `scripts/surface_audit.py`（全 122 技法 × MCP 全量 /
   精简 / CLI / HTTP + 门面·资源·提示，failed=0）；改工具面（广告与否、改名、门面增减）的同一提交改它的期望——它不进 CI，v0.52.0 发版前才发现 `bazi_direct` 不再广告后它恒红 1 条（未广告键走 `judge_unadvertised`）；它在全新数据目录上并行起 CLI，顺带守住记忆库首建的并发迁移（`_ensure_column`）。**反向陷阱：维护机装着 runtime，会让「其实依赖 runtime」的离线测试恒绿，
   只有 CI（唯一无 runtime 的环境）才炸**——离线/线材契约测试**禁以「算成功」为判据**（那是
   `@requires_runtime` 的活）；`tests/test_mcp_contract.py` 已用 autouse fixture 把 `HOROSA_RUNTIME_ROOT`
   钉到空目录强制与 CI 同形，发版前另跑一遍 `HOROSA_RUNTIME_ROOT=<空目录> uv run pytest` 复现该形状。
   **并行 agent（worktree 隔离）建在当前目录所在的仓**：派发前先 `cd` 回本仓（v0.40.0 一次因 cwd 在上游源码树里，worktree 被建进只读的
   Horosa-Public）；agent 规则首条是 LOCATION CHECK（toplevel 不在本仓 `.claude/worktrees/` 下即停手）。
   **live 复验同样要钉 JS 引擎**：只把两个后端 URL 指到 vendored 实例时，JS 技法走的是**已装 runtime 的旧 core-js**
   （解析顺序 `HOROSA_CORE_JS_ROOT` → 已装 runtime → 本仓），测的根本不是本仓代码（v0.40.0 据此误报过 jinkou/qimen
   缺段）。`tests/conftest.py` 已为 pytest 会话钉 `HOROSA_CORE_JS_ROOT=本仓`；手工脚本 / harness 自己钉（或 `HOROSA_RUNTIME_ROOT=<空目录>`）。
   **⚠️ 只钉 runtime root 不够**：默认端口上若有活服务，请求照样打通，本该失败的错误路径会成功
   （`test_error_paths_return_a_conformant_envelope` 实测在服务起着时红）——要真与 CI 同形，
   **必须同时把 `HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT` 指到不可达地址**。
5. **Java 侧是否可用，判据取「skill 正规路径」，不是裸 HTTP**（2026-08-05 实测纠正）：
   **裸 `curl`/`httpx` 打 `/nongli/time` 任何载荷形状都回
   `{"ResultCode":9999,"Result":"no.register.app.in.sys.forapp"}`——包括那些经 skill 调用完全成功的
   载荷**，所以裸探针会把好路由误判成坏的，不可作判据。原因是裸探针没带 `ClientApp`/`Signature` 头：
   注册表是 jar 内 classpath 的 `data/rsakey.json`（`RequestHeaderInterceptor` 核 ClientApp + SHA-256 签名），
   **与 Mongo 无关**（v0.36.0 收尾实锤，本机 Mongo 里根本没有注册表）。`_call_remote` 带 app 注册归一化，经它
   （或 `service.run_tool`）打才作数：判据 = `doctor issues: []` + 0-skip 全量 live（数字随版本变，见台账）。
   `doctor` 只探 `/common/time`、`selfcheck` 的 compute 步骤有 issue #14 的 chart 侧回退，
   两者仍不足以证明 Java 族技法可用——**要证就跑一条真 Java 技法**（如
   `service.run_tool("nongli_time", {...带 lat...})`）。
   **`ResultCode 9999` 是通用失败码、不是 `no.register.app` 的同义词**——必读 `Result` 原文再定性：
   `no.register.app.in.sys` = 注册/环境；`begin 1, end 3, length 1`（或 mac 侧看到的 `200001`）
   = 请求缺 `lat` 的上游输入处理崩溃，与 Mongo 无关；`Timed out … waiting to connect … mongodb.host`
   = **实例起法错**（裸 `java -jar` 用 jar 内写死的 `mongodb.host`），不是「本机无 Mongo」——按上游桌面模式起
   （`--mongodb.ip=127.0.0.1` + `HOROSA_DESKTOP_MONGO_OPTIONAL=1` + `HOROSA_MONGO_FALLBACK_DIR` + `needtranslog=false`，
   `start_vendored_instance.sh --with-java` 已内置）后无 Mongo/Redis 也全 Java 族真数据（v0.36.0 收尾实锤，
   本 Mac 首次 0-skip 全量 live 全绿）。`_java_result_code_hint` 已按此三分判别，
   认不出的 9999 只给中性提示（v0.26.1+ 台账）。
   🔴 **起 jar 必须把两个 Redis 缓存都关掉（v0.56.0-dev）**：`-Dparamhash.cache.redis.enable=false` **和**
   `-Dcachehelper.needcache=false`（jar 缺省 needcache=true、过期 86400 秒、键前缀 `astrostudy_`；上游桌面启动器自 v3.11.2
   缺省就传）。只关前者 + `--redis.ip=127.0.0.1` ⇒ 机器上若有 Redis，每张盘都缓存进去——2026-12-11 批量排盘把维护者的 Redis
   撑到 50 GB、Mac 交换区几乎写满。三个起 jar 的地方（vendored 实例脚本、linux / windows runtime 模板）由
   `tests/test_backend_cache_flags.py` 锁；新加任何起 jar 的入口都要进这张表。批量排盘前先确认这一点，并给任务设内存看门狗。
   **缺 lat 的失败会「时好时坏」**：Java 农历结果按**年**缓存，任何一次带 lat 的请求会焐热该年，
   此后同年无 lat 请求全部成功——复现必须换**冷年份**（五个占时工具入口按 `place_fields_required`
   逐字段报缺 date / time / zone / lat / lon，`tool.missing_field`）。
6. **`pkill` 法则**：bundled 与 live 星阙都跑 `webchartsrv.py`——`pkill -f webchartsrv.py` 会连星阙
   `:8899` 一起杀。按端口/PID 停；stop 脚本已按 runtime root 限定 kill 范围，保持住。

### 8.2 症状速查表

**症状速查表**：

| 症状 | 根因 | 处置 |
| --- | --- | --- |
| qimen/taiyi/jinkou `source: null` 或结果与星阙不一致 | 安装的 runtime pre-ken，`js_client` 落到本地脚手架 | 重装匹配 runtime；开发用 `HOROSA_CORE_JS_ROOT="$PWD/horosa-core-js"`（解析顺序：env → installed manifest → 包内 bundled） |
| HTTP 200 但 `ResultCode -1/1`、`Result` 是字符串 | ken 引擎异常被包成 200 信封 | `_require_ken_pan` 会拦 → `tool.ken_compute_failed`；查 `:8899` 日志 |
| `agent_guidance.required` / `details.agent_recovery` | 澄清闸生效（设计行为） | 按 SKILL.md：用 `prompt_to_user` 问用户，答后 `agent_confirmed_settings: true` |
| 神数探针看似空 snapshot | 读了顶层键，真身嵌在 `Result.snapshot` | 读 `Result.snapshot` / `Result.source`（skill 的 `_call_remote` 会解包 `Result`） |
| `Cannot find package 'lunar-javascript'` | `horosa-core-js` 未装 npm 依赖 | `npm ci --omit=dev`；打包/CI 已内置该步 |
| `needs an import attribute of type: json` / 全 JS 工具集体语法炸 | PATH 上 Node < 20.10 | 用 bundled Node 22（`engines` 已声明地板） |
| pytest 全绿但 `requires_*` 全 skip | 本地服务没起 | 起 vendored 实例（上面第 2 步）再跑 |
| 本地 pytest 全绿，CI 上离线测试红在 `runtime.not_installed` | 维护机装着离线 runtime，测试其实一路真算；CI 是唯一无 runtime 的环境 | 该测试要么进 `@requires_runtime`，要么改成不以「算成功」为判据；`HOROSA_RUNTIME_ROOT=<空目录> uv run pytest` 复现 CI 形状（§8 验证流程 4） |
| `pydantic_core` dylib/签名报错 | miniconda symlink venv 触 library-validation | `uv venv --clear --python-preference only-managed --python 3.12 && uv sync` |
| `uv run pytest` 报缺新 API（如 `mcp.types` 无 `Icon`）而 `python -m pytest` 正常 | 仓库搬家后 `.venv/bin/*` shebang 仍指旧路径 → 静默回退全局 pytest（旧依赖环境） | 同上重建 venv；判据 = 直接跑 `.venv/bin/pytest` 报 `bad interpreter` |
| 新时间钥匙/新参数结果与 Ptolemy/默认完全一致 | 长驻旧 chart 进程静默吞新键 | 心跳核 `pdSyncRev`；重启 vendored 实例 |
| `/predict/pd` params 回显 = 你送的白名单外值 | 回显是原样输入，引擎内已回退 core_alchabitius | 快照如实标注「未核验，引擎回退 Alcabitius 半弧法」，不静默换标签 |
| Windows 启动器超时 throw 但服务随后可用 | Java 连 Mongo/Redis 重试超 readiness 窗 | 忽略 throw，poll `doctor` / 双端点几分钟 |
| `runtime.start_failed`，stderr 是启动器**自己的** parse error（`Missing closing '}'` / `string is missing the terminator`） | `.ps1` 无 BOM → Windows PowerShell 5.1 按 ANSI 解码，非 ASCII 字符变 U+201D 被当成字符串定界符 | 模板存成 UTF-8 with BOM + 字符串字面量纯 ASCII（§6）；`uv run pytest tests/test_runtime_launcher_templates.py` 定案 |
| release guard 绿但 Windows 用户拿到旧功能 | pin-forward（manifest 指旧 zip） | `sync_windows_release.py --check` 定案 → §7 修复流 |
| 仓里冒出 `${env:HOME:-${sys:user.home}}/.horosa-logs/…` 目录 | dev 启动器裸跑未补丁的 vendored jar，log4j 的 basedir 没展开 | 已修（`extract_log4j_config.py` + `-Dlog4j2.configurationFile`）；`-Dbasedir=` 覆盖不了它。守卫 `verify_no_stray_runtime_dirs.py` |
| 结果段缺失，客户端想报「缺依赖」 | 幻觉依赖风险 | 按 SKILL.md：说本地未返回该段，跑 `doctor` / `openclaw-check`，不发明 MongoDB/7897 |
| chart 启动日志整段 traceback：`kintaiyi/game_theory.py … No module named 'scipy'` | prewarm 碰到 opt-in 博弈论子模块（默认关、懒 import）；scipy 两平台 bundle 均无（mac 同样） | 良性，无需处置；判据 = `/taiyi/pan` 回 `ResultCode 0 + source kintaiyi`；勿为此加 scipy（瘦身红线） |
| `doctor` 报 `services:java_backend_not_running` / runtime_state `degraded_chart_only` | Java 后端死或被拦（Windows 常见 = 代理/VPN/安全软件 WFP 拦 JDK-17 AF_UNIX loopback，jar 在 Spring bean 构造期秒退且自身日志为空） | 降级模式设计行为：chart 侧技法照常可用；`doctor.java_diagnostics` 有启动器捕获的崩溃摘录；用户侧处置 = 禁用干扰软件并重启（issue #14） |
| Java 族技法（nongli / bazi / ziwei / liureng）报 HTTP 500 | **9999 是通用码，先读 `Result` 原文**：`no.register.app.in.sys.forapp` = 请求没带/没签对 `ClientApp`（注册表在 jar 内 `data/rsakey.json`，与 Mongo 无关）；`begin 1, end 3, length 1` / `200001` = 请求缺 `lat` 的上游崩溃（按**年**缓存，故时好时坏——复现要换冷年份）；`Timed out … mongodb.host` = 实例裸 `-jar` 起的，jar 内写死的 Mongo 主机名解析不到 | 裸 HTTP 探针恒回第一种、不可作判据；一律用 `service.run_tool` 正规路径复现（§8 验证流程 5）；第三种改用 `start_vendored_instance.sh --with-java`（桌面模式，无 Mongo 也全族可用） |
| 第一次调某个技法就超时（Codex 60s / 其它客户端各自默认），而 runtime 其实正常 | 首次启动含解压 + CDS 训练（300–900 s） | 已改为有界启动：超预算回 `runtime.starting` + `retry_after_seconds`，**重试同一个调用**即可；`HOROSA_RUNTIME_CALL_WAIT_SECONDS` 调预算；`runtime status` 看启动器日志 |
| Clash / VPN 下「无法连接本地后端」而服务健康 | 回环探测走了用户代理 | 已内建绕代理（`loopback_httpx_client`）；自己 curl 排查时设 `NO_PROXY=127.0.0.1,localhost` |
| 用户的星阙桌面端被本工具关掉 | 旧 stop 按端口动手，不问归属 | 已修：只停**强证据**属于自己的（nonce / 命令行含 runtime 根 / 我方 pid）；守卫 `verify_runtime_scripts.py` + `tests/test_runtime_ports_identity.py` |
| `runtime.port_conflict_foreign` / `_unknown_holder` | 8899/9999 被别的进程占着，本工具**不会**代为终止 | 关掉报错里点名的进程，或 `HOROSA_PORTS=auto` 自动挑空闲口；确知是 Horosa 后端时 `HOROSA_RUNTIME_TRUST_PORTS=1` |
| doctor 报「端口被 另一份星阙实例（horosa-chart / horosa-backend；pid … `…\HorosaDesktop\embedded-runtime\…`——很可能是你开着的星阙桌面端…）占着」（`identity.nonce_mismatch`） | 星阙桌面端（或另一个 runtime 根）占着默认 8899/9999：它说的是星阙协议，但 nonce 不是本工具这一份，所以本工具既不采用、也不代为终止。装了桌面端的用户的默认形状 | 不想关桌面端：`HOROSA_PORTS=auto` 让本工具换端口；想直接用桌面端的引擎：设 `HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT` 指向它（外部模式）；或关掉它再重试。v0.39.0 前 doctor 把这种情况误报成「一个查不出身份的进程」并叫人关掉它（台账 v0.39.0） |
| 某个客户端里 horosa 一个工具都没有 / 装了却不出现 | 配置写错（占位符未展开、缺 `--transport stdio`、目录搬了、Codex 默认 10/60 s 超时） | `uv run horosa-skill client check`（读它**实际写着什么**）→ 按 `fix_command` 重生成 |
| 容器里连不上而宿主 curl 正常 / `421 Misdirected Request` | Host 头不在 DNS-rebinding 白名单 | `host.docker.internal` 已默认放行；自定义域名加 `HOROSA_MCP_ALLOWED_HOSTS` |
| 维护机上 `test_error_paths_return_a_conformant_envelope` 红、CI 绿 | 默认端口上有活服务，只钉 `HOROSA_RUNTIME_ROOT` 拦不住，本该失败的路径成功了 | 同时把 `HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT` 指到不可达地址（§8 验证流程 4） |
| Windows 首次启动弹防火墙 / `doctor` 报 `listener:not_loopback_only` | 旧模板起 Java 没钉 `--server.address=127.0.0.1`，绑在 0.0.0.0 | 升级 horosa-skill 后 `runtime restart` 重套模板（每次 start 都会重拷 `.ps1`）；`doctor.listener_scope` 应变为 `loopback_only: true` |
| Windows 用户名带空格（`C:\Users\John Doe`）时 chart/Java 都起不来，`.horosa-local-logs` 里 python 报找不到文件 | 旧模板 `-ArgumentList` 路径元素没引号，被拆成两段 | 升级后 `runtime restart`；判据 = `tests/test_runtime_launcher_templates.py` 的引号断言（v0.38.0 B1） |
| 只有 Windows：chart 类工具 `tool.backend_param_error`（/chart 回 `{"err":"param error"}`），chart 日志 `KeyError: 'Chiron'`；同一载荷 mac 全绿 | Swiss Ephemeris 的状态在 Windows 上是**线程本地**的（`sweodef.h`），上游 v3.11.2 的星历路径短路在进程级记「已设」→ CherryPy 池线程从没设过路径 → 默认 `\sweph\ephe\` 里找不到 `seas_18.se1`（行星静默退 Moshier，小行星直接丢） | 启动器模板起 chart 前 `$env:HOROSA_EPHE_PATH_FASTPATH = "0"`（`verify_runtime_scripts.py` 守着）；旧安装升级 skill 后 `runtime restart` 重套模板（v0.40.0） |
| 只有 Windows：服务刚起时同一个星历 / 产前朔望请求几次结果不一样（浮点末位，或事件时刻差秒级），热起来后才稳定 | 上游 astroextra 直接调 swisseph、不经 flatlib：没服务过 flatlib 请求的池线程没设过星历路径，libswe 落到编译期默认 `\sweph\ephe\`（干净机 Moshier；装过别的占星软件的机器读其旧文件）；用户全局 `SE_EPHE_PATH` 指到别处也会这样 | 启动器模板起 chart 前设 `SE_EPHE_PATH` 指向自带 swefiles（`verify_runtime_scripts.py` 不变量 6 守着）；旧安装升级 skill 后 `runtime restart` 重套模板（v0.40.0 公开后） |
| Codex 里 horosa 一堆报错 / 首轮看不到工具 | 多半是 `startup_timeout_sec`/`tool_timeout_sec` 没写（Codex 默认 10 s/60 s，冷启动与择日扫描都超） | `horosa-skill client check --client codex`（v0.38.0 起缺省也报 `codex_*_timeout_missing`）；重跑 `client config --format codex --write ~/.codex/config.toml` |
| 矩阵 lane / 自己写的脚本把 live 闸门跑成 `java_routes_dead`，而 Java 明明活着 | `HOROSA_SERVER_ROOT` 被设成 doctor `endpoints[*].url`（带 `/common/time` 探测路径） | 只取 scheme://host:port（`verify_runtime_live.origin_of`）；闸门探的是 `<root>/nongli/time` |
| live 全套只红在 `test_sync311_*` / sanshiunited 这类「钉上游新行为」的用例（`kook` 为 None、地点行回「星阙地点」、金标行格式差一列、castSeed 不复现） | 主干契约领先于已装 runtime：payload `export_registry_version` < 本树 `AI_EXPORT_SETTINGS_VERSION`（main × 公开 latest 的矩阵形状） | 偏斜非回归：这类用例挂 `requires_current_runtime_contract`（偏斜即 skip 并写明）；要验新行为就装下一版 runtime 或起 vendored 实例 |
| live 只红 `test_live_chart_service_reproduces_the_upstream_goldens` 的 ephemeris，diff 只在「留与顺逆转向」表（时刻差几十秒 / 方向对调） | 后端与 fixture 不是同一代留算法：v3.15.0 起上游由位置求极值、取到分钟、速率变号定向；旧后端（≤ v3.14）按速度过零求根、方向取噪声符号（台账 v0.40.0 / v0.53.0-dev） | 先核实例是不是 pin 住的上游；fixture 已按 v3.15.0 实抓（v0.53.0），live 比对停滞行时刻 ≤ 10 s、方向 = `station_truth`；别回头加纠正 |
| 改了端口（`HOROSA_PORTS=auto` / `HOROSA_LOCAL_*_PORT`）后 `runtime stop` 退出 0 却 `ok: false`、状态 `stop_requested`、端口仍在听 | 停脚本按端口命名的 pid 文件找进程，此前拿的是裸 os.environ（找默认端口的文件） | v0.38.0 起 start/stop 共用 `_launcher_env()`；升级后 `runtime stop` 即生效；残留进程按 PID 停（`lsof -nP -iTCP:<port> -sTCP:LISTEN`，永不 `pkill -f`） |
| `doctor` 报 `quarantine:runtime_binaries` / macOS 首次起 runtime 失败且无日志 | 浏览器下载的归档解出的 python / java / node 带 `com.apple.quarantine`，Gatekeeper 首次执行拦下 | 跑报告 `quarantine.fix` 给的 `xattr -dr com.apple.quarantine <current>`，再 `runtime restart`（只报不改，v0.38.0 B6） |
| 看不懂 doctor 的码 / agent 把 issue 码原样甩给用户 | 码是给脚本的 | `doctor --explain`（stderr 6–10 行人话，stdout 仍纯 JSON）；报告 `advice[]` 每码一句 `user_summary` + `next_action`（码表 `doctor._DOCTOR_ADVICE` 与 `manager.DOCTOR_ISSUE_CODES` 锁步） |
| Windows 装到 OneDrive / 长用户名下 `runtime.install_long_path` | 最深载荷条目近 200 字符 + 安装临时目录 | `doctor.windows.headroom_chars`（按 `.hi-XXXXXXXX/x/` 前缀估，v0.38.0 起比旧 `.horosa-install-…/extract/` 多约 20 字符）为负即会拒：`HOROSA_RUNTIME_ROOT=C:\horosa` 或 `LongPathsEnabled=1` |
| 慢网 / 企业代理下 `runtime.install_download_failed` | 每块 1 MiB 之间的读超时 120 s、每镜像 3 次 | `HOROSA_RUNTIME_DOWNLOAD_TIMEOUT_SECONDS` / `HOROSA_RUNTIME_DOWNLOAD_ATTEMPTS`；`doctor --probe-network` 看哪个镜像通（默认 doctor 零外网请求） |
| `setup` 在第 1 步 `network_probe` 就失败（5 s 内，`setup.network_unreachable`） | 清单 URL 经所有镜像都取不到（github.com:443 不通 / 代理拦 HEAD） | 失败包 `details.next_action` 给三条路：`HOROSA_RUNTIME_MIRROR=<前缀>`、`--archive <本地归档>`、`--no-probe-network` 跳过预检；`retry_command` 已带后者（v0.38.0 B4） |
| `setup --vectors` 在 `vectors` 步失败（`setup.vectors_failed`） | `steps.vectors.failure`：`deps`（依赖进不了启动器环境：没有轮子 / 连不上 PyPI）/ `download`（模型下不来）/ `disabled`（`HOROSA_KNOWLEDGE_VECTORS=0`）/ `timeout` / `unreadable` | 配置没动。`download` 设 `HF_ENDPOINT=<镜像>` 或把两份文件放进 `HOROSA_EMBED_MODEL_DIR`；不要向量就 `--no-vectors`，搜索照常（BM25） |
| `setup` 在 `stdio_probe` 失败（`setup.stdio_probe_failed`） | 客户端将要执行的那条命令起不来 server：命令路径不对、uvx 首跑下载失败、工具数与工具面不符 | 看失败包 `details.command` 与 `details.stderr_tail`；uvx 形态可先手跑 `uvx --refresh --from <wheel URL> horosa-skill --version`；checkout 内改 `--launcher uv`（v0.38.0 B4） |
| 自备知识库里明明有文件，计算时告警「没能带入」/ `knowledge mine` 里没有它 | 文件读不了（非 UTF-8 / UTF-16 / GB18030、> 2 MB、空、与别的文件同名、链到文件夹外）或同名多条有歧义 | 看 `knowledge mine` 的 `problems`（逐个文件写了原因）；歧义时用完整 id（相对路径去扩展名）；误删的从 `knowledge trash` → `knowledge restore <trash_id>` 放回（v0.43.1-dev） |
| 只有 Windows：太乙 / 三式合一报 `runtime.*` 或空的 `taiyi` 段，chart 服务 stderr 是 `DLL load failed while importing _parse_times: An Application Control policy has blocked this file` | Smart App Control 拒绝加载载荷里的 `astropy/time/_parse_times.pyd`（无签名、流行度不够；同一文件在旧根放行、新装 / 升级后被拦） | v0.43.1-dev 起 manager 每次 start 把应用控制替身拷进随包 Python（astropy 落回纯 Python 解析器，结果不变）：升级 skill 后 `runtime restart`；stderr 应改见 `horosa: Windows Application Control blocked … using the pure-Python fallback` |
| 只有 Windows：管道 / 重定向下 `horosa-skill --help` 抛 UnicodeEncodeError，或 stderr 的 JSON 解析时 UnicodeDecodeError | 文本流是 ANSI 代码页（cp1252 / cp936），而 JSON 输出按 UTF-8 写 | v0.47.2-dev 起所有入口统一 UTF-8；消费方一律按 UTF-8 解码（PowerShell 5.1 管道仍会按 OEM 重编码，用 `--output` 文件） |
| 报告路径变成 `名字 (1).pdf`，结果带 `requested_output_path` | 目标开在 Acrobat / Word 里，新报告另存（设计行为） | 关掉旧文件后重新生成即回原名；旧文件未动 |
| 太乙 / 三式合一择时报 `js_engine.timeout` | 扫描超出按窗口给的墙钟（每天 4 秒、封顶 540 秒；`details.timeout_seconds` 是实际用的数）：机器特别慢或在仿真里跑，不是引擎坏了。v0.49.1-dev 之前一律 60 秒，这两个技法的 92 天窗口在 Windows x64 上必超 | 拆短窗口；或调大 `HOROSA_JS_ENGINE_TIMEOUT_SECONDS`（取两者较大）并重启客户端 |
| Windows：客户端里 horosa 起不来 / `setup` 在 `stdio_probe` 失败带 `diagnosis.cause = windows_app_control_blocked`；终端里 `uv run …` 报 `Failed to spawn: … (os error 4551)` | Smart App Control（应用控制）拒绝运行 uv 给该环境现生成的 `Scripts\*.exe`（trampoline 无签名、无云端信誉，同机时拦时放）；`python.exe` 不受影响 | `setup` / `client config` 加 `--entry module`（SAC 开着时 `--entry auto` 已自动这样写）→ 配置变成 `… python -m horosa_skill serve`；终端里同样改用 `uv run python -m horosa_skill …`；doctor `windows.smart_app_control` 看状态；不必关闭 SAC（v0.43.1-dev 台账） |
| Windows：`setup`（或 lane 的客户端步骤）在 `stdio_probe` 失败，失败包带 `details.diagnosis.cause = windows_file_in_use`（stderr 尾巴是 `failed to remove file …\Scripts\horosa-skill.exe … (os error 32)`） | 另一个已挂着的 horosa MCP 会话（`uv run … serve`）占着 venv 里的 exe / 已加载的 .pyd；客户端那条 `uv run` 要先把 venv 同步到当前版本（`git pull` 换过版本号就会触发），删不掉被占文件，server 未启动即退出。macOS/Linux 可替换运行中的文件，不会遇到 | 关掉（或重启）挂着 horosa 的会话再重跑；终端里的 `uv run` 可临时 `UV_NO_SYNC=1`（依赖未变时安全）；维护机复验一律在**独立 git worktree**（自有 venv）里跑门禁与 lane，别和本机开着的 MCP 会话抢同一个 venv（v0.39.0 台账） |
| `setup --client claude-code` 只打印了命令没注册（`config_mode: printed`） | `claude` 不在 PATH（GUI 装的 Claude Code 没把 CLI 放进 shell PATH） | 复制 `steps.config.command` 到有 `claude` 的终端执行，或 `--scope project` 写当前项目的 `.mcp.json`（v0.38.0 B4） |
| Windows ARM（骁龙本）上 `install` 成功但结果带 `runtime.platform_emulated`、`doctor` 报 `emulated: true` | 不是故障：本机没有原生载荷，自动装了 win32-x64 载荷走 Windows 11 x64 仿真（v0.38.0 A4） | 正常使用；冷启动更慢，矩阵里 `HOROSA_RUNTIME_START_TIMEOUT_SECONDS=900`；若报 `install_missing_platform` 说明清单连 win32-x64 都缺，先查发布完整性 |
| Apple Silicon 上 `install` 报 `install_missing_platform`，`platform` 却是 `darwin-x64` | 宿主 Python 是 x86_64（Rosetta 下的旧 Homebrew / conda），旧 `_platform_key()` 照抄 `platform.machine()` | v0.38.0 起 `sysctl.proc_translated` 判出真芯片给 arm64 载荷（载荷自带解释器，宿主架构无关）；`doctor.arch.emulated: true` 只是提示 |
| `install` 报 `runtime.install_os_too_old` | 载荷声明的 `min_os`（派生 Windows 载荷 = 10.0.17763，即 Windows 10 1809）高于本机 | 升级系统或网关模式；`details.host_os` / `min_os` 已给出两边版本 |
| 终端里 `uvx …` 能跑，Claude Desktop / Cursor 里却起不来（file not found） | GUI 客户端在 Windows 上不继承 shell PATH，配置里写的是裸 `uvx` | 重跑 `client config`（v0.38.0 起写绝对路径）；`client check` 报 `command_not_on_path` 即此症 |
| Windows smoke 绿，但 step 里某条命令其实失败了 | GitHub `pwsh` 多行 `run:` 只拿**最后一条**命令的退出码当结果（v0.38.0 前 `tool run --output` 这个不存在的参数在此安静失败了几十轮） | 每个 pwsh 多行块首行 `$PSNativeCommandUseErrorActionPreference = $true`（`tests/test_ci_workflow_shape.py` 守）；关键产物要 `Test-Path` + 断言 `.ok` |
| Windows 上 Java 后端起不来（`java_diagnostics`：`Unable to access jarfile …??…` / `could not find java.dll`），或 chart 族大量报 `tool.backend_param_error` 而 chart 服务 stderr 是 `KeyError: 'Chiron'`；install 报 `runtime.path_not_ascii`；doctor 报 `windows:runtime_root_not_ascii` | runtime 根含非 ASCII 字符（中文用户名下的默认根即是）：随包 JDK 17 的 java.exe 用 `GetCommandLineA` / `GetModuleFileNameA`，pyswisseph 把 UTF-8 星历路径交给 C `fopen`（Windows 按 ANSI 解）——中文系统上的中文用户名同样中招 | `setx HOROSA_RUNTIME_ROOT C:\horosa`（纯英文路径），新开终端并重启 AI 客户端后重装；0.38.1 起 install 在下载前就拒并给出这条修法 |
| Windows 上用户名带中文 / 重音，健康机器却报 `port_conflict_foreign` / `stop_refused_foreign` | v0.38.1 前 PowerShell 的命令行输出按 UTF-8 解，而 Windows PowerShell 5.1 往管道写的是 OEM 代码页（cp437 / cp936），路径子串永不相等 | 升级到 0.38.1：映像路径（ctypes）是首选证据，PowerShell 只搬 base64 字节；`doctor.endpoints[].identity.evidence` 应见 `process.image_under_runtime_root` |
| `doctor` / `runtime status` 在 Windows 上跑几十秒到几分钟，MCP 客户端直接掐掉 | 探针各自超时相加（两端口 × 两地址族 netstat + 每个持有者一次 PowerShell）没人管总量 | 0.38.1 起 doctor 25 s / status 15 s 硬顶，`report.budget.skipped` 列出被预算挡住的探针；仍慢看 `budget.timings` |
| `install` / `upgrade` 报 `runtime.install_refused_running_foreign`，`--force` 也不行 | 端口上跑着不是本工具起的星阙服务，且**证明不了它的文件在别的根**（查不到持有者 / 持有者住在本根下 / 只有 app 标记的旧载荷）；升级不砍陌生人是不变量。持有者全在别的根（桌面端 / 另一 runtime root）时**不再拒**：放行 + `runtime.install_ports_held_elsewhere` 警告（v0.38.1 复审） | 关掉那个服务，或 `HOROSA_PORTS=auto` 换端口后再装；只是自家旧服务在跑时升级会自动停 → 换 → 起（结果 `stopped_before_swap` / `restarted`） |
| `runtime stop` 报 `runtime.stop_refused_clients_attached` | 另一个 MCP 客户端会话（Claude Code / Cursor 的 stdio server）仍挂在这份 runtime 上 | 关掉那些会话；确认要停就 `runtime stop --force`；只想重启用 `runtime restart`（客户端自动重连） |
| Zed / VS Code 的 `setup` / `client config --write` 报「不是合法 JSON」 | 配置文件带注释 / 尾逗号（JSONC） | 0.38.1 起走 `jsonc.upsert_server_entry` 文本级插入（注释保留、只动 horosa 条目、写完回读）；仍红说明括号不配对 |
| 终端里 doctor ready，Codex 里技法全报 `runtime.not_installed` | Codex 不转发 shell 环境，server 用另一套 runtime 根 | `client check --client codex` 报 `codex_env_roots_missing`；重跑 `client config --format codex --write`（env 表写两个绝对根）；`setup` 的 stdio 探针读 `horosa://runtime/status` 直接报 `setup.stdio_probe_runtime_mismatch` |
| doctor warning `runtime:payload_outdated` | 已装载荷落后于最后一次看到的发布清单，或 `export_registry_version` 低于本包期望（本机 0.3.0 / 6 < 14 一直被报 ready） | 按 warning 的 `fix` 跑对应上下文的 `upgrade` 命令；`doctor --probe-network` 刷新版本缓存 |
| 维护机上 `test_runtime_manager.py` 全绿、CI 上四条红在 `runtime.port_conflict_unknown_holder` | v0.37.0 起只 stub `_service_status` 的用例会拿那个 URL **真的**跑归属判定：维护机 9999/8899 上跑着真 runtime → ours；CI 上没人监听 → unknown | 本机复现要连**归属**一起伪装：autouse fixture 把 `identity.probe_identity` 打成返回 None、`listener_pids` 打成返回 `[]`，`pytest -p <plugin>` 挂上去。`_managed_mode` 已内置 classify_endpoint 桩 |
| `client openclaw-setup` / `openclaw-check` 在 Linux / Intel Mac 上打出 `NameError: name 'details' is not defined` | v0.38.1 错误格式化的 `runtime.platform_unsupported` 分支读了未定义的名字（只在不发载荷的平台可达，没有测试走过） | main 已修（随下一版）；在那之前照网关模式配置 `HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT`，`doctor --explain` 给同样的出路；`verify_undefined_names.py` 守住同类 |
| OpenClaw smoke / `client openclaw-setup` 报 `client.command_timeout` | 看 `details`：`phase: npx_install` = npx 首次下载 mcporter 超时；`output_complete: true` = 结果已完整打印但进程没退出（进程树里有子进程拖住管道）；两者都不是 = 调用本身没回来 | `npm i -g mcporter`（或 `HOROSA_MCPORTER_BIN`）；`MCPORTER_DEBUG_HANG=1` 重跑看 mcporter 在等哪个句柄，清掉残留 `horosa-skill serve --transport stdio`；其余先 `doctor` |
| 奇门 / 奇门择日 / 七政大限在**交节当日**与星阙不同 | v0.40.0 前 `src/shared/localNongliAdapter.js` 是近似公式（2026 立春差 6 小时），奇门本地路由 / 择日扫描 / 七政年界都吃它 | 已改为 verbatim vendor 上游 `utils/localNongliAdapter.js`（lunar-javascript 精确表 + 当地钟表折算）；selfcheck 值级金标守着 |
| 新装的 Devin Desktop（原 Windsurf）里看不到 horosa | 2026-09-08 起 Cascade 被移除，Devin Local 只读 Devin CLI 的 `~/.config/devin/mcp_config.json`（Windows `%APPDATA%\devin\mcp_config.json`），旧 `~/.codeium/windsurf/mcp_config.json` 不再被读 | 0.40.0 起 `setup --client windsurf` 写 Devin 路径（已有旧文件者原位合并）；`client check --client windsurf` 报两处路径 |
| Codex 里 horosa 工具的参数**没有说明**（模型乱填参数） | Codex ≥ 0.158 对每个工具的 inputSchema 有 5000 B 预算，超出即「压缩」剥掉 description | 今日最大 3274 B（v0.48.0），`verify_mcp_list_budget` 硬顶 5000 B；若某天红了先瘦 schema，别加 `tool_input_schema_max_bytes`（老版本 Codex 对未知键整块拒收） |
| 周一矩阵只有 Windows lane 红、step 是 `Live verification (Windows)`、产物里没有 pytest.log | pytest 预算到顶被杀（旧版无日志） | 看 lane-report `steps.pytest.seconds` 与 `budget_seconds`；预算按主机（nt 2700）；pytest.log 现在流式落盘，超时也有尾巴 |
| 八字快照农历行「闰闰五月」 | 上游 BaZi.js:317 对本地引擎结果重复加「闰」前缀（上游页面同样如此） | 0.40.0 起 bespoke `baziSnapshot.js` 声明式偏离：month 已带「闰」不再叠加；Java 形状仍加前缀 |
| 星历「留与顺逆转向」的方向与星阙桌面版不同（或与天象不符） | 桌面版 / runtime 还是 v3.14 及以前：旧 `calc_stations` 按留点那一刻≈0 的速度正负定向，是浮点噪声（金标 41 个留错 19 个） | v3.15.0 起上游速率变号定向、skill 原样转交（0.40.0–0.52.x 的方向纠正已在 0.53.0 撤）；升级桌面版 / runtime 即一致 |

## 9. Stability invariants（稳定性不变量 — don't regress these）

A global stability pass hardened these; keep them true when you touch the relevant code. 按六个主题分节——新增不变量放进对应小节，
同主题已有条目**先合并再加**（Compaction gate，§2）：

### 9.1 运行时生命周期 · 端口 · 身份（runtime lifecycle / ports / identity）

- **doctor 不凭一次探测判「半边没起」（v0.47.4）。** 只有一边通、一边不通才短暂复探（`_service_status_settled`，3 次 × 0.5 秒）；全通或全不通一次定论，
  没起的 runtime 上 doctor 不变慢，一直不通照报。瞬时抖动的成因未查清（CI 里 0.374 秒的快速失败），修法不依赖它。守卫 `tests/test_doctor_partial_reprobe.py`。
  测 doctor 某一块时只断言那一块（如 `services:*`）：`create_runtime_archive` 只造 macOS 布局，整体 `ok` 在 Linux / Windows CI 上为 False，macOS 本机绿不算数。
- **起与停同源同环境（v0.38.0 A5 真机 lane 首跑抓到）。** 启动器与停脚本的 env 只从 `manager._launcher_env()` 出
  （`HOROSA_SERVER_PORT` / `HOROSA_CHART_PORT` / HOME 族）——上游停脚本按端口命名的 pid 文件找进程，端口不一致 =
  永远停不掉、状态卡 `stop_requested`。守卫 `test_stop_passes_the_same_ports_as_start_to_the_stop_script`；
  生命周期操作只在 stub 上绿过不算数，矩阵 lane 的 stop 步骤要求端口真释放。
- **启动是异步、幂等、跨进程互斥的。** `start_local_services(wait_seconds=)` 最多阻塞预算秒，
  超出即 `{"starting": True, retry_after_seconds}` → 工具层的 `runtime.starting`。跨进程锁
  （`runtime/pidlock.py`）超预算时交给**启动器自己的 pid**（`LAUNCHER_OWNER`）；加锁后的每一条
  出口都在 `finally` 里释放（不释放会让一个长命的 serve 把后续所有启动永久挡死）。
  记着别的进程 pid 的锁按时长封顶（`_AGE_CAPPED_OWNERS`，960 s，大于一次启动的上限）：pid 会被回收，「活着」不等于还是它；
  持锁进程自己的 pid 不封顶，活着就不回收。服务全起来、等到别人起好、停服务成功时 `release_launcher` 收回，只动启动器的锁（v0.47.2-dev）。
- **绝不采用身份不符的服务栈，也绝不终止不属于自己的进程。** 「HTTP 200」不是身份证明：
  归属判定走 `runtime/identity.py` 的三级证据（`/horosaIdentity` 的 app 标记 + 启动 nonce → 监听
  进程命令行含 runtime 根 → 我方注册表 pid 存活）。`ours` 才用它，**强证据**才允许停/重启它
  （只有 app 标记 = 可能是用户自己开着的桌面端）。查不到持有者 ≠ 端口空着。
  握手已下结论的 foreign 分支（nonce 不符 / 别的 app）同样要**点名**持有者（`identity._name_holders_cheaply`：Windows 只走 ctypes 映像，
  不起 PowerShell），报错措辞按证据**实际证明了什么**来——星阙标记说「另一份星阙实例」，只有什么都没证明时才说「查不出身份」
  （`_doctor_summary`；v0.39.0 台账）。
  停脚本按 runtime 根路径限定 kill 范围，永不按进程名杀；管理器里没有任何一条路径可以终止不是我方登记的 pid。
- **状态文件原子写。** `runtime-state.json` 走 tmp + `os.replace`（`runtime/registry.py`）；
  一次 `write_text` 会让并发读者读到半个 JSON → 判成「没在跑」→ 再起一次。整份覆盖时保留
  别的进程写进来的长寿字段（`launch_nonce` / `clients` / `launcher` / `service_pids` / `ports`）。
- **pid 存活判定在 Windows 上走 ctypes `OpenProcess`，永远不调 `os.kill`。** Windows 的 `os.kill`
  没有信号 0 语义 —— 对任何非 CTRL 信号它直接 `TerminateProcess`，也就是会把目标**杀掉**而不是探测。
- **就绪分后端，重启有冷却。** Java 挂/chart 健康时，`start_local_services` 在冷却期
  （`runtime_java_retry_cooldown_seconds`，默认 120s）内返回 `{degraded, skipped_restart}`，**绝不** stop 健康的
  chart 服务；`_call_remote` 对 Java 端点冷却期内快速失败 `runtime.java_backend_unavailable`，chart 端点不受
  影响。新增「探针失败就重启」的路径前先读管理器的降级状态（v0.36.0）。
- **Java 实例只按上游桌面模式起，「live 需 Mongo」不再是合法理由。** jar 内 `conf/properties/cache/*.properties`
  把 Mongo 主机写死为 `mongodb.host`；裸 `java -jar` = 每个碰库请求 30s 超时后 9999，被当成环境限制记了十个版本。
  起法四件（`--mongodb.ip=127.0.0.1`、`HOROSA_DESKTOP_MONGO_OPTIONAL=1`、`HOROSA_MONGO_FALLBACK_DIR`、
  `needtranslog=false`）由 `start_vendored_instance.sh --with-java` 内置、`test_guard_wiring` 守；app 注册在 jar 内
  `data/rsakey.json`，与 Mongo 无关。发版前的 live 判据从此是 **0-skip 全量**（数字见台账），
  `MONGO_PORT=<空端口>` 可模拟干净机器（走文件回退）。
- **install / upgrade 换目录前必停自己的服务，且永不停陌生人的（v0.38.1 R3）。** `install()` 在 `replace(previous)` 之前先
  `endpoint_identities`：全不可达直接换；全部 `started_by_us` → `stop_local_services(ignore_clients=True)` → 换 → `start_local_services()`；
  可达但不是我们起的 → 先问 `identity.holders_outside_runtime_root(port, runtime_root)`：监听者**全部**证明跑在本根之外
  （映像 / 命令行都不在本根下 —— 用户的桌面端、另一个 runtime root）→ 换目录动不到它们的文件，**放行**、不停任何进程、
  记 `runtime.install_ports_held_elsewhere`（`held_by` 点名；next_action = 关那份实例或给本 runtime 换端口再 start）；
  任一证明不了（查不到 / 住在本根下 / 点不出名）→ `runtime.install_refused_running_foreign`，`--force` 不覆盖
  （**永远不把「查不到」当「在别处」**）。原因：旧清单钉着默认端口 + 桌面端占着它们是最常见形状，原来的
  拒绝把用户卡死，且提示的 `HOROSA_PORTS=auto` 对它无效（闸探的是旧清单的端口）——见台账 v0.38.1 / 2026-09-15。
  `tests/test_runtime_manager.py` 锁顺序 `["stop", "swap", "start"]`，并锁「别处 → 放行不 stop」与「部分证明不了 → 仍拒」。
  换目录全程（stop → 换入）持 `.runtime-start.lock`（`_swap_in_payload`），换完放锁再重启：别的会话只见 `runtime.starting`，不会从旧树起启动器；锁被占等不到报 `runtime.install_start_in_progress`，current/ 不动（v0.47.2-dev）。
- **崩溃后不用人动手（v0.47.2-dev）。** `.hi-*` 写 `.owner` 记 pid，install 一进来就清（属主死了 / 活着但超 6 小时 / 无标记超 1 小时），也在卸载清单里。current/ 缺失且 `previous/` 完整（`_payload_is_complete`）时恢复，只在 `start_local_services` 与 `_swap_in_payload` 做且要持启动锁：放进 `_require_runtime` 会让卸载把要删的东西挪回来，不持锁会撞上 install 的两次改名之间。下载的 416 看 `Content-Range`（总长等于分块 = 已完整），否则丢分块从头下；镜像回退看内容不只看 HTTP：清单要是含 `platforms` 的对象，归档逐候选校验 sha，坏字节不留给下一个候选续传。原始 URL 永远是最后一个候选。`doctor` 只读，不自愈。
- **`runtime stop` 不在别的 MCP 客户端脚下抽走服务（v0.38.1 R14）。** 登记表里仍存活的客户端 → `runtime.stop_refused_clients_attached`；
  `--force` 才停；`restart` / 升级换目录 / `uninstall` 走 `ignore_clients=True`（服务马上回来或本来就要删）。死掉的登记不拦。
- **stdio server 在客户端关掉 stdin 后 15 s 内退出（v0.38.1 发布后）。** 退出路径上不留非 daemon 线程、不阻塞（runtime 预热线程是 daemon）；
  孤儿 `serve` 会一直登记为 attached client，让 `runtime stop` / 升级拒绝，还会拖住调用方的 stderr 管道（TS SDK 以 inherit 起 server）。
  `tests/test_stdio_server_exit.py`（真子进程、不带 `--skip-runtime-start`、真调一次工具）在 Linux 与 Windows CI 上都跑。
- **Windows 上 runtime 根必须纯 ASCII，交给 java.exe 的参数一律纯 ASCII（v0.38.1）。** 随包 JDK 17 的 java.exe 用 `GetModuleFileNameA`
  找 java.dll、`GetCommandLineA` 读参数；Swiss Ephemeris（pyswisseph → C `fopen`）拿 UTF-8 路径、Windows 按 ANSI 解——「代码页能表示」
  也不够（「horosa lane é」下 Java 起来了，星历仍打不开）。所以 ① install 在下载前用 `windows_runtime_path_ok`（纯 ASCII）拒绝
  （`runtime.path_not_ascii`），doctor 报 `windows:runtime_root_not_ascii`；② 启动器 jar 参数是相对 `$Root` 的字面量 `$JarArg`
  （`verify_runtime_scripts.audit_windows_launcher` 守）。自动迁移到 ASCII 位置**没做**（ACL / 抢注面，待定）。真机证明：runtime-matrix
  Windows lane 的 `non_ascii_root_refusal` 步骤 + 「horosa lane runtime」根；三轮失败证据见 LESSONS v0.38.1 ⑥。
- **子进程文本一律显式解码（v0.38.1 A1/A19）。** `subprocess.run(..., text=True)` 必带 `encoding=`（UTF-8，或 tasklist 的 `oem`）
  + `errors="replace"`；归属证据优先走不经代码页的 ctypes 映像路径；PowerShell 只允许搬 base64 字节。`tests/test_subprocess_encoding.py`
  AST 扫描基线 0。
- **Runtime manager:** close file handles before `shutil.rmtree` on the Windows start path; a missing
  local `--archive` raises `RuntimeError`（which `install` catches）, not a raw tarfile error.

### 9.1.1 安装 · 下载 · 卸载 · 环境变量 · JS 引擎（v0.50.0-dev 运行时与环境批）

- **锁的「有人持锁」只有一个证据：锁文件已存在（v0.50.0-dev，E-08）。** 建不了锁文件的其它原因是 `LockDirNotWritableError`，
  start / install 报 `runtime.root_not_writable`，doctor 报 `runtime:root_not_writable`（只读探测）。锁里记 `start_token`
  （`procs.process_start_token`，只做相等比较）：pid 活着但口令不同 = pid 被回收，按死持有者回收；取不到口令按「不知道」走旧规则。
- **归档格式看内容不看后缀（E-04）。** `runtime/archives.py::sniff_format` 认魔数；读不了的归档一律 `runtime.install_archive_invalid`
  （`details.detected_format`），磁盘错误不算归档坏；`install --sha256` 是手工归档唯一的核对手段。文档里的 `--archive` 配方由测试按原文真跑。
- **清单没有 sha256 不装（C-15）。** 走网络的下载必须有摘要（清单或 `--sha256`），否则 `runtime.install_sha256_missing`；清单与归档都在
  本机时放行并带 `runtime.install_unverified` 告警。「谁控制镜像谁就控制摘要」是另一个问题（镜像信任，待维护者决定），不靠这条解决。
- **断点按内容定名（E-09）。** `manager._partial_paths`：`<文件名>.<sha 前 16 位>.part` + `.part.json` 旁注；来历对不上不续；续传带
  `If-Range`；续出来不对先从头干净重下一次；有进展的断线不吃重试次数；同一内容一把下载锁（`runtime.install_download_in_progress`）。
- **`--purge-data` 只删白名单（E-01）。** `runtime/purge.py::OWNED_NAMES` 登记本工具写进数据目录的每一种文件，新增一种落盘文件就要登记
  （锁步测试把各存储真写一遍再全清）；别的东西列进 `left_in_place`；数据目录只 rmdir；指到家目录 / 家目录上级 / 根 / 包着 runtime 根时
  `runtime.purge_refused`，一个字节都不删。dry-run 与真删用同一个计划。
- **env 值认不出要点名（E-10）。** 解析器返回 (值, 拒绝原因)，`config.env_rejections()` 记下来，provenance 写
  `default:rejected env:<NAME>=<值>`（前缀仍是 default），doctor 报 `env:rejected_value`；服务根 URL 形状不对照用并报 `env:invalid_url`
  （换默认值可能打到用户的桌面端）。值经 `redact_env_value`：名字像 KEY / TOKEN / SECRET 的整段遮，URL 遮 userinfo（doctor 的代理变量同理）。
  新的数值型 `HOROSA_*` 一律走 `config._env_int / _env_float / _env_bool`，不要自己 `float(os.environ[...])`。
- **每个 `HOROSA_*` 都有文档（E-15）。** 说明写在 `env_docs.ENV_FLAG_DOCS`，`docs/ENV_VARS.md` 由 `scripts/gen_env_reference.py` 生成；
  `tests/test_env_reference.py` 锁：登记即要说明、文档逐字节等于渲染、用户文档只许出现登记过的名字。
- **Node 解析一次、读版本（E-11 / C-19）。** `engine/node_runtime.py`：HOROSA_NODE_BIN → runtime 自带 → PATH；HOROSA_NODE_BIN 指空是
  `js_engine.node_bin_missing`（不回落）；低于 `NODE_FLOOR`（与 horosa-core-js `engines.node` 锁步）是 `js_engine.node_too_old`；进程在输出 JSON
  前就死了，`error.message` 是 stderr 里那行 `XxxError`，不是 `{}`。版本按文件身份缓存、已装清单按 mtime 缓存。
- **没有 runtime 归档的平台装 JS 引擎资产，不报「不支持」（E-02）。** `runtime/engine_asset.py`：清单缺本平台但有 `core_js` → `install` 自动
  只装引擎（`mode: engine_only` + `runtime.engine_only_installed` 告警 + 网关出路）；`--engine-only` 任何平台显式。复用 manager 的清单读取 / 镜像 /
  断点 / 摘要 / 安全解包，落 `<runtime 根>/core-js/`（`install.json` 记来历），**绝不碰 `current/`**；解析序 env → runtime → 本资产 → 源码树。
  Node 不随资产走：缺 / 太旧时照装并在 warnings 点名装什么；`uninstall --engine-only` 只删 `core-js*`，完整卸载也带上它。setup 在外部引擎 /
  无载荷两条路上尽力装它（失败不让 setup 失败）。引擎能力只说 headless JS 那部分：紫微、西占、三式、神数仍要 Java / chart（网关）。
- **端口占用看 socket，不只看 HTTP（E-07）。** `ports.port_taken`：有人 accept，或绑不上且点得出监听进程 = 占着；start 起启动器前、
  `runtime.start_timeout` 的 `port_takers`、doctor 都用它；非自家的占用者 → `runtime.port_taken`（不起、不杀）。测试里与 `classify_endpoint`
  一样钉住（`_managed_mode`），因为维护机的 9999 / 8899 上跑着桌面端。
- **升级先留后路，第一次干净启动才删旧版（v0.52.0-dev，PF-04）。** install 换入新载荷后不再立刻删 `previous/`，而是写
  `<runtime 根>/.upgrade-pending.json`（`manager._mark_upgrade_pending`）；`start_local_services` 是 `_start_local_services_impl` 的外壳：干净起来
  （ok、非 starting / degraded / external）→ `_confirm_pending_upgrade` 删标记与 `previous/`（删不掉进结果的 `previous_cleanup` 告警，不算失败）；
  `runtime.start_failed` / `runtime.start_timeout` 且没有 `port_takers`（端口被别人占不是新版的错）→ `_rollback_pending_upgrade`：停服务、拿换入锁、
  `current` → `failed-upgrade`、`previous` → `current`、删标记，抛 `runtime.install_rolled_back`（`next_action: retry_start`）。doctor 报 `upgrade_pending`。
- **wheel 带 runtime 校验和清单（v0.52.0-dev，PF-01 第三层）。** `horosa_skill/data/runtime_pins.json` 只在 release-runtime.yml 的 assemble 里
  由双平台清单生成（`scripts/write_runtime_pins.py`，缺平台 / 缺 core_js / 缺版本即拒），从 tag 的 worktree 重建 wheel（hatch 收 untracked 文件），
  `verify_wheel_contents.py --pinned-wheel` 验过才替换上传。安装时 `RuntimeManager.check_runtime_pin`：钉着的版本 sha 对不上 → `runtime.install_pin_mismatch`
  （镜像 / 清单被换了），**清单 sha 与钉值一致时走镜像也算 `sha256_verified`**；包里没钉这个版本 → `runtime.install_unpinned_version`，除非
  `--sha256` 或 `--allow-unpinned`。源码树 / 开发版 wheel 没有 pins 文件 = 不检查（不能让开发机装不上）。JS 引擎资产（`core_js`）同一道检查。

### 9.2 MCP 面 · schema · 错误信封（MCP surface / schema / errors）

- **工具结果有线上体积预算（v0.46.1）**：官方 MCP SDK 客户端 streamable HTTP 单条 SSE 事件上限 1 MiB，超出整条调用失败。
  `mcp_runner.MCP_RESULT_WIRE_BUDGET`（900 000 B）：转换后超预算时只略去 `data` 里最大的原始子树（说明占位 + `memory show` 指引），
  快照 / 导出段 / 依据卡不动（`tests/test_mcp_result_budget.py`）。加大结果的工具或字段时，用进程内 MCP 客户端量线上字节。
- **工具面（v0.45.0；v0.50.0 计数）**：全量面 = 121 个平铺技法 + 15 门面 = 136（`FULL_SURFACE_TOOL_COUNT`；`UNADVERTISED_TECHNIQUES` 里的 bazi_direct 只作注册键别名，v0.51.0-dev），精简面 = 15 门面 + `horosa_tool_run` = 16（`FACADE_TOOL_COUNT` / `COMPACT_SURFACE_TOOL_COUNT`）。新加的非技法工具做成门面，
  **别塞进 `TOOL_DEFINITIONS`**（那里每一项都计入技法总数）。检索与精读分两个工具（`horosa_knowledge_search` / `horosa_knowledge_read`）。常驻（`anthropic/alwaysLoad`）：
  guidance / dispatch / tool_run / knowledge_search。报告结果带 `file` 文件卡；MCP 层只给协商到 2025-06-18 及以后的客户端追加
  `resource_link`（老客户端按旧联合类型校验，多一个块可能整条作废）。守卫 `tests/test_mcp_tool_design.py`。

- **MCP schema：一个键要么在 schema 上要么不存在；签名求全、广告求准；每工具 inputSchema ≤ 5000 B。**
  ① MCP 扁平面按广告签名丢未声明的顶层键（FastMCP arg_model），
  CLI/tool_run/dispatch 不丢——服务读、文档写、样例带而 schema 没声明的键，MCP 用户会静默拿到另一张盘
  （PR #17 性别、神数五支性别/地点、`showPdBounds`……共 63 例）。守卫 `tests/test_mcp_flat_surface_keys.py`
  （样例载荷原始键 ⊆ 广告签名）；反向由 `verify_schema_knob_wiring` 管。枚举参数的描述与表锁步
  （`test_house_system_docs.py`：hsys 1=Alcabitius、3=Placidus）。
  ② `__signature__`（校验层）永远声明全模型字段——瘦它 = 静默丢键；
  `tools/list` 的瘦身只在注册后重写 `Tool.parameters`（`surfaces/mcp_schema.py`：域核心 + 推运目标 + 工具自有
  字段 + 闸门三键 + `request`）。硬预算全量 ≤256 KB / 精简 ≤30 KB（`verify_mcp_list_budget.py` 棘轮只降不升）；
  加字段/加描述前先量。enum 只进广告层且与表锁步（v0.36.0）。
  ③ Codex 0.158 的 `tool_input_schema_max_bytes` 缺省值，超出即静默剥说明。`verify_mcp_list_budget.py`
  对全量 / 精简两面逐工具硬顶（今日最大 3 274 B，horosa_astro_indiazeri，v0.48.0 瘦身后）；tools/list 总量棘轮照旧。
- **`request` 与顶层参数合并（v0.47.2-dev）。** `_merge_mcp_arguments` = `{**flat, **request}`：两边都算数，同名不同值时 `request` 优先，说明经 `request_conflict_scope` 进 `warnings`。
  调用点在各工具的 `try` 之外，所以合并本身不抛：坏 `request` 原样往下走，由 `_normalize_mcp_request` 报 `tool.invalid_payload`。闸门读合并后的载荷（确认位放哪边都算）。守卫 `tests/test_mcp_request_merge.py`。
- **有档位的旋钮按枚举声明；隐藏字段的两种声明法取并集（v0.40.0）。** 七政 `doubingSu28` 曾声明成 bool：`True` 被后端读成 1（斗柄定房法），
  上游缺省 2，2–8 七档根本传不进——有档位就 `Literal`/enum + 上游缺省，描述与表锁步。长尾旋钮用模型级 `ADVERTISE_HIDDEN` 或字段级
  `x-horosa-hidden` 声明不广告（校验照收、tools/list 零字节），`mcp_schema` 的 `unadvertised` 必须是**两者并集**（git 自动合并曾让后一行覆盖
  前一行，症状只是预算缩了 564 B；`tests/test_mcp_hidden_fields.py` 守）；家族共享的隐藏旋钮放 mixin（`_ChartDayBoundaryKnobs`），
  不进 `BirthInput`（广告层按「不在 BirthInput 里」判子类自有字段，塞进去 = 同名键被静默踢出 tools/list）。
- **MCP HTTP 客户端的头经 httpx.AsyncClient（mcp ≥ 1.30 API；v0.40.0）。** 测试与 lane 用 `streamable_http_client(url, http_client=create_mcp_http_client(headers=…))`，
  留 `streamablehttp_client(url, headers=…)` 退路给 1.29；`pydantic>=2.11` 下限随 1.30。
- **能算 ≠ 能被找到。** 新技法必须同时带：`engine/synonyms.py` 一条（键集与 TOOL_DEFINITIONS 锁步）、
  `engine/router.py` 一条规则（或进 `ROUTING_EXEMPT`）、`contracts/router_corpus.json` 至少一句语料
  （`verify_router_corpus.py` 的 `min_pass` 只升不降）。择日搜索族词面含基底技法名，基底规则一律
  `and not is_zeri`。`HOROSA_TOOLSETS` 未知 token 告警丢弃、全空回落全量，过滤生效即注册 `horosa_tool_run`。
- **每个能走到 `run_tool` 的表面入口都必须先过闸（v0.47.2-dev）。** 闸门在表面入口，不在 service：`service.run_tool` / `dispatch` / `hecan` 本身不拦，新入口就是新的绕闸路。
  `hecan` 与 `dispatch` 同闸（`validate_agent_preflight`；一次确认覆盖选中的全部技法，显式 `tools` 时不问用哪种技法）。守卫 `tests/test_gate_coverage.py` **枚举而不点名**：
  MCP 侧 `list_tools()` 全部工具 + 正向对照，CLI 侧 AST 扫全部 Typer 命令。要豁免就进闸表 `exempt_tools`；内部探针（`selfcheck`）在载荷字面量里写确认位。
- **工具自有的结果敏感项，闸门必须点名问到。** 族策略（ASTRO_BIRTH/SHENSHU/PREDICTIVE）只是底座；有自有旋钮
  的工具用工厂出专属策略（`_progression_target_policy`）。闸问题要么带 `options`（可枚举者并行 `values`，
  表单答案只写回这些值），要么字段进 `FREE_TEXT_GATE_FIELDS`；`tests/test_gate_policies.py` 守。
  加旋钮 = 加问题 + `sensitive_settings.json` 自测 + live 翻转测试（v0.36.0）。
- **闸门问什么，以 live「改参数结果必变」为准，不以代码转发了什么为准。** 演禽（xianqin）转发了 lat/lon，引擎却不读
  （上海↔乌鲁木齐逐字节相同）——问地点就是假闸门。给工具挂结果敏感项前先翻转一次；不敏感的项用**反向** live
  断言钉住（`test_xianqin_ignores_place_so_its_gate_must_not_ask_for_it`），上游哪天读了它会先红（v0.36.0 收尾）。
- **CLI 的拒绝只有一个写入点（v0.47.2-dev）。** stderr 上的 JSON 只由 `surfaces/refusals.py::_write_refusal` 写（`default=str`，AST 守卫 `tests/test_cli_refusals.py` 扫全部 surfaces）；带码的拒绝走 `_emit_refusal` / `_refuse`（过 `recovery_for`，与 MCP 同一套恢复说明）。pydantic 错误一律经 `errors.validation_errors`：`exc.errors()` 的 `ctx` 里是异常对象，进 details 就出不了进程。
- **`dispatch` / `hecan` 的入参（v0.47.2-dev）。** `DispatchAPI._validated`：严格校验不过（数字经纬度、数字时区）才 `normalize_request_payload` 重来，否则同一份载荷在 MCP 能跑、在 CLI 被拒。别改成入口全量归一化：每个技法在 `run_tool` 里本来就归一化，全量归一化不改结果，只改成功命令回显的 `normalized_inputs`。`_load_payload` 按字节读、解 utf-8-sig，读取失败是 `tool.invalid_payload` 的 JSON 拒绝。
- **错误码是接口。** 每个 `code="…"` 必须经 `errors.classify_code` 落到恢复规则（精确表 → 基础设施前缀 →
  `*_missing_*`/`*invalid*`（修入参）/`*_failed`/`*_unavailable`（重试再体检）后缀），`verify_error_recovery.py`
  硬红；文案用 `errors.bilingual(zh, en)`，非双语计数只降不升。service 与 MCP 两条错误路径都走
  `recovery_for`（agent_recovery.kind/prompt_to_user/next_action + details.hint）（v0.36.0）。
- **错误信封的顶层镜像三键在所有错误路径上一致。** `ToolEnvelope` / `DispatchEnvelope` 的
  `code`/`message`/`details` 是 `error.*` 的向后兼容镜像（给按顶层键读的 CLI / 旧 agent 提示词）。
  MCP 面构造的错误（闸门、pydantic 校验）与 `service.run_tool` / `dispatch` 自己构造的错误
  （`runtime.*` / `transport.*` / `tool.ken_compute_failed` / `tool.internal_error`）**两条路径都要填**——
  只填一边时，调用方恰恰在最常见的失败上读到 `None`。守卫：
  `test_mcp_contract.py::test_error_paths_return_a_conformant_envelope` 同时覆盖闸门与闸门之后的失败。
- **MCP 工具体只有一份：`mcp_server._gated_run`（v0.47.2-dev）。** 澄清闸 → elicit → 执行 → 三分支兜底都在这里，`_agent_preflight_error` 只有这一个调用点（AST 守卫）。新工具传 `gate` 与 `refuse`（错误 dict → 返回形状），别抄函数体：抄出来的 except 分支曾各不相同。
- **存档是旁路：写不进去不许丢结果（v0.47.2-dev）。** `run_tool` 与 `dispatch` 的存档块各自 `except Exception`：结果照回、`memory_ref=None`、`warnings` 带 `memory.save_failed`（`service._context._memory_save_failed`）。别把存档挪回闸外或挪进别的 `try`。守卫 `tests/test_memory_save_failure.py`。
- **`run_tool` 分段（v0.47.2-dev）：校验 → `_compute_tool_result` → `_success_envelope` / `_failure_envelope` → `_persist_tool_result`。** `input_normalized` 在计算段里会被重新绑定（上游推运缺省、印度流派预设），失败信封与存档读最新值，所以它住在 `_ToolCall` 上，别改成计算段的返回值（`tests/test_run_tool_phases.py`）。
- **`run_tool` always returns a `ToolEnvelope`, never lets an unexpected exception escape.** Tool
  execution + snapshot/summary/export post-processing run inside a try that catches `HorosaSkillError`
  **and** a last-resort `except Exception` → `ok=False` / `tool.internal_error`. Only invalid-payload
  `ValidationError`（raised *before* that try）intentionally surfaces as `tool.invalid_payload`. Do not
  add a tool/post-processing path that can raise out of `run_tool` — it would crash the CLI, break the
  MCP session, or abort a whole `dispatch`.
- **Surfaces never dump a traceback.** CLI file reads（`--ai-report-file` / `--ai-answer-file`）raise
  clean `typer.BadParameter`; the MCP `horosa_report_*` handlers wrap unexpected renderer/IO errors via
  `_mcp_internal_error_payload`; subprocess calls carry timeouts（incl. `openclaw-check --full`, 900s）.
- **失败要走到 `warnings` 或错误码（v0.47.2-dev）。** `verify_silent_degrades` 的宽 except 规则含项目错误基类（`HorosaSkillError` / `ToolTransportError`）：吞后端失败要 `_degrade`，只写进 `data` 不算告诉调用方。`report_from_tool` 先看 `result.ok`：失败的 run 也会存档，查 `memory_ref` 挡不住，回 `ok:false` + 原错误码。
- **`input_normalization` degrades, never crashes.** The date/time regexes are shape-only（they accept
  month `13`, day `45`）, so anything building a `datetime` from them must tolerate `ValueError`（see
  `_combine_date_time`）. IANA-zone→offset conversion uses the *chart date*, not `now()`. `Z`/`UTC`/
  `GMT` → `+00:00`. Compact coords like `121e28` parse as 121°28′（NOT float scientific notation）.
- **报告类工具的 `output_path` 是不可信输入（v0.40.0 审计 P0）。** MCP 工具的调用方是模型，`output_path` 可能来自提示注入。落盘一律经 `HorosaSkillService._report_output_path`：相对路径按输出目录解析，绝对路径必须在输出目录或 `HOROSA_REPORT_OUTPUT_ROOTS` 白名单根内，越界 `report.output_path_not_allowed` 且不写文件；三个报告工具 `destructiveHint=True`。新加任何「按调用方给的路径写文件」的工具，都走这个闸（守卫 `tests/test_report_output_path_guard.py`）。
- **Report rendering is atomic.** `render_report` renders to a temp sibling then `os.replace()`s —
  never write a report format directly to its final `output_path`（a mid-render failure would corrupt it）.
- **`js_client` keeps the transport contract.** Every Node failure becomes a `ToolTransportError`:
  missing/unstartable Node → `js_engine.node_unavailable`, timeout → `js_engine.timeout`. The
  `subprocess.run` call is wrapped — don't let a raw `OSError`/`TimeoutExpired` escape. On the JS side,
  `bin/cli.mjs` always prints a JSON `{ok:...}` envelope to stdout（never a bare stack trace）and
  coerces a `null`/scalar parsed payload to `{}` so tools don't null-deref on `payload.field`.
- **Tracing is best-effort.** `TraceRecorder._write_event` swallows local-write failures（like
  `_emit_otlp`）; a trace write must never crash or mask the traced operation.

- **广告层类型（v0.48.0）。** 没有一个属性只广告 `"null"` 类型；`Any | None` 字段的广告类型来自 `schemas/tools/advertised_types.py`
  （按 runner 实际接受的形状定，未登记即红）。这张表只能放在 `schemas/tools/` 里（放别处会骗过 `verify_schema_knob_wiring`）。守卫
  `tests/test_mcp_advertised_types.py`。共享字段单份字节由 `tests/test_mcp_list_slim.py` 锁（+1 B ≈ 全量 +100 B）；技法描述尾行固定 `GUIDANCE_TAIL`，
  aka 只去掉首句里已有的**整词**。今日最大单工具 schema 3 274 B（horosa_astro_indiazeri）。
- **字典字面量不许重复键（v0.48.0）。** 后写的静默覆盖先写的，CI 也不跑 ruff：`tests/test_no_duplicate_dict_keys.py` 用 AST 扫 src/ 与 scripts/。
- **上游后端不读的键照收、不广告、不下发、给了就警告**（v0.48.0 印度校时 11 个死键，同宿占的处理；证据逐行写在 `INDIA_RECTIFY_DEAD_KEYS` 注释里）。
  后端 `str(x).split(',')` 的键在 skill 边界把数组并成逗号串（`prashnaSchools` / `rectifyCustomRp`）。
- **错误信封不变量（v0.50.0-dev）。** 任何 ok:false 都有顶层 code、message 与 `details.agent_recovery.kind`；入参错误是 input。
  `tests/test_mcp_error_contract.py` 对全量面每个工具 × 三组坏参数机检；门面出门前 `_ensure_error_contract` 补齐 service 直接 return 的失败；
  无码的 `ToolValidationError` 是 `tool.invalid_input`。错误码只写字面量，按技法生成的码走 `errors.tool_code(tool, family)`（族登记在
  `TOOL_CODE_FAMILIES`），**禁 `code=f"…"`**；pytest 下包内代码抛未登记码以 `UnregisteredErrorCode`（BaseException）红；每个码要在测试里出现，
  `contracts/error_code_test_debt.json` 只减（`verify_error_recovery.py`）。
- **工具面与说明书同源（v0.50.0-dev）。** `surfaces/toolsets.surface_plan` 一份计划，注册代码、initialize 说明书、server_profile 都从它算；
  `HOROSA_TOOLSETS` 一个合法值都没有 → 精简技法面（不是全量），问题进 stderr / server_profile / doctor；`all` 就是全量。
  源码与 skill 里不写死工具数（`tests/test_catalogue_count_literals.py`）。
- **广告层零无描述属性（v0.50.0-dev）。** 一个字段名一句描述，住 `surfaces/mcp_field_docs.py`；说不清的技法旋钮不广告（按名照收、计入隐藏旋钮）；
  不过闸的门面不广告闸门三键；闭集（报告 format / style）给 enum；合盘 inner / outer 带形状。`verify_mcp_list_budget.py` 守。
- **HTTP 传输说真话（v0.50.0-dev）。** 横幅与 421 回包用 `surfaces/mcp_hosts.py`（判据与 SDK 逐条相同）列能连 / 会被拒的地址与要加的
  `HOROSA_MCP_ALLOWED_HOSTS=…` 一行；防护本身不动。Bearer 按 UTF-8 字节比（非 ASCII 曾 500）；令牌掩码最多露四分之一。

### 9.3 导出 · 快照 · 引擎移植（export / snapshot / vendored engines）

- **导出段只存 body，引擎对象只在 `data.<key>` 存一份。** `export_snapshot.sections[*]` 形状固定为
  `{index, raw_title, title, included, body}`（envelope 0.8.0）；`_pick_section_data` 对未识别段返回
  `None`，绝不兜底整份 `response_data`（v0.36.0：qimen 5 MB / india_chart 101 MB 的来历）。守卫：
  `tests/test_response_budget.py`（引擎对象恰出现一次 + 信封字节按内容封顶）——加段/加数据键前先跑它。
- **降级必须让调用方看见。** 富化/子引擎/可选后端失败一律 `_degrade(fmt, *args[, note=])`（日志 +
  当前 `run_tool` 的收集器 → `envelope.warnings`，嵌套调用冒泡）；预设段缺席自动进 warnings + summary
  （「结果不完整：预设 N 段中 M 段未产出」），dispatch 汇总一行。包内裸 `logger.warning(` 基线 **0**
  （`scripts/verify_silent_degrades.py`；启动期通知用 `logger.log(WARNING)` 并注明无调用方）。MCP
  elicitation 每个出口写 `details.elicitation.status`，纯函数 `_apply_gate_decision` 可离线测（v0.36.0）。
  同一脚本的第二条规则 `silent_handler`（v0.41.1）：处理体只有 pass / continue / 返回或赋值常量、且什么都不调用的宽 `except` 按文件计数入棘轮
  （基线 = 「拿不到就是答案」的探针，每处带注释）。新增一处要么改 `_degrade`，要么在同一 change 里写明理由并 `--update-baseline`。
- **`TOOL_GUIDANCE` 的条目可能被多个工具共用（v0.41.1）。** chart 族五个、神数几组都指向同一个策略 dict；往条目里加字段一律写时复制
  （`TOOL_GUIDANCE[t] = {**TOOL_GUIDANCE[t], ...}`），别原地写——`test_options_keys_never_leak_onto_tools_that_share_a_policy_dict` 锁。
  `agent_guidance` 自 v0.41.1 是包（`base` → `policies` → `tool_table` → `contracts` → `catalog` → `preflight`），导入路径不变。
- **`service` 自 v0.41.1 是包，`HorosaSkillService` 由 16 个 mixin 组合（`remote` / `enrich` / `runners/*` / `api/*`），导入路径不变。**
  分层：`_context` · `_clock` · `_common` · `endpoints` → `options_*` → `text/*` → `export` · `envelope` → mixin 层；runner 之间、`api/*` 与
  runner 之间只经 `self.` 互调（测试在实例上替换 `run_tool` / `_run_qimen_tool`），下层不反向依赖 mixin，mixin 成员不重名
  （`tests/test_service_structure.py` 三条锁 + 门面对外名单冻结）。读「现在」一律 `_clock.now(...)`（冻结时间的夹具 patch 那里；同一盘算两遍再比正文的测试必须冻结——`当前时点` 写到分钟）。
  **monkeypatch 打在用到名字的子模块上**（如 `service.runners.predictive.correct_station_directions`），包根门面上的同名 re-export 够不着
  ——`tests/test_monkeypatch_targets.py` 抓「只 re-export 不使用」的 patch 点。按路径读源码的扫描（端点登记、算源生成 / 校验）扫整个包。
- **重试 / 回退只许改写法，不许改值（v0.41.1）。** `_java_chart_payload_candidates` 曾在 `param error` 后把 `gpsLon` 取 `abs()` 重试——
  西经变东经、盘照样起得出来。候选只能换格式（日期分隔符、`zone` 写法、省掉可选键），任何承载结果的数值（经纬度、时刻、时区偏移）必须原样；
  `test_service.py` 的经度符号断言是负向对照。
- **`tools/*.js` 只准引用 vendor 常量，不准抄。** 顶层字面量若与所 import 的 vendor 模块导出同名（规范化）
  或深相等，`npm test` 的 `test/handcopy.mjs` 即红（v0.36.0：liureng.js 曾抄 24 张 LRConst 表，vendor 修了
  六亲、消费点仍旧值）。改 vendor 真值时，金标打在**工具输出**（消费点）上，不只打在那张表上。
- **声明旋钮 = 交付翻转金标。** 每个新 schema 字段在 `selfcheck.mjs` 至少一条「改它结果必变」+ 一条「写错
  键名结果不变」的负向对照。`js_boundary_contracts` 的子串 oracle 对「同模块另一函数恰有同名参数」的死键
  失明（v0.36.0 heluo `step2`），只当第一道网；生成器已认默认导入与 `opts: local` 嵌套，regen 后仍要翻转验证。
- **宫主/宫神星只从 `astro_rulers.py` 取。** 它是上游 `wholeSignRulers.js` 的移植（夹具与断言照抄上游 jest），
  Python 面不许再各自算宫主（上游 #79 双实现漂移）；段内子块（[主宰星链] 尾块「◆ 整宫制宫主表(wholeSignRulers)」）
  段级棘轮看不见，加子块要配逐字夹具测试。上游 v57 把当前分宫制宫神星表迁出成独立段 [分宫制宫神星表]（行星力量/角续果
  口径，非主宰依据；分宫制即整宫制时折叠为一句说明），v0.40.0 已随 v58 同步（`astro_rulers.build_house_system_ruler_section_lines`）；
  名称一律上游单字表（日/月…），v56 旧移植印全名（月亮）而测试也断言错值。
- **排除上游能力前先在上游源码确认它挂在哪一层。** `/qizheng/moira` 是 Java 聚合层路由，曾因 Python chart
  服务 500 被记成「不存在」两个版本（v0.36.0 C1 接活）。「某服务 500」≠「路由不存在」；台账「维持排除」条目
  必须写判据。Java 端可选富化一律经 `_call_remote` + `_degrade`，段列 optional。
- **校验族按「最常调 × 最易编」排优先级；评测器必须有 bench 入口。** faithfulness v3 = 11 族（四柱/落座/身宫/
  三传/紫微主星/卦名动爻/塔罗/奇门值符值使九宫/择日命中区间/推运时段边界/词元兜底），每族至少三条对抗测试；
  HorosaBench `faithfulness` 类 case 跑工具→抽真值→判答案（`expect_ok`/`expect_min_flagged`）。新技法上架时
  若其结果有可抽的机读真值，同批加族或加 case（v0.36.0）。**三种结论（v0.50.0-dev）**：零断言 = `not_assessed`（ok=null、
  ratio=null、CLI 退出 3），不是通过；新族只认引擎明写的值（日主 / 英文四柱 / 格局 / 大运；用神多派对照不判），永不推算。
  bench 报告结论旁写 `coverage`，`pass_rate` 分母是全部 case；手写片段对仓里录下的真实导出离线核对（app 形样例停在旧版式，不算）。
- **节气种子只来自 lunar-javascript 精确表，禁近似公式（v0.40.0）。** `vendor/utils/localNongliAdapter.js` verbatim（`buildLocalJieqiYearSeed(year, zone)` 折成当地钟表，
  域外年返 null 走后端实算）；`src/shared/` 不得再出现与上游同名的自写件（allowlist 守卫）。selfcheck 用 2026 立春 04:02:08 vs 旧公式 10:16:32 做负向对照。
- **bespoke vendor 件的每一处偏离都要在文件内标明出处与理由，并有两向测试（v0.40.0）。** `baziSnapshot.js` 的「闰闰」修法 = 只在 month 未带「闰」时加前缀，
  selfcheck 同时断言本地形状不叠字、Java 形状仍加前缀；restamp 只在逐 hunk 复核后做。
- **`/nongli/time` 的 `birth` 是起局用的那一刻，不等于真太阳时（v0.59.1-dev）。** 直接时间档它是钟表时，平太阳时档它仍是真太阳时（四柱却按平太阳时取）。
  要写「真太阳时」就用 `_display_solar_time`（上游 `resolveDisplaySolarTime`），标签跟着值走，别按档位名套。新技法收 `timeAlg` 的，
  `test_clock_time_label.py` 的普查用例会自动带上它（乌鲁木齐，两档差两小时；上海只差几分钟，看不出错）。
- **移植口径以上游读的那个键为准，测试替身按真实下发参数造（v0.40.0）。** `/nongli/time` 的 `year` 是正月初一口径干支、`yearJieqi` 才是立春
  口径——六爻以时起卦旧移植取错键；页面 getter 的兜底值不是页面缺省（`fieldVal(f,'timeAlg',1)` 的 1 从不触发，真缺省是字段种子 0）；
  「缺键透传」会翻转缺省（`after23NewDay` 缺省 1，`undefined` 被 vendored 件当 0）。stub 把纯逻辑桩死会让「六壬择时恒零命中」这类 bug 恒绿——
  stub 只许替网络 / UI，`revendor_core_js` 的 stub 审计守。
- **调 vendored builder 要对齐上游调用点的实参（v0.44.2）**：漏传只落兜底（印度表头漏 `chartnum` → D9 盘恒印「命盘 / D1」）；文本与结构化数据矛盾
  先查本仓接线，定性「上游口径」须在 Horosa-Public 找到同样输出的调用点（`test_india_school_header_names_the_requested_varga`）。
- **合法的 JSON `null` 是「查无」，不是失败（v0.40.0）。** `_call_remote` 只对传输 / 非 2xx / 非 JSON 重试；`null` 原样交给上层判读，
  绝不无限重试且每轮真打后端。
- **vendor 件不补占位段；re-vendor 变换剪尾巴要补回尾部导出（v0.40.0）。** 缺席段由上游 optional 双登记表达，skill 不在导出层「编」段
  （自拼占位曾藏住 sanshiunited 8 个条件段）；`truncate_before` 剪 React 尾部时由 `_reexport_required` 补回头部已定义名的 `export { … }`
  列表；`_prune_default_export` 认三种形态（`export default { … }` / `export { … }` / 被剥函数的裸 `export default name;` 整行删），
  新形态先补变换与 `tests/test_revendor_transform.py`，禁手补空 shim 顶替。
- **Cross-platform text digests are line-ending independent.** Any sha stamped on one OS and compared on
  another hashes CRLF→LF-normalized bytes: `revendor_core_js._sha256_file`（vendor stamps `upstream_sha256`/
  `derived_sha256`; raw bytes only for non-UTF-8）and `decisions/eval.py::dataset_sha256`（the Jev dataset
  fingerprints locked in `contracts/jev_thresholds.json`）. A raw-bytes digest made the hand-made-drift guard
  permanently red on Windows（v0.35.0+ 台账）and would let a Windows regeneration write a lock no other platform
  can satisfy（v0.39.0 台账）. Don't switch either back to `read_bytes()`; any script that *writes* LF artifacts
  （sources, eval sets, locks, reports）must pass `newline="\n"`
  （`tests/test_decisions_eval.py::test_dataset_sha256_is_line_ending_agnostic`）.
- **上游的进程级短路 / 缓存若暗含「C 库状态全进程共享」，Windows 上必须单独验（v0.40.0）。** Swiss Ephemeris 把全部状态
  （星历路径、已开文件、恒星黄道模式…）声明成 TLS（`sweodef.h`：GCC `__thread` / MSVC `__declspec(thread)`，只有 `__APPLE__`
  为空）——Windows 上 `swe_set_ephe_path` 只对调用线程生效，mac 上才是全进程。上游 v3.11.2 的 `HOROSA_EPHE_PATH_FASTPATH`
  在进程级记「已设」，CherryPy 池线程于是从不设路径 → 小行星全丢 → /chart「param error」：mac lane 绿、两条 Windows lane 红。
  Windows 启动器模板起 chart 前设 `$env:HOROSA_EPHE_PATH_FASTPATH = "0"`（上游自带的 kill-switch；不改 vendored 代码）。守卫：
  `verify_runtime_scripts.py` Windows 不变量 5 + 上游开关名漂移警报（`--self-test` 负向对照）、
  `tests/test_runtime_launcher_templates.py`；端到端仍靠 release-runtime 的 Windows lane。以后同步上游，凡新增「记住 C 库状态」
  的开关都按这条审：要么按线程记账，要么 Windows 启动器关掉。**只关短路不够（v0.40.0 公开后）**：上游 `astroextra`（不含行运的
  星历、产前朔望）经 `swe_lon` 直接调 swisseph、从不经过 flatlib，没服务过 flatlib 请求的池线程仍没设过路径。libswe 对这种线程
  首次计算时先看环境变量 `SE_EPHE_PATH`（它连显式 `set_ephe_path` 都压得过），没有才落到编译期默认 `\sweph\ephe\`（盘符相对：
  干净机退 Moshier，装过别的占星软件的机器如本维护机 `C:\sweph\ephe` **静默读旧星历**）——公开版冷启 40 个星历响应 39 个偏离
  自带星历。所以 Windows 启动器起 chart 前另设 `$env:SE_EPHE_PATH` 指向自带 swefiles、目录缺席即拒启（与上游桌面端启动器同；
  也挡住用户全局 `SE_EPHE_PATH` 的劫持），守卫 = 不变量 6 + `test_se_ephe_path_reaches_threads_that_never_set_a_path`（真载荷，
  含负向对照）。冷启确定性要专门测（刚起时并发同一请求、与进程内参照逐值比）；Windows 复验要比数值，不能只看没报错。
  离线探针必须带被测进程的真实环境变量——09-30 曾据不带环境的探针误判「星阙桌面端同中」，它的启动器设了 `SE_EPHE_PATH`，不受影响。

- **农历日期按钟表日期、择时盘补纬度（v0.57.1-dev，有意偏离）。** `nongli_time` 正文写农历月日（`service/text/chinese.py::_nongli_date_lines`）；
  真太阳时跨了日期就按直接时间再取一次，只取农历日期进 `civil_lunar`（`service/enrich.py::_attach_nongli_civil_date`），干支仍按真太阳时，
  再取失败不写农历行（不拿真太阳时那天冒充）。择时单盘 / 扫描候选的 /chart 响应补 `params.gpsLat`（`runners/horary_election.py::_with_chart_latitude`）：
  paransModule 读它，回显白名单里没有。re-vendor 时核对上游是否已在 /chart 回显或前端补上纬度、农历是否已写月日，补上了就撤掉这两处。

### 9.3.1 报告 · 盘图 · PDF（reports / figures）

- **模块分层（v0.47.2-dev）。** `builder.py` 只管顺序与章节清单。`source.py` 读存档、出人读章节；`question.py` 拆用户问题；`default_report.py` 是确定性回填（机器写的，**只进机器 JSON**：人读版读 `human_*`，那里只有调用方自己写的）；`gates.py` 是质量闸（量调用方自己写的答案）；`search_index.py` 建大纲、纯文本、检索键；`template.py` 是给 AI 的模板；`layout.py` 定正文印什么、按什么顺序。依赖单向（`tests/test_report_modules.py`）：`source` / `question` / `search_index` 不依赖别的报告模块，闸碰不到 `default_report`。
  渲染：DOCX 与 PDF 都按 `layout.body_blocks` 的同一串块画，新增正文内容改 `layout.py`，渲染器只加画法（`tests/test_report_layout.py`）。块带用途不带样式。封面、目录、报告说明不进这串块：PDF 把基本信息画在封面、说明只给解读报告，DOCX 排在正文、两种报告都有。
  索引只建一次：要等全部章节定稿，所以交付清单排在索引之前，清单里关于索引的三项由 `index_checks` 从输入判断。章节用 `[*head, 清单, *tail]` 拼，不按位置回填。
- **`output_path` 的字符串闸在第一次文件系统访问之前（v0.47.2-dev，`winpaths`）。** `resolve()` 不是纯函数：对 UNC 路径它会向对方发起 SMB 连接并送出 NTLM 认证（实测卡 21 秒才拒绝）。Windows 上网络 / 设备路径、保留设备名（含 `NUL.pdf`、`COM¹`）、
  NTFS 备用数据流、非法字符一律先拦；`HOROSA_REPORT_OUTPUT_ROOTS` 配过的共享按字符串放行。新增任何接收路径的工具走同一道闸（`test_guard_refuses_before_touching_the_filesystem`）。
- **`render_report` 的结果要原样传到调用方（v0.47.2-dev）。** `format` 记真实格式，`degraded_from` / `degrade_reason` / `requested_output_path` 进结果与摘要（`_render_outcome_fields` / `_render_outcome_notes`）——此前退化成 TXT 仍报「已生成 PDF」。
  目标被占用（开在 Acrobat / Word 里）不算渲染失败：`_place_rendered` 另存 `名字 (1).pdf`，旧文件不动。
- **字体集枚举与 TTFont 都按文件缓存（v0.47.2-dev / v0.48.1-dev）。** `_face_names` 的「字面名 → 序号」表与 `_TTF_CACHE` 里解析好的
  `TTFont`，键都带 mtime + 大小，系统更新字体后自动重来。共用一个 `TTFont` 是 reportlab 的本来用法：子集状态按文档存在对象里
  （`WeakKeyDictionary`），`registerFont` 对同名只认第一次。测试别往 reportlab 全局注册表里注册字体（同字形面会被映射到那个对象）。
- **PDF 按字补字形（v0.43.1-dev）。** 主字体（Songti / 雅黑）缺的字逐字走补字链 `_PDF_GLYPH_FALLBACK_CANDIDATES`：扩展 B 古籍字
  （Win：SimSun-ExtB / MingLiU-ExtB）→ 符号与拉丁扩展（mac：Arial Unicode + Apple Symbols；Win：Segoe UI Symbol + Arial；Linux：DejaVu）。
  阈值 0x80（埃及历 ḥ ṭ、梵文 ṇ ṃ 在 U+2E80 以下，旧阈值永远不补）。reportlab 只吃 TrueType 轮廓（.otf CFF 会抛 TTFError）。
  `_render_pdf` 里的 `Paragraph` 是包过一层的同名函数——新增段落照旧写 `Paragraph(...)` 即自动补字，别绕过它。
  守卫 `tests/test_pdf_glyph_fallback.py`、`tests/test_report_polish.py`。O-17：mac 补华文 / 冬青黑体；画不出的字进 warnings（`test_fix314_pdf_missing_glyphs`）。

- **完整排盘报告与 PDF 排版（v0.43.0 → v0.43.1-dev 重做）。** `style:"chart"` 不要 AI 解读、收录全部有内容的导出段；
  缺省 `analysis` 没解读仍回 `analysis_required`；没有盘面的工具（解析 / 注册表 / 知识检索）回 `report.no_chart_content`。现行规矩：
  - reportlab 的 flowable **排过一次就不能再排**：每遍 `compose(pages)` 现组 story，目录自绘，两遍间页码稳定才停；分栏用 `Panels`
    （每屏按剩余高度现切，保证「先左栏后右栏」的读序——Table 跨页只会竖着断）。
  - 引擎没给内容的段（正文是 `_missing_detail_text` 的护栏话）：builder 标 `placeholder` + `human_visible: False`，人读版只在技法依据表
    「本次未产出」一行列名——那句话是写给 AI 的，不给人看。规则库查询（`_RULE_LOOKUP_TOOLS`）同样拒绝出 chart 报告。
  - 附录只放人读口径：设置值经 `source._setting_text`（布尔 → 是 / 否、有码表的 → 文字；宫制 / 黄道 / 岁差 / 性别不列——技法卡是请求口径，
    实际值看正文；没码表的枚举不列），不放引擎内部名 / 导出设置版本 / aiExport 来源串（它们留在 JSON）；基本信息里经纬度写「东经 121°28′」、`gender` 布尔写男 / 女、非字符串的 `name` 不列。
  - 盘图在 `reports/figures.py`：**只取**引擎数据（宫头、经度、lonspeed 正负、`aspects.normalAsp`、紫微 houses、奇门 cells、六壬
    layout / ke / sanChuan），绝不自己算位置或量相位（铁律 1）。七政 / 印度 / 宿占不套西洋轮；任何一种取不全就整张不画。
    位置键 `branch` / `gua` / `kind` / `layout` 登记在 `localize._DOCUMENT_MACHINE_KEYS`（繁体输出不转，渲染器按简体地支、卦名定格）。
    无宫体系（`_WHEEL_NO_HOUSES`，巴比伦）只画星座环 + 行星、不画相位；卜卦 / 择日的相位取 `data.raw.aspects`。六爻变卦**只在
    `changed_code` 与本卦 + 动爻对得上时才画**（结果里没有引擎推出的之卦码；样例载荷的 changed_code 与动爻不符），对不上只画本卦；
    卦图不画六神（`data.lines[].god` 可与「断卦结构」表不一致）；三式合一不画 `data.qimen` 子盘（与合盘概览对不上）。
    通则：**同一结果有两处来源时，图只取能与正文对上的那处，对不上就不画**。轮上度数紧贴星名正下方，标签间隔按两行字高折角度。
  - v0.44.1 补齐：太乙十六宫（`pan.palace16` / 三式的 `data.taiyi`，对照正文「十六宫标记」）、七政四余地支方盘（星名跟引擎换位后的
    id 走、对照庙旺表的曜 → 地支）、七政择日动盘（对照「择日动盘」每行的宫）、南印方盘（按 `params.varga` 的分盘、宫的 sign 在
    `chart.houses`）、量化盘 90° 度盘（因子集同正文、对照折叠值）、合盘双圈（轴线不穿外圈）、择日画 `data.base` 那一刻的盘。
    新图种只改 `figures.py`：PDF / DOCX 共用 `DRAWN_KINDS` / `figure_drawing` / `figure_notes` / `grid_position`。
  - **盘图用星阙 app 原版画法（v0.49.0-dev，`reports/app_charts.py`）。** app 用 D3 / SVG 画的盘跑 app 自己的代码：
    `horosa-core-js/app-charts/`（adapter，喂 app 组件的就是 app 喂它的那份引擎结果）→ `node app-charts/build.mjs --source-root <pin 住的
    Horosa-Public>` 打成 `dist/app-charts.cjs`（自带 d3 / linkedom，零运行时依赖）→ CLI `render-charts` 出 SVG → svglib 转矢量。 `render-charts` 写完 stdout 就 `process.exit(0)`（app 代码加载时留着轮询的 setTimeout，自然退出要空等约 2.5 s）；必须等写入回调再退，直接 exit 在管道下截断于 65 511 字节。守卫 `test_the_render_process_exits_as_soon_as_its_output_is_written`。
    报告服务在转繁体**之前**调 `_attach_app_figures`（一次 Node），成功的规格带 `app_svg`、`renderer: app`；拿不到就画自绘图并写
    `renderer: builtin` + `renderer_note`。PDF / DOCX / PNG 都经 `figure_drawing`（`is_drawn` 判是否画图），`drawing_to_png` 支持嵌套
    Group / 变换 / Path / 旋转文字。规矩：①打包只用 pin 住的上游（本机 Horosa-Public 常超前）；改了 adapter 或上游动了就重打包（re-vendor Runbook 的一步，
    v0.53.0-dev 起；包与随包塔罗牌面记的上游提交必须 == provenance pin，`test_the_bundle_is_built_from_the_recorded_upstream_pin` 守），
    `scripts/verify_app_charts_bundle.py`（preflight）逐字节核；②app 文件的裸 npm 引用只放行绘图栈，其余是桩——放新组件前先证
    放行版 / 桩版逐像素一致；③svglib 只认标准 14 字体：文字字族一律走 Courier 占位再换回嵌入 TTF，符号字体（ywastro / morinus，
    随包 `data/fonts/`，用户 2026-11-09 确认可分发）按文件注册；④adapter 只做无损的记法换算与「纸面无意义的交互件」剔除（如紫微中宫的
    「命盘信息」按钮），不改 app 的画法、不算位置；上游 bug 照「只报」处理（紫微经度科学计数法）。⑤**重画 / SSR 转 SVG 的盘跟不上上游组件不报错**（v0.53.0-dev
    奇门暗干旧位、三式丢附加层、金口诀描边）：同步时逐条核组件 diff，手抄审计扫 app-charts/adapters。新加一种盘：adapter + `RENDERERS` + `app_charts.plan` 登记 + `tests/test_app_charts.py` 用真实引擎夹具断言 + 对照 app 截图。`HOROSA_APP_CHARTS=0` 只画自绘图。
    已接：西洋单轮（AstroChartCircle）、合盘双圈（drawDoubleChart，内圈甲方）、紫微（ZWChart）、七政四余（GLChart，fields 取 params）、
    太乙（TaiyiBoardSvg，React 17 `renderToStaticMarkup`）、大六壬（RengChart；runner 在结果里留 `board_context` = 起课盘的
    objects / isDiurnal + 实用贵人 / 性别，盘上缺 nongli 时照 app `lrChartFor` 用 gods 农历覆盖）、六爻（GZChart + app 的 analyzeLiuyao；变卦与本卦 + 动爻对得上 / 无动爻才换）、
    量化盘 90° 度盘（UranianDial：类组件直接 new + draw()）、金口诀（JinKouPanChart；runner 留起课盘 `board_context`）、宿占（SZChart；
    中宫四柱：本盘走 chart 服务时 runner 另取同刻农历放 `board_context`，不并进 chart）。原先没图的技法用 `kind="app"`（app 专属图，
    `figures._APP_ONLY` + `app_charts._APP_ONLY_PAYLOADS`）：没有自绘版本，app 画不出来就整张不进报告（`_drop_undrawn_app_only`，不留空框）。
    巴比伦（BabylonHoroscope.renderWheel；起盘口径 = core-js `tools/babylon.js` 回的 `board` {jdn, opts}，runner 存 `board_context`）、
    飞宫（FeiGongMain.prototype.renderCenter 挂在裸实例上调；取页面块里的 svg）、米雄（MichonDualRing，SSR）。
    ⑨打包用自动 JSX 运行时（app 是 umi 3 + React 17，文件里可以不 import React）；⑩页面模块拖进纯 UI（时空面板 → 地图 + 城市库 ~4 MB）
    时把那几个 app 路径列进 `APP_UI_ONLY` 桩掉，输出须逐字节不变，bundle 上限守卫 3 MB（现行 5.7 MB；v0.54.0-dev 上游本盘动作栏 `QuickDockBar` 与 `services/qizheng|astro3d` 被拖进来——先桩、33 张夹具图逐字节同，才调上限；夹具裁剪只按显式丢弃名单，不按保留白名单）；⑪React 写的 `style={{ fontFamily }}` 落成内联 style，
    规整时把字族 / 字重 / 斜体提成属性；斜体映到 Courier-Oblique 占位再换回报告字体；⑫页面级令牌：页面容器
    （`.horosa-workspace-shell .<scope>` 及其亮色版）重定义的变量按 scope 存（theme.mjs `scopes`），adapter 回 `themeScope` 指明。
    坚七政（GuoLaoQizhengWheel；颜色全在组件 less → `app-charts/css.js` 照浏览器亮色内联令牌与类规则）、策天 / 演禽（KinAstroMain 的
    `renderZiWeiCopiedCenter` 在裸对象上调，从返回元素的 props 取 app 自己转好的紫微盘，再走紫微画法）。
    ⑬svglib 不认 dominant-baseline：规整时折成 dy（middle / central 0.35em、hanging 0.8em），所有 app 图都受益；⑭桩掉的包若在画图路径上，
    app 的 try/catch 会把错吞掉、盘面静默缺块（lunar-javascript 被桩 → 策天中宫无四柱）：新接一族要逐项核盘面上该有的数据都在，
    计算库（lunar-javascript）放行；放行后已接各族输出逐字节不变（分进程比对）。
    HTML 类（app 用 HTML + less 画的盘）在 app-charts 里用 JS 照 app 尺寸重画成 SVG：数据 / 配色一律调 app 自己的函数与表
    （奇门 `qimen.js` 照 DunJiaBoard 的 214 px 宫格；南印 `india.js` 用 IndiaSouthChart 导出的 helper + styles.less 尺寸；八字 `bazi.js`
    SSR 出 BaZiFineChart 简盘、从标记里读行 / 格 / 生克连线再照 03-bazi.less 排版——私有函数不导出时就读 app 渲染出的 DOM）。
    ⑮行内 `<tspan>`（不带 x）svglib 按占位字体字宽排、换字体后压字：adapter 不用；守卫「每个 tspan 自带 x」。⑯规格的 `legend` =
    自绘图的画法说明，换成 app 图就不印（`figure_notes`）；数据说明留在 text / lines。⑰app 缺省值逐项照页面（八字简盘、
    onlyZiGanShen=true 不出副星；南印缺省盘式 south、DEFAULT_OBJECTS 无 lots）。参考图：SSR 出 app HTML 盘 + 预处理的 app less
    （notes-local/app-board-ref，`.claude/launch.json` 的 app-board-ref 静态服务 18767）。
    卜类（地占护盾 / 小六壬 / 小成图 / 轨策 / 灵棋 / 五兆）同法：SSR 页面方法 → 读 DOM → 照 less 排版（共用 `adapters/cnxkit.js`
    的令牌与文字助手，页面令牌走 `themeScope: horosa-huangji-redesign`）；antd 件（Popover / Tag）是桩、SSR 不出来：Popover 在子类里
    剥掉外壳（`el.props.children`），Tag 那一枚自己画、值仍调 app 的判定函数（灵棋 isWuDay）。正文只回名称、盘要整对象时，由 core-js
    工具把算正文那一份对象放进 `board_context`（小成图 qi 的本 / 之卦、轨策 qiGua 结果），不在 adapter 里重算。bundle 上限 4 MB。
    一掌经（core-js 交 renderBoard 读的 model 切片）、统摄法（导出的 buildTongSheFaModel + renderMatrixStylePanel，剥 Card）、天文地图
    （AcgD3Map 实例化后调它自己的 rebuild；linkedom 缺 SVG DOM 的 viewBox / width / height baseVal，给挂载的 svg 补只读值供 d3-zoom 读）、
    三式合一（SanshiUnitedBoard：CSS module 样式表——构建时让 `SanShiUnitedMain.less` 的 styles.x 回 "x"（`CSS_MODULES`），SSR 标记
    才看得出每个元素穿哪条规则；内联的 % / px / calc() 几何按所在盒解析，配色字重取样式表；runner 留起课星盘 board_context；
    换下自绘的六壬天地盘时标题随之改为「三式合一盘」——app 请求可带 `title`）。adapter 要读自己样式表的文字用 `@horosa-app/x.less?text`。
    ⑱app 图高 ≤ 600 pt（按宽高比收窄，标题与图同页）；格子盘 / 九宫图注一律走 `figure_notes`（含 legend）。
    ⑲塔罗牌阵（v0.49.0-dev，TarotMain.renderCenter）：core-js 交产出正文的同一个 reading（`board_context`，牌只记 id + sid，app 侧按牌组表取回、sid 不符就不画）；牌面图 = 上游 public/tarot-art 144 张**逐字节**随包（`data/tarot-art/` + manifest，`scripts/sync_tarot_art.py`，preflight 里与 pin 比对；扫描件来源 / 授权上游未记录，只认维护者 2026-11-09 准许分发，见第三方事实 `tarot-art.provenance`，别写成「公有领域」），app 侧只引用 `options.art` 里确有的图、其余画 app 的符号牌面；`embed_images` 只读 `tarot-art/` 白名单。app 的发牌动画（fill both）盖掉了内联 translate/rotate（上游 bug，只报），图照内联几何画（= 减少动态效果下的 app）。印不出的装饰符号走 `horosa-optional-glyph`，去掉不印方块；DOCX 有照片的图出 JPEG。
    测试里跑 node ESM 一律走 `tests/node_esm.run_node_esm`（Windows 路径；守卫 test_subprocess_encoding）。
    ⑲app 在结果之外另取的盘（推运图族 / 推运 / 恒星推运双盘、天星择日与产前朔望的时刻盘、七政四余与七政择日的 Moira 圆盘——七政页缺省盘式，方盘只作退路）**出报告时**经真引擎补算（v0.49.0-dev，`reports/aux_charts.py` + `ReportsAPI._report_figures`）：存档入参 + 结果里实际用过的时刻、runner 同一份请求体、`save_result=False`、先 probe 不起 runtime；工具调用仍 `withChart: 0`；「缺省今天」一律钉回原结果（Moira 流年钉 `generated_at`），重起须与存档一致；失败留原图 + `figure_gaps` 说明。app 文件的 `react-dom` 只放行 server（客户端渲染器的 scheduler 让进程永不退出）。⑦桩模块按（包, 导入方）生成、逐个导出具名导入，别回到单个 CJS Proxy；
    ⑧位图用 RGB 底 + RGBA 画笔（半透明要混合）；`<title>` / `<desc>` 规整时剔除；正文字体缺字形的符号走报告补字字体链。⑤颜色一律按 app **亮色主题令牌**解析（构建时从 `layouts/app/*.less`
    抽，`app-charts/theme.mjs`）——`var()` 的回退值有的是暗色（六壬底色 #090b0e），不能拿来当亮色；⑥读 app 代码、写 adapter 一律对照
    **pin 住的上游**（本机 Horosa-Public 常超前，引了 pin 上没有的文件会打包失败）。
    下结论「结果里没有某数据」前先 dump 一份真实结果（v0.44.0 把太乙误列进未做清单）。 **app-text 通道（v0.53.0-dev）**：上游只在页面 / React 树里的正文函数经报告盘图 bundle 跑（`adapters/texts.js` → `cli app-text` → `run_app_texts`；Python 取数、上游函数出正文：盘面细节全表、量化盘汉堡要素 / 时间层）；bundle 不可用 = 段不出 + warnings；新登记要真 bundle 用例。 往返会话里**写也要在超时里**，且对面要把没答完的请求收完才许退（上游 Promise.all 一样失败就不等其余；v0.58.1-dev：Windows 管道几 KB 就堵死，`test_hosted_app_text.py`）。
  - **报告骨架（v0.45.0，全部技法共用；v0.51.0-dev 审计 O-09 起解读在盘面之前）**：封面基本信息 + 「关键设置」（技法卡里的结果敏感口径，人读规则同附录）→ 核心结论 / 总览摘要
    （AI，STORM 式 lead）→ 「AI 解读」部分（注明不是引擎输出、依据后附盘面；起盘依据 / 正文解读 / 建议 / 不确定处与限制）→ 完整盘面（盘图 + 导出段，
    标题前印段号 `E{n}`，n = 导出段序号，与报告模板 `cite_id` 同号）→ 附录。以前解读排在盘面之后：星盘 35 页里解读从第 33 页开始。排盘报告（style=chart）不变。PDF 里 AI 文字的 `[E3]` 链到该段（只链报告里真有的段号，
    悬空目标 reportlab 会报错）；DOCX 盘图带替代文字（`docPr descr`）。守卫 `tests/test_report_structure.py`。
  - **带标签 PDF（v0.45.1，`reports/pdf_tagging.py`）**：结构树在 reportlab 里自写（pikepdf 新版要 macOS 14/15，不加）。新加任何会**画东西**的
    flowable / 表 / onPage 回调，必须进标签或标 Artifact：段落用渲染器的 `Paragraph`（按样式名定 H/P），表用 `Table`（= 版式表）或
    `tagging.data_table`，盘图走 `pdf_flowables(table=, figure=)`。`tests/test_pdf_tagged.py` 逐个运算符查；本机可设 `HOROSA_VERAPDF` 跑 veraPDF。
    正文字体嵌入了才声称 PDF/UA——CI 的 Ubuntu 没中文 TTF 走 CID 支；字体相关用例用 `conftest.font_host`，每台机器三种字体现场都跑（v0.45.1 / v0.50.0 两次 CI 红）。
    DOCX 画十二宫 / 九宫表格；星盘轮 / 卦图经 `drawing_to_png`（Pillow 画 Wedge / Circle / Line / Rect / String，不用要另装
    rlPyCairo 的 renderPM）嵌位图——新增图元要在那里补上；DOCX 纸张 A4。
  - 版式：Frame 四边各有 6 pt 内边距——满宽元素用 `content_width`（版心 − 12），别用版心宽（会右出框）。
    封面（基本信息卡 + 报告说明），条目少的目录排在封面下方、多的另起一页；宽而矮的表转竖排（四柱）、全空列不印、表头不折行、短值窄表按内容定宽；
    以西文为主的段落不走 CJK 断行（`_mostly_latin`）；列宽下限含本列最长数字 / 西文串（`_UNBREAKABLE_RE`）；≤14 行的表整张不拆；
    键值行的键 ≤14 字，15–24 字须带括注或数字（否则是句子）；DOCX 封面无页脚、目录域预填章名、键值行成两列表；
    连续「键：值」行成对照表（冒号前是时刻的不算）；长小数人读版四舍五入到 4 位；全角标点不落行首（`_extend_kinsoku` + `wordWrap="CJK"`）；
    段内小标题进书签第三级（不进目录）。报告标题经 `_report_technique_name`（去页签名 / 分组前缀）。
  - 守卫：`tests/test_report_polish.py`、`tests/test_user_knowledge_and_chart_report.py`。
- **人读版只印调用方自己写的（v0.47.2）。** 页面写着「以下是 AI 依据上方盘面所作的解读」，所以这个标题下不能站机器文字（实测八字：AI 2 段 69 字，机器 16 段 3084 字）。`merge_ai_report` 的 `human_*` 一律取自 `read_caller_answer`，`layout.py` 只读 `human_*`（含「核心结论」卡片）。
  机器版 JSON 的回填不动：闸与覆盖矩阵要对齐全部章节。流年等盘面数据在「完整盘面」里，读者不缺信息。守卫 `tests/test_report_prints_only_the_callers_answer.py` 枚举全部字段形状 × 三个技法。说「只进 X」之前把每条进入路径走一遍（第一次审计只试了四种形状就下了结论）。
- **JSON 报告的闸量调用方自己写的答案（v0.47.2-dev）。** `_ai_coverage_status` / `_section_coverage_matrix` / `_report_quality` / `_delivery_checklist` / `report_index.has_ai_answer` 读 `_caller_answer_view`，不读 `merged_ai_report`：后者含确定性回填，量它永远是绿的。回填本身保留（`ai_report.analysis_sections`）。只有调用方给了一段 `answer_text` 且没写 `analysis_sections` 时人读版才不带它；否则 `human_analysis_sections` 含回填，印在「AI 解读」下面（现状如此，待决，见 LESSONS）。`ready_to_deliver` 要结论、摘要、分析段、建议、证据；逐章覆盖如实报但不拦交付（定向解读可交付，见 `_complete_analysis_sections`）；`style:"chart"` 不要 AI。新增闸时写一条它该是 False 的测试。
- **报告 `language` 缺省 `None`：没写就跟 `HOROSA_OUTPUT_SCRIPT`（v0.47.2-dev）。** 入参模型里别放「看起来像缺省」的具体值，也别用 `model_fields_set` 判调用方写没写：MCP 的 `_normalize_mcp_request` 走 `model_dump`，缺省值到 service 时已经是显式入参。测这类行为要走 `call_tool`，只调帮手函数绕过了 `model_dump`（`tests/test_report_language_surfaces.py`）。

- **盘图 PNG 与日历 ICS 只用引擎数据（v0.48.0）。** PNG 出的就是 `style:"chart"` PDF 的那几张图（`build_figures` 与 PDF 同一张清单，测试锁定）；
  缺中文字体或缺字形就拒绝（`report.png_font_unavailable`），绝不出方块字。MCP 内联图片只在 `mcp_runner._plan_inline_images` 决定：受
  `MCP_RESULT_WIRE_BUDGET`、单张 512 KiB、最多 4 张约束，超出只给链接并在 `inline_images` 写明。ICS 只用结果里写着的日期：结束 = 结果自带的结束或
  下一期开始，从不「开始 + 时长」自算；本地时间按结果自带时区转 UTC，有 JD / 毫秒值就逐条交叉核对；0001–9999 以外的年份跳过并说明；
  不支持的工具 `report.no_calendar_content`。`.ics` 一律 CRLF（`.gitattributes` `*.ics -text`）。
- **PDF / PNG 字体的注册名 = 前缀 + 字体文件身份摘要（v0.48.0）。** reportlab 对 TrueType 同名再注册静默忽略，只按候选序号命名会让
  别的文件拿回旧字体（Windows 上序号 0 恰是真字体，CI 两条红）。守卫 `tests/test_pdf_font_registration_identity.py`。

### 9.3.1c 报告落盘与版面健壮性（v0.50.0-dev）

- **`output_path` 先查后写（`reports/output_path.py`）。** 次序：参数 / 格式 / 样式 → 取 run → 事前检查（无副作用）→ 排版落盘 → **之后**才写回解读
  （结果 `answer_source`）；`report_from_tool` 在起盘之前查。名字长度在任何 stat 之前查（整条路径超 PATH_MAX 时 stat 抛 OSError）。
  已有文件只替换记忆库 artifacts 表里记着的 `report_*`（`_is_recorded_report`），存储区（记忆库 + -wal/-shm、trace、档案、知识库、runtime）
  一律不写——输出根就是存档目录。缺省名带样式、`reserve_set` 原子占（多张 PNG 整组）。错误码 `report.output_path_unusable`（`details.reason`）。
  run 取到之后的错误带 `details.run_id`。加覆盖开关之前先问维护者。
- **调用方文字走块树（`reports/markdown.py`）。** 核心结论、摘要、解读正文、建议、所问 = CommonMark + GFM 表格 / 删除线，PDF 与 DOCX 画同一棵；
  CommonMark 不认的中文成对 `**` / `~~` 补认；原始 HTML 按字面（只认 `<br>`）。键值对照表、长小数取 4 位只给引擎导出段（`add_body`）。
  解读的 `#` / `##` 进目录第二级。核心结论 = `direct_answer`，只给 `ai_answer_text` 时取 `first_statement`，没有句子不印卡。
  调用方文字合计上限 `AI_REPORT_MAX_CHARS`（200,000，`report.ai_report_too_large`）。
- **一块排不下不许拖垮整份 PDF。** 新的版式块要么能拆（段落、`CardPiece`、开 `splitInRow` 的表），要么由 `Guarded` 兜底（只摊开这一块，
  `LAYOUT_SPILLS` 记一笔）；测试断言「正常排出、不靠兜底」。长内容按屏 / 按组量（`Panels._screen_cap`、`_LINES_PER_FLOWABLE`），
  别每页重排剩余全部——测试按「四倍内容不到八倍时间」量。**别用 reportlab 的 `keepWithNext`**：它把标题与下一块包成 KeepTogether，
  下一块若本身是 KeepTogether（小表、盘图），内层 wrap 恒报「无限高」→ 每次强制换页（一份 12 页的报告撑到 20 多页）。标题分组由
  `settle_keep_with_next` 自己做（并进下一块的 KeepTogether / 短块合包 / 长块只要求 40 mm），量高度用 `_height`（KeepTogether 量内容）。
  「完整盘面」「AI 解读」按「部分标题 + 第一块正文」现量换页高度（`_part_room`），放得下就接着排。
- **PDF/UA 声明按实际引用的字体判（`TaggingCanvas.fonts_all_embedded`）。** canvas 初始字体（`initial_font`）、表格 `FONTNAME`
  （`_own_font`）、矢量图起始字体（`TaggedFigure` 设 `initialFontName`）都是报告字体；新加会 `setFont` 的地方照此办。CID 回退时结果 `warnings`
  与封面写明。
- **PDF 的符号：** `_pdf_symbols` 按含义换 emoji（不同含义不同符号），`_wrap_missing_glyphs_chain` 只对符号按 cmap 兜底成 ▸；文字补不了照旧原样。
  DOCX 保留 emoji、写生成时刻、按输出文字的 `w:lang`、字体表备用名 + 字符集（`_docx_apply_language_and_font_fallback`）。PNG 写 dpi = 72 × 倍率。
- **退化 TXT 是读者那份（`_reader_text`）**，同一串人读块 + 开头说明，不写机器版 plain_text；同名 .txt 已有就 -2。
- **缺图要说清（`report.chart_figure_unavailable`）。** 有盘没画成：PNG 回这个码、消息先说缺哪张；三种产物都叫 `figure_gaps`；
  `attach_app_svgs(undrawn=)` 交回丢掉的 app 专属图。app 的界面提示（「起盘后显示…」）在 adapter 里剔除，说明走 adapter 回的 `note`。
- **技法依据报告给人读：** 设置经 `setting_reader_text(standalone=True)`（与完整报告同一函数），空值不列，「设置确认」与运行 id 只在 JSON；
  每个技法一行起盘时刻 / 地点。工具结果里给 AI 的卡片（`render_technique_card_markdown` 缺省）不变。

### 9.3.1b 盘图 · app 信息板（河洛 / 神数，v0.49.0-dev）

- **先量再画。** 河洛、神数各页中栏多是「信息板」（标签 / 值卡片）。加一块之前先证明它比正文多东西：SSR 出 app 的板方法，抽出全部文字
  片段，繁转简后逐段对照 `snapshot_text`；只是把正文重排成卡片的不加（图不该重印正文）。2026-11-09 实测结论：
  - **加**：河洛（HeLuoMain.renderCenter）。正文缺起卦详情 14 行、先后天卦画 + 纳甲六亲世应 + 元堂、卦辞吉凶 / 卦旨 / 互覆卦 / 理数标签、
    易经爻辞与推命、大限每段吉凶。
  - **不加**：皇极经世（卦符与元会运世位次正文已有）、太玄（四位卦画只是筮数 2·2·1·1 的字符图）、荆诀、神易数、邵子、铁板（八卦滚
    卦画对应的卦名正文已列）、分定经、北极、南极、蠢子、神数正传（板上多出的只有推算式字串与「辟卦基数＋序数」）。
    策天 / 演禽 / 坚七政 / 五兆早已有盘图。上游板改版（加了正文没有的内容）时按同法重量。
- **长板按 app 自己的卡切成几张图。** 河洛中栏约 760 × 2400 px，一张图排进一页就小得没法读：`figures._APP_ONLY_PARTS` 列（部分, 图名），
  规格带 `app_options.part`，`app_charts.plan` 并进 Node 请求的 options（起卦详情 / 先天卦 / 后天卦 / 大限）。纸面上无意义的交互件照删：
  「经文」展开钮、下钻 ▾ 列、表头「点行看爻辞、点▾看流年」。
- **板上另算的值由引擎同一次调用交出。** app 的 getModel 另算年柱纳音与 chartExtras；core-js `tools/heluo.js` 照同式放进
  `heluo.board_context`，adapter 只把结果拼成 app 的 m、调 app 的 renderCenter。没有 board_context（旧 runtime）就不出图。
  守卫 `tests/test_app_charts_heluo.py`（改结果里的值板跟着变；三条负向对照各自红）。
- **页面兄弟模块的桩只对 app 内部引用生效。** HeLuoMain 在 `APP_UI_ONLY` 里（KinAstroMain 的兄弟页），adapter 用 `@horosa-app/` 直引拿到真模块，
  KinAstroMain 那条引用仍是桩。卦辞库 heluoTiaowen.json（388 KB）在画图路径上；esbuild 缺省 ascii 字符集把 CJK 转成 `\u` 转义，
  JSON 进 bundle 约翻倍（+0.76 MB）。bundle 上限 5.5 MB。
- **卡片式混合组件（svg + 绝对定位 HTML）**：svg 原样留，HTML 部分（标题、图例、错位后的标签）读 SSR 出的 DOM 的位置 / 颜色 / 文字重画成
  svg 文字，宽度按 app 量到的栏宽给（赤纬推运 AstroDeclinationLadder，`adapters/declination.js`，v0.49.0-dev）。`left:0;right:0;text-align:center`
  是横跨整卡、`left + translateX(-50%)` 才是以 left 为中；svg 会丢 `<text>` 首尾空白（图例里的全角空格），空白要折成 x 前进量；卡片高 = 内容高
  + 上下内边距。页面主图换掉原图时走补算盘同一套 `aux` / `aux_superseded`：画不出留原图 + `figure_gaps`。对照法：app 的 SSR 标记 + 令牌 /
  app CSS 与重画结果在无头 Chrome 里并排截图。

### 9.3.2 记忆存档（memory store / artifacts）

- **`runs/` 的产物是一次起盘唯一的完整副本，写它绝不原地（v0.47.2-dev）。** `memory/store.py` 里写文件只有 `_write_json_atomic`（同目录临时文件 + fsync + `fsretry.replace`，失败清临时文件、不动原文件）；`write_text` / `write_bytes` 回潮即红（`test_the_store_has_no_in_place_writes`）。权限按 umask，改写沿用原文件的。
  改写产物后同步落库的 `file_size` / `sha256`（manifest 与检索取落库值，不现算）；`report_*` 是交付物，写回答案不刷新。
- **记忆库出问题不拖垮计算（v0.47.2-dev）。** `MemoryStore()` 不因存储问题抛错：`OSError` / `sqlite3.Error` 记进 `init_error`，`connect()` 每次重试以便自愈，`integrity_check` 报 `ok: false`。写库一律用 `_writer()`：malformed 且 `PRAGMA integrity_check(1)` 确认后才隔离重建（别的进程刚隔离时报错文字一样），本次写照常抛错；读路径不隔离；锁占用绝不隔离。隔离后自动照 `runs/` 重建（见下条），日志指的命令必须真的存在（`test_the_quarantine_notice_promises_no_tool_that_does_not_exist` 查 CLI）。
- **记忆门面也受 MCP 线上预算约束（v0.47.2-dev）。** `MemoryQueryInput.include_payload` 缺省 false：`horosa_memory_query` 只回摘要；`horosa_memory_show` 回全量。超 `MCP_RESULT_WIRE_BUDGET` 时 `_fit_result_budget` 裁 `results[].artifacts[].payload` 与 `result.artifacts[].payload`：先裁 `payload.data` 的原始子树（`_PROTECTED_DATA_KEYS` 不动），不够再整份换占位。CLI 的 `memory query` 不走 MCP，仍缺省带载荷。新增任何不带顶层 `data` 的大结果都要接进 `_fit_result_budget`，否则预算管不到。
- **记忆检索搜的是检索文档，不是文件字节（v0.50.0-dev，取代「两层 + 深扫窗口」）。** 每个 run 一行 `run_search`：`head` = 问题、答案（含 `answer_history`）、技法键 / MCP 名 / 中文名、实体、摘要行；`body` = 产物里的 `export_text`（没有才取 `snapshot_text`）。路径、id、时间戳、JSON 键一律不进；两栏与查询词都过 `knowledge.retrieval.normalize`（繁简、全半角、大小写）。空白分词、词间 AND；≥3 码点走 trigram（`detail=none`，用 GLOB 不用 MATCH），短词与缺 FTS5 走 `instr`（`%` `_` `*` 都是普通字符）。写路径在同一事务里维护文档；`stamp ≠ runs.updated_at` 的行（旧版本进程写的、绕过 store 写的）查询前补 head；老库的正文按 2 s 预算逐次回填，没回填完的数进 `not_scanned`，`memory rebuild` 一次读完。顺序只看 `created_at DESC, rowid DESC`（不再按点用次数重排：翻页之间点开一条会重复 / 漏一条）。新增可搜来源要进文档，不许回到读文件比字符串。
- **过滤条件在 service 里归一（v0.50.0-dev，`service/api/memory.py`）。** `tool` 认注册表键、MCP 名（大小写不论）、中文名（`search.tools_named`，可能几个）与库里真有的名字，否则 `tool.unknown`；`entity` 有命主档案时连名字与全部别名一起找（`profiles.resolve_in`），比的是 `entities.search_key`（归一 + 日期写法统一）；`after` / `before` 经 `memory/timefilter.py` 成 UTC 时刻再比，只给日期 = `zone`（缺省本机）的那一整天，认不出的拒收 `memory.query.invalid_time`；结果的 `applied_filters` 说用了什么。列表行的 `subject` 只留认人字段，全量走 show；`limit` 封顶 100（说出来）。
- **库是 `runs/` 的索引，产物才是真相（v0.50.0-dev，`memory/rebuild.py`）。** `rebuild_from_artifacts`：没有行的 run 照 manifest（缺了照各产物的 `record_meta` / `conversation`）整条找回，有行的收下漏记的产物、修指错的路径、补写缺的 manifest；只增不删、幂等；`min_age_seconds`（60）内的文件不收（可能有写者没提交）；坏库隔离后自动跑（20 s 预算，不读正文），`store_meta` 记 `quarantine` / `last_rebuild` 给别的进程看。`store_health` 在查询（便宜检查，可疑才清点，缓存 60 s）与 doctor（每次清点）报 `.corrupt-*.bak`、没进库的 run 文件、没做完的重建；`.bak` 永不删。崩溃残留（临时文件、无行产物、无 manifest、空 run）只报，`--sweep` 才删且只删确定没人写的。manifest 的调用带 `id`、产物带 `tool_call_id`，老 manifest 按技法与文件名序号配对。
- **写回答案（v0.50.0-dev）。** 空答案拒收（不能用来清空）；不传 `user_question` 沿用已存的；不同的旧答案进 `runs.answer_history_json`（≤20 条，同文重写不进），manifest 与 show 可见、仍可搜；未知 run 抛 `UnknownRunError`（`ValueError` 子类）→ `memory.run.not_found`；结果名 `ai_answer_text`，`ai_answer` 旧名留一个版本；没同步到的产物进 `artifacts_skipped`。答案 ≤ 100 000 字、结构化 ≤ 256 KB。删除 / 导出只在 CLI（`memory delete` 先删文件再删行，反过来 rebuild 会把删掉的找回；报告只列不删）。
- **存档增长（v0.47.2-dev）。** 产物是紧凑 JSON（`_write_json_atomic`）。写回答案算点用，`prune_unused` 另判 `ai_answer_text` 以覆盖旧行：「用过」与 `is_memory_worthy` 的「值得留」要一致。`doctor.memory_db.usage` 报 run 数与各部分字节数，库打不开时 `runs` 是 `null`。没有自动保留也没有 `VACUUM`（保留 / 压缩待维护者定）。`run_search_fts` 以 `run_search.id`（显式 INTEGER PRIMARY KEY，`VACUUM` 不重排）为 rowid；改外部内容表的主键前先想 FTS 同步。

- **命主档案库（v0.48.0，`<data_dir>/profiles/profiles.db`）。** WAL + 跨进程写锁（新库首批并发写者在 rollback 模式下会死锁）；
  损坏的库是用户数据，绝不自动隔离重建（`profile.store_corrupt`）；`--purge-data` 缺省保留档案，`--purge-profiles` 才删。存档案时只给地名，
  走技法同一条地名解析补坐标与时区（唯一命中才补；只改备注且标签没变不重查；换了地名 zone 跟新地名走）。CLI `profile` 与门面同走
  `ToolsAPI.profile`（v0.48.1-dev 前 CLI 直调 `run_action`，地名不解析，之后起盘缺坐标被拒）。档案身份键折繁简（v0.50.0 `store_key`：
  「媽媽」存进「妈妈」，显示名不改写）；旧库里已有的两条按各自主键照旧各取各的（精确名优先），不自动合并。rename 不合并两个人；
  导出 / 导入只在 CLI（导入整份先校验，坏一条一条都不写）。

### 9.4 客户端配置 · setup · doctor（client config / setup / doctor）

- **随包 Python 的应用控制替身（v0.43.1-dev，`manager._install_app_control_shims`）。** Smart App Control 可能拒绝加载载荷里流行度不够的原生扩展，
  且判定按文件实例、会变。`scripts/runtime_templates/windows/python/` 每次 start 拷进 site-packages；`_STUBS` 只登记**有纯 Python 等价路径**的模块
  （现为 `astropy.time._parse_times`），替身必须与真扩展同形且只在 4551 时生效。载荷新增没有回退的原生依赖前，先想好被拦时的退路。
  守卫 `tests/test_app_control_runtime_shim.py`；端到端只有 Windows release lane 看得见（离线门禁不装载荷）。
- **Windows 上留一条不经 trampoline 的入口（v0.43.1-dev）。** `python -m horosa_skill` ≡ `horosa-skill`（`horosa_skill/__main__.py`）。
  `client config` / `setup` 的 `--entry auto`（缺省）在 Smart App Control 为「开」时写 `… python -m horosa_skill serve`，其余情况生成物逐字节不变；
  `--entry script|module` 显式压过。`setup` 探针认 `(os error 4551)`（只锚这段不本地化的尾巴）→ `windows_app_control_blocked`，给改写后的命令。
  新增任何「客户端照抄执行」的命令形态，都要能套 `module_entry_command`（只换 `serve` 前一位）。守卫 `tests/test_windows_app_control.py`。

- **`setup` 的步骤顺序与失败包是契约（v0.38.0 B4；v0.41.0 加 `skill`；v0.47.2 加 `vectors` → 九步）。** `network_probe → install → vectors → config → skill → doctor →
  client_check → stdio_probe → next_steps`，顺序冻结在 `tests/test_cli_output_contract.py::test_setup_public_keys`；失败包只走 stderr、退出码 2，键
  `step / code / config_untouched / backup_path / retry_command / steps`，**`config` 步之前失败保证 `config_untouched: true`**
  （`tests/test_setup_command.py` 负向：装失败时预置配置逐字节相等）。`doctor` / `client check` 与 `setup` 永远共用
  `_doctor_report` / `_client_check_report`（不许各写一套判定）；`stdio_probe` 必须真 spawn 配置里那条命令（进程内
  `create_mcp_server` 证明不了客户端能起它）；`_build_client_config_payload` 只在 `uv` 启动器与 mcporter/openclaw 形态下解析
  checkout——wheel 装出来的包旁边没有 pyproject.toml，uvx 形态必须能在没有 checkout 的机器上生成配置（ci.yml wheel 步骤锁）。
- **`setup --vectors`（v0.47.2）：先验证、后写配置，再由 server 自己确认。** 配置写上 `[vectors]` 而依赖装不上（没有 onnxruntime 轮子的平台），server 就起不来了，
  比没有向量糟得多——所以 `vectors` 步在 `config` 之前，用**客户端那条启动命令**把 `serve` 换成 `knowledge index --vectors` 真跑一遍（`_knowledge_index_command`），
  失败 `config_untouched: true`、`retry_command` 带 `--no-vectors`。准备跑在全环境里（要走代理 / `HF_ENDPOINT`），所以 `stdio_probe` 还要读 `horosa://runtime/status`
  的 `knowledge_vectors.ready`，这才是客户端形状环境里的结论（`setup.stdio_probe_vectors_not_ready`）。`--vectors/--no-vectors` 是三态：没给时模型在就沿用（升级靠重跑 setup，
  丢开关搜索会悄悄变差）；`client config --vectors` 是纯生成器，不看磁盘。`--from` 写 PEP 508 直接引用 `horosa-skill[vectors]@<URL>`，**不留空格**（有的客户端按空格拆命令；本地 wheel
  转百分号编码的 file URI），且 uvx 带 `--python 3.12`（`VECTORS_PYTHON`，v0.47.3：uv 不为带 extra 的包按 requires-python 换解释器；真机验证要在项目目录之外跑，否则项目配置会替你选中解释器）；读 `--from` 的检查一律先过 `_launcher_source`，否则 `://` 会让「本地 wheel 没了」静默跳过。`_quote_cli_arg` 引方括号（zsh 不引就 `no matches found`）。
  守卫 `tests/test_setup_vectors.py`。
- **写用户的客户端配置 = 只动自己的键、先备份、原子替换、认不出形状就拒绝；命令一律绝对路径。** `_merge_client_config`
  按产物根键（`mcpServers`/`servers`/`context_servers`；codex 走 tomlkit；v0.41.0 起新格式由产物显式声明 `root_key`，Goose 的 YAML 走
  `yaml_block`）只 upsert `<root>[<server_name>]`，写前 `.horosa-bak`；**保注释写入按原文件的换行、按原字节写**（文本模式在 Windows 上会把 CRLF
  文件写成 `\r\r\n`——windows-smoke 才判得红），
  临时文件 + `os.replace`，非对象/非法 JSON 或没有 server 块的说明产物一律拒写（v0.38.0 B2：此前 vscode/zed/claude-code 的
  `--write` 会把用户整个 settings.json 覆盖成 payload）。`uv`/`uvx` 启动器都经 `client_tools.resolve_*_command` 写绝对路径——GUI
  客户端在 Windows 上不继承 shell PATH；`client check` 的 `command_not_on_path` 守。配置路径用 `_client_config_locations`
  （按 os 与 `%APPDATA%`/`~/Library`/`~/.config` 算），不写死 POSIX 表。Codex 审计「没写超时」与「写太短」都报。
- **`setup` 第 4 步装 skill：只建议性、每客户端一处、绝不覆盖别人的（v0.41.0）。** wheel 带 `skills/horosa-agent` 的生成副本
  （`gen_agent_mirrors.py`，docs-sync `bundle_drift` 锁）；`skill_install.CLIENT_SKILL_DIRS` 给每个客户端**显式**登记一个目录（读共享
  `~/.agents/skills` 的就只装那里，`[]` = 不读本机 skill），两处都装会让同时读两处的客户端看到两份。已有目录：软链接与无标记的同名目录不动、
  用户改过的先 `.horosa-bak`、替换走「暂存目录 → 挪开旧的 → 换入」。失败只进 `notes`，不让 setup 退出 2。**setup 新写的任何路径都要有接缝**：
  单测经 `skill_install.default_home` 重定向，lane 每次带 `--skill-dir <工作目录>`（lane 继承真 HOME，否则本地跑一次就写进维护者的 `~/.agents`）。
- **路径/用户值进配置文本必须走序列化器，禁裸 f-string 插值。** `client config` 各格式产物
  （TOML/JSON/deep-link）里的 command/args/cwd 一律 `json.dumps`（JSON 转义 ⊂ TOML 基本字符串转义）
  或 `quote`；裸插值在 Windows 上会把 `C:\Users\…` 的反斜杠原样写进 TOML → 整文件不可解析、
  `--write` 拒绝合并（v0.33.0 codex `command` 就这么在 mac/Linux 恒绿、windows-smoke 连红两次）。
  守卫：`tests/test_client_config.py`（windows-smoke 上跑 = 唯一能判红的形状）。
- **doctor 先定模式再说话（v0.50.0-dev，E-05 / E-06 / MCP-10）。** `manager.doctor` 先给 `deployment`（managed / external / not_installed）：
  没装是一条 `runtime:not_installed`（不是 12 条 `missing:*`），网关只看两个地址（`external:unreachable`），可达即 ready；summary 中英成对；
  命令一律经 `runtime/hints.py::cli_command` / `contextualize` 按安装方式写（checkout / installed / wheel / plugin / mcpb），不写死 `uv run`；
  就绪后的下一步客户端中立，只有设了 OPENCLAW_WORKSPACE 才给 OpenClaw 命令。`js_engine` 一节报引擎在不在、实际用的 node 与下限；
  缺了是 `js_engine:unavailable` 告警（网关仍 ready，写明哪些技法会失败）；`selfcheck` 真跑一次纯 JS 的地名检索，没引擎不许说「全部通过」。
- **doctor 的每个码都要有人话，默认零外网请求（v0.38.0 B6）。** issue 码的真值 = `manager.DOCTOR_ISSUE_CODES`（`missing:*` 前缀族），
  warning 码 = `surfaces/doctor.py::_DOCTOR_WARNING_CODES`；`_DOCTOR_ADVICE`（同模块）逐码给 `user_summary` + `next_action`，报告 `advice[]` 与 `--explain`
  都从它出。`tests/test_doctor_machine_conditions.py` 扫 `doctor()` 源码里新增的 `issues.append("…")` 字面量——不登记必红。
  默认 `doctor` 只打 127.0.0.1（`trust_env=False`），`--probe-network` 才逐镜像 HEAD 清单 URL（负向对照：默认路径上
  `_probe_manifest_url` 被替换成 raise 仍必须绿）。quarantine / 长路径余量 / 仿真进程都只**报**不改：修复命令交给用户。
  「最新版本」只读缓存（v0.38.1 R4）：`latest_version` / `freshness` 来自 `<runtime_root>/.latest-manifest-cache.json`
  （每次成功抓取发布清单顺手写）；没有缓存就老实 `null` 并提示 `--probe-network`。过期是 warning，不阻断。
- **平台策略只有一处真值、两处镜像，回退只许公告着做（v0.38.0 A4）。** 真值 = `contracts/release_platforms.json`；镜像 =
  `manager.SUPPORTED_PAYLOAD_PLATFORMS` / `PLATFORM_FALLBACKS`（wheel 不带 contracts）与 README×2 平台表，各有锁步测试。
  `install()` 走回退必须返回 `platform_fallback{requested, installed, mode}` + `warnings[runtime.platform_emulated]`（含版本短路那条
  返回），doctor 必须给 `host_platform / payload_platform / emulated / arch`；**darwin-x64 永不回退到 arm64**（Rosetta 反向不成立，
  `test_intel_mac_is_refused_even_when_an_arm64_payload_exists` 是负向对照）；平台键看芯片不看宿主 Python（Rosetta 下的 x86_64
  Python 仍拿 arm64 载荷）；载荷或清单声明的 `min_os` 必须在下载前、解压后各查一次（`runtime.install_os_too_old`）。

- **setup 重跑幂等、配置不靠终端（v0.50.0-dev）。** Claude Code 用户级注册先读 `$CLAUDE_CONFIG_DIR/.claude.json`（缺省 ~/.claude.json）：一致不动、
  不同 remove + add、失败用 add-json 装回；`claude mcp add` 的名字必须排在 `-e` 前（`client_config/claude_cli.py`）。终端里非缺省的引擎 / 数据变量
  写进每种带 env 的客户端条目，密钥永不写，行为开关只点名（`client_config/env_carry.py`，三表锁登记表）；stdio 探针用客户端真给的环境
  （最小系统变量 + 条目 env）。无载荷平台 / 外部引擎跳过安装、照写配置。
- **配置落盘只有一个口（v0.50.0-dev）。** `client_config/merge._commit_config`：内容不变不写不备份；首份 `.horosa-bak` 是用户原文件、永不覆盖，
  之后另存时间戳备份（留 5 份）；原子替换、保留原权限位（备份同权限）；Codex TOML 与 OpenClaw 主配置同样走它。

### 9.5 测试 · CI · 跨平台（tests / CI / cross-platform）

- **CLI 的 stdout / stderr 恒为 UTF-8（v0.47.2-dev，`_HorosaApp.__call__` + `_utf8_stdio`）。** 管道 / 重定向下 Windows 文本流是 ANSI 代码页，曾让 55/60 个 `--help` 崩、stderr 错误信封不是合法 UTF-8。
  CliRunner 换掉真流抓不到这类问题：测输出编码一律起真子进程 + `PYTHONIOENCODING=cp1252`（三平台都复现），见 `tests/test_cli_stdio_encoding.py`；断言帮助文字要设 `_TYPER_FORCE_DISABLE_TERMINAL=1`，否则 Linux runner 上 `GITHUB_ACTIONS` 让 rich 把选项名拆进 ANSI 色码（Windows 本机复现不了）。
- **Windows 上别的进程开着文件是常态（v0.47.2-dev，`fsretry`）。** Python 的 `open()` 不带 FILE_SHARE_DELETE，有读者时 `os.replace` / `unlink` 抛 PermissionError：src 里禁裸 `os.replace`（`test_no_raw_os_replace_in_the_package`），
  多个会话共读的状态文件读也走 `fsretry.read_text`；放锁（`pidlock.release`）绝不抛——从 finally 冒出去会盖掉调用方结果并把锁留在盘上。判共享冲突注意 `open()` 的 PermissionError 只带 errno 13、winerror 是 None。
- **模块级读环境变量只走 `config._env_int` / `_env_float`（v0.47.2-dev）。** import 时抛错 = 载入它的入口全部起不来。测这类问题起真子进程（`tests/test_mcp_env_import.py`）。
- **分层：下层不 import 上层，函数体里的也算（v0.47.2-dev）。** `surfaces` 之下的模块不 import `surfaces`，只有 `surfaces` 与 `benchmark` import `service`（豁免名单已清零，只能保持为空）；工具 → 导出键的表与缺段护栏在 `exports/contract.py`，工具数常量与工具族集合在 `engine/registry.py`，`advertise_hidden_fields` 在 `schemas/tools/base.py`。`surfaces/cli.py` 不许在模块顶层 import MCP server：MCP SDK 占 CLI 启动的三成，只有 `serve` 用得到。守卫 `tests/test_layering.py` 扫 AST，子进程核对 `sys.modules`。
- **树里出现的每个 `HOROSA_*` 名字都要进 `config.ENV_FLAG_REGISTRY`（v0.47.2-dev）。** skill 不读的（测试开关、启动器交给上游引擎的旋钮、
  星阙桌面端构建脚本的变量）登记为 `internal`，否则维护机 / 用户 shell 里合法的变量每次启动都报「未知环境变量」，告警沦为噪音。
  不是环境变量的名字写进 `tests/test_config.py::_NOT_ENV_FLAGS` 并给理由。守卫 `test_every_horosa_name_in_the_tree_is_registered`。
- **多进程共写的追加文件一律走 `appendlog.append_line`（v0.46.2-dev）。** Windows 上 `open(path, "a")` / `os.open(O_APPEND)` 的追加是 CRT 模拟的
  （seek + write 两步，8 进程并发每轮丢约 24% 的行）；`append_line` 在 Windows 用只申请 `FILE_APPEND_DATA` 的原生句柄（内核在末尾原子写），
  整行一次 `WriteFile`。trace 与决策台账已改；新增任何被多个 MCP 会话共写的 `.jsonl` 照此办。守卫 `tests/test_appendlog.py`（含旧写法本机丢行的负向对照）。
- **本机门禁镜像在 Windows 上走 `python -m pytest`（v0.43.1-dev）。** `run_ci_gates.local_command`：ci.yml 的 `uv run pytest …` 在 Windows 上实际执行
  `uv run python -m pytest …`（应用控制可能拦新 venv 的 `pytest.exe`）；镜像对照面（`ci_test_steps`）不变。新增 console-script 型步骤时登记进
  `_CONSOLE_SCRIPT_MODULES`。
- **Windows 的「链接」有两种（v0.43.1-dev）。** 符号链接要特权（普通用户 `WinError 1314`，托管 runner 是管理员所以 CI 看不见），目录联接（junction）不要，
  且 `Path.is_symlink()` 对它是 False。产品里判「这是别人链过来的」一律 `is_symlink() or is_junction()`（`skill_install.skill_status`）；
  测试里造链接先试 symlink、Windows 上再建 junction（`_winapi.CreateJunction`），别 `pytest.skip` 了事——skip 掉的正是 Windows 用户会遇到的形状。

- **测试会话永不连桌面版：`tests/conftest.py` 拒连 127.0.0.1:8899/9999、两个后端默认 :9（v0.41.1 重构第 0 批）。** 直接 `uv run pytest` 曾经
  不钉后端：34 处 `Settings(...)` 用默认端口，没设 `*_SERVER_ROOT` 的代码回落到桌面版——维护机上真发请求（`test_uninstall_dry_run_then_execute`
  一条就探 20 s），CI 上那两个端口没人所以永远看不见。conftest 把两个根 setdefault 成 :9（与 `run_ci_gates.py` 同形，显式的 8877/9977 不受影响），
  并在进程内把连这两个端口一律当「没人在听」（`tests/test_desktop_port_guard.py`）。自写的调 service 脚本同理：开头断言两个根已设且不是 8899/9999。
- **测试也永不读写用户真实的数据目录与 runtime（v0.41.2）。** 拒连端口挡不住文件系统：`Settings()` 默认落在 `%APPDATA%/HorosaSkill` 与
  `%LOCALAPPDATA%/Horosa/runtime`（mac/Linux：`~/.horosa-skill` / `~/.horosa/runtime`），维护机上那里是真 runtime、真记忆库——曾有用例去「启动」
  真 runtime、改写它的 boot jar。conftest 的 autouse `_never_touch_the_users_real_dirs` 把两个默认目录换成临时目录（Settings 默认值调用时解析），
  `tests/test_test_isolation.py` 守；要测默认路径解析本身的用例自己再 monkeypatch。
- **本机门禁镜像也跑多行步骤：`run_ci_gates.ci_test_steps` 收「每一行都是 `uv run …`」的 `run: |` 块（v0.41.1）。** 旧解析器跳过所有多行块，
  两行的 `verify_runtime_scripts.py`（+ `--self-test`）从没在本机跑过，文档却写「每个 verify_* 都跑」；测试只核单行步骤，所以同样看不见。
  现在 `tests/test_guard_wiring.py` 要求 ci.yml test 作业里点名的**每一个** `verify_*.py` 都进镜像（镜像 26 步，v0.51.1-dev 加 export-contract mirror）。
  CI 先取钉住的公开上游设 `HOROSA_SOURCE_ROOT`，镜像同样做（`ensure_upstream` → `.upstream/horosa-public`，钉子不变就复用；离线 `--no-upstream`），
  否则没有 vendored 树的机器镜像恒红一步、[upstream-checkout] 测试静默跳过（v0.53.2-dev Windows 复验）。
- **monkeypatch 目标必须被它所在的模块用到（`tests/test_monkeypatch_targets.py` 的 `useless_patch_reason`）。** 函数挪走、旧模块只留 re-export 时，
  `monkeypatch.setattr("horosa_skill.A.f", …)` 照样成功却不起作用，测试「因为错误的原因通过」。拆大模块时：被 patch 的名字跟着代码走，
  或让调用方经模块查名（`module.f()`），别靠 re-export 兜。
- **现行文档里点名的路径 / 工作流 / `check_*` 必须真存在（`tests/test_doc_references.py` 的 `dangling_references`，v0.41.1）；bump 规则点名每个
  站点、不写数量（`undocumented_sites`）；本文每个 `##` / `###` 块 ≤ 120 行（`oversized_chunks`）。** 历史叙述归 LESSONS，现行文档只写现在成立的事。
- **测试看内容，不拿文件大小 / 耗时当替身（v0.41.2）。** PDF 字节数大头是嵌入的中文字体子集，随机器漂几倍；要证「正文进了 PDF」就收集交给
  reportlab 的段落与表格文字（`tests/test_technique_card.py` 的 `_pdf_story_text`）。只在一台机器上校准过的阈值不是断言。
- **测试替身住 `tests/fakes.py`，别从测试模块互相导入（v0.41.1）。** `ci.yml` 只读（`permissions: contents: read`），并发组 PR 按 ref、
  main 按提交 sha——共用组会让 main 的排队运行被丢掉（`ci_permission_and_concurrency_problems` 锁）。发布后完整性巡检的清单检查在
  `scripts/verify_published_release.py`（`verify_published_release` 有单测，本机可复跑），工作流只调它。
- **测试 spawn 系统工具用绝对路径；扫真实安装目录的解析器测试要把那层 monkeypatch 掉（v0.38.0 反向「本机绿≠CI绿」）。**
  裸名 `subprocess.run(["bash"/"uv"…])` 在满负载 Windows 上偶发 `WinError 2`（PATH 搜索输给进程 churn + AV 扫描）——
  导入期 `BASH = shutil.which("bash")` 解析一次绝对路径再 spawn，缺席即 `skip`（`tests/test_runtime_launcher_patch.py`）。
  解析器测试（uvx/uv 的 `_windows_*_fallbacks()` 扫 `%LOCALAPPDATA%`/`%APPDATA%`/`%USERPROFILE%`）不 monkeypatch 掉那层，
  测的就是「本机装没装该工具」——维护机装了就红、无 uvx 的 ubuntu `test` 才绿，**托管 windows-latest lane 同样会红**
  （`test_resolve_uvx_command_derives_from_the_uv_sibling`）。这是横切教训 #7 的镜像；`scripts/run_ci_gates.py` 是把它
  提前到本机的 meta-guard。**复验时一次只跑一套重活**（两套 pytest / lane 并发 = 自造 flake），且**别在本 session 的 MCP
  server 还占着 `.venv\Scripts\horosa-skill.exe` 时跑真 `uv run` 用例**（`uv sync` 删不掉被占的 exe → `test_stdio_probe_*` 假红）。
- **要一个「别人」的监听进程，就让那个进程自己绑 0 号并报端口；「先探再由另一进程绑」在 Windows 上是竞态，不是等待不够
  （v0.40.0 tag 前闸）。** `listening_server` 曾是「探针 `bind(0)` 拿号 → 关 → 再 spawn `http.server <号>`」，夹具自报抓到
  `child exited rc=1` + `PermissionError: [WinError 10013]` on bind——探针刚放掉的号在子进程去绑时已被独占 / 保留（本机动态
  端口段只有 1024–15000，全量 pytest 的 churn 把窗口撞出来；单独跑恒绿）。现在子进程 `ThreadingHTTPServer(('127.0.0.1', 0))`
  自己拿号、`print(port, flush=True)`，夹具读那一行即已 bind+listen（`tests/test_runtime_ports_identity.py`）。夹具自报一到
  「exited rc=1 + bind 异常」就别再加秒数。端口必须外定的服务（`serve --port <号>`，没有 `--port 0`）只对「绑不上」签名
  （10013 / 10048 / EADDRINUSE / attempting to bind）的早退有界换号（3 次），其它早退带 stderr 立刻红
  （`tests/test_http_and_clients.py::test_streamable_http_handshake_end_to_end`）。合成 churn 两种模型都没复现——证据以自报为准，
  修法靠消灭窗口。**矩阵 Windows 超时先分「慢 / 挂」**：流式 pytest.log + `--pytest-args=--durations=40` 一跑就分清（本机真机
  1111 s / 1755 passed，慢在 110 技法渲染三条 + PowerShell CIM 的 `process_command` 0.45 s/次），预算只对「慢」有意义。 <!-- docs-sync:ignore-count -->
  CI job 的 `timeout-minutes` 同理：推送后看一眼 job 时长，占比 > 90% 就提前加（windows-smoke 单元测试 30–42 分钟，45 → 60，v0.50.2-dev）。
- **证据的形状不许由偶然决定。** ① CI 里 `shell: pwsh` 的多行 `run:` 块首行必须是 `$PSNativeCommandUseErrorActionPreference = $true`，
  否则只有最后一条命令算数（`tests/test_ci_workflow_shape.py`）；② 计数守卫的覆盖面是正则规则（`COUNT_PROSE_EN` 认 `real|local`），
  不是某句话恰好的措辞；③ 仓里有的文件文档不得否认（`verify_docs_sync.check_docker_claims`），Dockerfile 的 `COPY` 必须盖住
  pyproject force-include 的每个源路径（`tests/test_dockerfile_matches_wheel_includes.py`）。`tool run`/`dispatch`/`ask`/`hecan`
  的 `--output` 是 stdout JSON 之外的**附加**文件出口（Windows 管道会按代码页重编码），stdout 契约不变（v0.38.0 B0）。
- **`scripts/*.py` 凡打印非 ASCII——字面量**或数据**——必须重配 stdout/stderr 为 UTF-8。** 惯用块紧跟 `import sys`：
  `for _stream in (sys.stdout, sys.stderr): _reconfigure = getattr(_stream, "reconfigure", None); if …: _reconfigure(encoding="utf-8", errors="replace")`。
  `print(json.dumps(x, ensure_ascii=False))` 就是「打印数据」——Windows 管道/控制台是 cp1252，第一个 CJK 即
  `UnicodeEncodeError`（v0.40.0-dev：benchmark 报告新进中文用例，`run_ci_gates` 23/24，ubuntu 恒绿）。守卫：
  `tests/test_scripts_stdio.py`（字面量扫描 + `ensure_ascii=False`+`print(` 扫描）；ci.yml `windows-smoke` 跑 benchmark smoke。
- **未定义名字 / 位置 re 参数基线 0（v0.38.1 发布后；`B034` 自 v0.40.0 / 2026-10-05）。** `scripts/verify_undefined_names.py`（`ruff==0.16.7` 钉死，
  只选 F821/F822/F823/`B034`，src/scripts/tests）。只在没人跑的平台上可达的分支就是没测过的代码——这类「运行时必崩」错误靠静态检查兜，
  不靠 pytest 走到。`re.split` 的 maxsplit、`re.sub` / `re.subn` 的 count / flags 一律关键字传参：3.13 起位置传参弃用，而 CI 钉 3.12，
  只有 venv 更新的维护机会看到那行警告。
- **lane 永不碰调用者自己的客户端配置（v0.38.1 发布后）。** 全部客户端的 setup 步骤一律 `--config <work>/client-configs/…`（v0.41.0 起再加 `--skill-dir <work>/skills/<client>`）；Claude Code user scope
  步骤用 `Lane.claude_user_scope_env()`（`HOME` / `USERPROFILE` / `CLAUDE_CONFIG_DIR` 指向 `<work>/claude-user-home`）——旧实现继承真 HOME，维护机上
  `claude mcp add --scope user` 写的是真 `~/.claude.json`，清理那句 `claude mcp remove --scope user horosa` 还会删掉维护者原有的条目（托管 runner 没有
  `claude`，矩阵从没暴露）。本机用真 `claude` 验过隔离：add / get / remove 全落在隔离目录，真配置 sha 不变。守卫
  `tests/test_verify_runtime_live.py::test_claude_user_scope_step_never_touches_the_invoking_users_claude_config`。
- **`evaluation_lock` self-heals.** `acquire_evaluation_lock` reclaims a stale lock（dead PID on POSIX,
  or age threshold when liveness is unknown）but never reclaims a *live* owner. **Never call
  `os.kill(pid, 0)` on Windows** to probe liveness — on Windows `os.kill` maps to `TerminateProcess`,
  it would *kill* the lock owner. Windows liveness goes through ctypes `OpenProcess`（`evaluation_lock.py`）— same rule as the
  runtime registry bullet above; never reintroduce `os.kill` probing.
- **live 闸问三件事：活不活、点没点名、够不够新（v0.40.0-dev）。** `tests/test_local_js_tools.py::requires_current_runtime_contract` 读已装
  payload 的 `export_registry_version`，小于本树 `AI_EXPORT_SETTINGS_VERSION` 即 skip 并写明「偏斜，非回归」；**未知不跳**（外部 vendored
  实例的新鲜度由 preflight / mirror 守卫另管）。main 领先公开 runtime 是常态——托管矩阵每周一就是「main × 公开 latest」形状，
  `verify_runtime_live.py` 的 lane 报告同样带这一维度。
- **逐字节金标碰上病态求根：只放宽病态的那一格，放宽量 = 实测噪声窗口（v0.40.0）。** 上游 `astroextra.calc_stations` 对速度二分
  求根、方向取**根处**速度的符号（`hit_speed`，只剩噪声）：Swiss Ephemeris 速度抖动 5–9e-9 °/日，停滞处变化率小，根落在「符号由噪声
  决定」的窗口里（实测冥王星 6.9 s、天王星 3.7 s、木土海 ≈ 0.5 s、水金火 ≤ 0.03 s）——mac 金标 41 行错 19、Windows 错 20，时刻跨平台差
  ±1 s。live 比对（`tests/test_sync311_newtools.py::_lift_station_rows`）把停滞行拿出来：星体 / 方向 / 位置逐字节、时刻 ≤ 10 s，其余
  逐字节；放宽前先证明漂移仍抓得到（退 Moshier 时停滞只挪 1–28 s，但约半数月相、四成月亮入座按秒变）。
  产品层：0.40.0–0.52.x 声明式偏离 `engine/ephemeris_stations.py` 按逐日速度纠正方向；**上游 v3.15.0 修好（位置求极值、速率变号定向、
  时刻取到分钟），v0.53.0 撤除**——自我退役守卫照设计变红后翻成 `test_upstream_station_directions_match_the_derivation_and_the_truth`
  （上游方向 = 交替推导 = `station_truth`）。同类「在临界点上取值」的字段（边界上定星座、平局取整…）同步上游时一并审。
- **假 PID 的单测要替换所有按 PID 查真系统的入口（v0.40.0）。** `identity` 先问映像路径（`process_image_path`）再取命令行：只换了
  `listener_pids` / `process_command` 的用例在托管 runner 上 PID 4242 恰被占时拿到别人的映像、证据退成 `identity.app_marker`（release 模式矩阵
  ARM lane 红过一次）。守卫 `test_fake_pid_identity_tests_pin_the_image_lookup_too`：换了 `listener_pids` 字面 PID 的用例必须同时换 `process_image_path`。
- **夹具的就绪信号在满足契约的最早一刻发，之前不许有可能阻塞的库调用（v0.40.0）。** 「别人」的监听子进程先裸 socket bind + listen + 报号，
  再把 socket 交给 `ThreadingHTTPServer(..., bind_and_activate=False)`：HTTPServer 的 `server_bind` 会 `socket.getfqdn('127.0.0.1')` 反查主机名，
  托管 macOS runner 上超过 30 s（draft 矩阵 macOS lane 四条 ERROR at setup）。守卫 `test_foreign_listener_reports_its_port_before_any_name_lookup`
  （getfqdn 被下毒即抛错；构造在前的写法报不出号 = 负向对照）。跨平台夹具改动要等三平台 lane 都跑过才算验过。
- **夹具的就绪等待到点必须 `pytest.fail` 点名原因，不许静默放行（v0.40.0-dev）。** `listening_server` 等 30 s，仍未监听就
  `pytest.fail("http.server never started listening … slow spawn, not a port bug")`——满负载 Windows 上的慢 spawn 曾被误诊成端口探测缺陷。
- **子进程测试 import 的是本 checkout（v0.40.0）。** `tests/conftest.py` 会话期把本树 `src` 前置进 `PYTHONPATH`（editable install 指向跑过
  `uv sync` 的主 checkout，worktree 里 `python -m horosa_skill…` 子进程不经 pytest 的 `pythonpath`）并设 `PYTHONDONTWRITEBYTECODE=1`
  （同一秒内改回同长度代码会留陈旧 `.pyc`）；`test_subprocess_children_import_this_checkout_not_the_editable_install` 守。
- **录制-回放夹具：键含所有改变结果的字段，断言的是远端路径（v0.40.0）。** `/chart` 只按 date/time 键控会让「请求错了 hsys」回放出看似正确
  的答案；离线 `CaptureClient` 记录 `_call_remote` 真正打出去的路径（`/chart` 落成 `/`），断言端点要过 `_chart_server_endpoint`。

- **不替换全局 `time.sleep` / `time.time` 等进程级函数（v0.48.0）。** 别的线程会被一起替换，测试偶发红。被测代码给自己的接缝
  （如 `manager._reprobe_sleep`），测试只替换接缝。
- **合并并行分支后逐块复核（v0.48.0）。** 两个分支往同一处追加结构相似的块、结尾几行相同时，git 会把那几行当成共同后缀只留一份；
  门禁跑着时不在它的工作区合并或改文件。

### 9.5.1 守卫的证据与跳过（v0.50.0-dev）

- **新守卫先看它红**：写出它要抓的那个缺陷（变异体：影子副本里改一行），实跑看它红，再看它在真树上绿；两样都写进 docstring 的「负向对照」。
  深审 C-18 十把守卫各自漏掉了自己声称防的缺陷（台账 2026-11-12「守卫红不了」）。
- **证据只认代码**：「名字出现」不是「被调用」。旋钮接线认代码记号（`verify_schema_knob_wiring`：AST / JS 记号，注释与说明句不算，只描述旋钮的文件不算读者，
  基线每条写上游读者 `file:line`）；值金标认调用（`verify_value_goldens`）；错误码「有测试」认测试代码里的字符串字面量（docstring 不算）。
- **期望不和被测物住一个文件**：闸门行为的整表期望在 `tests/fixtures/gate_matrix.json`（122 技法 × 四形状，`uv run python tests/test_gate_matrix.py --record`
  重录，diff 里看清改了谁）；生成件（`contracts/jev_eval/*.jsonl` 等）由测试按生成器重算比对。
- **跳过要说出标签**：原因以 `tests/skips.py` 的七个标签之一开头（`[upstream-checkout]` `[platform]` `[host]` `[opt-in]` `[version-skew]`
  `[not-applicable]` `[no-runtime]`）；没标签的 skip 在 conftest 变成失败，跑完打印「skipped by reason: …」计数，`test_skip_tags.py` 静态扫全部字面量
  （只在别的平台触发的也查）。live lane（`verify_runtime_live.py`）只放行 `LIVE_LANE_ALLOWED_SKIP_TAGS`（白名单，与 `skips.LIVE_LANE_ALLOWED` 锁步）；
  live 用例的函数体里不 skip：闸已确认实例活着且点名，再出错就是失败；只有已装 payload 早于本树时才 `[version-skew]`。
- **上游检出只认 `HOROSA_SOURCE_ROOT`**：用 `skips.upstream_path` / `needs_upstream`，没设就跳过，绝不猜维护者路径（猜到别的版本的 checkout 会直接红）。
  CI 不设它：这批测试只在 preflight / 维护机跑，计数见每次运行末尾的 `upstream-checkout N`。
- **并发测真路径**：sleep 桩只能量「事件循环让不让路」；串扰要用真 MCP 客户端打真技法（`test_real_local_techniques_run_concurrently_without_cross_talk`）。
- **本机绿 ≠ CI 绿：结论取决于本机环境的用例，把环境当参数**（台账 2026-11-12「macOS 绿 ≠ CI 绿（又一次）」）。字体：`conftest.font_host`
  （host / no_cjk_font / no_fonts，模拟 CI ubuntu 没有中文 TrueType、精简容器连补字字体也没有）；平台：钉 `runtime.hostinfo._platform_key`（`test_doctor_modes.host`）。
  「CI 上走另一支」不是 `[host]` skip 的理由——v0.50.0 那 8 条红里 4 条是产品缺陷。疑似平台分支时推前在 Linux 容器里跑受影响的用例
  （维护机是 colima：`/private/tmp` 不共享，把 `git ls-files` 打 tar 管道进容器）。

- **假后端只给输入，不给结论（v0.58.1-dev）。** 夹具顺手造出被测的那一段，skill 少产出它时测试照绿。`assert a or b` 先想哪一半恒真。
  重写 JSON 夹具不许 `sort_keys`（按键序输出的正文全变样）；`ruff --fix` 只对刚改的那个文件跑（整棵树跑过一次，删掉十几处转出口的导入）。
  一条金标用例在第一个工具就断，会藏住后面工具的差别：重录后整表再跑一遍。

### 9.5.2 macOS 绿 ≠ Windows 绿：本机就能抓的那几类（v0.50.0-dev，windows-smoke 13 红）

本机全绿、main CI 的 windows-smoke 红 13 条，七个原因里五个本机就能看见。写代码 / 写测试时按下面办，守卫在 `tests/test_windows_portability.py`。
- **CI 的 Windows runner ≠ 普通 Windows 机器（v0.50.2-dev）**：runner 开着长路径、有建符号链接的特权，维护机 / 用户机常两样都没有
  （`LongPathsEnabled = 0`、WinError 1314）。依赖它们的用例按本机能力分支（`output_paths.path_limit()`、`_symlink_or_skip`），跳过原因带 `[host]`。
- **开着的文件动不了**：Windows 上 SQLite 与 `open()` 都不带 FILE_SHARE_DELETE，连接没关就改名 / 删库是 WinError 32（坏库永远隔离不了）。
  `with sqlite3.connect()` 只提交**不关**——一律 `with closing(sqlite3.connect(...)) as conn, conn:`（守卫禁裸写法）；打开后 PRAGMA 失败要先关再抛
  （`knowledge/index._connect`：异常的 traceback 会把连接挂到隔离那一步）。conftest 让每条用例都在 `tests/winsim.py` 下跑：本进程开着的路径
  （含其下文件）拒绝 replace / rename / unlink / remove / rmdir，本机当场红；专测 POSIX 语义、Windows 上本就跳过的用例标 `posix_file_semantics`。
- **路径键用 `/`**：`str(p.relative_to(root))` 在 Windows 是反斜杠，拿去当键或和写死的 `a/b.py` 比永远对不上——一律 `.as_posix()`（守卫禁 `str(…relative_to…)`）。
- **时钟是粗的**：Windows 的 `time.monotonic` 15.6 ms 一跳。预算用完判「此刻 ≥ 截止」，别用 `>`（同一跳里永不成立，预算 0 会一口气做完）；
  测预算的用例加「整段在同一跳里」的粗钟变体（`tests/test_memory_search.py::clock`）。
- **路径长度按本机数**：Windows 没开长路径时整条 260 个 UTF-16 单元，stat 对超长路径只说「不存在」——事前按字符串判
  （`reports/output_path.path_limit` / `check_path_length`，长路径开关读 `winpaths.long_paths_enabled`）；用例的「超长」按 `path_limit()` 造，别写死。
- **归档名两边一个判法**：tar 解包过 `archives._portable_data_filter`（前导 `/` `\` 都去、盘符名与反斜杠 `..` 两边都拒）；测「绝对路径」别用
  `f"{tmp_path}/…"`（Windows 上是盘符路径，另一回事）。
- **给 Windows 用户粘的命令**：`claude_cli.shell_text` 写 PowerShell 与 cmd 都读成同一个 argv 的形式（参数里不放 JSON、`--` 加引号、多条每条一行），
  执行一律 argv 列表不经 shell；`tests/winshell.py` 按两种终端拆命令，Windows 那一支在本机端到端重放。setup 与 `client config` 打印的命令
  都走它，别另写一个拼命令的函数（v0.50.2-dev 前 `client config` 的那条光写 `--`，PowerShell + npm 的 claude.ps1 一律坏）。带 JSON 的参数
  （VS Code `--add-mcp`）没有共同写法：cmd、PowerShell 各一条；目标是 `.cmd`（code.cmd）时 cmd 会再拆一遍，路径里有 `& | < > ^ %` 就不给命令。
  这类结论用真终端验（`tests/test_client_config_paste.py` 起 cmd / Windows PowerShell / pwsh），只用模型拆不够。
- **存活探针**：`os.kill(pid, 0)` 在 Windows 上是控制台 Ctrl+C，不是「只问在不在」——一律 `runtime.procs.pid_alive`（守卫：只有 procs.py 能调 os.kill）。
- **字体随平台变**：Windows 的 Segoe UI Symbol 真有黑白 emoji；断言「画得出」（按字形表核，`renderers._drawable_codes`），别断言某个字一定被换掉。
  「画得出」≠「拿得回」：reportlab 的 ToUnicode 把基本平面以外的码位写成 5 位十六进制，`renderers._patch_to_unicode_cmap` 改成代理对（v0.50.2-dev）；
  验 PDF 文字时连 ToUnicode 一起核（`tests/test_pdf_glyph_fallback.py`），只看显示会漏。
- **lane 的环境 ≠ CI 的环境**（v0.50.1 发版矩阵三 lane 同红）：lane 的 pytest 设着 `HOROSA_RUNTIME_START_TIMEOUT_SECONDS` 等行为开关，断言「没有 warnings」
  的用例要先清 `HOROSA_*`；时间上限按要拦的回归定（脱敏旧实现 43.7 s → 线 10 s），给 ARM 仿真 lane 留余量。lane 的用例取自 main HEAD，修用例不必重打 tag。
- **改 horosa-core-js/package.json 同一提交重生锁文件**（`npm install --package-lock-only`；v0.50.0 tag 因此作废，`test_lockfile_root_mirrors_package_json` 守）。
- **夹具是 macOS 布局、判定按宿主平台（v0.52.0-dev，PR #30 Linux + Windows 同红）**：`create_runtime_archive` 造 `runtime/mac/…`，而
  `_payload_is_complete` / `_required_paths` 按宿主取 `runtime/linux/…` / `runtime/windows/…`——凡断言「载荷完整」才会发生的行为（升级标记、
  崩溃后恢复），本机绿、CI 两个平台都红。用例里按宿主补齐（`tests/test_runtime_manager.py::_complete_for_this_host`），并加 `host=linux` 档
  （`monkeypatch` `platform.system` → "Linux"），让 macOS 本机就能看见这一类。

### 9.5.3 审计后半程的四条（v0.51.0-dev）

- **一个模块里顶层函数 / 类不许重名**：后定义的静默顶掉前一个（`_cn_number` 两份 → 「二十三点」KeyError）；ruff F811 抓不到，
  守卫 `tests/test_no_shadowed_definitions.py`。
- **会写进程状态的入口（os.environ / 模块级缺省）在测试里要经 monkeypatch 登记**：serve 的自动令牌写 `HOROSA_MCP_TOKEN`，
  不登记就漏到按字母序在后面的用例（conftest `_mcp_token_never_leaks_between_tests`）。
- **service 层设置确认闸**（`service/api/gate.py`）：`run_tool / dispatch / hecan / report_from_tool` 缺省 enforce；入口已过闸、内部嵌套、脚本一律写
  `gate="checked"`（AST 守卫 `test_every_internal_and_surface_call_says_which_gate`）。测试套件缺省 checked，专测闸门标 `@pytest.mark.service_gate`。
- **改输出缺省形态时，测「下一层」的老用例显式放开上一层**（full 视图超模型预算回目录，线上预算层的用例放开 `mcp.result_budget`），别为了让它们绿去改新形态。
- **起卦一律真随机（v0.53.0-dev，跟上游 v3.15.0）**：随机起法只取系统随机源（`true_random.py`；本机 JS 走 vendored trueRandom.js），上游缺省随机的这里也缺省随机，确定性档（时间 / 生辰 / 手动种子 / 报数 / 给定爻）保留可选。每个起卦技法都回传 `data.cast = {method, random, source, replay}`，`replay` 原样传回即逐字重开、不依赖记忆库；记录长度、骰子池、五兆重开配方都读上游源对拍（`tests/test_true_random_casting.py`）。上游发布说明已写定的口径直接照做，不当待定项抛给用户。**同一结果里只许有一次随机（v0.53.1）**：一个技法若要调引擎两遍（如六爻补卦辞），第二遍必须钉第一遍的随机结果（六爻传 `lines`、去掉 `castMethod`），否则快照正文和 `data.cast.replay` 会是两卦；随机起卦的用例要比快照正文本身，只比结构化字段会因错误的原因通过。断言具体内容（某段文字、某张牌）的用例一律走确定性档并断言 `cast_method`，真随机只留给「每次不同 / replay 可重开」这类断言（v0.53.2-dev：塔罗计时用例抽到愚者即红，约 1/22，发版矩阵 macOS lane 实红）。
- **技法登记普查**：`scripts/technique_census.py <技法名>` 列它在哪些表里；`contracts/technique_census.json` 由 `--write` 录，改了表成员要重录（`tests/test_technique_census.py`）。普查把模块全局里「技法名 ≥3 且过半」的容器都当表，所以模块 / 类体的推导式里不许写 `:=`（它会泄漏成全局，值随 frozenset 遍历顺序变——v0.52.0 发版矩阵只在 Windows ARM 红，`tests/test_no_leaked_walrus.py`）；只有一条 lane 的普查红，先查遍历顺序，别重录。

### 9.6 发布 · 分发（release / distribution）

- **发布件 = darwin seed + 派生的 win32-x64 + JS 引擎资产（≥ 0.50.0）+ wheel + `.mcpb` + SBOM + 清单 + SHA256SUMS + PyPI（2026-12-02 自 0.53.1 开通，Trusted Publishing）。** `publish-pypi.yml`
  由 release-runtime 的 publish job 翻公开后显式 dispatch（`--ref <tag>`；用 `GITHUB_TOKEN` 翻公开产生的 published 事件不触发下游），补发同样 `gh workflow run publish-pypi.yml --ref <tag>`；`verify_wheel_contents.py` 锁 wheel 内容（知识包 / bench / 闸表 /
  Windows 启动模板 / 入口点 / 运行期契约 / skill 副本；core-js 不进 wheel，随 runtime 与它自己的资产走）；`server.json` 自 v0.54.0 起登记 mcpb + pypi（pypi 条目钉 `horosa-skill` / 当版 / `uvx serve --transport stdio`；注册表要求 PyPI 上已有那一版且 README 带 `mcp-name:` 标记，release-runtime 只异步 dispatch publish-pypi——Trusted Publisher 绑定 publish-pypi.yml 文件，不能当 reusable job 用 `needs` 排序——所以 publish-mcp-registry.yml 在发布前轮询 PyPI JSON 最多 10 分钟、超时即失败，`verify_server_json.registry_workflow_problems` 盯这一步；渲染时的 HEAD 只探 mcpb 的 url，pypi 的 identifier 是项目名不是 url——v0.54.0 首次两包登记就红在这里，离线用例的 `--no-head` 盖住了它），mcpb 的 `fileSha256` 必须来自真正上传的那次 `--draft` 构建（`release-completeness.yml` 对齐）。
- **官方 MCP Registry：名字按 GitHub 原样大小写、只在翻公开之后登记、只信发布页的 sha（v0.41.0）。** OIDC 授予
  `io.github.<repository_owner>/*`、前缀比较区分大小写 → `io.github.Horace-Maxwell/horosa-skill`；注册表的 `/v0/validate`
  （`mcp-publisher validate`）只查 schema 与语义，命名空间 / 包存在 / publisher-provided ≤ 4096 B / 资产 HEAD 都只在 publish 时执行——
  这些由 `verify_server_json.server_json_problems` 在本地复刻。`release-runtime.yml` 的 `mcp-registry` 作业挂在 `publish` 之后（草稿资产
  匿名 404），调用 `publish-mcp-registry.yml`：`render_registry_server_json.py` 用公开 `SHA256SUMS.txt` 渲染（tag 处的 server.json 带的是旧 sha）、
  复刻 HEAD 探测 → 已登记则跳过（版本不可变）→ 钉版本 + sha 的 publisher → OIDC 发布。已公开的版本补登记：手动 dispatch 同一工作流。
- **Agent Plugins v1 = 仓根 `plugin.json` + `mcp.json`（1.0.0；v0.41.0）。** schema 封闭：清单只许 10 个字段（skills / MCP 按目录约定发现，
  写进清单是规范外字段）；stdio 条目只许 `type`（必填）/ `command`（单个可执行名，不展开占位符）/ `args` / `env` / `cwd`；Cursor 不展开
  `${PLUGIN_ROOT}` → 一个占位符都不写，命令是 `uvx` + 钉当前版本的 wheel、精简面。VS Code / Copilot CLI / Codex / OpenHands 优先读它，
  OpenClaw / Claude Code 仍读 `.claude-plugin/`——两套并存不会重复注册。`verify_client_configs.check_agent_plugin` 锁；`bump_version` 同改两份。
- **PyPI 上传的就是发布页那份 wheel（v0.59.1-dev）。** `publish-pypi.yml` 从发布页取它，对过 `SHA256SUMS.txt`、验过带本版 `runtime_pins.json` 才上传，
  只许在发布 tag 上跑；sdist 照旧从 tag 打。0.53.1–0.59.0 是从 tag 另打的，没有钉值。工作流取 tag 上那份，改它从下一版起生效。
- **发布的 wheel 是 assemble 重建的那份（v0.52.0-dev）。** `publish_release.sh --draft` 先传的 wheel 不带 `runtime_pins.json`；release-runtime.yml
  assemble 生成双平台清单后在 tag worktree 里写 pins、`uv build --wheel`、断言文件名 = `horosa_skill-<ver>-py3-none-any.whl` 并 `--pinned-wheel` 验，
  在 `sha256sum` 之前放进 `dist/runtime`，与清单一起覆盖草稿资产（SHA256SUMS 因此算的是带 pins 的那份）。`test_release_pipeline_shape.py` 锁这段形状。
- **零安装 = wheel 资产 + 镜像前缀 + 钉版本锁。** 每个 Release 附 `horosa_skill-<ver>-py3-none-any.whl`（发布脚本
  [6/9] `uv build --wheel`；`release-completeness.yml` 对 ≥ 0.38.0 断言在场并真跑 `uvx --from <URL> horosa-skill --version`）；
  `HOROSA_RUNTIME_MIRROR` 由 `runtime/mirrors.py` 统一改写清单/归档/wheel 三种 URL；`client config --launcher uvx-wheel`
  是免 git、免 PyPI 的推荐零安装启动器（`uvx-git` 需要 git + github.com 直连）。文档/`server.json`/examples 里
  钉版本的 `@v<x>#` / `/v<x>/…whl` / `/v<x>/…mcpb` 由 `verify_docs_sync.check_pinned_install_commands` 锁死；
  受限网络的三条路成文于 `docs/INSTALL_RESTRICTED_NETWORK.md`（v0.38.0 B3）。

## 10. 上游镜像注记（upstream 星阙 — skill 必须镜像的行为）

**skill 自有：出生时刻未知模式（v0.52.0-dev，审计输入一路待决项 1 第二档；上游没有对应功能）**：本命类角色的 `time` 是明确的「不详 / 未知 / unknown」
（`TIME_UNKNOWN_WORDS`）时——八字（`bazi_birth` 等）、西洋本命五盘（chart / chart13 / hellen_chart / draconic / harmonic）、germany 按当地 12:00 算，
`service/birth_time.py::apply` 在导出契约挂上之前过滤快照再重解析：八字去时柱 / 命宫 / 身宫 / 小运 / 五行力量 / 格局·用神 / 盲派结构、起运注「约数」；
西洋只留起盘信息 / 星与虚点 / 相位 / 行星 / 月宿 / 12分度 / 主宰星链 / 埃及历，**整块**删四轴与阿拉伯点（◆ 小节、`主体：` 块、带宫位标记的点名小标题，
只删标题会让下面的行挂到上一块下），去 `(10th; 1R)` 宫位标记，落宫 / 入垣宫 / 地平坐标 / 分值列抹成 —，日夜三分注「须白天 / 夜间出生」。
头段上游每多一行都要重看（v3.18.0 的「四轴：」漏出过正午硬算的上升；`test_no_angle_survives_in_the_real_text` 逐行扫真盘面，v0.58.1-dev）；略去的段保留段名 + 一行说明（否则导出契约补「本次计算未返回」占位，像引擎没给）。结果挂 `data.birth_time`（技法卡同挂）+ 中英告警。其余本命技法抛
`tool.time_unknown`（`refusal_text` 按族说还能用什么，`must_ask_user`）；**缺 time 仍是缺**，照旧要问。离线样例过滤看不出漏网——改过滤器必须对
vendored 实例实跑 chart / germany 读一遍正文（2026-11-20 第一次实跑查出六类漏网）。

**有意偏离上游缺省：推运目标时刻的时区（v0.51.0-dev，审计 F03）**：上游缺省 `dirZone = 本命时区`；skill 在没给 `dirZone`、给了带钟点的目标时刻时，
按目标地点（`dirLat` / `dirLon`，否则出生地）**在目标日期**的偏移取（`service/api/tools._default_target_zone`，与地名补时区同一个 `dstAwareZoneAt` +
IANA 按钟点换算），偏移与出生时不同才进 warnings；dispatch 的目标取自 `context` 时 `dirZone` = context 的时区（`dispatch_plan._target_for`）。
原因：夏令时出生（中国 1986–1991 夏季、欧美每年一半）的人在标准时间的目标钟点上差一小时，按目标时刻起的盘是另一张。显式 `dirZone` 逐字节不变；
换算不了（无坐标 / 旧 runtime / 无 JS 引擎）就不补、照旧按本命时区。守卫 `tests/test_fix314_target_zone.py`。

**有意偏离上游缺省：黄道星释的停层（v0.51.0-dev，审计待决项 4）**：上游缺省四层全算；skill 在没给 `stopLevelIdx` 时取 `aiMode` 要的层
（l1_all→1 / l2_in_l1→1 / l3_in_l2→2 / l4_in_l3→3，`service/enrich._ZR_STOP_LEVEL`；l1_all 也到 L2 是因为 [当前时点]「当前所处：L1 … / L2 …」
读 L2，停在 0 那半句就没了），显式值比要的层浅 → `tool.predictive_invalid_option`。原因：缺省信封 1 MB、正文只读到 L2，L3 / L4 的
八十多万字节没有读者只进存档；钻取本来就是一次新调用。live 各 aiMode（含带当前目标时刻的盘）的正文与 stopLevelIdx=3 逐字相同。
守卫 `tests/test_fix314_zr_stop_level.py`。

**有意偏离上游取法：地名的夏令时切换日（v0.51.0-dev，审计 F14）**：星阙选点按当日正午取偏移；钟点与正午偏移不同时 skill 以前一律拒、让用户在两个偏移里选
（其中一个是错的）。现在钟点只对应一个偏移（1986-05-04 01:30 上海只能是 +08:00）→ 用钟点的偏移并在 caveat 里说明与正午取法不同；钟点真落在缺口 / 重叠里才问
（`service/api/place._switch_day_is_ambiguous`，与 IANA 名路径同一个 `_wall_time_ambiguity`）。守卫 `tests/test_fix314_inputs_f.py`。

**有意偏离上游文本：七政神数「当前大限」与演禽「贵格 / 贱格 / 福禄上格 / 贫贱下命」的排版（v0.51.0-dev，审计 O-14）**：两门后端把 dict /
dict 列表直接交给 `horosa_engine_common.row()`，正文印成「palace_index：2；branch：2；branch_name：寅…」「name：蛟吞日月；ganzhi：壬午、name：…」。
skill 按响应里的结构化值（`qizheng.dasha.current`、`literature.gui/jian/fulu/pinjian`）重排这几行（`service/runners/shenshu._undict_shenshu_rows`），
值一字不改；响应里没有结构化值就原样不动。上游修了以后这层自然失效（行里不再有键名，结构化值照样能排）。守卫 `tests/test_fix314_no_raw_keys_in_text.py`（含 live）。

**奇门节气种子要补日柱（v0.47.0，上游 preciseCalcBridge.fillJieqiDayGanzhiFromLocal）**：chart 服务的 Python `/jieqi/year` 从不带日柱
（Java 版不加 `seedOnly` 才带）。`tools/qimen.js` 当年只抄了 `fetchPreciseJieqiSeed` 没抄补日柱，种子 `dayGanzhi` 全空 → 本地路由
（飞盘 / 混合 / 日家 / 金函 / 刻家，置闰 / 无闰 / 茅山）回落 甲子 / 旧锚，局数大面积错，测试喂的是自带日柱的假种子所以一直绿。
日柱按交节当天的日期取（v3.13.1：按节气名查本地表会把冬至取成上年 12 月那个）。验证用 live 种子 fixture（`tests/test_sync3131_bu.py`）。
**节的含义变了，Python 兜底也要删**：七政 [相位] v3.13.1 改为七政相位（會衝刑合半合、同口径日速判入离），旧 Python 兜底读后端通用占星
`chart.aspects`——JS 一失败就静默印出上游已判错的口径；改为「无」。**口径行有两张表同产一句时**（`_CLS_CALIBRE_HEAD_DEFAULTS` 与
`classical_backend_overrides` 尾巴），删一张表里的键输出不变，只有逐键对上游源才抓得住（`tests/test_sync3131_western.py`）。

**晚子时双开关（upstream v2.2.1+）**：`after23NewDay` 与 `lateZiHourUseNextDay` 两个**独立** flag 只在
`hour == 23` 生效；完整规格、自检矩阵（`2026-05-27 23:30:00` 四象限）与向用户问法的**属主 =
[`skills/horosa-agent/references/late-zi.md`](./skills/horosa-agent/references/late-zi.md)**。维护者要点：

- **状态（as of v0.23.0）**：晚子时双开关（`after23NewDay` 日柱 / `lateZiHourUseNextDay` 时干）**已全链
  穿透**——神数 14 路（`ShenShuInput`）、`bazi_*` / `ziwei_birth` / `liureng_*` / `jinkou` / `qimen` /
  `taiyi` / `sanshiunited` / `jieqi_year` / `nongli_time`（schema 字段 + service 层白名单转发），以及
  v0.23.0 补线的 **`canping` / `heluo`**（`CanPingInput`/`HeLuoInput` schema + `tools/{canping,heluo}.js`
  的 `baziParams` 透传给 `buildLocalBaziResult`）。验证：`references/late-zi.md` 四象限矩阵
  （`2026-05-27 23:30:00` × 两开关），heluo 两开关皆可见（日 辛丑↔壬寅、时干 戊子↔庚子）、canping 只用
  时支故 `lateZiHourUseNextDay` 对其为 no-op（仍 verbatim 转发）；回归 `test_canping_heluo_late_zi_switches_thread`。
- **法则**：所有起中式四柱的 chart-flow payload（`bazi_*`、`ziwei_*`、`liureng_*`、`qimen`、`taiyi`、
  `jinkou`、`sanshiunited`、`canping`、`heluo`、`nongli_time`、`jieqi_year`、Bazi-aware `chart`）两 flag
  一律 **verbatim 转发**到引擎；导出快照带 `排盘规则: 日柱开关【…】+ 时柱开关【…】` 行，tool formatter
  必须保留、报告/AI 解读必须引用回去（strip 掉 = 用户换过开关时静默错解）。
- **缺省（v0.40.0 起）**：日界开关缺省**不发送**（schema 缺省 `None`，不再 `False`——Java 把 JSON `false` 读成 0，曾在
  每次调用里盖掉星阙缺省 1）；走本地引擎的路径（八字 lunar 本地、紫微 ZiweiCalc）显式传 1/1；金口诀两开关都转发 ken；
  `jieqi_year` 的 after23NewDay 上游 Java 写死不读。矩阵 (1,0) 行 = 壬寅 **戊子**（两开关完全独立，上游 dayBoundary.js:47-57）。
- 真后端返回的四柱与矩阵不符 = runtime pre-v2.2.1（让用户重装 runtime），**不许**在 skill 侧打补丁掩盖。
- 上游根因参考（替用户排障星阙侧数值时省几小时）：① Java `ChartController.getParams()` 是**白名单**，
  没 `params.put(...)` 的字段静默丢、默认接管——上游加 chart-flow 字段要审计所有 `getParams()` 型
  controller；② `mvn package` ≠ 活进程更新（`lsof -ti :9999` + `ps -p <PID> -o lstart=` 核进程启动时间
  晚于 jar mtime）；③ `lunar-javascript` 硬编码 `timeGanIndex`，`setSect()` 只移日柱不移时柱——
  `lateZiHourUseNextDay=0` 要前端用 `getDayGanIndexExact2()` 自算时干；④ 三重缓存
  （JVM 内存 + Redis + `.horosa-cache/paramhash/`）——新键自动 miss 但类型变更可能命中旧条目，排障时清
  `redis-cli KEYS "*chart*"` + `.horosa-cache/`；⑤ 前端 `chartMem`（`services/astro.js`）按
  `JSON.stringify(values)` 键控，`requestOptions.cache = false` 强刷；⑥ AI 快照必须带规则行（见上）。
  权威上游源：`Horosa-Web/astrostudyui/src/utils/dayBoundary.js` 及其 `__tests__`（Horosa-Public；本节漂移时以上游为准
  同步过来，不从本仓改上游）。

**西占新功能四同步**（上游加占星功能时必查）：新增占星功能默认只渲染成 tab，**不会**自动接入
AI导出 / AI分析 / 命盘事盘储存——漏接 = 用户眼里「不全面/不稳定」。判读类 → 写 `astroAiSnapshot.js`
section builder + `aiExport.js` 段名 + 升 `AI_EXPORT_SETTINGS_VERSION`；预测类 → 写
`buildXxxSnapshotText` + 在 `aiAnalysisContext.regenerateChartTechniqueSnapshot` 加 case；希腊点/阿拉伯点
只要进 `AstroConst.LOTS` 即自动进导出（`buildLotsSection`）；新 chart-calc 参数四点存/取
（`models/user.js` fields + 存档复制、`utils/localcharts.js buildLocalChartRecord`、`models/astro.js`
重建 fields），**铁律：勿连带改坏 pdMethod/主限法**；事盘 module 注册 `utils/localcases.js
CASE_TYPE_OPTIONS`（`state.extra` 已通用存取）；**陷阱：predictHook 只管 UI 实时刷新，AI 分析不遍历
hook、走专用 builder**。全链路以 Horosa-Public 的 `utils/aiExport.js`（预设表）与各 `build*SnapshotText` 为准。

**法奇门叠加层**（qimen 快照 +8 段）：纯前端 JS（`DunJiaFaCalc` / `DunJiaFaDoc`）consume kinqimen 的
`pan` 叠加 `[六害总览][化解方案][八门化气大阵][用神分论][财富七要][事业七要][恋爱姻缘][孤辰寡宿]`——
这是 JS 格式化层、非后端缺失；`pan.source == "kinqimen"` 守恒不变。上游「AI导出 / 导出设置段表 /
AI分析挂载 / 命盘事盘储存」四处走同一 builder + 同一段表——**新增段必同步 builder + 段表两处**。
八神显示已归一 `勾→虎 / 雀→玄`（`DunJiaCalc.buildCells`，盘面/hover/八宫/化解/快照一致）；六害化解口径
以荀爽视频 docx 为准。`[八门化气大阵]` 可含 `faRelatedPeople` 逐人「生年干·姓名」行（**折叠进现有段，
段表不动**）：skill 侧 Python 把 `{name, birth}` 经 `/nongli/time` 的 `yearJieqi`（立春界，1991-02-03 →
庚）归一为年干，JS 保持上游 verbatim 只 stamp `pan.faRelatedPeople`（显式数组为准，缺省不出行；不引
`lunar-javascript` 的 `birthToYearGan`，走自家 nongli 后端同口径）。re-vendor 星阙 JS 时会带入
`DunJiaFaCalc.js` + `DunJiaFaDoc.js` 并改 `DunJiaCalc.js` / `QimenXiangDoc.js` / `aiExport.js` 等
（guarded 增量，占星零回归）。

（上游 AI-analysis **SSE Issue #8** 只影响星阙桌面端 chat 流、不影响 skill 计算路径——原文与处置见
[`docs/LESSONS.md`](./docs/LESSONS.md)。）

- **坐标文字串（v0.48.0）。** 十进制 → `31n13` 与上游 `AstroHelper.convertLatToStr` / `convertLonToStr` 逐值相同（秒 `Math.round`、分向下取整、逐级进位），
  地名路径与通用十进制路径共用 `_format_compact_coordinate` 一个函数；金样 `tests/fixtures/coordinate_text_upstream.json` 由上游源在 node 里跑出。
  上游桌面选点用 GCJ-02 点写文本、AI 地名解析用 WGS84（差 1′），skill 跟 AI 路径；差异待报上游（skill 不偏离）。
- **IANA 时区换算带上游的规则覆盖表（v0.48.0）。** `input_normalization._TZ_RULE_OVERRIDES` 逐条锚定 vendored `timezone.js` 的 `TZ_RULE_OVERRIDES`。
- **地名「何时可以不问用户」是 skill 的规则，不镜像上游（v0.50.0，有意偏离）。** 上游 `resolvePlaceOffline` 原样跑、字段原样回（parity 金标照旧），
  但它的 high 会经拼音首字母（NYC → 银川）与地区半截提示（St. Petersburg → 佛州）给错城市。`src/tools/placeResolve.js` 另出 `verdict`：
  条目本名 / 英文名 / 全拼 / 行政区词干 / `placeData/aliases.json` 别名等于规范化查询才 resolved，可带库能核对的国家 / 行政区上级限定词；
  同名多地照问——唯一的例外（v0.51.0-dev，待决项 5）：无限定词、候选里恰好一个精选城市（上游 cities.json）、不是经别名到达、对手里没有同在中国的地方
  （Suzhou / Fuzhou 同音照问）→ 取它，`matched_by: prominence` + caveat `prominence_default` 每次披露；只在用户写的分隔符上拆，跨逗号不粘连。别名只指向库里唯一一条（坐标从条目取，表里无坐标）；
  `placeData/regions.json` 由 `scripts/gen_place_regions.mjs` 从 CLDR 生成，勿手改。改规则先跑 `tests/test_place_acceptance.py`（语料 + 全库性质）。
  re-vendor 后上游若修了首字母 / 头尾回退，规则照旧成立；城市库换版要重审语料里的歧义行。上游缺陷清单待报上游，skill 不改 vendored 原件。

- **入参的时间 / 时区口径（v0.51.0-dev，有意偏离，审计输入一路）。** ① 标准时以前（tzdb 给 LMT）改按出生地经度的地方平时（北京 1900 → +07:46，
  上游沿用参考城市上海的 +08:05），中国大陆 1949-10-01 前只给五时区制 caveat、不自动套（`service/api/place.py::local_mean_time_override`）；
  ② 显式数字偏移与地名当日偏移正好差一个夏令时 → `tool.zone_conflict` 问一次（`zone_confirmed: true` 重试照用；坐标 + 偏移不做，会拦掉程序化调用）；
  ③ 中式命理（八字 / 紫微 / 河洛 / 参评 / 一掌经 / 神数正传与命盘类神数）收「辰时」：时辰中点 + 直接时间（timeAlg=1，显式 timeAlg 照用），子时不分早晚照问（`service/api/tools.py::SHICHEN_PRECISION_TOOLS`）；
  ④ 真太阳时挪了时辰 / 日子时另起一次直接时间并写明两种读法（只加说明，原结果不变）。上游没有这几条；re-vendor 时核对上游是否已改口径。

- **`[古典格局]` 只挂上游会挂的盘（v0.50.0-dev）。** `engine.registry.CLASSICAL_ANALYSIS_TOOLS` 镜像钉版 `pipeline.js` 的 `CLASSICAL_SKIP_KEYS` /
  `CLASSICAL_SKIP_DERIVED`（`test_analysis_tool_set_mirrors_the_upstream_skip_list` 对钉版逐项比）：十三分 / 十二分 / 希腊分 / 调波 / 龙盘不挂（本命分析冒充派生盘结论），
  `[埃及历]` 吃本盘、全族照挂（`ASTRO_CHART_FAMILY_TOOLS`）。分析请求带这张盘的非缺省古典口径（上游 `{...chartObj.params}`）。重置盘按钉版照本命出生地分析；
  上游 HEAD `dacdc905` 已改为按重置后地点、随重置盘快照进正文——re-vendor 时跟进并改测试。口径行（`build_classical_calibre_line`）只写有名字的档，
  float 容许度不卡档（有意偏离：headless 可给表外值且后端照算）。

## 11. 第三方引擎与 MIT 义务（ken）

ken 引擎开源、**MIT-licensed**，作者 **kentang2017**：
[`kinqimen`](https://github.com/kentang2017/kinqimen) · [`kintaiyi`](https://github.com/kentang2017/kintaiyi)
· [`kinjinkou`](https://github.com/kentang2017/kinjinkou)。MIT 要求版权+许可文本随每次分发：

- **永不 strip** runtime payload 里的 `Horosa-Web/vendor/{kinqimen,kintaiyi,kinjinkou}/LICENSE`
  （`verify_runtime_release.py` 要求引擎目录在位，LICENSE 随目录走）。
- 致谢在 `README.md` / `README_EN.md`「致谢 / Acknowledgements」+ GitHub release notes；bump / 重 vendor
  引擎时保持 credit 准确。

## 12. 经验台账

逐版本教训**原文**（台账正文最新在上，v0.40.0 起；索引表在文件顶部）：
[`docs/LESSONS.md`](./docs/LESSONS.md)。新教训按 §2 协议：台账落原文 + 蒸馏进本文对应章节。
