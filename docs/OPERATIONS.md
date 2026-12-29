# Operations

> 读者：运维 / 用户支持。何时读：install / doctor / serve / run 运维操作时。

## 目标

这份文档面向维护者，描述 Horosa Skill 的安装、运行、发布、校验和排障路径。

## 本地运行

1. 进入 [`horosa-skill`](../horosa-skill)
2. 运行 `uv sync --dev`
3. 运行 `uv run horosa-skill install`
4. 运行 `uv run horosa-skill doctor`
5. 运行 `uv run horosa-skill serve`

## 本机门禁（push 前）

本机只认一条镜像 CI 的命令；「顺手跑几把守卫」不算数（v0.39.0 前夜 28 处单语 raise 就是这么漏到 CI 的）：

```bash
cd horosa-skill
uv run python scripts/run_ci_gates.py        # 解析 ci.yml test job 的 26 个 `uv run …` 步骤，按 CI 形状（空 runtime 根 + 两个不可达 *_SERVER_ROOT + 钉住的公开上游）本机跑一遍
(cd horosa-core-js && npm test)              # loadcheck（全量 import）+ selfcheck（值级金标）+ handcopy（手抄表审计）
```

它只镜像 test 作业里的 `uv run …` 步骤（每个 `verify_*.py` 都在内，`tests/test_guard_wiring.py` 锁）；不在镜像里的是装依赖、上面单列的两步 npm，
以及两步「runner 专用」的零安装检查（push 后看 CI）。🔴 **别 `for g in scripts/verify_*.py` 裸跑**：
`verify_runtime_live.py` 是会下载 730 MB runtime 并起服务的真机 lane，`verify_matrix_digests.py` 需要 publish job 的输入。

## 发布前检查（preflight）

**打 tag 之前必须先跑这一条**（AGENTS §7 强制；它把跨树校验一并跑完，成功会重写 `contracts/upstream_provenance.json`，
那个 diff 就是「跨树核对真发生过」的 git 证据）：

```bash
HOROSA_SOURCE_ROOT=<Horosa-Public checkout> uv run python scripts/preflight_release.py
```

它按顺序断言：git 身份 + `origin/main` 无滞留 → HEAD 的 ci.yml 结论为 success → `verify_upstream_sync --require-upstream --write-state`
→ `verify_export_section_baseline --source upstream` → `verify_vendor_runtime_sources` → `verify_export_contract_mirror` → `verify_technique_provenance` →
`verify_docs_sync`（含四把文档制度守卫）→ `verify_builder_parity` → `verify_runtime_scripts`（启动器补丁在当前上游树上仍打得上）→
`verify_no_stray_runtime_dirs` → 最后才查**上游 pin 在上游公开远端上**（v0.40.1 起放到最后：`--write-state` 可能刚改写了 pin，要验的是最终
会被提交的那一个；先 `git -C <Horosa-Public> fetch origin`）。任一红 = 不打 tag。

## 上游版本升级（re-vendor）Runbook

上游星阙出新版时按此顺序，缺一步就会出现「同步了却没同步」（LESSONS v0.40.0 两大条的七个形态）：

```bash
export HOROSA_SOURCE_ROOT=/path/to/Horosa-Public                # 只读；唯一参照源
# 选哪棵树：本地上游 HEAD == 公开远端（git ls-remote 核）→ 同步与 --scan 用本地；本地多未推送提交 → 先等上游推送，不钉未公开的提交。
# 公开克隆只给门禁用：不能 --depth（bazi_pithy 的 generated_at 取文件历史，生成脚本拒绝浅克隆），且没有 gitignore 的 dist-file 与 node_modules。
git -C "$HOROSA_SOURCE_ROOT" status --porcelain                # 只允许非 vendored 路径的 WIP；vendored 子树必须干净
PIN=$(python3 -c 'import json;print(json.load(open("horosa-skill/contracts/upstream_provenance.json"))["upstream_git_sha"])')
git -C "$HOROSA_SOURCE_ROOT" branch --contains "$PIN"          # 为空 = 上游改写了历史：逐文件核旧内容是否保留，别信 diff 的文件数
bash horosa-skill/scripts/sync_vendored_runtime_sources.sh      # 重灌 vendor/runtime-source（引擎 / jar / dist-file / 启动脚本）；末尾的 upstream-sync 红是预期
cd horosa-skill; SRC="$HOROSA_SOURCE_ROOT/Horosa-Web/astrostudyui/src"
uv run python scripts/revendor_core_js.py "$SRC" --from-manifest --check    # 工单：verbatim 会自动重渲染；curated / bespoke 要人工复核
uv run python scripts/revendor_core_js.py "$SRC" --from-manifest            # 新上游 import 解析不到 → 在 vendor_manifest.json 加条目或 import_redirect，再跑
#   bespoke / curated：对上游 diff 逐 hunk 落改动，然后 --restamp <vendor/rel.js>；只有确认 diff 与 skill 无关时才直接 restamp
(cd horosa-core-js && npm test)
(cd horosa-core-js && npm ci && node app-charts/build.mjs --source-root "$HOROSA_SOURCE_ROOT" --check)   # 报告盘图 bundle + 罕见字 / PDF 缺字表
#   过期 → 去掉 --check 重打；新旧包把 tests/fixtures/app_charts_live.json.gz 的图逐张渲染比对，变了的目检（上游画法改动才放行）
uv run python scripts/sync_tarot_art.py                                         # 随包塔罗牌面跟 pin（包与牌面的提交 == provenance pin，test_app_charts 守）
uv run python scripts/verify_export_contract_mirror.py            # aiExport 版本变了：推进 MIRRORED_UPSTREAM_AIEXPORT_VERSION、回填新段
uv run python scripts/verify_export_section_baseline.py --source upstream --require-upstream
uv run python scripts/gen_knowledge_packs.py && uv run python scripts/gen_bazi_pithy_pack.py   # 手册包：要 Node + horosa-core-js 的
#   devDependencies（npm ci）——它把上游手册模块打包运行（scripts/harvest_help_books.mjs），逐章与上游自己的纯文本对账；FAIL 就照报错
#   处理（新手册 → HELPDOC_DOMAINS，新标签 → 教收割器怎么排），别手改包。跑完 `--check` 应为 up to date；知识库计数变了同步 README×2 / SKILL / AGENTS
node scripts/build_hover_knowledge_bundle.mjs && uv run python scripts/build_knowledge_index.py
uv run python scripts/gen_mcp_app_notes.py --source-root "$HOROSA_SOURCE_ROOT"      # 交互盘面卡片的释义表（要 horosa-core-js 的 devDependencies；排在悬浮知识之后，它读那份）
uv run python scripts/gen_zeri_condition_meanings.py                              # 择日条件说明与参数表：取自上游条件注册表 / 各家工作台
uv run python scripts/gen_meihua_pack.py                                          # 梅花参考表：取自 vendored gua/meihua/data（出处写 provenance 的 pin，--write-state 之后再跑一次）
uv run python scripts/verify_runtime_scripts.py && uv run python scripts/verify_runtime_scripts.py --self-test   # 上游启动脚本变了，macOS 补丁的锚点可能失效
uv run python scripts/gen_technique_provenance.py && uv run python scripts/gen_technique_provenance.py --check
uv run python scripts/audit_upstream_ports.py --scan --from "$PIN" --to <新上游 sha>   # 手抄移植审计：每个 UNREVIEWED 逐条核对，
#   结论写进 contracts/upstream_port_audit.json（no_port / port_unchanged / ported / reviewed），再把 from/to 改成本次区间
#   结论按区间：换区间时 reviewed 随之换；0 hit 先对上一区间跑同一条命令做对照
uv run python scripts/verify_upstream_sync.py --require-upstream --write-state   # 全绿才写 provenance
uv run python scripts/run_ci_gates.py                                            # 再做下面的 live 验证
```

上游新增的**用户可见口径**（新设置 / 新段 / 缺省变化）逐条进 schema / guidance / 技法卡 / CHANGELOG（v3.11.2 的 `southMonth` 是样板）。

### 直接跑上游的代码，逐段对照（v3.18.0 起；re-vendor 之后、发版之前必做）

读 diff 看不出「缺省变了」「参数名对不上被静默吞掉」「拼正文的函数藏在页面组件里」。上游的页面代码能在 node 里无头跑，所以直接比两边的正文：

```bash
bash horosa-skill/scripts/start_vendored_instance.sh --with-java
cd horosa-skill; export HOROSA_SOURCE_ROOT=<装了 astrostudyui/node_modules 的上游检出>   # 没装 → 这些用例 skip，等于没比
export HOROSA_CHART_SERVER_ROOT=http://127.0.0.1:8877 HOROSA_SERVER_ROOT=http://127.0.0.1:9977
uv run pytest -q tests/test_upstream_mount_parity.py      # 每个技法的正文 vs 星阙「AI 挂载」：两个样本、随机起课写死同一课、文本 / 日期类设置各拨一次
uv run pytest -q tests/test_upstream_page_parity.py       # 不走挂载的：世俗盘、合盘、骰子、占星地图、择日十家、天象、万年历、日子馆、风水、玄史、行年
uv run pytest -q tests/test_upstream_options_are_told.py  # 上游每个设置项都在指引或入参说明里提到过
uv run python tests/app_mount.py --every --out /tmp/sweep.json    # 每个设置项的每个值各拨一次（约千项、二十来分钟，不进日常门禁）
```

- 对不上时先分清是哪边：页面与挂载不同 → 跟页面；上游自己的 bug → 写进 `notes-local/upstream-reports`，skill 不偏离、也不模仿崩溃；
  其余一律是 skill 漏跟。容许的差别只写在 `app_mount.py` 的 `EXTRA` / `MISSING` / `ONLY_IN_JAVA` / `NOT_COMPARED` 与各测试文件里，**每条带理由**。
- 上游的 AI 助手工具（`utils/aiTools/tools/*.js`）是现成的无头入口，页面有的计算多半能从那里直接跑出来：新接一门先去那里找。
- 样值要能改动正文：`moved` / 「样值没改动星阙正文，这条等于没比」的断言就是防这个。

## Live 验证 Runbook（发布前必做）

**永远打本仓的 vendored 实例，不打默认端口 `:8899` / `:9999`**（那可能是维护者开着的星阙桌面端，且来源不可考）：

```bash
bash horosa-skill/scripts/start_vendored_instance.sh --with-java     # chart @ 8877 + java @ 9977；就绪判据 kentang prewarm … failed=0
cd horosa-skill
export HOROSA_CHART_SERVER_ROOT=http://127.0.0.1:8877 HOROSA_SERVER_ROOT=http://127.0.0.1:9977
# HOROSA_RUNTIME_ROOT 必须是空目录：已装的旧载荷会顶替 JS 引擎与「契约够不够新」判定
HOROSA_RUNTIME_ROOT=$(mktemp -d) HOROSA_SKILL_DATA_DIR=$(mktemp -d) uv run pytest -q -rs -p no:cacheprovider      # 0 failed；skip 只许环境类理由
HOROSA_RUNTIME_ROOT=$(mktemp -d) HOROSA_SKILL_DATA_DIR=$(mktemp -d) uv run python scripts/section_harness.py      # N tools run; clean=N（含依据卡算源 = 声明）
uv run python scripts/surface_audit.py                                # 每个技法走 MCP 全量面 / 精简面 / CLI / HTTP + 门面·资源·提示：failed=0
bash horosa-skill/scripts/stop_vendored_instance.sh                  # 只按 pidfile 停 8877/9977；绝不 pkill -f
```

ken 技法（奇门 / 太乙 / 金口 / 三式合一）由 chart 服务上的 ken 后端算（`/qimen/pan` `/taiyi/pan` `/jinkou/pan`），`horosa-core-js`
只重排成 aiExport 段——它们的验收就在上面这套 live 里（每技法段齐、`missing_selected_sections == []`、`unknown_detected_sections == []`）。
`section_harness.py` 直调 service，看不见只存在于表面层的东西（澄清闸、MCP 参数处理、`horosa_tool_run`、CLI 退出码与 `--input/--output`、
HTTP 鉴权、门面 / 资源 / 提示）——那是 `surface_audit.py` 的活；它用的载荷就是 `tool list` / guidance 发给 agent 的 `example_payload`，
所以示例本身也在这里被 live 验证。

## Runtime Release Runbook（托管流水线）

Runtime release 采用「轻仓库 + 重 release 资产」模式；v0.38.0 起全部在托管流水线上完成，维护机只做 darwin 种子。

```bash
# 0. 前提：main 已推送且 ci.yml 绿；上游 pin 已在上游公开远端；版本已 bump（python scripts/bump_version.py X.Y.Z → uv lock → run_ci_gates）
#    同步过上游（或 live 用例成批增加）的版本：本机 vendored 实例 live 全套带 --junitxml 跑一次（不设 HOROSA_SOURCE_ROOT，同 lane），再
#    uv run python scripts/estimate_lane_budget.py <junit.xml>   # 三条 lane 的 pytest 估算 vs 预算 / job 超时；非 0 先加预算（v0.51.0 三 lane 全被杀）
HOROSA_SOURCE_ROOT=… uv run python scripts/preflight_release.py           # 全绿；若重写了 provenance 就提交它
git tag vX.Y.Z && git push origin vX.Y.Z
bash horosa-skill/scripts/publish_release.sh --draft --dispatch           # seed / JS 引擎资产 / .mcpb / wheel / SBOM 上 DRAFT；dispatch release-runtime.yml
#    → 派生 Windows 半 → assemble（双平台清单钉 tag + size + 顶层 core_js 条目、SHA256SUMS、SBOM、attestation）→ runtime-matrix 三台真机（真下载 + 25 个客户端 + HTTP 握手）
#      assemble 还在 tag worktree 里写 runtime_pins.json、重建 wheel 并替换草稿那份（v0.52.0 起；SHA256SUMS 算的是带钉值的 wheel）
git add server.json && git commit -m "chore(release): pin mcpb sha" && git push   # mcpb sha 必须来自这一次 --draft 构建（打包不可复现）
python horosa-skill/scripts/sync_windows_release.py --check --tag vX.Y.Z --draft   # 必须 [OK]；[GAP] 才是权威
gh release edit vX.Y.Z --notes-file <说明.md>                              # 双语发布说明；还是草稿占位句的话 publish=true 一开始就被拦（v0.59.0 起）
gh workflow run release-runtime.yml -f version=X.Y.Z -f publish=true -f run_matrix=true -f arm_nonblocking=false -f dry_run=false
#    （可以省掉前一趟：`--draft` 不带 `--dispatch`，写好说明、推完 mcpb sha 后直接跑这条——同一条 run 里照样 assemble → 全矩阵 → --check --draft，任一红就不公开）
#    publish job：三条 lane 装的归档 sha == draft 资产 digest → --check → 翻 latest → dispatch completeness + release 模式矩阵
#    mcp-registry job（v0.41.0）：翻 latest 之后才跑（草稿资产匿名 404）→ 从公开 SHA256SUMS 渲染 server.json → 已登记则跳过 → OIDC 发布
python horosa-skill/scripts/sync_windows_release.py --check              # 公开 latest [OK]
curl -s "https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Horace-Maxwell%2Fhorosa-skill/versions/X.Y.Z" | head -c 200   # 注册表已列出
gh release view vX.Y.Z --json assets                                     # 两个归档 + JS 引擎资产 + manifest + SHA256SUMS + sbom + mcpb + whl
```

要点：`publish=true` 必须带 `run_matrix=true`（resolve 直接 fail）；官方 MCP Registry 版本不可变，名字大小写必须与 GitHub owner 一致
（`io.github.Horace-Maxwell/…`），已公开的版本补登记用 `gh workflow run publish-mcp-registry.yml -f tag=vX.Y.Z`；tag 只在 release 仍是 draft 时允许重指；每周一 04:23Z 的 schedule
矩阵拿 main 打公开 latest（lane pytest 预算按主机，现值在 `scripts/verify_runtime_live.py`；pytest.log 流式落盘）；
`release-completeness.yml` 每 6 小时校资产（SBOM / mcpb 解包 + sha / wheel 零安装 / 清单 min_os / digest vs SHA256SUMS）；清单那一段是 `scripts/verify_published_release.py`（有单测，本机可对任意 tag 复跑：先下载 `runtime-manifest.json` 与 `SHA256SUMS.txt`，再 `python3 horosa-skill/scripts/verify_published_release.py --tag vX.Y.Z --repo Horace-Maxwell/horosa-skill --manifest … --sums …`）。
矩阵 lane 没分到机器（标注「not acquired by Runner」或「lost communication」）时，同一个 6 小时任务会自动重跑它（`scripts/matrix_watch.py`，最多 4 次；`--dry-run` 可在本机看它会怎么判）；
`release-runtime` 遇到同样情况要人工执行 `gh run rerun <run> --failed`。
Windows 半边由 `build_runtime_release_windows.py --seed` 在 windows-latest 上派生。v0.38.0 之前的本地双平台构建脚本与 Linux 实验构建器已于 v0.41.1 删除（git 历史可找回）。

- 必要资产：`horosa-runtime-darwin-arm64-v<version>.tar.gz`、`horosa-runtime-win32-x64-v<version>.zip`、`runtime-manifest.json`、
  `SHA256SUMS.txt`、`horosa-skill-sbom.json`、`horosa_skill-<version>-py3-none-any.whl`（零安装：`uvx --from <URL> horosa-skill …`）、
  `horosa-skill-<version>.mcpb`（Claude Desktop 一键包；`server.json` 的 mcpb package 直指它）、
  `horosa-core-js-v<version>.tar.gz`（0.50.0 起：平台无关的 JS 引擎资产，见下节）。

### JS 引擎资产（horosa-core-js，0.50.0 起）

没有离线 runtime 的机器（Linux、Intel Mac、Docker、pip / wheel 网关安装、没跑 `install` 的人）靠它拿到本地 JS 引擎；
`horosa-skill install` 在清单里没有本平台时自动只装它，`install --engine-only` 在任何平台显式装它（`<runtime 根>/core-js/`，不碰 `current/`）。

- **谁产出**：`publish_release.sh` 第 [2/9] 步 `scripts/build_core_js_asset.py`——已跟踪的 `horosa-core-js/` 树（工作树必须等于 HEAD）+
  `package-lock.json` 的生产依赖闭包（从刚 `npm install --omit=dev` 过的 node_modules 逐版本核对后拷入；`--npm-ci` 在临时目录新装），
  排除集与载荷的 `RSYNC_FILTERS` 锁步；确定性归档（同一棵树同一份字节）。本机单独试：`python3 horosa-skill/scripts/build_core_js_asset.py --out-dir /tmp/x`。
- **谁写清单**：`generate_release_manifest.py --core-js-archive`（维护机的 darwin 清单与 assemble 的最终双平台清单都写）——顶层 `core_js`
  条目 `{url（钉 tag）, sha256, size, archive_type, version, node_floor, root}`，node 下限与版本从归档自己的 `package.json` 读；**永不进 `platforms`**。
- **谁拦**：`verify_runtime_release.py`（`core_js.since` 起缺条目即拒；给了归档就核字节 / 必需条目 / 依赖 / 越界成员）；
  resolve 作业先查 draft 上有这件资产；`sync_windows_release.py --check` 对缺资产、缺条目、未钉本 tag、sha 与 GitHub digest（退路 SHA256SUMS）
  不符、size 不符都报 `[GAP]`；`release-completeness.yml`（`verify_published_release.py`）对公开 latest 同样五项。
- **Node 不随资产走**：用户机器上要有 Node ≥ 20.10（`engines.node`，`contracts/release_platforms.json` 的 `core_js.node_floor` 锁步）；
  缺了引擎照装，install 结果与 doctor 的 `js_engine` 节说清楚装什么。Docker 镜像自带钉版本的 Node（与 `runtime_toolchain.json` 同版本）。
- **出事了**：`[GAP: JS engine asset …]` = draft 上缺件 → 重跑 `publish_release.sh --draft`（它与 seed 同批上传）；
  `[GAP: core_js manifest sha256 … != published …]` = 清单与上传的字节不是同一次构建 → 重跑流水线让 assemble 从 draft 重取。

### 矩阵 lane 红了怎么看

```bash
gh run list --workflow runtime-matrix.yml --limit 5                     # 或 release-runtime.yml；gh run list --commit 要完整 SHA
gh run download <run-id> -n runtime-matrix-win32-x64 -D /tmp/lane      # darwin-arm64 | win32-x64 | win32-arm64
python3 -c 'import json;r=json.load(open("/tmp/lane/lane-report.json"));print(r["ok"],r.get("installed_archive_sha256"),r.get("download"));[print(k,v.get("ok"),v.get("seconds"),v.get("problems")) for k,v in r["steps"].items()]'
tail -40 /tmp/lane/pytest.log                                            # 超时也有尾巴（v0.40.0 起）
```

- **只有 Windows 红、mac 绿，chart 类全是 `tool.backend_param_error`**：先在 lane 的 chart 日志里找 `KeyError: 'Chiron'`——那是
  「C 库状态线程本地」类问题（Swiss Ephemeris 在 Windows 上按线程存星历路径，AGENTS §8 / §9.3；v0.40.0 draft 就是这条）。
  要在 Windows 上复现，用一次性诊断分支：workflow 只读 draft 资产（`gh release download vX.Y.Z -p 'horosa-runtime-win32-x64-*.zip'`，
  需要 `contents: write` 才看得见 draft），按启动器 bootstrap 的方式自己 `sys.path.insert`（内嵌 Python 带 `._pth`，不认
  `PYTHONPATH`），绝不整段打印环境变量；查完删分支。不碰 main / tag / draft。

- 每周巡检（`runtime-matrix.yml` cron，周一 04:23Z）已有真机 schedule 运行史：2026-09-14、09-21 三 lane 全绿；09-28 两条 Windows lane 在
  pytest 1500 s 处超时（预算已按主机改 nt 2700 + 流式 `pytest.log`，v0.40.0 的 draft 矩阵首次验证）。查：`gh run list --workflow runtime-matrix.yml --event schedule`。

### 历史：没有 payload 变化的发布「重打，不重建」（≤ v0.37.0）

v0.38.0 前 Windows 半边只能在 Windows 构建机上重打（`repack_release_assets.py`，`.ps1` 的 UTF-8 BOM 必须原封不动）。托管派生之后每次发布都从
darwin 种子重新派生 Windows 半；那个重打脚本已于 v0.41.1 删除（托管流水线不可用时从 git 历史取回）。

🔴 **绝不要在资产不齐时打 tag。** `releases/latest/download/runtime-manifest.json` 是安装路径的唯一入口；一个没有资产的新 tag 会让
`latest` 指向它，于是每一次新安装都 404——这正是「缺半」台账反复记的失败模式（托管流水线的 digest 闸 + `--check` 就是为它而设）。

## Provenance / Attestation

v0.38.0 起 attestation 由 `release-runtime.yml` 的 `assemble` job 对两份归档 + 清单 + SHA256SUMS 做（v0.38.0 实测
`gh attestation verify runtime-manifest.json --repo Horace-Maxwell/horosa-skill` exit 0）
（`actions/attest-build-provenance@v3`，dry run 不做）：`gh attestation verify horosa-runtime-win32-x64-vX.Y.Z.zip
--repo Horace-Maxwell/horosa-skill`。**≤ v0.37.0 的资产没有 attestation**——旧 `release.yml` 是 `runs-on: self-hosted`
而本仓从未注册过 self-hosted runner（v0.9.2→v0.25.0 的 20 次 tag 触发全部排队 24h 后被取消，零 step 执行；
实测 v0.26.0 的 manifest 查 attestation 404），该 workflow 已删除。对旧版本别照着跑 verify 再去怀疑资产。

## 文档实时更新制度（v0.40.0 起，AGENTS.md §2 协议 v3）

文档不是「有空再补」的东西：每次改动都由守卫裁定文档有没有跟上。

| 事件 | 你要做的 | 谁在看 |
| --- | --- | --- |
| 踩坑 / 修 bug | LESSONS 原文 + 索引行；AGENTS 蒸馏；CHANGELOG；守卫 | `verify_docs_sync.py::check_lessons_distilled` |
| 新增 / 删除一份指导性文档 | `docs/DOC_MAP.md` 加/删行 | `check_doc_map` |
| 改技法输入模型（`schemas/tools/` 的字段 / 描述 / 缺省） | `uv run python scripts/gen_mcp_fields.py` | `tests/test_mcp_fields.py` |
| 改 30 秒摘要（薄镜像内容） | 改 `horosa-skill/scripts/gen_agent_mirrors.py` 模板 → `python scripts/gen_agent_mirrors.py` | `check_agent_mirrors_generated` |
| 任何第三方事实变了（客户端路径 / 超时 / 预算 / SDK / CI 运行时） | `horosa-skill/contracts/third_party_facts.json`：改 `fact`、更新 `verified_on`、修 `affects` 里的代码与文档 | `check_third_party_facts`（CI 警告）+ `.github/workflows/docs-currency.yml`（每周一严格，开 issue） |
| 发版 | `python scripts/bump_version.py X.Y.Z` → `uv lock` → `verify_docs_sync.py` | `check_versions` / `bump_version.py --check` |
| 多会话接力 | 复制 `docs/templates/HANDOFF_TEMPLATE.md` 为仓根 `HANDOFF-<主题>.local.md`（gitignored）；开始先读、结束前更新 | 人工（协议 v3 第 5 条） |

复核一条第三方事实的最小动作：打开 `source_url` → 与 `fact` 逐句对 → 变了就改代码与文档、没变也把 `verified_on` 改成今天。
账本里的 `max_age_days` 是 120：过了这个天数，CI 会在 docs-sync 步骤打 `::warning`，周一的 docs-currency 会把它开成 issue。

## 故障处理

- `doctor` 显示 `runtime.manifest_invalid`
  - 检查 `~/.horosa/runtime/current/runtime-manifest.json`
- `services:not_running`
  - 先运行 `horosa-skill stop`
  - 再运行 `horosa-skill serve`
- benchmark 只想跑无 runtime 部分
  - 运行 `uv run horosa-skill benchmark run --skip-runtime`
- `uv run` / `pytest` 报 `pydantic_core` 的 `.so` `library load disallowed by system policy`
  - `.venv` 指向了 miniconda（带 library validation）。重建为 uv 自管 CPython：
    `uv venv --clear --python-preference only-managed --python 3.12 && uv sync`
- 奇门/太乙/金口报 `transport.connection_error` 或返回空盘
  - chart 服务（`:8899`）未起或未挂载 ken。确认后端在线，且 `import kinqimen/kintaiyi/kinjinkou` 能成功
    （`vendor` 在 PYTHONPATH 上）。
- Windows 上 `install` 报 `runtime.path_not_ascii` / doctor 报 `windows:runtime_root_not_ascii`
  - runtime 根必须纯 ASCII：`HOROSA_RUNTIME_ROOT=C:\horosa` 后重装（随包 JDK 与 Swiss Ephemeris 按 ANSI 读路径；自动迁移未做）
- 报告工具报 `report.output_path_not_allowed`
  - `output_path` 是不可信输入：只能落在输出目录或 `HOROSA_REPORT_OUTPUT_ROOTS` 白名单根内（提示注入防线，不是 bug）
- 报告工具报 `report.output_path_unusable`
  - 看 `details.reason`：`existing_file`（已有文件不是星阙写的报告，不替换）、`store_area`、`extension_mismatch`、`name_too_long` 等；起盘与写回之前就拒，什么都没写（v0.50.0）
- 工具返回 `runtime.starting`（带 `retry_after_seconds`）
  - 后端仍在冷启动；按给定秒数重试。首启与 Windows ARM 仿真慢，`HOROSA_RUNTIME_START_TIMEOUT_SECONDS` 缺省已按仿真放大
- Jev（`HOROSA_JEV*`，默认关）
  - `horosa-skill jev status` 看开关 / scope / surfaces，`jev events` 看决策台账；`HOROSA_JEV_API_KEY` 永不打印、不进任何配置文件或报告
