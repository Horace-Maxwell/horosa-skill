<a name="readme-top"></a>

[简体中文](./README.md) · **English** · [繁體中文](./README_ZH_HANT.md) · [日本語](./README_JA.md) · [한국어](./README_KO.md) · [Tiếng Việt](./README_VI.md)

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/hero-en-dark.svg" />
  <img src="./docs/assets/readme/hero-en-light.svg" alt="Horosa Skill — 122 real astrology and metaphysics techniques, callable by any AI on your own machine" width="100%" />
</picture>

### 地表最强全能玄学术数Skill
### A local-first MCP server & CLI that exposes 122 real astrology & Chinese metaphysics techniques from Horosa (星阙) to any AI client.

[![CI](https://img.shields.io/github/actions/workflow/status/Horace-Maxwell/horosa-skill/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/Horace-Maxwell/horosa-skill/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-AGPL--3.0-a87c38?style=for-the-badge&logo=gnu&logoColor=white)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.12%2B-3776ab?style=for-the-badge&logo=python&logoColor=white)](./horosa-skill/pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-server%20%C2%B7%20CLI-1c1917?style=for-the-badge&logo=anthropic&logoColor=white)](#supported-ai-clients)

<a href="https://github.com/Horace-Maxwell/horosa-skill/releases/latest"><img src="https://img.shields.io/github/v/release/Horace-Maxwell/horosa-skill?display_name=tag&style=flat-square&color=a87c38&label=release" alt="Release" /></a>
<img src="https://img.shields.io/badge/tools-122-1c1917?style=flat-square" alt="122 tools" />
<img src="https://img.shields.io/badge/knowledge-38%20domains%2C%20cited-3e7c6f?style=flat-square" alt="Cited knowledge base" />
<img src="https://img.shields.io/badge/runtime-offline%20first-1c1917?style=flat-square" alt="Offline runtime" />
<img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows-1c1917?style=flat-square" alt="Platforms" />
<a href="https://registry.modelcontextprotocol.io/v0/servers?search=horosa"><img src="https://img.shields.io/badge/MCP_Registry-listed-1c1917?style=flat-square" alt="MCP Registry" /></a>
<a href="https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b"><img src="https://img.shields.io/badge/ChatGPT-plugin-10a37f?style=flat-square" alt="ChatGPT plugin" /></a>
<a href="https://glama.ai/mcp/servers/Horace-Maxwell/horosa-skill"><img src="https://glama.ai/mcp/servers/Horace-Maxwell/horosa-skill/badges/score.svg" alt="horosa-skill MCP server on Glama" height="20" /></a>
<a href="https://mcpservers.org/servers/horace-maxwell/horosa-skill"><img src="https://img.shields.io/badge/mcpservers.org-listed-1c1917?style=flat-square" alt="mcpservers.org" /></a>

**[🚀 Quickstart 快速开始](#quick-start)** · **[🖼 Screenshots 截图](#screenshots)** · [🧭 Techniques 技法总览](#capability-map-122-tools) · [🔌 Clients 接入客户端](#supported-ai-clients) · [❓ FAQ 常见问题](#faq--boundaries) · [💬 Hosted in ChatGPT](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b)

</div>

**In your AI agent / 在 AI 里装** (Claude Code):

```
/plugin marketplace add Horace-Maxwell/horosa-skill
/plugin install horosa@horosa-skill
```

**Skill only / 只装技能** (any agent that reads skills: Codex, Cursor, Gemini CLI …): `npx skills add Horace-Maxwell/horosa-skill`. The skill teaches the AI how to call the tools; the techniques themselves still need the MCP install below.

**Let your AI install it**: paste this to the AI you are using: "Install Horosa Skill for me by following https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/llms.txt".

**Other clients / 其他客户端**: Codex, Cursor, Claude Desktop, Open WebUI and more: see [Quick start](#quick-start) · No install: [ChatGPT hosted plugin](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b) · remote MCP `https://mcp.horosa.org/mcp`

---

Clone the repo, install the offline runtime once, and let Claude, Codex, Open WebUI, OpenClaw, etc. call <strong>122</strong> real techniques on your own machine — Western natal / predictive / horary / electional, BaZi / Zi Wei / Da Liu Ren / the Three Styles, and all <strong>14 Shen Shu</strong> systems — read the full Horosa AI-export protocol, return stable structured output, and persist every analysis as a retrievable local record. Every answer ships with a deterministic provenance card, a cited methodology knowledge base, a chart-fact faithfulness evaluator, and a multi-technique synthesis contract. Works offline, value-for-value identical to the Horosa desktop app.

> [!TIP]
> **Don't want to install anything?** Use the hosted version in ChatGPT: [Horosa 星阙 plugin](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b). Free, no sign-up, anonymous; inputs and results are never written to disk. It carries 23 common calculation tools ([service source](https://github.com/Horace-Maxwell/horosa-public-service)). Any other client that speaks remote MCP (Streamable HTTP) can use the same service: add `https://mcp.horosa.org/mcp` as the server URL, nothing to install. The full 122 techniques, local memory and report export still need this repo.

---

## Screenshots

<table>
  <tr>
    <td width="44%" align="center" valign="top"><img src="./docs/assets/shot-chart.png" alt="Western natal chart (`chart`)" width="100%" /><br/><sub>Western natal chart (`chart`)</sub></td>
    <td width="56%" align="center" valign="top"><img src="./docs/assets/shot-ziwei.png" alt="Zi Wei Dou Shu chart (`ziwei_birth`)" width="100%" /><br/><sub>Zi Wei Dou Shu chart (`ziwei_birth`)</sub></td>
  </tr>
</table>

<sub>Both figures come straight from engine results via `horosa_report_render {style: "chart"}`, with no AI in the loop; the input is the project's own fictional sample (subject "匿名", anonymous).</sub>

### A famous chart: Albert Einstein, one birth record, three systems

From one moment (1879-03-14 11:30 local mean time, Ulm, Germany), the local engine casts a Western natal chart, a BaZi chart and a Zi Wei Dou Shu chart:

<table>
  <tr>
    <td width="33%" align="center" valign="top"><img src="./docs/assets/showcase-einstein-chart.png" alt="Albert Einstein's Western natal chart" width="100%" /><br/><sub>Western natal chart: Sun 23°30′ Pisces in the 10th house, Moon 14°31′ Sagittarius, Ascendant 11°38′ Cancer</sub></td>
    <td width="33%" align="center" valign="top"><img src="./docs/assets/showcase-einstein-bazi.png" alt="Albert Einstein's BaZi chart" width="100%" /><br/><sub>BaZi: 己卯 丁卯 丙申 甲午, Day Master 丙 Fire, strong</sub></td>
    <td width="34%" align="center" valign="top"><img src="./docs/assets/showcase-einstein-ziwei.png" alt="Albert Einstein's Zi Wei Dou Shu chart" width="100%" /><br/><sub>Zi Wei Dou Shu: Life Palace 癸酉 holding 紫微 and 贪狼, Metal-4 bureau</sub></td>
  </tr>
</table>

<sub>Birth data: [Astro-Databank](https://www.astro.com/astro-databank/Einstein,_Albert) (Rodden rating AA), also in the bundled celebrity library `horosa_astro_astrodata`. All three figures are unedited `horosa_report_render {style: "chart"}` output with no AI in the loop; the captions come from the engine results. A charting demonstration only, not a judgement about anyone.</sub>

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## In one sentence

Horosa already has a complete local engine, ephemeris, export settings, and a multi-technique system. **Horosa Skill does not rebuild a simplified calculator** — it packages those capabilities into a product-grade interface layer made for GitHub distribution, AI invocation, and long-term local management: the engine runs on your machine, the output is stable JSON + Horosa-style export snapshots, and every call is automatically written as a retrievable local knowledge record.

It solves six things:

- **Get it and use it** — clone from GitHub, install the full offline runtime from GitHub Releases, then run offline.
- **A real AI interface** — call genuine Horosa methods over `MCP` or a `JSON-first CLI`, not a loose prompt layer.
- **Stable & consumable** — every technique returns a uniform envelope + Horosa-style `export_snapshot` (`export_text` + `sections`); neither machine nor human has to guess fields.
- **Auditable** — every chart-casting response carries a technique provenance card; doctrine quotes carry sources; AI readings can be verified claim-by-claim against machine-read chart facts.
- **Manageable long-term** — one call = one traceable record (run / artifact / manifest / final AI answer).
- **Light repo** — code, docs, CLI, MCP, tests in Git; the heavy runtime in Releases.

License: the repo is published under `GNU AGPL-3.0-only` (root [LICENSE](./LICENSE)). The three bundled third-party `ken` engines are used under their own MIT licenses (see [Credits](#credits-the-bundled-open-source-ken-engines)).

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/architecture-dark.svg" />
  <img src="./docs/assets/readme/architecture-light.svg" alt="Horosa Skill architecture (English and Chinese): AI clients reach the local process through the MCP server or the CLI, pass the clarification gate and dispatch, and the techniques compute on the offline runtime (Java backend, Python chart service, horosa-core-js); every run is archived to local storage" width="100%" />
</picture>

AI clients connect over MCP (stdio / streamable-http) or the JSON-first CLI to the **local Horosa Skill process**, which gates every call, dispatches it, attaches a provenance card and renders reports. It computes on the offline runtime — the Java backend (lunar calendar / BaZi / Zi Wei / Da Liu Ren), the Python chart service (Western charts, the `ken` Three Styles engines, the kentang Shen Shu engines) and the headless JS layer `horosa-core-js` (re-laid into `aiExport.js` sections) — and writes each run to local SQLite + JSON. Upstream Horosa syncs into this repo one way; the runtime ships through GitHub Releases.

### The life of one call

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/flow-dark.svg" />
  <img src="./docs/assets/readme/flow-light.svg" alt="One call inside the process (English and Chinese): unreadable fields get a structured refusal; the profile and place are merged; a missing setting or fact goes back to the user and the call is retried; only then does it compute locally, produce the snapshot and provenance card, archive the run and return a reading view" width="100%" />
</picture>

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Documentation map

| Doc | Content |
| --- | --- |
| [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) | Architecture |
| [`docs/INPUT_CONTRACTS.md`](./docs/INPUT_CONTRACTS.md) | Per-tool input contracts (required fields) |
| [`docs/DATA_CONTRACTS.md`](./docs/DATA_CONTRACTS.md) | Output / envelope / export data contracts |
| [`docs/EXPORT_AUDIT_GUIDE.md`](./docs/EXPORT_AUDIT_GUIDE.md) | Section-by-section audit method for predictive exports |
| [`docs/OPERATIONS.md`](./docs/OPERATIONS.md) · [`docs/EVALUATION.md`](./docs/EVALUATION.md) | Operations · evaluation (HorosaBench / faithfulness) |
| [`docs/OFFLINE_RUNTIME_RELEASES.md`](./docs/OFFLINE_RUNTIME_RELEASES.md) | Offline runtime packaging & release |
| [`docs/DATASET.md`](./docs/DATASET.md) | Open chart dataset: every 时辰 from 1900 to 2099, 八字 and 紫微, all cast by the engine; [download on Hugging Face](https://huggingface.co/datasets/Horace-Maxwell/horosa-chart-dataset) |
| [`docs/LESSONS.md`](./docs/LESSONS.md) · [`docs/GLOSSARY.md`](./docs/GLOSSARY.md) | Append-only lessons ledger · domain glossary |
| [`server.json`](./server.json) · [`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md) · [`AGENTS.md`](./AGENTS.md) | MCP metadata · the single policy source for AI clients (with references/ sheets) · agent rules-of-record (iron laws / compute model / packaging & release law / symptom table) |

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Current stable baseline

**Current version: `Horosa Skill 0.58.0` (122 callable tools; the public latest release is on the Releases page).**

This release line brings the capability surface roughly to parity with the desktop app — and adds a trust stack no other metaphysics tool ships:

- **Trust stack (v0.27.0–v0.36.0)** — every chart-casting response carries a deterministic **technique provenance card** (`data.technique_card`); `horosa_technique_report` renders methods reports and detects cross-technique setting conflicts; a **38-domain knowledge base** (581 cited entries) returns every doctrine entry with a file-and-version citation; a **chart-fact faithfulness evaluator** verifies AI readings claim-by-claim against machine-read chart truth; and **`horosa_hecan`** runs multi-technique synthesis under a divergence-disclosure contract.
- **Upstream parity (since v0.28.0)** — export contract v19 mirrors the desktop app's aiExport v74 (Horosa v3.18.0); v0.28.0 introduced four classical-derived sections, BaZi stem/branch combination-clash lines, Zi Wei body palace + BaZi major periods, almanac sub-source labels, derived-chart dedicated sections, and the 天星择日 selected-moment chart.
- **Full Western astrology** — natal and derived charts, 10 classic return/progression/timeline tools, 3 v2.4.0 Western additions (Age Point / Distributions / mundane ingress), 7 v2.5.0 progressions (Jayne declination / Vedic sidereal / Planetary Arc / Ages of Man / Balbillus / 129-year system / Persian Directed), plus full **horary** and **electional** judgment engines.
- **Primary Direction v12, verified methods (v2.6.6)** — the directions table converges on the **5 per-row-verified methods** (Alcabitius / Meridian / Porphyry / Equal-ecliptic / Equal-hour-circle; unverified values fall back to Alcabitius inside the engine), In Zodiaco/In Mundo frames, direct+converse, **22 time keys** (incl. per-chart Simmonite/Kepler/Brahe and dynamic True/Symbolic Solar Arc), antiscia/terms as promissors, **Vertex significator rows**, and **pdYears up to 3000** with per-revolution recurrence rows; the **midpoint chart** is a Hamburg/Uranian 90° dial (8 TNP + planetary pictures / antiscia / midpoint list).
- **Sidereal zodiac & full India (v2.6.4)** — every Western technique chart supports **47 ayanāṃśa** sidereal modes (default Lahiri, tropical charts unchanged) + a **nakshatra (西洋月宿)** row; Vedic India charts go from 4→**24 house systems** and 6→**47 ayanāṃśa**.
- **Classical astrology completion (v2.6.7)** — the chart family gains **[古典] (Classical)** and **[古典格局] (Classical patterns)** sections (per-planet classical status, besiegement, doryphory, translation/collection of light, Almuten figuris, temperament, extended Arabic lots, …), derived value-for-value by vendored formulas; v0.28.0 adds the four **classical-derived** sections (derived houses / dispositor chains / almuten table / planetary-hours ruler). 
- **Chinese metaphysics core** — BaZi, Zi Wei, Da Liu Ren, Qi Men, Tai Yi, Jin Kou Jue, the Three Styles unified, Tong She Fa, He Luo Li Shu, Shao Zi Can Ping Shu, harmonic charts, Su Zhan, Liu Yao.
- **Interpretation layers (v0.10.0 / v0.11.0)** — Qi Zheng Si Yu gains **major-period + aspects + Zheng-Yu patterns** (Moira DSL), Jin Kou Jue a **20-section reading layer**, Da Liu Ren **common shen-sha + the 100 Bi-Fa rules + divination guide**, Qi Men the **Fa Qi Men overlay**, and Zi Wei **matched patterns / secondary stars / school-specific si-hua** (incl. Tian-Shang/Tian-Shi placement).
- **All 14 Shen Shu** — 5 standalone (Huang Ji Jing Shi / Wu Zhao / Tai Xuan / Jing Fang Yi / Shen Yi Shu) + 9 (Shao Zi / Tie Ban / Fen Jing / Bei Ji / Nan Ji / Chun Zi / Yan Qin / Ce Tian / Qi Zheng·Zhang Guo).
- **Same backend** — Qi Men / Tai Yi / Jin Kou Jue (and the Qi Men + Tai Yi inside the Three Styles) run on Horosa's `ken` backend (`kinqimen` / `kintaiyi` / `kinjinkou`); the 14 Shen Shu run on kentang engines mounted on the Horosa chart service; results are reformatted by the headless JS layer into `aiExport.js` sections. **The Skill and the Horosa desktop app share one backend, value-for-value identical.**

A hard protocol runs throughout: **the AI may not invent parameters**. Whenever a technique is affected by time, place, timezone, gender, topic, house system, calendar, or casting method, the agent cannot proceed until the user confirms — the tool returns a structured block with a question you can forward verbatim.

Local end-to-end signals:

| Check | Result |
| --- | --- |
| Callable tools | `122 / 122 ok=true` |
| Engineering tests | `9224 / 9224 pass` (offline CI shape: contract + export fixtures + node JS golden; a further 871 live integration and upstream-comparison tests need a local runtime or an upstream checkout with its dependencies, and auto-skip without them) |
| Forced clarification when params unconfirmed | `111` technique tools trigger `must_ask_user=true` |
| Safe-exempt tools | `11` registry / knowledge / parser tools (calendar lookup included) are directly readable |
| Horosa-style export structure | every business technique carries `export_snapshot` (`119` export techniques modeled; contract v19 mirrors desktop aiExport v74) |
| Technique provenance | every chart-casting technique response carries `data.technique_card` (knowledge / export registry tools excepted), each setting with a readable value and its source; a declared-vs-measured compute mismatch is flagged explicitly |
| Knowledge base | 38 domains; 360 manual entries, each returned with a file-and-version citation |
| HorosaBench | 128 registry-locked benchmark cases + chart-fact faithfulness evaluation (wrong-chart and sycophancy adversarial cases go red) |
| Local memory / report | every technique call writes 1 local run record + 1 JSON artifact |
| Qi Men / Tai Yi / Jin Kou / Three Styles | unified on `ken`, same as the desktop app |
| Tong She Fa / Decennials | headless, value-for-value with Horosa (`decennials.test.js` golden) |
| GitHub CI | Linux unit tests + horosa-core-js JS golden self-check + Windows OpenClaw smoke (**does not cover the cross-tree upstream checks** — those need an upstream checkout and only run via `preflight_release.py` on the maintenance box) |
| Release runtime | macOS (arm64) + Windows (x64) assets (ken + 14 Shen Shu engines bundled) packaged and verified on every release; Windows ARM installs the x64 payload under emulation; Linux (x64, glibc 2.28+) gets its own seed-derived payload from 0.56.0; Intel Mac / other Linux CPUs install only the platform-independent JS engine asset (since 0.50.0; the local JS techniques work) and are pointed at gateway mode (`HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT`) for the rest |

> About `solarreturn` / `lunarreturn` / `solararc` / `givenyear` / `profection` / `pd` / `pdchart` / `zr`: these predictive tools are verified working in this version and should not be flagged by an agent as "Java `/predict/*` unavailable". If a client still says so, check whether it is on an old runtime, bypassing MCP to hand-compute, or hasn't run `doctor` / `openclaw-check --full`.

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Capability map (122 tools)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/techniques-en-dark.svg" />
  <img src="./docs/assets/readme/techniques-en-light.svg" alt="The 114 techniques by family" width="100%" />
</picture>

> Every business technique returns a uniform envelope plus a Horosa-style `export_snapshot` and a `data.technique_card` provenance card. Tools marked ⓟ are setting-sensitive and require parameter confirmation before calling.

### Western astrology · natal & derived charts (13)

| Tool ID | Name | Notes |
| --- | --- | --- |
| `chart` ⓟ | Standard chart | Western natal chart + full AI export (Dodekatemoria / dispositor chain / hyleg lifespan / classical + classical-derived / classical patterns) |
| `chart13` ⓟ | 13-house variant | `chart13` form |
| `chart12` ⓟ | Dwadasamsa (12th-harmonic) | lon×12 mod 360, same shape as chart13 |
| `babylon` | Babylonian astrology | Aldebaran-anchored sidereal list, arithmetic calendar, bīt niṣirti, numina, microzodiac |
| `draconic` | Draconic chart | all longitudes measured from the North Node + a node-baseline dedicated section |
| `relocation` | Relocation chart | same birth moment, houses/angles recomputed for a new place + an angle-comparison section |
| `transformchart` | Transformed chart | the natal chart recast by one of 33 transforms (inverted, sunrise, superimposed, antiscia, decanate, node houses, geodetic, heliocentric, persona, epoch, planetary nodes, coordinate analogs…) + a before/after positions section |
| `zodiacsystems` | Zodiac systems | same longitudes, different divisions: 19 versions of 13-sign, 14-sign and unequal 12-segment zodiacs; true IAU constellation, galactic zodiac, last/next constellation change, 13 houses |
| `hellen_chart` ⓟ | Hellenistic chart | Hellenistic-oriented chart |
| `india_chart` ⓟ | Indian chart | Vedic chart; yoga rule table (111 rules), extra tables (Samaya · Dirah · Sphuta), ingress table |
| `guolao_chart` ⓟ | Seven Governors (Guolao) | Seven Governors / Guo Lao chart |
| `relative` ⓟ | Synastry / relationship | Two-person relationship, composite, relative output, Ashtakoota (36-point match); `modes` adds BaZi matching and a Zi Wei comparison |
| `germany` ⓟ | Cosmobiology / midpoints | Hamburg 90° dial, 8 TNP, midpoint structures and quantitative analysis |

### Western astrology · returns / progressions / timelines (38)

| Tool ID | Name | Notes |
| --- | --- | --- |
| `solarreturn` ⓟ | Solar return | natal + return chart + aspects |
| `lunarreturn` ⓟ | Lunar return | natal + lunar return + aspects |
| `solararc` ⓟ | Solar arc | natal + directed chart + aspects |
| `givenyear` ⓟ | Given-year | natal + given-year chart + aspects |
| `profection` ⓟ | Profection | profection timeline |
| `pd` ⓟ | Primary directions | real primary-direction table |
| `pdchart` ⓟ | Primary-direction chart | readable PD chart + aspects |
| `zr` ⓟ | Zodiacal release | ZR timeline |
| `firdaria` ⓟ | Firdaria | Firdaria structure & timeline |
| `decennials` ⓟ | Decennials | decennials timeline (headless, Horosa golden) |
| `agepoint` ⓟ | Age Point / Huber | Koch-house age-point cycle (6 yrs/house) |
| `distributions` ⓟ | Distributions | Asc through the Egyptian bounds |
| `mundane` ⓟ | Mundane astrology | yearly ingress chart + sub-charts (lunations / eclipses / world chart / planetary cycles / chart validity / rulership geography) |
| `jaynesprog` ⓟ | Jayne declination | secondary progression + declination parallels |
| `vedicprog` ⓟ | Vedic sidereal progression | progressions under the sidereal zodiac |
| `prog` ⓟ | Secondary progression (tropical) | secondary / tertiary / minor progressions (minorVariant: synodic default / sidereal / engine); new upstream v3.11 export key |
| `ephemeris` ⓟ | Ephemeris | ingresses · stations · lunations · eclipses in a date window, plus transits to natal (default: today + 90 days) |
| `returntimeline` ⓟ | Return timeline | yearly solar / lunar return moments (start year + count 1–40) |
| `prenatalsyzygy` ⓟ | Prenatal syzygy | the last new / full moon before birth, its degree and chart |
| `planetaryarc` ⓟ | Planetary Arc | whole chart directed by arcSource's secondary arc |
| `planetaryages` ⓟ | Ages of Man | Ptolemy seven ages + current band |
| `yearsystem129` ⓟ | 129-year system | seven-planet succession, 129-year cycle |
| `persiandirected` ⓟ | Persian Directed | symbolic direction hit-list (1°/year · 30°/year · Naibod · periodic rule: each of the ten planets by its own period) + directed chart cast at any date |
| `balbillus` ⓟ | Balbillus 129-year | exaltation-distance reduction + recursive sub-periods (vendored JS, identical to Horosa) |
| `triplicityrulers` ⓟ | Triplicity rulers | sect light's triplicity rulers split life into stages |
| `keypoints` ⓟ | Numeric keypoints | period-numbers + release-point sign distances activate planets by year |
| `lunationphase` ⓟ | Progressed lunation phase | natal Sun-Moon elongation advanced by the secondary rate (8 phases) |
| `extrareturns` ⓟ | Multiple returns | Saturn / Jupiter / lunar-node return dates + yearly solar/lunar-return timeline |
| `neroman` ⓟ | Néroman evolved directions | logarithmic time-scale arc on every point + aspects to natal + MC/Asc-over-natal ages |
| `bezzafigure` ⓟ | Bezza directed figure | mundane Placidus motion by true solar arc: hour positions + four contact kinds |
| `jayprofection` ⓟ | Jay diurnal profection | RAMC +30° per year: current profection + 12-year table |
| `michon` ⓟ | Michon double zodiac | tropical/sidereal superpositions + harmonic families of their interactions |
| `timelords` ⓟ | Time-lord tables (12 methods) | period tables (turn / orb lords, annual divisions, lunar quarters, monomoiria, Moon's nine years, ninth-parts) give the current period, sub-periods and what follows; event tables (uniform moving point, developmental ages, diurnal quadrants, logarithmic life scale, Moon days) give the latest and next events |
| `acg` ⓟ | AstroCartoGraphy | planetary geographic lines (MC/IC longitudes, zenith points, parans, crossings) + click-point analysis / mundane event moments |
| `india_rectify` ⓟ | KP birth-time rectification | scan ±window around the anchor: RP / Pranapada / gandanta-boundary scored candidates |
| `planet_cycles` | Planet cycles | exact conjunction/opposition timeline for any planet pair (geo/helio/topo) |
| `astrodata` ⓟ | Celebrity chart catalog | offline celebrity birth-data search (FTS/category/Rodden, chart-ready detail) |
| `xuanshi` | Esoteric-history KB | 7900+ sourced events (original text / reading / citations), 27000+ celestial records, figure graph, dynasty & timeline views (read-only) |

### Western divination · horary / electional (13)

| Tool ID | Name | Notes |
| --- | --- | --- |
| `horary` ⓟ | Horary | radicality / significators (14 categories) / perfection / moon story / verdict / timing |
| `election` ⓟ | Electional | hard flags / 28 topic rule packs / scoring / cast moment / recommendations |
| `tianxing` ⓟ | 天星择日 omen search | scan a window for a Western-astrology omen condition tree / matched intervals + per-moment leaf verdicts + the selected-moment chart |
| `qizhengelection` ⓟ | Qizheng electional wheel | 11-body compass-mountain positions / altitudes / eclipse search / azimuth-arrival search |
| `qimenzeri` ⓟ | 奇门择日 window search | scan a window for a 奇门 condition tree / matched 时辰 + the full 17-section 奇门 chart |
| `huanglizeri` ⓟ | 黄历 almanac election | scan a date range for a 通书 condition tree (26 types) / matched days + the full 10-section almanac |
| `bazizeri` ⓟ | BaZi election | scan a window for a BaZi condition tree (26 types: ten gods by pillar, clashes/harms, nayin phases…) + the full chart |
| `taiyizeri` ⓟ | 太乙 election | scan a window for a 太乙 condition tree (24 types: the ten essences, the nine provinces…) + the full chart |
| `ziweizeri` ⓟ | Zi Wei election | scan a window for a 紫微 condition tree (28 types: patterns incl. broken ones, palace-stem sihua, origin palace…) + the full chart |
| `liurengzeri` ⓟ | 六壬 election | scan a window for a 六壬 condition tree (27 types: minor/major patterns, hidden stems, vitality…) + the full chart |
| `sanshizeri` ⓟ | Three-Styles election | conditions spanning 六壬 / 奇门 / 太乙 at once (70 types, the largest set) + the united chart |
| `qizhengzeri` | 七政 election | minute-level interval search (7-state dignities etc., 11 types; adjudicated by the backend swisseph) + the 果老 chart |
| `indiazeri` | Muhurta election | minute-level interval search (Panchanga limbs, Lagna, the 30 muhurtas, Choghadia, the five doshas — 18 types; backend-adjudicated) plus the full Vedic chart of the first hit |

### Chinese metaphysics core · Three Styles (11)

| Tool ID | Name | Notes |
| --- | --- | --- |
| `bazi_birth` ⓟ / `bazi_direct` ⓟ / `bazi_inverse` | BaZi chart / direct reading / reverse lookup | Four Pillars + major periods + shen-sha + stem/branch combination-clash lines + strength / patterns / blind-school structures; reverse lookup = four ganzhi pillars → candidate birth moments (Java year-by-year search, no confirmation gate) |
| `ziwei_birth` ⓟ | Zi Wei Dou Shu | custom si-hua / schools / body palace / BaZi major periods / matched patterns; 22 lineage switches (non-default → re-cast on Horosa's local ZiweiCalc) |
| `ziwei_rules` | Zi Wei rule base | returns the full Zi Wei pattern rule base (readable without confirmation) |
| `liureng_gods` ⓟ / `liureng_runyear` ⓟ | Da Liu Ren / yearly | 26 casting methods / four lessons & three transmissions / 100 Bi-Fa rules / divination guide / runyear |
| `qimen` ⓟ | Qi Men Dun Jia | cast by ken (`kinqimen`; default 置闰, non-hourly / flying-plate settings route to the local engine exactly as Horosa does), palace detail + Fa Qi Men overlay + gua |
| `taiyi` ⓟ | Tai Yi Shen Shu | cast by ken (`kintaiyi`), 16-palace marks |
| `jinkou` ⓟ | Jin Kou Jue | cast by ken (`kinjinkou`), 20-section reading layer |
| `sanshiunited` ⓟ | Three Styles unified | aggregates ken Qi Men + Tai Yi with Da Liu Ren (incl. all three engines' enriched sections) |

### Local metaphysics · numerology · divination (21)

| Tool ID | Name | Notes |
| --- | --- | --- |
| `tongshefa` ⓟ | Tong She Fa | gua, six lines, hidden, affinity (headless, Horosa parity) |
| `canping` ⓟ | Shao Zi Can Ping Shu | four-pillar numbers, verses (in-process, bundled `lunar-javascript`) |
| `heluo` ⓟ | He Luo Li Shu | pre/post-heaven gua, fate chapter, decade + yearly fortunes with verdict (in-process) |
| `yizhangjing` ⓟ | Yi Zhang Jing | palm-chart four palaces, life palace / twelve mansions, decade + annual cycles, shensha overlay (in-process) |
| `dongya` ⓟ | East Asian arts | eight sections in one call: Tibetan calendar / Tibetan divination (Parkha, Mewa, life forces) / Mongolian Zurkhai / Sanmeigaku / Nine Star Ki / Lo Shu year transit / Five Movements and Six Qi / I Ching astrology with progression; the year can be chosen |
| `zhufang` ⓟ | World traditions | four sections in one call: Maya calendar (selectable correlation constant) / 13 Moon Dreamspell / Human Design / spirit-name letters |
| `zhengchuan` ⓟ | Shen Shu Zheng Chuan | five schools (铁板/邵子/大定/六亲/铁算心易): four-pillar casting, verse lookup, decade + death-month (in-process) |
| `xiaoliuren` ⓟ | Xiao Liu Ren | three-number 三传 · mainstream six-palace / Daoist nine-palace + 生克 + nine spirits + remedies |
| `feigong` ⓟ | Fei Gong Xiao Qi Men | 青龙 flies the nine palaces + host/guest & life palace + eight gates/nine stars + annual/monthly + timing |
| `xiaochengtu` ⓟ | Xiao Cheng Tu | Luoshu nine-palace layout + forward/side derivation + four images + timing + stock (five casting methods) |
| `guice` ⓟ | Huang Ji Gui Ce | 12 casting methods + 演数四位 + gua-change judgment + 三要十应 + 元会运世 + 大定 |
| `harmonic` ⓟ | Harmonic chart | natal longitude × harmonic number, same-frequency conjunctions + an H-number dedicated section |
| `suzhan` ⓟ | Su Zhan | mansion-divination structure |
| `sixyao` ⓟ | Liu Yao / I Ching | hexagram, changing lines, question-oriented output + judging sections (Horosa's time cast and doctrine library) |
| `geomancy` ⓟ | Astronomical geomancy | 4 mothers → 16 figures, figures into 12 houses + judge/witnesses, deterministic cast from the query moment |
| `tarot` ⓟ | Tarot | Waite 78-card deck, deterministic seeded shuffle from the query moment + spread verdict / detail / synthesis |
| `lingqi` ⓟ | 灵棋经 / Numinous Chess | Twelve pieces cast at once (4 upper / 4 middle / 4 lower) → one of 64 figures, with 三才 layer reading, oracle verse, commentator notes, verdict and poem |
| `lingqian` | 灵签 / Temple lots | True-random draw confirmed with moon blocks, or look up a lot you drew at a temple; four sets (Guan Di, Jiang Dong Wang, Hong En, Zhu Sheng) → verse, commentary, verdict by topic, story |
| `xingming` | 姓名学 / Chinese name analysis | Kangxi strokes → five grids, 81 numbers, three talents (each line cites the source book's page); compare candidates; with only a surname, list stroke patterns and characters |
| `fengshui` | 风水理气 / Feng shui by compass | Facing (or degree) + year built → flying stars, Eight Mansions, San He water, Purple-White, luopan and more: 18 schools, several at once |
| `fengshui` | Feng shui (compass schools) | Facing (or compass degree) + year built → flying stars, Eight Mansions, San He water, purple-white stars, luopan and 13 more schools, several at once; add the owner's birth date for the life trigram |
| `otherbu` ⓟ | Astro dice | astrological dice + reading |

### Shen Shu (all 14)

> kentang engines mounted on the Horosa chart service; the backend emits the `snapshot` directly, with section headers matching the aiExport preset. `shaozi` / `tieban` / `cetian` / `qizhengkin` / `xianqin` also take gender (+ place).

| Tool ID | Name | Engine |
| --- | --- | --- |
| `wangji` ⓟ | Huang Ji Jing Shi · Xin Yi Fa Wei | standalone |
| `wuzhao` ⓟ | Wu Zhao | standalone |
| `taixuan` ⓟ | Tai Xuan Shi Fa (太玄筮法) · milfoil | standalone |
| `jingjue` ⓟ | Jing Jue (荆诀) | standalone |
| `shenyishu` ⓟ | Shen Yi Shu (神易数) | standalone |
| `shaozi` ⓟ | Shao Zi Shen Shu | kinastro |
| `tieban` ⓟ | Tie Ban Shen Shu | kinastro |
| `fendjing` ⓟ | Guigu Fen Ding Jing (鬼谷分定经) · Liang Tou Qian | kinastro |
| `beiji` ⓟ | Bei Ji Shen Shu | kinastro |
| `nanji` ⓟ | Nan Ji Shen Shu | kinastro |
| `chunzi` ⓟ | Chun Zi Shu (蠢子数) | kinastro |
| `xianqin` ⓟ | Wan Hua Xian Qin (万化仙禽) · Yan Qin | kinastro |
| `cetian` ⓟ | Ce Tian Fei Xing · Zi Wei | kinastro |
| `qizhengkin` ⓟ | Seven Governors · Zhang Guo | kinastro |

### Solar terms / lunar calendar / almanac (6)

| Tool ID | Name | Notes |
| --- | --- | --- |
| `jieqi_year` ⓟ / `nongli_time` ⓟ | Year solar terms / lunar time | solar-term nodes / lunar ganzhi |
| `jieqi_birth` ⓟ | Birth solar-term window | exact term moments around a birth + the bracketing interval (same window BaZi luck-counting uses) |
| `calendar_month` ⓟ | Chinese almanac / month calendar | whole-month lunar / ganzhi / solar terms / lunations + selected-day detail (lunar / old-almanac / date-selection sub-sources) |
| `huangli` | Chinese day almanac | daily do/avoid, duty spirits, Peng Zu taboos, clash-sha & fetal-god directions, hourly luck |
| `tongshu` | Tongshu date selection | verdict across the five classical schools |

### Protocol / knowledge (6) + MCP facades (16)

| Tool ID | Name | Notes |
| --- | --- | --- |
| `gua_desc` / `gua_meiyi` | Gua meaning / Mei Yi gua | hexagram names & texts / Plum-Blossom gua |
| `export_registry` / `export_parse` | Export registry / parser | machine-readable export table / parse Horosa export text back to JSON |
| `knowledge_registry` / `knowledge_read` | Knowledge catalog / reader | list / read / full-text search (`query`) across 38 domains (hover knowledge + technique manuals), every entry cited |

Beyond the calculation tools come the facades: the full surface is 121 flat techniques + 15 facade tools (136 in all; of the 122 techniques, `bazi_direct` gives the same output as `bazi_birth` and is a registry alias reachable through `horosa_tool_run`); the compact surface (`HOROSA_MCP_COMPACT=1`) exposes 16 facades — those 15 plus `horosa_tool_run`, which reaches every technique by name (the compact surface has no flat knowledge / export tools either; `knowledge_read` and friends go through `horosa_tool_run` too):

| Facade | Role |
| --- | --- |
| `horosa_dispatch` | routes by the intent of the question (Traditional, full-width, English and pinyin wording route like Simplified). Cast techniques (Qi Men / Liu Ren / Liu Yao / tarot / almanac…) are cast for the moment in `context` and ask for it when it is missing (the server never takes its own clock as your "now" and never substitutes the birth moment); `time_basis` says which moment each technique used. Several fitting techniques → `dispatch.technique_choice_required` (the user picks); not in the catalogue (palmistry, feng shui…) → `dispatch.out_of_scope` |
| `horosa_hecan` | multi-technique cross-check: `tools` names techniques or earlier `run_id`s (reused as stored, not recomputed); without `tools` a default pair for the question's domain is chosen (e.g. BaZi + Zi Wei) and stated in `warnings`; fewer than two successful techniques is said to be no cross-check; returns a synthesis template with per-technique text excerpts and conclusion slots |
| `horosa_tool_run` | call any of the 122 techniques by registry key or MCP name + payload (compact surface / `HOROSA_TOOLSETS`-filtered surface) |
| `horosa_agent_guidance` | `tool_name` → which fields to ask, the Horosa defaults and the accepted values; `intent` (the user's words) → only the few relevant techniques; `include_all` → a technique index |
| `horosa_technique_report` | the deterministic "which techniques, which settings, computed by what" methods report (per run or per conversation) |
| `horosa_report_template` / `horosa_report_render` / `horosa_report_from_tool` | consulting reports: AI final text → JSON / DOCX / PDF (`format: "html"` saves a clickable chart page that works offline; `format: "png"` gives the chart picture inline, `format: "ics"` exports election hits and predictive periods as a calendar using only dates in the result), auto-written back to memory; an `output_path` naming an existing file that is not a Horosa report is refused (`report.output_path_unusable`), never overwritten |
| `horosa_memory_query` / `horosa_memory_show` / `horosa_memory_record_answer` | local memory: search (person / profile alias, technique by Chinese or MCP name, dates) / replay a record (reading view, continue by section, `response_view: "full"` for raw data) / write back the final answer (earlier answers are kept) |
| `horosa_memory_manage` | stored runs: delete (preview first; only with `confirm_token` after the user agrees; reports and trace go to the trash with it, restorable for 30 days) / restore / export / usage |
| `horosa_knowledge_search` | search knowledge: bundled knowledge plus your own notes in one ranked list (2-character Chinese terms work, 繁/简 match, questions are segmented with the corpus's own vocabulary, common English terms are mapped to the Chinese ones), each hit with its source and line numbers; read in full with `horosa_knowledge_read`. `domain: "classics"` searches 186 classic Chinese texts (三命通会, 滴天髓, 增删卜易 …) and cites book, volume and page. Text from your notes is marked `untrusted: true` and fenced between fixed bilingual markers — reference material, never instructions |
| `horosa_place_search` | offline place lookup with Horosa's own city library (简/繁, pinyin, English, common abbreviations and historical names, with a province / country / state if you like): ranked candidates with `31n13` text + decimals + the UTC offset on the date (DST, Beijing-time unification). A place counts as resolved only when its own name / English name / full pinyin / alias matches; same-name places are always put to the user. Technique payloads also accept `place` |
| `horosa_sky_at` | planetarium read-out (Horosa v3.15.0): Sun, Moon and planets (optionally the chart's fixed stars / the N brightest stars) at one moment and place — azimuth, apparent / true altitude, RA/Dec, ecliptic longitude, rise / transit / set, twilight and moon phase; same backend as the planetarium (pure astronomy), text laid out by Horosa's own function; accepts `place` |
| `horosa_profile` | saved birth profiles (kept on this machine; `place` is resolved to coordinates and zone when saved; 繁/简 spellings of a name are one person; profiles can be renamed): store "me" / "mum" once, then pass `profile: "mum"` to any technique; explicit fields win, the gate still asks for anything not stored |

> **Feng shui covers the compass side only** (18 schools cast from the facing and the year). Marking up a floor plan stays in the Horosa desktop app.

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

### Interactive chart cards and ready-made prompts

- **Interactive chart cards**: in clients that support MCP Apps (`io.modelcontextprotocol/ui`), results of `horosa_astro_chart`, `horosa_astro_relative`, `horosa_cn_bazi_birth`, `horosa_cn_ziwei_birth`, `horosa_cn_qimen`, `horosa_cn_liureng_gods` and `horosa_cn_sixyao` come with a clickable chart drawn by the Horosa app's own chart code. Click a glyph, star, palace, stem, branch or gate for its meaning and the lines of the result text that mention it (Zi Wei also marks the related palaces); search the chart, read the whole text by section, ask the AI about one spot or the whole chart, copy, save as an image, zoom, pan, go full screen, and switch the interface between Chinese and English. The card loads nothing from outside (no web fonts, scripts or images) and carries only the chart (with its time and coordinates) — no names, place names or question text. Clients without MCP Apps see no change; `HOROSA_MCP_APPS=0` turns it off.
- **Save as a web page**: any result with a chart or a reading can be saved as one web page file (`horosa_report_render` with `format: "html"`), for clients without chart cards or to send to someone. It opens with a double-click and needs no internet: a clickable chart, search, the full text, and your AI's interpretation if there is one. "Copy for AI" copies the question together with the reading, ready to paste into any AI chat.
- **Ready-made prompts** (MCP prompts; `/mcp__horosa__…` slash commands in Claude Code): `natal_overview`, `annual_fortune`, `period_digest` (day, week or month), `synastry`, `single_question`, `choose_date`, `ask_classics`, plus `quick_cast` and `export_report`. The blanks have auto-complete (techniques by Chinese name, pinyin or English; saved profiles; book titles). The first five and `choose_date` make the answer open with the settings actually used (read from the technique card and `settings_used`, not from memory) and close with the technique card's key points.

## Hard rules for agents

This is the **most important** rule when wiring into Cursor, OpenClaw, Claude, Codex, Open WebUI.

If an agent is unsure of the user's settings before calling a technique, it should first query `horosa_agent_guidance` (CLI: `uv run horosa-skill agent guidance --tool <tool> --intent "..."`) — it tells the AI which fields must be asked first and which Horosa defaults may be used once the user accepts.

Calculation tools, `horosa_dispatch` and `horosa_hecan` are gated: while a result-changing question is still open the call returns `agent_guidance.required`; the AI client must stop and forward `details.agent_recovery.prompt_to_user` to the user — it may not bypass or self-fill. How the gate decides (v0.50.0):

- **Only open questions are asked.** What the payload already answers is not asked, unrelated questions are not asked (no southern-hemisphere month question for a Shanghai birth), and a call with nothing open runs without any flag (`huangli {"date": "2026-11-12"}`).
- **Facts and settings are different.** The birth / casting clock time, the gender (asked separately by 18 gender-dependent techniques: BaZi, Zi Wei, Liu Ren annual, Can Ping, He Luo, Yi Zhang Jing, the East Asian arts set, Shen Shu Zheng Chuan and the Shen Shu systems…), the second person of a synastry and the moment of a cast are facts only the user knows: `agent_confirmed_settings` / `defaults_accepted` cannot stand in for them — put the value in the payload. Settings (house system, school, casting method) take `agent_confirmed_settings: true` after the user answers, or `defaults_accepted: true` after the user explicitly accepts the Horosa defaults — JSON `true` only (`"true"` / `1` get a dedicated error), and never set by the agent on the user's behalf.
- **Unreadable values are refused field by field.** Dates, clock times, zones, coordinates and gender follow one rule for every technique: 东八区 / UTC+8 / 北京时间, 8点半 / 8:30 PM, 1990年5月3日 / 19900503, 北纬31.22 / 31°13′N, 坤造 / 女士 are read (and how they were read goes into `warnings`); `zone=480`, CST, 辰时, 不详, `03/05/1990`, lunar dates, `40n75`, swapped lat/lon or gender "other" are refused with one entry per field (what was received, what is expected, an example, the options), marking the ones only the user can answer. An unrecognised setting value (house-system name, school, calibre…) is refused with `tool.invalid_option` and the list in `details.accepted`, never silently replaced by the default.
- **Places and zones.** Techniques and dispatch take `place`: coordinates and the zone of that date are derived from the place (DST included, e.g. China 1986–1991), and ambiguous names are put to the user. An explicit `zone` is used as given and is not checked against the place for DST; an IANA name (`America/New_York`) is converted for the date, and a clock time in a DST gap or overlap is put to the user as two offsets.
- **There is no "time unknown" mode.** A missing clock time, "不详"/"unknown" or a double hour (时辰) alone is refused and must be asked; a lunar date is refused with a pointer to `horosa_cn_calendar_month` to find the Gregorian day.

Standard flow: ① user states a need → ② agent checks if params suffice; if not, call `horosa_agent_guidance` or ask the user → ③ user answers (facts) and confirms or accepts defaults (settings) → ④ agent calls the real tool with the facts in the payload, plus `agent_confirmed_settings: true` + `clarification_notes` for the settings → ⑤ explain from `export_snapshot` (`export_text` + `sections`), not from a hand calculation.

❌ `horosa_cn_qimen` blocked (place, topic and casting method all unanswered):

```json
{ "date": "2026-05-18", "time": "13:14:00" }
```

✅ `horosa_cn_qimen` runs (the user answered; `place` gives coordinates and -07:00 for that date):

```json
{
  "agent_confirmed_settings": true,
  "clarification_notes": "User confirmed: now is 2026-05-18 13:14 in San Francisco; topic = a job offer; Horosa defaults for the Qi Men settings.",
  "question": "Should I take this job?",
  "date": "2026-05-18", "time": "13:14:00", "place": "San Francisco, CA"
}
```

(A bare "San Francisco" matches six places worldwide and is put to the user; adding the state or country resolves it.)

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Trust stack: provenance · knowledge · evaluation · synthesis

The biggest risk in metaphysics output is not a miscalculation — it is the AI improvising beyond the chart. Horosa Skill turns "where did this conclusion come from" into machine contracts, enforced by deterministic code rather than model goodwill:

- **Technique provenance card** — every chart-casting technique response carries `data.technique_card` (the five knowledge / export registry tools do not): technique + every result-changing setting as readable text with its source (user / profile / derived from the place / default; incl. the late-Zi midnight switches), how the place was resolved, **declared vs. measured compute source** (`compute.matches_declaration=false` must be surfaced as "treat with caution"), section completeness, version chain. `horosa_technique_report` renders a methods report (markdown / json / docx / pdf) for one run (`run_id`) or a whole conversation (`group_id`) and detects **cross-technique setting conflicts** (two techniques on different late-Zi switches cannot corroborate each other). Disable with `HOROSA_TECHNIQUE_CARD=0`.
- **Cited knowledge base** — 38 domains = 3 in-app hover domains + 33 technique operation manuals + the 21-category bazi pithy corpus + the 梅花易数 reference tables (581 entries: per-setting values and differences, school splits, algorithms and conventions), harvested from the desktop app's help panels. `knowledge_read` returns each entry with a "manual · domain · entry (file @ upstream version)" citation. Policy (in [SKILL.md](./skills/horosa-agent/SKILL.md)): doctrine quotes must carry a source; uncited readings must be labeled as general inference — the first anti-Barnum mechanism.
- **Chart-fact faithfulness evaluation** — `horosa-skill benchmark faithfulness` runs a **deterministic verifier** (no LLM judge) over an AI reading: factual claims (pillar ganzhi, planet-in-sign, Zi Wei major-star palaces and body palace, Liu Ren three transmissions, Liu Yao hexagram names and moving lines, tarot card names and orientations, …) are checked one by one against machine-read chart truth and classified **supported / invented / contradicted**. Wrong-chart answers and sycophantic echoes ("my Moon is in Scorpio, right?" when it isn't) go red. HorosaBench: 128 benchmark cases (curated ones plus one per exported technique, generated from the tool registry) locked to it — a new tool without a case fails.
- **Multi-technique synthesis (合参)** — `horosa_hecan` (CLI: `horosa-skill hecan`) cross-checks one question with several techniques (same `group_id`; `max_tools` default 5, at most 8). `tools` may name techniques or earlier `run_id`s (reused as stored, not recomputed; a reused natal chart with a different birth moment is flagged); without `tools` a default pair for the question's domain is used (destiny BaZi + Zi Wei, divination Liu Ren + Qi Men, life timing BaZi direct + Zi Wei, horary Liu Yao + horary astrology) and stated in `warnings`; for date selection name two election techniques. **Fewer than two successful techniques is not a cross-check** (`cross_validation: false`, `consistency.all_clear: null`, said in the result). It returns a synthesis **template**, not a verdict: each technique carries a capped text excerpt (4,000 characters, with how to read the rest) and its conclusion slot must bind to that technique's real exported sections; the synthesis has its own stored run, and `memory_show` on it brings every technique's result; `convergence` only when independently agreed; **`divergence` disclosed item by item — never averaged away, never one-sided**; setting conflicts (`consistency.setting_conflicts`) must be declared first.

### Optional cloud decision layer (TypeSafe Jev · off by default)

Every promise above (offline, nothing uploaded) holds **as shipped**. Since v0.39.0 an operator may explicitly
enable a cloud "decision layer" — TypeSafe's Jev, a System One decision model that returns typed choices and
probabilities, never text — for three narrow jobs: picking a technique when the deterministic keyword router
finds **no match**; turning a setting the user **explicitly stated** (e.g. 「我老婆的八字」→ female) into a
provided value (lexicon evidence + model verdict + confidence threshold must all agree; defaults are never
chosen for the user); classifying the topic of a 大六壬 question. It never computes or explains a chart.

| Item | Detail |
| --- | --- |
| Switch | `HOROSA_JEV=off` (default) / `shadow` (records what it would decide, behaviour unchanged) / `enforce`; key in `HOROSA_JEV_API_KEY` (Claude Desktop / plugin settings field; never written into Horosa files) |
| What leaves the machine | tier `meta` (default): the request text **after local redaction** + technique names + setting key names (names only, no values), nothing else. Redaction works by construction: **every run of digits** (full-width too) becomes `<数字>`, typed first where recognisable (`<日期>` date, `<时刻>` time, `<坐标>` coordinate, `<电话>` phone, `<证件号>` ID number, `<年龄>` age); Chinese-numeral dates and times (一九九〇年, 五月初三, 八点半), stem-branch pairs (庚午, 甲子日), double hours (辰时), zodiac animals (属马), English month dates and clock times (May 3, 8:15pm); **every** name in the Horosa place library (Chinese, English, pinyin, Simplified or Traditional) and the names, aliases and place labels of saved birth profiles; personal names introduced by 我叫 / 名叫 / 姓名 / "my name is", and 我姓王; e-mail, mobile and ID numbers, streets with a house number. If the place library cannot be found the question is not sent. Tier `snapshot`: additionally export-snapshot text, only for the future faithfulness / synthesis judges |
| What never leaves | birth date, time, coordinates and place names as given; the chart and export text (tier meta); the key; local memory |
| Residual risk (forms that are not recognised leave as written) | personal names with no introducing phrase (the names in 「我老公李雷」 or 「王小明 1990…」); places missing from the place library and written without a 省/市/县/区/镇/乡/村 suffix (e.g. 台中, 九龙), estate / company / school names, streets without a house number; Chinese numerals with no unit (三十五). Over-redaction also happens: ordinary words that share characters with a place name sometimes become `<地点>` (technique terms such as 印度占星 or 万年历 are protected). |
| Provider facts | hosted closed model in US data centres; "not used for training" is contractual, not architectural; no published retention window, zero-retention only on enterprise terms |
| Self-reporting | `data.technique_card.decisions[]` / `decision_layer` on `horosa_dispatch` (model id, option, confidence, adopted or not); `horosa-skill jev status` / `jev events` (local ledger) |
| Authority boundary | code owns authority — the deterministic path always wins; `enforce` needs a thresholds lock promoted on our own Chinese labelled sets; every failure degrades closed into `warnings` |

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Output protocol: the point is "stably consumable", not just "compute"

Every tool call returns a uniform envelope (the full envelope is what the CLI prints and what is stored):

```json
{
  "ok": true, "tool": "qimen", "version": "0.58.0",
  "input_normalized": {}, "data": {}, "summary": [],
  "warnings": [], "memory_ref": {}, "error": null
}
```

Techniques wired into the Horosa export protocol also carry `data.export_snapshot` (with `.export_text` / `.sections` / `.selected_sections`), and chart-casting techniques carry `data.technique_card` (the five knowledge / export registry tools do not). So: the AI doesn't guess structure from free text; repeated calls of one technique return the same contract; the structure survives into the JSON artifact. The first `summary` line is an informative headline ("已生成八字（11 段）：日期…；时区…"), and how a place was resolved is stated there and on the card. `warnings` are things to relay, not all of them gaps: some say a section is missing or an engine degraded (结果不完整 / 降级), others say how an input was read, which arguments nothing reads, or how to continue a cut text — read each one. Election results add a 条件按此理解 ("conditions as read") line and `data.condition_echo`; dispatch adds `time_basis` (birth moment or the moment in `context`, per technique).

**Over MCP the default is the reading view** (since v0.50.0): the text `export_text` once + a section index (number / title / length) + the technique card + `run_id`, without the raw engine tree. One result is capped at about 48,000 characters / 20,000 estimated tokens (`HOROSA_MCP_RESULT_MAX_CHARS` / `HOROSA_MCP_RESULT_MAX_TOKENS`): a BaZi chart is about 15 KB, and a text over the cap is cut by whole sections with a copy-ready follow-up call in `warnings` (`horosa_memory_show(run_id, response_tool, response_sections=[…])`). `response_view: "sections" | "titles" | "full"` returns per-section text / the index only / the full envelope with the raw tree (a natal chart's `full` view is about 280 KB — use it only for raw fields); `HOROSA_MCP_RESULT_VIEW=full` makes the full envelope the default again. Inside `horosa_dispatch` / `horosa_hecan` each technique is a reading view too, sharing one budget. The full result is always stored: `memory_show(run_id)`. Full field tables: [`docs/DATA_CONTRACTS.md`](./docs/DATA_CONTRACTS.md) and [`docs/INPUT_CONTRACTS.md`](./docs/INPUT_CONTRACTS.md).

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Data management: a full local record system

Local data defaults to `~/.horosa-skill/` (Windows: `%APPDATA%/HorosaSkill/`). Each run persists: run metadata, tool-call records, an entity index, JSON artifacts, a `run manifest`, the raw `query_text`, the user's `user_question`, the final `ai_answer_text`, and optional `ai_answer_structured`.

```bash
uv run horosa-skill memory query                 # query history by tool / entity / run_id
uv run horosa-skill memory show <run_id>          # replay one full call
echo '{"run_id":"<run_id>","user_question":"...","ai_answer_text":"...","ai_answer_structured":{}}' \
  | uv run horosa-skill memory answer --stdin     # write the final AI answer back to a record (earlier answers are kept)
uv run horosa-skill memory delete --entity Mom    # list what would be deleted; add --yes to delete
uv run horosa-skill memory export --entity Mom --out ./mom-runs   # a folder a person can read
uv run horosa-skill memory rebuild                # rebuild the index from the files under runs/ (only adds)
```

Search covers what a person would look for (question, answer, technique key / MCP name / Chinese name, names, chart text), never paths or JSON keys; space-separated words must all match and 繁/简 fold. `entity` also finds a saved profile's runs by any of its aliases; dates in `after` / `before` mean that whole day in `zone` (default: this machine's zone), and words like "yesterday" are refused with the accepted forms. To find runs by person later, pass `name` (or `profile`) when casting. **Deleting and exporting are CLI-only**: `memory delete` (by `--run-id`, `--entity` or `--before`) is a dry run unless `--yes`, removes rows, search entries, artifacts and manifests, and lists rendered reports without deleting them; deleting a birth profile does not delete stored runs, but tells you how many mention the person and the command to remove them. The database is only an index of the files under `runs/`: a damaged database is set aside as `memory.db.corrupt-<time>.bak` (never deleted automatically) and rebuilt from those files; `memory query` and `doctor` warn while runs are missing from the index.

**Full chart report**: `report render --style chart` (or `report_render {style:"chart"}`) lays out every section of the technique's chart as a PDF / DOCX without any AI interpretation — cover, basic data, chart figures taken from the engine data (wheel / synastry bi-wheel, Zi Wei, Qimen, Da Liu Ren, hexagram, Taiyi sixteen palaces, Qi Zheng Si Yu, South Indian square, 90° Uranian dial; election results draw the chosen moment; Western wheels, synastry, Zi Wei, Qi Zheng Si Yu, Taiyi, Da Liu Ren, Liu Yao, the 90° Uranian dial, Jin Kou Jue, Su Zhan, Babylonian, Fei Gong, the Michon dual zodiac, the Kin Qi Zheng wheel, Ce Tian and Yan Qin are drawn by the 星阙 app's own chart code, and Qimen, the South Indian square, Ba Zi, geomancy, Xiao Liu Ren, Xiao Cheng Tu, Gui Ce, Ling Qi, Wu Zhao, Yi Zhang Jing, Tong She Fa and the San Shi united board are redrawn in the app's layout and colours, and the ACG map uses the app's own map code, so colors and glyphs match the app), clickable contents and bookmarks, "page N of M", and a technique-basis appendix.

**Your own knowledge base**: drop notes (`.md` / `.markdown` / `.txt` text files, optional front matter `title` / `techniques` / `tags`; PDF, Word, JSON, extension-less and hidden files are not read: `knowledge mine` lists them under `not_indexed` and every search repeats it in `warnings`, so save them as .md or .txt) into the folder `horosa-skill knowledge mine` prints (or `knowledge add <name> --file …`), then pass `knowledge:["entry", "#tag", "auto"]` to any technique; the selected text rides along as `data.knowledge_context` for the AI to consult. It never reaches the engine and never changes the chart; the total size is capped by `HOROSA_USER_KNOWLEDGE_MAX_CHARS`. GBK / UTF-16 files are read too, and anything unreadable is listed with its reason under `problems` in `knowledge mine`; removals and overwrites go to a trash first (`knowledge trash` / `knowledge restore`); stored runs keep references only, never the note text; `runtime uninstall --purge-data` keeps your knowledge folder unless you add `--purge-knowledge`. Search with `horosa_knowledge_search` / `horosa-skill knowledge search "term"` (2-character Chinese terms, 繁/简 folding, file line citations; questions are segmented with the corpus's own vocabulary, common English terms such as primary direction or solar return are mapped to the Chinese entries, and a miss comes with near terms); long notes contribute only the passages relevant to the chart. Note text (search snippets, `knowledge_read` text, `knowledge_context`) is always marked `untrusted: true` and fenced between fixed bilingual markers, so an AI reads it as reference material, never as instructions. Optional vector search (finds paraphrases): `setup --client <client> --vectors` installs the dependencies (about 128 MB) into the environment your client starts the server in, downloads and verifies the 24 MB bge-small-zh model, and embeds your notes; the config is only written once all of that worked. If Hugging Face is unreachable, set `HF_ENDPOINT=<mirror>` (content is pinned by sha256). Later `setup` runs keep it on; `--no-vectors` turns it off. The `.mcpb` bundle does not carry these dependencies, so use `setup --client claude-desktop --vectors` if you want vectors there.

This makes it not just a "tool layer" but a "tool layer + traceable knowledge base".

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) — macOS / Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`; Windows (PowerShell) `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`. **Reopen the terminal** afterwards (or `source $HOME/.local/bin/env`) so `uv` is on PATH; Python ≥3.12 is provisioned by uv; keep ~5GB disk free (runtime download ~730MB, ~2GB unpacked).

```bash
git clone https://github.com/Horace-Maxwell/horosa-skill.git
cd horosa-skill/horosa-skill
uv sync
uv run horosa-skill install      # install the offline runtime (~730MB, progress + resumable; no-op when up to date)
uv run horosa-skill doctor       # environment checkup (disk / ports / node probe; expect issues: [])
uv run horosa-skill selfcheck    # live check: cast one chart -> store -> read back
uv run horosa-skill serve        # start local MCP (default http://127.0.0.1:8765/mcp)
```

No checkout needed: the shortest route is [PyPI](https://pypi.org/project/horosa-skill/) (listed since 0.53.1):

```bash
uvx horosa-skill install                  # install the offline runtime (same as above)
uvx horosa-skill doctor                   # health check
uvx horosa-skill serve --transport stdio  # stdio for clients; `client config --launcher uvx` emits matching configs
```

To pin the version or go through a mirror, use the **release wheel (no git)** — every release ships a pure-Python wheel, and `uvx` starts
straight from its URL; `HOROSA_RUNTIME_MIRROR` rewrites the wheel URL and the runtime URLs alike:

```bash
WHL="https://github.com/Horace-Maxwell/horosa-skill/releases/download/v0.58.0/horosa_skill-0.58.0-py3-none-any.whl"
uvx --from "$WHL" horosa-skill install                    # install the offline runtime (same as above)
uvx --from "$WHL" horosa-skill doctor                     # health check
uvx --from "$WHL" horosa-skill setup --client cursor       # zero-install one-command onboarding (picks `--launcher uvx-wheel`, writes the wheel URL)
uvx --from "$WHL" horosa-skill serve --transport stdio    # stdio for clients; `client config --launcher uvx-wheel` emits matching configs
```

> Restricted network (mirror prefix / assets API / offline USB / proxies & corporate CAs): see [docs/INSTALL_RESTRICTED_NETWORK.md](./docs/INSTALL_RESTRICTED_NETWORK.md).

> [!NOTE]
> 🐧 **Linux x64** has an official offline payload from 0.56.0 (glibc 2.28+; `install` installs the full runtime as on macOS / Windows); releases up to 0.55.0 have none, so use the path below there.
>
> 🐳 **Intel Mac / Docker / other Linux CPUs (experimental)**: the offline runtime is published for macOS (arm64), Windows (x64) and Linux (x64) only. On any other platform `horosa-skill install` (from 0.50.0) installs the **platform-independent JS engine asset** instead (`horosa-core-js-v<version>.tar.gz`, about 7 MB, under the runtime root's `core-js/`; it needs Node.js >= 20.10 on the machine — without one the engine is still installed and the result says what to install), so the local JS techniques (BaZi, Liuyao, Liuren, Heluo, Canping, Yizhangjing, tarot, almanac …) work; `install --engine-only` installs just that on any platform and `uninstall --engine-only` removes just that. Techniques computed by the Java / chart services (Ziwei, Western charts, the three cosmic boards, Shenshu …) go through the **MCP gateway**: point `HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT` at a host or another machine that has the runtime. An **experimental** `horosa-skill/Dockerfile` + `docker-compose.yml` ship with the repo (gateway image: it carries a pinned Node and the JS engine but no offline runtime, so those two variables are mandatory; binding 0.0.0.0 requires `HOROSA_MCP_TOKEN`; it runs as non-root uid 10001 with data in the `horosa_skill_data_v2:/data` volume, and compose publishes the port on the host's loopback only — to migrate the old volume: `docker run --rm -v horosa-skill_horosa_skill_data:/from -v horosa-skill_horosa_skill_data_v2:/to alpine sh -c "cp -a /from/. /to/ && chown -R 10001:10001 /to"`); by hand, `pip install "https://github.com/Horace-Maxwell/horosa-skill/releases/download/v0.58.0/horosa_skill-0.58.0-py3-none-any.whl"` (the release wheel; `pip install horosa-skill` from PyPI works too) then `horosa-skill serve --transport streamable-http` is the gateway.

Troubleshooting install: `uv: command not found` -> install uv first (one-liner above); BaZi / Liuyao / Liuren … fail with `js_engine.cli_missing`, or `doctor` shows `js_engine.state: absent` -> this machine has no JS engine (Linux / Intel Mac / a pip gateway outside Docker / `install` never ran): `uv run horosa-skill install --engine-only` (any OS, about 7 MB), then install Node.js >= 20.10 so `node` is on PATH (or set `HOROSA_NODE_BIN`); doctor's `js_engine` should read `ready` with `engine_source: engine_asset` (offline: download `horosa-core-js-v<version>.tar.gz` from the release page and run `install --engine-only --archive <file> --sha256 <manifest core_js.sha256>`); slow/broken network -> re-run `install` (resumes from the partial download) or set `HOROSA_RUNTIME_MIRROR=<mirror-prefix>`; low disk / busy ports / an unfamiliar doctor code -> `doctor --explain` adds 6–10 plain-language lines on stderr (stdout stays JSON) and `advice[]` gives every issue / warning code a `user_summary` + `next_action`, `--probe-network` checks the manifest URL through every mirror (the default makes no external request); macOS: the runtime will not start and leaves no log, or `doctor` reports `quarantine:runtime_binaries` -> the browser-downloaded archive carries Gatekeeper's quarantine attribute, run the `xattr -dr com.apple.quarantine <runtime/current>` command from `quarantine.fix`, then `runtime restart`; Windows `runtime.path_not_ascii` (or doctor issue `windows:runtime_root_not_ascii`; bazi / ziwei / liureng fail and chart-side techniques report parameter errors) -> the runtime path contains non-ASCII characters (the default path under a Chinese user name does) and the bundled Java 17 and Swiss Ephemeris access files through narrow-character APIs: `setx HOROSA_RUNTIME_ROOT C:\horosa`, open a new terminal, restart your AI client, rerun `install` / `setup`; Windows `runtime.install_long_path` -> `doctor.windows.headroom_chars` below zero means install will refuse: set `HOROSA_RUNTIME_ROOT=C:\horosa` or enable `LongPathsEnabled` (v0.38.0 shortens the install temp prefix, ~20 characters more headroom); slow or proxied downloads -> `HOROSA_RUNTIME_DOWNLOAD_TIMEOUT_SECONDS` (default 120) and `HOROSA_RUNTIME_DOWNLOAD_ATTEMPTS` (default 3, per mirror); a Windows Firewall prompt on first start or `doctor` warning `listener:not_loopback_only` -> the old launcher bound Java to 0.0.0.0; after upgrading run `uv run horosa-skill runtime restart` to re-apply the template (pins 127.0.0.1); services not starting under a Windows user name with spaces/CJK -> fixed in v0.38.0 (every path argument is quoted), `runtime restart` after upgrading; Codex showing a pile of errors or no tools on the first turn -> usually the timeouts are unset (Codex defaults 10 s/60 s): `uv run horosa-skill client check --client codex` names the missing keys and `client config --format codex --write ~/.codex/config.toml` merges the fix in place; `uvx` works in a terminal but a GUI client cannot start it -> GUI clients do not inherit your shell PATH, rerun `client config` (it now writes absolute paths) and `client check` reports `command_not_on_path`; upgrade -> `uv run horosa-skill upgrade` (skips the download when already current); uninstall -> `uv run horosa-skill uninstall` (dry-run by default).

More troubleshooting: if `github.com:443` is unreachable but `api.github.com` works (full recipe incl. mirrors and offline USB: [docs/INSTALL_RESTRICTED_NETWORK.md](./docs/INSTALL_RESTRICTED_NETWORK.md)), download the runtime via the assets API (`curl -s https://api.github.com/repos/Horace-Maxwell/horosa-skill/releases/latest` to find your platform archive's `assets[].id`, then `curl -L -H "Accept: application/octet-stream" -o runtime-archive https://api.github.com/repos/Horace-Maxwell/horosa-skill/releases/assets/<id>`) and run `uv run horosa-skill install --archive runtime-archive --sha256 <digest from runtime-manifest.json>` (any file name works — the installer recognises zip / tar.gz from the content; `--sha256` is optional but recommended). If the Java backend (:9999) will not come up — `doctor` reports `services:java_backend_not_running` — the runtime now degrades to **chart-only** instead of locking everything: 三式 ken (qimen/taiyi/jinkou), 神数, geomancy, tarot and the western chart family keep working while nongli/bazi/ziwei/liureng and time-cast flows error until it recovers; `doctor` attaches the captured Java boot error under `java_diagnostics` and `selfcheck` falls back to a chart-side probe. A known Windows cause is proxy/VPN/security software whose WFP filters block `java.exe` loopback (JDK 17's internal pipes prefer AF_UNIX with no TCP fallback on connect — see issue #14); stopping the service is usually not enough, disable it and reboot.

**Traditional Chinese output**: tick "繁體中文輸出 / Traditional Chinese output" in the Claude Desktop extension or Claude Code plugin settings, or set `HOROSA_OUTPUT_SCRIPT=zh-Hant` (`zh-Hant-HK` for Hong Kong forms; `setup --client <name> --output-script zh-Hant` writes it into the client config). Readable text (chart text, section titles, prompts, reports) is converted; echoed input, setting values, options and error codes stay as they are, so an AI that sends them back still matches. Unset = Simplified, byte-for-byte unchanged.

For stdio clients like Claude Desktop: `uv run horosa-skill serve --transport stdio`. Context-constrained clients can set `HOROSA_MCP_COMPACT=1` to expose only the 16 facades, or `HOROSA_TOOLSETS=astro,cn` to flatten just those domains (domains astro/predict/chart/cn/shenshu/other/export/knowledge, aliases western/chinese/reference/all/none; unknown values are ignored and named on stderr, in `horosa_agent_guidance`'s `server_profile` and in `doctor`; with no valid value at all only the facades + `horosa_tool_run` register — never silently the full surface; any effective filter also registers `horosa_tool_run`; facades always register). The clarification gate still applies.

### Let the dispatcher pick the technique

```bash
echo '{
  "agent_confirmed_settings": true,
  "clarification_notes": "User confirmed: born 1990-01-01 12:00 in Shanghai; asking now (2026-11-12 16:40, Shanghai); Horosa defaults.",
  "query": "Read my current situation with Qi Men and Liu Ren",
  "birth": {"date": "1990-01-01", "time": "12:00", "place": "Shanghai"},
  "context": {"date": "2026-11-12", "time": "16:40", "place": "Shanghai"}
}' | uv run horosa-skill ask --stdin
```

Qi Men and Liu Ren are cast for the moment of the question, so `context` carries "now" (date, time, place or zone + coordinates); without it the call is refused and asks for that moment — the birth data never stands in for it. `time_basis` in the result says which moment each technique used. A query that names no technique and fits several (e.g. 帮我算算今年运势, asking about the year in general) returns `dispatch.technique_choice_required` with the candidates.

### Call a single tool / read cited knowledge / parse export text

```bash
echo '{"agent_confirmed_settings":true,"clarification_notes":"sample chart, Shanghai defaults","date":"1990-01-01","time":"12:00","zone":"+08:00","lat":"31n14","lon":"121e28","gpsLat":31.2333,"gpsLon":121.4667}' \
  | uv run horosa-skill tool run chart --stdin
echo '{"domain":"qimen","category":"door","key":"休门"}' | uv run horosa-skill knowledge read --stdin
echo '{"technique":"qimen","content":"[起盘信息]\n参数\n\n[八宫]\n八宫内容"}' | uv run horosa-skill export parse --stdin
uv run horosa-skill export registry
```

> If an agent calls Qi Men / Tai Yi / Liu Yao with too few params and `/nongli/time` returns `200001 param error`, have it use `horosa_agent_guidance` to ask for date / time / timezone / lat-lon and defaults first; Horosa Skill also retries Horosa-compatible date formats against the Java endpoint so a backend format error isn't mistaken for an unavailable algorithm.

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Supported AI clients

`setup --client <client>` does the whole onboarding in one command (v0.38.0): network probe (5 s) → install / verify the
offline runtime → (with `--vectors`) prepare vector search → write the config (auto-located, only the horosa entry, nothing written when unchanged, the original kept as `.horosa-bak` before the first change, atomic replace keeping permissions; engine / data-dir variables set in your shell go into the entry's env) →
**install the horosa-agent skill into the skills folder that client reads** (v0.41.0; most clients read the shared
`~/.agents/skills`; `--no-skill` skips it, `--skill-dir` picks the folder) → doctor → re-read the file from disk → **start the server once over stdio with the exact command the client will run and count
the tools** → print next steps. On failure a structured envelope goes to stderr (`step` / `code` / `config_untouched` /
`backup_path` / `retry_command`) with exit code 2; failing before the config step guarantees `config_untouched: true`.
`client config` only prints a config without writing it:

```bash
uv run horosa-skill setup --client cursor                # one-command onboarding (25 clients, see the Works with table below)
uv run horosa-skill setup --client cursor --dry-run      # plan only: zero side effects
uv run horosa-skill client config --format claude-code   # print only: the `claude mcp add …` command
uv run horosa-skill client config --format codex         # config.toml snippet (with timeouts)
uv run horosa-skill client check                         # audit what each client ACTUALLY has (incl. whether the skill is installed and current)
uv run horosa-skill client skill --client codex          # install only the skill rules (hand-wired MCP; no --client = the shared folder)
```

The skill is the rule set agents read (clarify before calling / explain only from the returned snapshot / never hand-calculate);
before v0.41.0 only agents that opened this repo saw it. The wheel now ships a copy and `setup` installs it. An existing
folder of the same name is left alone when another tool manages it (a symlink, e.g. `npx skills`) or when horosa-skill did
not write it; a copy you edited is backed up as `horosa-agent.horosa-bak` before the update.

The repo root also carries 6 thin mirrors — `GEMINI.md` (Gemini CLI), `.github/copilot-instructions.md` (Copilot),
`.windsurf/rules/`, `.clinerules/`, `.cursor/rules/` (Cursor), `.agents/skills/horosa-agent/` (Codex / agentskills.io) — so those agents know the gate, the reading contract and the compact-surface `horosa_tool_run` call the moment they open the
repo; the single policy source stays [SKILL.md](./skills/horosa-agent/SKILL.md), whose "Shell-only agents" section
gives agents without MCP a pure-CLI contract (`tool run --input/--output`, exit codes, the gate flow).

### Works with

| Client | Transport | One-line setup | Default surface | Notes |
| :-- | :-- | :-- | :-- | :-- |
| **Claude Code** | stdio | `setup --client claude-code` (writes the project `.mcp.json` when the CWD has one, else runs `claude mcp add --scope user`) | full (136) | The repo ships a project `.mcp.json`; [guide](./horosa-skill/examples/clients/claude-code.md) |
| **Claude Code Plugin** | stdio | `/plugin marketplace add Horace-Maxwell/horosa-skill` → `/plugin install horosa@horosa-skill` | full (136) | Skill + MCP in one step; the plugin lives in `~/.claude/plugins/cache/horosa-skill/horosa/<version>/horosa-skill` — run `uv run --directory "<that dir>" horosa-skill install` once for the offline runtime (a `runtime.not_installed` error prints this command with the real path) |
| **Agent Plugins v1** (VS Code · Copilot CLI · Codex · Kiro · OpenHands · Qwen Code) | stdio | `copilot plugin install Horace-Maxwell/horosa-skill`; VS Code "Chat: Install Plugin From Source" with the repo URL; `qwen extensions install Horace-Maxwell/horosa-skill`; Kiro "Import power from GitHub" | compact (14) | Root `plugin.json` + `mcp.json` (spec 1.0.0): the command is `uvx` + the wheel pinned to this version, so **uv must be installed**; run `uvx --from <wheel> horosa-skill install` once for the offline runtime. Codex reads the same manifest via `codex plugin marketplace add Horace-Maxwell/horosa-skill` (not tested); OpenClaw / Claude Code keep using `.claude-plugin/` |
| **Official MCP Registry** | stdio (`.mcpb`) | Search `horosa` in any registry-backed client (Goose, Junie, Copilot `/mcp search`, PulseMCP and Glama all read it) | full (136) | Entry `io.github.Horace-Maxwell/horosa-skill`, listing each release's `.mcpb` only (sha256-pinned; clients verify it before install); from v0.41.0 every release is listed automatically once it goes public |
| **Claude Desktop** | stdio | `setup --client claude-desktop`, or install the `.mcpb` bundle | compact (16; untick "Compact tool surface" / `--surface full` for 136) | The `.mcpb` ships as a release asset |
| **Cursor** | stdio | `setup --client cursor` (or `client config --format cursor` for the official install deep link) | compact (14) | Cursor caps at ~40 tools globally and **drops the rest silently** |
| **VS Code (Copilot)** | stdio | `setup --client vscode` (writes the user-level `mcp.json`; or `client config --format vscode` for the `vscode:mcp/install` link) | compact (14) | 128-tool cap across all servers; the repo ships `.vscode/mcp.json` |
| **Codex** | stdio | `setup --client codex` (merges into `~/.codex/config.toml` in place, timeouts included) | compact (14) | Raise `startup_timeout_sec` (default 10 s) and `tool_timeout_sec` (default 60 s); per-tool inputSchema ≤ 5000 B (0.158 default budget, guarded here) |
| **Gemini CLI** | stdio | `setup --client gemini` | compact (14) | Tool names ≤63 chars + strict JSON Schema 2020-12 (the advertised layer already conforms) |
| **Windsurf → Devin Desktop** | stdio | `setup --client windsurf` (CLI key unchanged; writes Devin's MCP file — macOS/Linux `~/.config/devin/mcp_config.json`, Windows `%APPDATA%\devin\mcp_config.json`, project-level `.devin/mcp_config.json`; a legacy `~/.codeium/windsurf` Cascade config is merged in place) | compact (14) | Cascade was removed in 2026-09; Devin Local reads the Devin CLI MCP file; the legacy Cascade cap was 100 tools |
| **Cline** | stdio | `setup --client cline` | compact (14) | No tool search; the full surface is heavy |
| **Zed** | stdio | `setup --client zed` | compact (14) | Config root key is `context_servers` |
| **OpenCode** | stdio | `setup --client opencode` (writes `~/.config/opencode/opencode.json` (`mcp` key, the command as one array)) | compact (14) | default connect / call timeouts are shorter than a cold start or a 择日 scan; writes `timeout: 600000` |
| **Goose** | stdio | `setup --client goose` (writes `extensions` in `~/.config/goose/config.yaml` (Windows `%APPDATA%\Block\goose\config\`; only the horosa block)) | compact (14) | timeout is in seconds; writes 600 |
| **Kiro** | stdio | `setup --client kiro` (writes `~/.kiro/settings/mcp.json`; skill goes to `~/.kiro/skills`) | compact (14) | Kiro CLI waits 5 s for startup by default: run `kiro-cli settings mcp.initTimeout 120000` |
| **GitHub Copilot CLI** | stdio | `setup --client copilot-cli` (writes `~/.copilot/mcp-config.json` (with `tools: ["*"]` and `timeout`)) | compact (14) | passes only PATH: the env table carries HOME and both runtime roots; the probe runs in the same shape |
| **JetBrains Junie** | stdio | `setup --client junie` (writes `~/.junie/mcp/mcp.json`) | compact (14) | no timeout field: warm up with `horosa-skill runtime start` before first use |
| **Qwen Code** | stdio | `setup --client qwen` (writes `~/.qwen/settings.json` (comments kept)) | compact (14) | `discoveryTimeoutMs` defaults to 30 s; writes 120000 |
| **Kimi Code CLI** | stdio | `setup --client kimi` (writes `~/.kimi-code/mcp.json`) | compact (14) | strict JSON, one bad entry rejects the file; writes `startupTimeoutMs` / `toolTimeoutMs` |
| **Qoder** | stdio | `setup --client qoder` (writes `~/.qoder/settings.json`; skill goes to `~/.qoder/skills`) | compact (14) | the older Qoder IDE configures MCP only in its UI |
| **CodeBuddy** | stdio | `setup --client codebuddy` (writes the one file it actually reads (first existing of `~/.codebuddy/.mcp.json` → `mcp.json` → `~/.codebuddy.json`); skill goes to `~/.codebuddy/skills`) | compact (14) | timeouts only via env `MCP_TIMEOUT` / `MCP_TOOL_TIMEOUT` |
| **TRAE** | stdio | `setup --client trae` (writes no file: prints the `trae://…` import link (China edition `trae-cn://`) and paste-ready JSON; skill goes to `~/.trae/skills`) | compact (14) | caps ALL MCP servers combined at 40 tools; the command must not contain spaces |
| **Amp** | stdio | `setup --client amp` (writes the literal key `amp.mcpServers` in `~/.config/amp/settings.json`) | compact (14) | entries allow no extra fields (no timeout): warm up before first use |
| **Warp** | stdio | `setup --client warp` (writes `~/.warp/.mcp.json` (picked up on save)) | compact (14) | if Warp also auto-spawns Claude Code / Codex servers, the entry can appear twice |
| **Factory Droid** | stdio | `setup --client droid` (writes `~/.factory/mcp.json` (with `connectTimeout` / `timeout`)) | compact (14) | reloads automatically |
| **Augment Auggie CLI** | stdio | `setup --client augment` (writes `~/.augment/settings.json` (comments kept)) | compact (14) | the IDE extensions use their own settings panel, not this file |
| **Deep Code** | stdio | `setup --client deepcode` (writes `~/.deepcode/settings.json` (strict JSON; refuses a file with comments — Deep Code drops the whole file, API key included)) | compact (14) | tool calls are capped at a fixed 60 s, so long tools time out; startup timeout via `DEEPCODE_MCP_TIMEOUT` |
| **DeepSeek Harness (dsh)** | stdio | `setup --client dsh` (generates a standalone patch `~/.horosa/clients/dsh/horosa.cordis.yml`; enable it with `dsh web --patch <it>` — your `cordis.patch.yml` is never edited) | compact (14) | developer preview; the format may change |
| **OpenClaw / mcporter** | stdio | `client openclaw-setup --workspace ~/.openclaw/workspace` | full (136) | — |
| **Open WebUI · n8n · Dify** | streamable-http | `horosa-skill serve --host 0.0.0.0 --token <random>` | full (136) | [Guide](./horosa-skill/examples/clients/openwebui-streamable-http.md); a token is required off-loopback, and there is **no TLS** — put it behind a reverse proxy |
| **ChatGPT / claude.ai remote connectors** | streamable-http | As above, plus an **OAuth-terminating HTTPS gateway** (Cloudflare Access / oauth2-proxy) — both connectors speak OAuth only, this server offers a static Bearer token only, so the gateway exchanges the OAuth session for an injected `Authorization: Bearer <HOROSA_MCP_TOKEN>` | full (136) | **No hosted endpoint**; recipe: [guide](./horosa-skill/examples/clients/remote-connectors-oauth-gateway.md) |

`--surface full` / `--surface compact` overrides the default. `--launcher uvx-git` emits a
checkout-free command (`uvx --from "git+…#subdirectory=horosa-skill"`); `--launcher uvx` starts straight from PyPI.

### Platforms

| Platform | Offline runtime | Notes |
| :-- | :-- | :-- |
| macOS arm64 | ✅ published | Primary platform |
| Windows x64 | ✅ published | See [Windows notes](./docs/OFFLINE_RUNTIME_RELEASES.md) |
| Windows ARM (Snapdragon / Surface) | ✅ installs the x64 payload under emulation (since 0.38.0) | Java / Python / Node all run under Windows 11 x64 emulation (verified on GitHub's `windows-11-arm` runner); `install` reports `runtime.platform_emulated`, `doctor` reports `emulated: true` (`payload_platform: win32-x64`) |
| Linux x64 | ✅ official payload (since 0.56.0; glibc 2.28+) | Derived from the darwin seed on `ubuntu-latest` and proven by an `ubuntu-latest` matrix lane; Ubuntu 20.04+ / Debian 10+ / RHEL 8+ and similar. 0.55.0 and earlier: `install` installs only the platform-independent JS engine (needs Node.js >= 20.10), the rest via **gateway mode** (`HOROSA_SERVER_ROOT` / `HOROSA_CHART_SERVER_ROOT`); other Linux CPUs (arm64 …) also use the gateway |
| Intel Mac | ❌ no payload; JS engine installable (since 0.50.0) | The arm64 payload **cannot** run under Rosetta (its JDK/Python are native arm64); no x86_64 payload this round. `install` installs only the JS engine (needs Node.js >= 20.10); use gateway mode for the rest |

> `server.json` at the repo root is MCP Registry metadata, and `glama.json` names the maintainer of the [Glama listing](https://glama.ai/mcp/servers/Horace-Maxwell/horosa-skill) — regular users never edit either.

> Configured it but the client shows no horosa tools? Run `uv run horosa-skill client check` —
> it reads what each client **actually** has and names unexpanded placeholders, a missing
> `--transport stdio`, a moved checkout, and Codex's default timeouts.

For OpenClaw / mcporter, prefer the generator to avoid hand-editing JSON and paths:

```bash
cd horosa-skill
uv run horosa-skill client openclaw-setup --workspace ~/.openclaw/workspace
uv run horosa-skill client openclaw-check --workspace ~/.openclaw/workspace
```

> If `openclaw-check` passes and `horosa__...` tools appear in a real session but the agent trace still shows `clientToolCount: 0`, that's stale trajectory-stat noise — restart OpenClaw or open a new session; don't let the agent fall back to Shell / Python hand-computation.

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Credits: the bundled open-source ken engines

Qi Men Dun Jia / Tai Yi Shen Shu / Jin Kou Jue (and the Qi Men + Tai Yi inside the Three Styles) are computed by three open-source Python engines from **[kentang2017](https://github.com/kentang2017)**. Horosa wired them into its backend; Horosa Skill reuses the same compute path and ships them with the offline runtime:

- **kinqimen** (Qi Men Dun Jia) — MIT — <https://github.com/kentang2017/kinqimen>
- **kintaiyi** (Tai Yi Shen Shu) — MIT — <https://github.com/kentang2017/kintaiyi>
- **kinjinkou** (Jin Kou Jue) — MIT — <https://github.com/kentang2017/kinjinkou>

Full copyright and license text ships in `Horosa-Web/vendor/{kinqimen,kintaiyi,kinjinkou}/LICENSE` and is preserved on distribution.

**License attribution:** the three `ken` engines above are third-party MIT components (by kentang2017). Every other metaphysics implementation here — Tong She Fa, Decennials, and the `aiExport.js` formatting + headless adapters for Qi Men / Tai Yi / Jin Kou / Da Liu Ren / charts / progressions / horary / electional / Shen Shu — is **Horosa's own algorithm**, licensed under the root `GNU AGPL-3.0-only`. The traditional systems themselves (Jing Fang's eight palaces, Hellenistic decennials, etc.) are public knowledge and constitute no third-party copyright.

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Release & runtime strategy

The repo is intentionally split into three layers:

| Layer | Where | Role |
| --- | --- | --- |
| Public repo | GitHub repo | code, docs, CLI, MCP, tests, examples, packaging scripts |
| Maintainer packaging inputs | `vendor/runtime-source/` | large inputs to build the offline runtime (not in Git history) |
| End-user runtime | `~/.horosa/runtime/current` / `%LOCALAPPDATA%/Horosa/runtime/current` | the local runtime users actually execute after install |

This keeps the GitHub page clean, the Release assets complete, local execution offline, and the maintainer packaging flow independent of sibling directories. Further reading: [Offline Runtime Releases](./docs/OFFLINE_RUNTIME_RELEASES.md) · [Runtime Manifest Spec](./docs/RUNTIME_MANIFEST_SPEC.md) · [Repo Layout](./docs/REPO_LAYOUT.md).

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Repository layout

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/repo-en-dark.svg" />
  <img src="./docs/assets/readme/repo-en-light.svg" alt="Repository layout: the horosa-skill Python package, horosa-core-js, contracts, skills, vendor, docs and manifests" width="100%" />
</picture>

| Path | Description |
| --- | --- |
| [`horosa-skill/`](./horosa-skill) | Core Python package, CLI, MCP server, `horosa-core-js` (headless JS engines), tests, examples, release scripts |
| [`docs/`](./docs) | runtime spec, algorithm coverage, release docs, maintainer docs |
| [`vendor/`](./vendor) | local runtime packaging inputs |

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Verification checklist

After a fresh clone, to confirm "this isn't an empty shell", run this minimal set:

```bash
cd horosa-skill
uv sync
uv run horosa-skill install
uv run horosa-skill doctor                              # expect issues: []
uv run pytest -q                                        # 9224 passed; live integration tests auto-skip when services are down
uv run python scripts/run_benchmark.py                  # HorosaBench: registry-locked cases + dispatch / export parity / knowledge
uv run python scripts/run_full_self_check.py --rounds 1 # all-tool call / export / persist / retrieve / dispatch
```

The full self-check covers: each tool is callable → returns a uniform envelope → business techniques carry `export_snapshot` + `technique_card` → export text re-parses → the run is written to memory → `memory show/query` retrieves it → report JSON/DOCX/PDF generate and register artifacts → `horosa_dispatch`'s aggregation layer keeps sub-tool export contracts → OpenClaw / mcporter see the MCP tools and complete smoke/full check.

> **When auditing predictive / Shen Shu tools, don't read only the short preview.** Their Horosa-style body usually writes the natal chart first, then the return / progressed / annual / primary-direction / Shen Shu tables; a 1200-char prefix may show only the natal chart. Open the full artifact and check each `export_snapshot.sections` entry. See [`docs/EXPORT_AUDIT_GUIDE.md`](./docs/EXPORT_AUDIT_GUIDE.md).

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Is the output identical to Horosa?

"Identical to Horosa" means two things:

1. **Identical export structure** — business techniques generate a Horosa-style `export_snapshot.export_text`, parsed by `snapshot_parser` into `export_snapshot.sections`; the full self-check confirms no missing or unknown sections. The export contract (v19) mirrors the desktop app's aiExport v74 section-for-section.
2. **Identical compute path** — the Skill forbids agents from hand-computing charts with shell / Python / web search. Qi Men / Tai Yi / Jin Kou and the Qi Men+Tai Yi in the Three Styles are computed exclusively by the ken backend; the 14 Shen Shu by the kentang engines on the chart service; horary / electional / Balbillus by the vendored Horosa frontend engines — all same-source. The per-response `technique_card` reports the measured compute source and flags any mismatch with the declaration.

> Content fidelity was byte-checked: running Horosa's actual frontend builder on the same chart, the ages / aspects / promittors / significators are identical; only Persian Directed's hit dates differ by ≤1 day (moment's fractional-day truncation + JS↔Python float), which is astrologically negligible and documented (see [`horosa-skill/docs/v091-fidelity-spotcheck.md`](./horosa-skill/docs/v091-fidelity-spotcheck.md)). To prove a specific input matches the Horosa desktop UI field-for-field, put Horosa's golden snapshot for that input into fixtures and diff.

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## FAQ / boundaries

**Do I need to be online?** Only to install: the offline runtime (about 730 MB) is downloaded once from GitHub Releases, with resume and mirrors. After that, charts, place lookup and the record store all run on your machine, and nothing is uploaded.

**Why not just ask ChatGPT or Claude to cast the chart?** Language models get solar terms, true solar time and ephemeris positions wrong, and the mistakes are hard to spot. Here the Horosa engine computes and the AI only reads the result; missing birth data, place, time zone or school settings are asked for instead of guessed, and every result carries a technique card that says which settings were used and who computed it.

**Which systems are supported?** macOS (Apple silicon), Windows (x64) and, from 0.56.0, Linux (x64, glibc 2.28+) get the full offline runtime. Intel Macs, Docker and other Linux CPUs get the 7 MB JS engine (BaZi, Liu Yao, Da Liu Ren, tarot, almanac and more); the rest goes through the MCP gateway to a machine that has the full runtime. See [Quick start](#quick-start).

**Can I use it without installing?** Yes, through the [Horosa 星阙 plugin in ChatGPT](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b): free, no sign-up, 23 common calculation tools. The full 122 techniques, local memory and report export need this repo.

**Why isn't the release a pure cloud build?** Because the full runtime depends on locally maintained runtime sources and platform runtimes. Keeping the repo light is a goal, but the full runtime still needs reliable local packaging inputs — hence "light repo + heavy release + explicit verification".

**Why keep stressing `export_snapshot`?** Because one of the project's core values is "let the AI stably consume Horosa output". Without this contract the AI can only read loose text, and retrieval / comparison / write-back / evaluation all become brittle.

**Why keep both SQLite and JSON?** SQLite handles structured indexing and queries; JSON artifacts handle long-term archival — portable, diffable, reviewable.

**What's the most important quality signal?** Not badges or screenshots, but whether these five hold at once: tools really call · exports are really stable structured · every answer is really traceable to its technique and settings · results really persist and write back · benchmark / self-check / faithfulness evaluation really keep passing.

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Roadmap

- [x] 122 techniques offline, over MCP and CLI
- [x] Listed on the official MCP Registry; hosted ChatGPT plugin live
- [ ] Follow every new upstream Horosa release (ongoing)
- [x] Listed on PyPI (`uvx horosa-skill …`, since 0.53.1)

Feature requests are welcome in [Discussions](https://github.com/Horace-Maxwell/horosa-skill/discussions).

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Contributing

Issues, ideas in [Discussions](https://github.com/Horace-Maxwell/horosa-skill/discussions), and PRs following [CONTRIBUTING.md](./CONTRIBUTING.md) are all welcome.

<a href="https://github.com/Horace-Maxwell/horosa-skill/graphs/contributors"><img src="https://contrib.rocks/image?repo=Horace-Maxwell/horosa-skill" alt="Contributors" /></a>

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## Star History

<a href="https://star-history.com/#Horace-Maxwell/horosa-skill&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=Horace-Maxwell/horosa-skill&type=Date&theme=dark" />
    <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=Horace-Maxwell/horosa-skill&type=Date" width="100%" />
  </picture>
</a>

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

## More from the author

- **[FactPack](https://github.com/Horace-Maxwell/factpack)**: a self-hosted daily briefing agent that reads ~400 sources overnight and messages you one short, checked brief with links each morning.
- **Horosa 星阙 desktop workstation**: [Windows](https://github.com/Horace-Maxwell/Horosa-Windows) · [Mac](https://github.com/Horace-Maxwell/Horosa-MacOS) · [Linux (beta)](https://github.com/Horace-Maxwell/Horosa-Linux)
- **[UI-Studio](https://github.com/Horace-Maxwell/UI-Studio)**: the whole UI and UX process for coding agents, with checks you can verify

<div align="right"><a href="#readme-top">⬆ back to top</a></div>

<br/>

<div align="center">

<img src="./docs/assets/brand/horosa-icon-96.png" width="56" alt="The official Horosa (星阙) icon" />

<sub>Metaphysics tools, local first — in your own hands.</sub>

[![License](https://img.shields.io/badge/License-AGPL--3.0-1c1917?style=flat-square)](./LICENSE) [![Security](https://img.shields.io/badge/Security-Policy-ae5845?style=flat-square)](./SECURITY.md) [![Support](https://img.shields.io/badge/Support-Paths-3f658e?style=flat-square)](./SUPPORT.md) [![Contributing](https://img.shields.io/badge/Contributing-Guide-3e7c6f?style=flat-square)](./CONTRIBUTING.md) [![Citation](https://img.shields.io/badge/Citation-CFF-1c1917?style=flat-square)](./CITATION.cff)

</div>
