# 中式技法 notes (大六壬 / 奇门 / 金口 / 三式 / 数算 / 六爻 / 神数)

> 读者：AI 客户端。何时读：调用中式技法前，或解释其结果时。策略总纲：[`../SKILL.md`](../SKILL.md)。

## 大六壬 defaults

- Xingque-compatible default: `guirengType: 2`（星占法贵人）. Only use `guirengType: 0`
  （六壬法贵人）or `1`（遁甲法贵人）when the user explicitly requests that noble-person system or an
  existing saved case specifies it.
- The gate asks about 贵人体系 / 昼夜贵人; `defaults_accepted: true` (after the user accepts defaults) keeps `guirengType: 2`. 贵人 3（甲戊兼牛羊）/ 4（干合阳阴贵）
  are available too (v0.40.0).
- 起课 runs on the vendored 星阙 `LiuRengMain` engine: all **26 起课法** (`options.castMethod`, default `zheng`
  正时正将; `xuanshi` needs `xuanShiZhi`, `yanshu`/`baoshu` need `yanShuNum`), 换将 (`yueJiangMethod`), 分昼夜
  (`fenZhouYe`), 涉害 (`seHaiMethod`/`seHaiBoundary`/`shiRuKe`), 阴阳系, 年神序, 土旺衰, 十二长生五行 and `options.timeAlg`
  (0 = 真太阳时, default) — full list in `horosa_agent_guidance(tool_name="liureng_gods")` → `options_keys`.
  Unrecognised values fail with `tool.liureng_invalid_option` instead of silently falling back.
- `liureng_runyear`: `date`/`time` = the querent's birth, `guaDate`/`guaTime` = the casting moment.
- Exports mirror the upstream snapshot builder (tables, 起课法/换将/分昼夜 lines, [十二长生]/[大格]/[小局]/[参考]/[概览]) plus
  the 解读层 (常用神煞 / 毕法 / 占断向导 — the 占断向导 section appears only when `zhanCategory` ∈
  {hunyin/taichan/jibing/caiyun/…}); [三传] carries 递生递克 and the per-传 空/禄/马 badges.

## Casting for the moment of the question (“用当前时间起一个大六壬盘” and similar)

1. Take the current local date and time from your own context, and where the user is (ask if you do not know).
   The server never uses its own clock as the user's "now".
2. Direct tool: `date` / `time` / `place` = that moment and location, `question` = the user's words.
   `horosa_dispatch` / `horosa_hecan`: the same moment goes in `context`; birth data goes in `birth`
   (`time_basis` in the result says which moment each technique used).
3. Explain only from the returned sections. Never replace the call with a calendar script for 干支 / 天盘 / 四课 / 三传.

## 奇门遁甲 — defaults and routing (v0.40.0)

- 起局法 default = **置闰** (`qijuMethod: zhirun`, 星阙 `DunJiaMain` DEFAULT_OPTIONS); `chaibu` 拆补 / `maoshan` 茅山 /
  `wurun` 无闰 / `shuzi` 阴盘报数 (needs `shuziReportNumber`). `timeAlg` 0 = 真太阳时 (default): ken casts from the
  true-solar date parts, so 九宫 and 时柱 agree.
- Routing mirrors upstream `isQimenLocalRoute`: 非时家 (`paiPanType` ∉ {3,5}), 飞盘/混合, 报数, or any of the seven
  local-only settings non-default → the pan is computed by the local `calcDunJia` engine (not ken). The result says so:
  `data.route.local = true`, `compute_sources.pan = local_route_calcDunJia`. This is upstream's own choice, not a fallback.
- 金口诀 routes the same way: all five 流派/盘法 keys default → ken; any non-default → local `buildJinKouData`
  (`compute_sources.jinkou = local_route_buildJinKouData`; `timeBasis` then has no effect and a warning says so).
  地分 defaults to **auto = 占时支**; 贵人 default 0; 十二长生五行 default = day-stem element.
- 太乙: five 流派 axes via `options.school` (`jishen`/`wenchang`/`keJianChen`/`sanji`/`youshen`; `shijiCoord` was retired upstream in v3.16.1 and is ignored with a warning), `timeBasis`
  `direct` (default) / `trueSolar` — the 四柱 follow the chosen basis, like upstream.
  `yearBound` `pillar` (default) / `lunar` (年计 / 月计 count by the lunar year, no effect on 命法) and `dayConst` `sync` (default) /
  `literal` (日计 only: each school's printed constant) are stated in the snapshot when non-default.
- 金口诀 `schoolGuiTable`: `shiwu` (default) / `liuren` (same table as 大六壬 遁甲贵人) / `gejue` (the 贵人歌 reading, which was `liuren` up to v0.55.0).
- 八字 near a solar term: `jieqiFrame` `apparent` (default: 年柱 / 月柱 / 起运 compare the true-solar birth time with the term) / `absolute` (compare the
  clock time). When the birth is within about an hour of 立春 or another 节, say which one the chart used; the snapshot prints it as 「交节比较」.

## 奇门遁甲 — 法奇门 overlay sections

The qimen snapshot ends with 8 法奇门 sections:
`[六害总览] [化解方案] [八门化气大阵] [用神分论] [财富七要] [事业七要] [恋爱姻缘] [孤辰寡宿]`.
These are computed by the **JS formatting layer** (`DunJiaFaCalc`/`DunJiaFaDoc`) on top of the
kinqimen pan — they are not a backend feature gap; `pan.source == "kinqimen"` still holds. The
`[八门化气大阵]` section may include per-person 「生年干·姓名」 rows when the payload carries
`faRelatedPeople` (skill normalizes `{name, birth}` → year stem by 立春 boundary). 八神 display is
normalized `勾→虎 / 雀→玄`.

## 三式合一 / 统摄法

- `sanshiunited` composes 奇门 + 太乙 with the 大六壬 leg — expect all three parts. Per-leg settings: `qimen_options` /
  `taiyi_options` (or top-level `taiyiTimeBasis` / `taiyiYearBound` / `taiyiDayConst`) / `liureng_options` (castMethod locked to `zheng`, as upstream).
  Outer ring: `outerCoord` `ecliptic` (default) / `equatorial`; under `equatorial`, `ascRaMode` `improved` (default) /
  `classic` picks the ascendant RA that seats 第 1 宫 (the snapshot states it; otherwise `classic` is ignored with a warning).
- `tongshefa` export contract is exactly 本卦/六爻/潜藏/亲和 (najia/六合/升降 UI detail is
  intentionally out of scope).

## 数算 (canping / heluo)

- Computed fully in-process (vendored bazi chain + `lunar-javascript`) — no chart-service round trip.
- `timeAlg` default `0` = 真太阳时 (longitude + EoT correction, 星阙 default); `1` = clock time. Day-boundary switches
  default to 1/1 like every other 中式 tool (v0.40.0; the skill previously defaulted these three 数算 tools to clock time).
- 邵子 canping: `基础条文` is a real verse; `完整条文` may show the engine's `【条文待補充】`
  fallback — that is upstream-faithful (the id scheme isn't covered by the 6144-verse CSV), identical
  on macOS/Windows. Don't call it a bug and don't invent verses; the accurate 流年 table lives in
  `data.canping.series`.

## 六爻 (sixyao)

- Manual cast: `lines` = six objects bottom to top with coin values `6` / `7` / `8` / `9` (6 and 9 move), or `0` / `1`
  with `change`; or `gua_code` = a hexagram name (`火天大有`, `大有`, Traditional too) or a six-digit code. A cast that
  cannot be used (seven lines, unknown name) is refused, never replaced by a time cast. `data.cast_method` says which.
- No `lines` and no `gua_code`: the software casts **true-random** (星阙 v3.15.0, same as its `cast_random_case`):
  `castMethod` `yarrow` 大衍蓍草 (default) or `coins` 三钱, each line from the system random source. The six lines come back
  in `data.lines` / `data.cast.replay.lines` — pass them back as `lines` to reopen the same hexagram. `castMethod: "time"` casts
  **by the moment** with 星阙's own `buildTimeGua`: 上卦 = (年支序 + 农历月数 + 农历日数) % 8, 下卦 = + 时支序, 动爻 = % 6,
  where the 时柱 follows `timeAlg` (0 = 真太阳时, default). Same moment = same hexagram.
- The user gives something to cast from (numbers, words, dice, sounds, an object seen in a direction …): pass it, never cast
  at random instead. Numbers go in `numbers` (one or two = 报数, three = upper / lower / moving line). Everything else is
  `castMethod` + `castInput`, 18 methods with an example each in `horosa_agent_guidance {"tool_name": "sixyao"}` →
  `options_keys`. An input that cannot make a hexagram is refused with what is missing.
- The text ends with [梅花体用] / [梅花断语] / [梅花应期] — the same hexagram read by 梅花易数; `meihua` sets the topic, posture
  and signs noticed at the time.
- `gender` (求测人) only labels the chart; default 男, shown on the technique card as a default.
- 判读口径: `liuyaoSettings` (24 keys: 流派 `school`, 占类 `askType`, 用神 / 飞伏 / 旬空 / 神煞 …; see `options_keys`).
  [断诀命中] and [占类断语] depend on `askType` and these keys — the gate asks for them.

## 随机起卦（v3.15.0：一律真随机）

The cast is drawn from the **system random source** (never a pseudo-random formula), as in the 星阙 desktop pages. Every
cast — random or not — returns `data.cast` = `{method, random, source, replay}`: `replay` holds exactly the fields to pass
back (with the full `tr1-…` record) to reopen the same cast, no local memory needed. Deterministic modes stay available.

| tool | default | deterministic modes | reopen with |
| --- | --- | --- | --- |
| `sixyao` | `castMethod` yarrow (or coins) | `time`, `numbers`, `castMethod` + `castInput`, `lines`, `gua_code` | `lines` |
| `lingqi` | `seedMode` random | `time_seed` | `seed` or `counts` |
| `lingqian` | `seedMode` random | `time_seed` | `set` + `jiao` + `seed`, or `set` + `no` |
| `tarot` | `seedMode` random (1344-byte record) | `birth`, manual `seed` | `seed` |
| `geomancy` | `seedMode` random (192-byte record; dice/coins/sand/tablets same source) | `time_seed`, `seed`, `castNumbers` | `seed` |
| `jingjue` / `taixuan` | random (32-byte record) | `options.seedMode` `time_seed`, `options.seed` | `options.seed` |
| `wuzhao` | `ganzhi` 干支起例 (deterministic, as upstream); random modes day/hour/minute/tang/dunhuang/qian | — | `data.replay_options` / `castSeed` |
| `xiaochengtu` | dayan / yaoqian without seed | `seed`, `manualCounts` | `manualCounts` |
| `otherbu` 骰子 | roll whatever of planet / sign / house is missing | give all three | the three values |

A true-random record looks like `tr1-<hex>` (shown as 「真随机 xxxxxxxx…」). Records from the desktop app are accepted as
the seed too. Never make up a seed to "reopen" a cast — only pass back the one the tool returned.

## 神数 (14 tools)

- Gender is a required fact for 铁板 `tieban`, 邵子 `shaozi`, 北极 `beiji`, 南极 `nanji`, 蠢子 `chunzi`, 策天 `cetian`,
  七政四余钦 `qizhengkin`, 万化仙禽 `xianqin` and 神数正传 `zhengchuan` (except `xinyi`): ask, never assume.
- `date`/`time` input (split into engine fields internally), 晚子时 switches forwarded, and a **typed** `options`
  object per tool (keys and allowed values in `horosa_agent_guidance(tool_name=…)` → `options_keys`; unknown keys are
  reported in `data.params_ignored`, never silently forwarded). `cetian`/`qizhengkin`/`xianqin` also take `gender` +
  place. `wangji` (皇极经世) `xinyiMethod` accepts `datetime` (default) / `number` / `direction` / `character` / `none`.
- Display names follow 星阙's technique table: 荆诀 (jingjue), 神易数 (shenyishu), 鬼谷分定经 (fendjing), 蠢子数 (chunzi),
  万化仙禽 (xianqin).
- Some presets have conditional sections (tieban/chunzi/cetian may emit fewer than the full preset
  for a given input) — a few `missing_selected_sections` on real exports is expected there, like
  election.

## 神数正传 + 4 新占卦技法（上游 v3.5.0）

**共通铁律 · 冻结值**：这些技法的「课/局/卦/四柱」一经起出即为**冻结值**——改流派、改用宫、改十开关
只**重排判读**，绝不重起课/局/卦（重起 = 伪造一个用户没见过的盘）。改了起卦输入 = 另占新盘。

- **`zhengchuan` 神数正传**：`school` 五选一——`tieban` 铁板 / `shaozi` 邵子 / `dading` 大定 / `liuqin`
  六亲 / `xinyi` 铁算心易。除 `xinyi`（查询层，只需 item/sound/ke/gong/xqZhi/xqYushu）外，都需生辰
  （date/time/zone[+lon] + gender），四柱走 `/nongli/time` 权威口径（立春界年柱）；铁板/邵子异步载条文
  正文库。流派专属：shaozi `fatherAge`/`motherAge`/`yuan`；liuqin `askHourZhi`/`env`；dading `dadingYear`
  （所推流年，小运/大运/岁君自八字推运表派生，四柱仍以权威柱为准）。段随流派子集出、唯一恒出=起盘信息。
- **`xiaoliuren` 小六壬**：`nums=[月,日,时]` 三正整数显式起课，或按占时（date/time → 农历月/日/时支序）。
  `school` main 主流六宫（无五行生克，[生克]段如实标注）/ dao 道门九宫（含生克与拜解）。6 段严格。
- **`feigong` 飞宫小奇门**：`qiMode` hour 时支（默认，占时）/ manualZhi 选支 / manualNum 数取 / yearZhi 年支，
  + 日干支（占时自 `/nongli/time` 取）。命宫随 `mingAge`/`mingGender`；`koujing` 河魁口径 zheng/yi 两说。7 段严格。
- **`xiaochengtu` 小成图**：`qiguaFa` manual（上/下卦 up/lo + dongYaos）/ number（upNum/loNum + qiguaShu）/
  stock（open/close **字符串保末尾 0**）/ dayan 大衍 · yaoqian 摇钱（不给 seed / manualCounts 即**软件真随机**，回传
  `data.xiaochengtu.counts` 作 manualCounts 传回即原样重开）/ time（占时梅花卦）。
  `yongGong` 用宫 1-9 非5。[股市]段仅 stock 模式出。
- **`guice` 皇极轨策**：`qiguaFa` 十二法（time/baoshu/wushu/shengyin/zizhan/zhangchi/chicun/weiren/ziji/
  dongwu/jingwu/duanfa）+ 各法专属输入；十开关流派（school/yanshuFa/qiguaShu/shuXi/shiFang…）。起卦时刻
  （date/time）供元会运世/时方所需四柱。占事直断/演数/四位 恒出，余段随盘面/开关条件出。
