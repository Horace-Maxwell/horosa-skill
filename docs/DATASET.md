# Horosa chart dataset — every 时辰 from 1900 to 2099, cast by the engine

[中文说明在下面](#中文说明)

**Download**: [Hugging Face — Horace-Maxwell/horosa-chart-dataset](https://huggingface.co/datasets/Horace-Maxwell/horosa-chart-dataset) (two subsets, `bazi_birth` and `ziwei_birth`; about 1.8 GB).

Two tables of charts cast by the Horosa engine (the same code the MCP server and CLI run), one row per
date × 时辰 × gender:

Each table has 73,049 days × 12 时辰 × 2 genders = **1,753,176 rows**.

| Table | What a row holds |
| --- | --- |
| `bazi_birth` | four pillars, hidden stems, 十神, 神煞, 纳音, five-element scores, 格局 / 用神, 调候, 盲派 roles, 大运 list with start age |
| `ziwei_birth` | twelve palaces with every star, 四化, 长生, 五行局, 命主 / 身主, 子斗, and the 格局 the engine recognised |

Nothing in the files was computed by hand or by another library. Every value is what the engine returned; the
generator only chooses which parts to keep. The per-year flow tables (小运 and the nested 流年 inside each 大运)
were dropped because they made one 八字 result about 575 KB. Cast the chart again with the engine if you need them.

## How the charts were cast

- **Grid**: every day from 1900-01-01 to 2099-12-31; each 时辰 at its midpoint clock time
  (子 00:00, 丑 02:00 … 亥 22:00); male and female.
- **Place**: 120°E, 30°N, zone +08:00. At 120°E clock time equals local mean solar time. The midpoint keeps each
  slot an hour away from the 时辰 boundaries, so the equation of time (at most about 16 minutes) never moves a
  chart into the neighbouring hour.
- **Settings**: the Horosa defaults: true solar time, and 晚子时 counted as the next day.
- **Versions**: each table's `meta.json` records the horosa-skill version and the upstream Horosa commit.

## Columns

Both tables: `id`, `date`, `shichen`, `clock_time`, `gender`, and `data` (the kept engine result, as compact JSON).
For filtering without parsing `data`:

- `bazi_birth`: `year_pillar`, `month_pillar`, `day_pillar`, `hour_pillar`, `day_master`
- `ziwei_birth`: `life_palace`, `life_palace_main_stars`, `wuxing_ju`, `life_master`, `body_master`

Files are `year=<YYYY>.jsonl.gz`, one JSON record per line.

## What it is for

- Checking another calculator against Horosa, chart by chart.
- Statistics over the whole calendar: how often a 格局 appears, how 五行局 distribute.
- Training or evaluating models that read charts. A model should read a chart, not compute one: give it the
  engine's output, as the Horosa MCP tools do.

It holds no people. No birth data of any real person is in these files.

## License

The dataset is released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): use it for anything,
commercial use included, and credit "Horosa (星阙) / horosa-skill". The generator and the engine stay under the
repository's AGPL-3.0.

## Rebuild it

```bash
bash horosa-skill/scripts/start_vendored_instance.sh --with-java
cd horosa-skill
export HOROSA_CHART_SERVER_ROOT=http://127.0.0.1:8877 HOROSA_SERVER_ROOT=http://127.0.0.1:9977
uv run python scripts/gen_chart_dataset.py bazi_birth --start 1900 --end 2099 --out ../dataset --workers 6
uv run python scripts/gen_chart_dataset.py ziwei_birth --start 1900 --end 2099 --out ../dataset --workers 6
```

A rerun skips the years already written, so an interrupted run picks up where it stopped.
Slots that failed are listed in `<technique>/failures.jsonl`; `--repair` re-casts just those into their year files and leaves
only what still fails (connection errors are retried three times on the way; an engine refusal is not).

```bash
uv run python scripts/gen_chart_dataset.py ziwei_birth --out ../dataset --repair
```

## 中文说明

**下载**：[Hugging Face — Horace-Maxwell/horosa-chart-dataset](https://huggingface.co/datasets/Horace-Maxwell/horosa-chart-dataset)（`bazi_birth`、`ziwei_birth` 两个子集，约 1.8 GB）。

两张表：每一天（1900-01-01 至 2099-12-31）× 十二时辰 × 男女，用星阙引擎排出的八字盘和紫微盘，每张表 73,049 天 × 12 时辰 × 2 = 1,753,176 行。

- **全部由引擎算出**：生成脚本只挑字段，不算任何东西。去掉了逐年的小运、流年表（一张八字原始结果约 575 KB），要用就拿引擎重排。
- **排法**：每个时辰取中点钟点（子 00:00、丑 02:00 … 亥 22:00）；地点东经 120°、北纬 30°、东八区，这里钟表时就是地方平太阳时；
  取中点是为了离时辰边界一小时，均时差（最多约 16 分钟）不会把盘推进邻近时辰。设置用星阙缺省：真太阳时、晚子时归次日。
- **用途**：逐盘对照别家排盘；全历统计（格局出现频率、五行局分布）；训练或评测「读盘」的模型——模型只负责读，不负责算。
- **不含任何真人**：没有任何人的出生资料。
- **补跑**：失败的盘记在 `<技法>/failures.jsonl`；`--repair` 只重排这些、并回对应年份文件，仍失败的留在清单里（连接错误途中自动重试三次，引擎拒算不重试）。
- **许可证**：数据集用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)——随便用、可商用，注明出自「星阙 / horosa-skill」即可；生成脚本与引擎仍是本仓的 AGPL-3.0。
