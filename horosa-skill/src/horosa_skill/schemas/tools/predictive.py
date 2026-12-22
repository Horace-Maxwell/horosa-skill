"""推运族输入：返照 / 太阳弧 / 主限 / 小限 / 黄道释放 / 年龄点 / 各类推运 / 星历 / progextra 族 / 多重回归 / 129 年 / 波斯向运 / 法达 / 十年期。"""
from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field, field_validator

from horosa_skill.schemas.tools.base import BirthInput, _unadvertised


class PredictiveInput(BirthInput):
    predictive: bool | None = False
    # pdchart 界限显示开关（service 读 params.showPdBounds；agent_guidance 一直在文档里写它，schema 此前未声明 → MCP 扁平面丢弃）。
    showPdBounds: int | bool | None = None


class ProfectionInput(PredictiveInput):
    # [Q-105] 小限页 G9 年/月/日小限 + 多起点（上游 utils/profectionSummary.js，挂载齿轮 techniqueMountSettings.js:1359-1362）。
    profGrain: str | None = Field(default=None, description="[小限摘要]粒度：y 年（缺省）| m 月 | d 日")
    profStart: str | None = Field(default=None, description="[小限摘要]起点：asc 上升（缺省）| sect 区分光 | fortune 福点 | moon | mc")


class ZodiacalReleaseInput(PredictiveInput):
    # 上游 AstroZR.js ZR_BASE_POINTS / AI_MODE_ITEMS（挂载齿轮 techniqueMountSettings.js:1277-1285）。
    basePoint: str | None = Field(
        default=None,
        description="起算点：Pars Fortuna（缺省）/Pars Spirit/Pars Mercury…Pars Saturn/Asc/Desc/MC/IC/十二星座英文名",
    )
    aiMode: str | None = Field(default=None, description="输出层级：l1_all（缺省）| l2_in_l1 | l3_in_l2 | l4_in_l3")
    aiL1Idx: int | None = Field(default=None, description="钻取序号（0 起；aiL2Idx/aiL3Idx 同）")
    aiL2Idx: int | None = None
    aiL3Idx: int | None = None


class AgePointInput(BirthInput):
    # 年龄推进点 (Age Point / Huber): backend /predict/agepoint computes the whole age-point cycle from the natal
    # chart (no separate target time). Needs predictive on so the predict engine runs.
    # 上游 v3.13.0 四项口径（utils/agePointOptions.js；挂载齿轮 techniqueMountSettings.js:1496-1505，Java 白名单同名）。
    predictive: bool | None = True
    apMethod: str | None = Field(default=None, description="推进方式：koch Koch 宫·每宫 6 年（缺省）| equal5 等速·自上升每年 5°")
    apEvents: str | None = Field(default=None, description="事件：full 全部点 × 五种相位（缺省）| conj 只报合七星")
    apYear: str | None = Field(default=None, description="年长：tropical 回归年（缺省）| sidereal 恒星年")
    apMaxAge: int | None = Field(default=None, description="年限（岁）：72（缺省）| 100 | 120 | 144")


class DistributionsInput(BirthInput):
    # 界推运 (Distributions / 分配法): backend /predict/dist computes distributor (bound-lord) + partner periods
    # as the releaser moves through the bounds (界表随全局界系). Natal params only.
    # 上游 v3.13.0 四项口径（utils/distributionsOptions.js；挂载齿轮 techniqueMountSettings.js:1484-1493，Java 白名单同名）。
    predictive: bool | None = True
    distReleaser: str | None = Field(
        default=None,
        description="发放点：Asc 上升（缺省）| MC | Desc | IC | Sun…Pluto | North Node | Vertex | Pars Fortuna | Spirit | Syzygy",
    )
    distMethod: str | None = Field(default=None, description="时间算法：classical 上升时间（缺省）| exact 斜升差逐度 | qisma 每度 1 年")
    distYear: str | None = Field(default=None, description="年长：tropical 回归年（缺省）| egyptian 365 日 | julian 365.25 日")
    distYears: int | None = Field(default=None, description="年限：100（缺省）| 60 | 80 | 120 | 150")


_TARGET_DATE_DESC = "目标日期 YYYY-MM-DD（缺省=今天，上游同律）"
_MINOR_VARIANT_DESC = "小推运月长：synodic 朔望月/年（缺省）| sidereal 恒星月/年 | engine 引擎历史值"


class JaynesProgInput(BirthInput):
    # Jayne 赤纬推运 (v2.5.0): secondary progression to a target date, then declination parallels.
    predictive: bool | None = True
    targetDate: str | None = Field(default=None, description=_TARGET_DATE_DESC)
    targetTime: str | None = "12:00:00"
    orb: float | None = 1.0
    minorVariant: str | None = Field(default=None, description=_MINOR_VARIANT_DESC)


class VedicProgInput(BirthInput):
    # 恒星推运 Vedic (v2.5.0): progressions under the sidereal zodiac.
    predictive: bool | None = True
    targetDate: str | None = Field(default=None, description=_TARGET_DATE_DESC)
    targetTime: str | None = "12:00:00"
    orb: float | None = 1.5
    minorVariant: str | None = Field(default=None, description=_MINOR_VARIANT_DESC)


# ── 推运图族四法（上游 v3.13.0 之后 219d8a67：utils/directedFigures.js + 后端 astrostudy/directed_figures.py）──
# 设置名 = 上游挂载齿轮字段 = 星阙页保存键（techniqueMountSettings.js NEROMAN_FIELDS…MICHON_FIELDS），值域 = 齿轮选项；
# 缺省 = directedFigures.js *_DEFAULTS（= 后端缺省）。四法都按回归黄道算（后端 _natal_from_request 强制 zodiacal=0）——
# 黄道 / 岁差制只影响 [起盘信息] 的盘头文字，故不进广告层（照收）。口径旋钮全量见 horosa_agent_guidance。
_DIRECTED_TARGET_TIME_DESC = "目标时刻 HH:mm:ss（缺省 12:00:00）"
_DIRECTED_TROPICAL_ONLY = frozenset({"zodiacal", "siderealAyanamsa"})


class NeromanInput(BirthInput):
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = _DIRECTED_TROPICAL_ONLY | {"targetTime", "nerK", "nerT0", "nerKeepDec", "nerOrb"}
    predictive: bool | None = False
    targetDate: str | None = Field(default=None, description=_TARGET_DATE_DESC)
    targetTime: str | None = Field(default=None, description=_DIRECTED_TARGET_TIME_DESC)
    nerK: float | None = Field(default=None, description="弧常数 K：1–5000（缺省 273.18）；弧 = K × ln(1 + 年龄 ⁄ t0)")
    nerT0: float | None = Field(default=None, description="出生前年数 t0：0.01–10（缺省 0.75 = 孕期）")
    nerKeepDec: bool | int | str | None = Field(
        default=None, description="换到赤道：false 按黄经度数（缺省）| true 保留本命赤纬（真实赤经减弧、赤纬不变）"
    )
    nerOrb: float | None = Field(default=None, description="演进对本命相位容许度：0.5 | 1（缺省）| 2 | 3（度）")


class BezzaFigureInput(BirthInput):
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = _DIRECTED_TROPICAL_ONLY | {"targetTime", "bezzaOrb"}
    predictive: bool | None = False
    targetDate: str | None = Field(default=None, description=_TARGET_DATE_DESC)
    targetTime: str | None = Field(default=None, description=_DIRECTED_TARGET_TIME_DESC)
    bezzaOrb: float | None = Field(default=None, description="接触窗（当前弧 ±）：0.5 | 1（缺省）| 2 | 3 | 5（度）")


class JayProfectionInput(BirthInput):
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = _DIRECTED_TROPICAL_ONLY | {"targetTime", "jayFrom"}
    predictive: bool | None = False
    targetDate: str | None = Field(default=None, description=_TARGET_DATE_DESC)
    targetTime: str | None = Field(default=None, description=_DIRECTED_TARGET_TIME_DESC)
    jayFrom: int | None = Field(
        default=None, description="逐年表起始年龄：-1 当前所在的十二年一轮（缺省）| 0 | 12 | 24 … 120（12 的倍数）"
    )


class MichonInput(BirthInput):
    # 双黄道与目标时刻无关（上游挂载齿轮不收目标日期）。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = _DIRECTED_TROPICAL_ONLY | {"michonOrb", "michonSwap", "michonEqual"}
    predictive: bool | None = False
    michonOrb: float | None = Field(default=None, description="容许度：0.5 | 1（缺省）| 1.5 | 2（度），距角离该族精确角在此以内才归族")
    michonSwap: bool | int | str | None = Field(default=None, description="守护：false 现代守护（缺省）| true 水金互换（金牛/天秤与双子/处女对调）")
    michonEqual: bool | int | str | None = Field(default=None, description="宫位：false 本盘宫制（缺省）| true 等宫（上升居第一宫正中）")


# ── 时主轮转十二法（上游 v3.14.0：utils/timeLordTables.js + 后端 astrostudy/timelord_tables.py，/astroextra/timelords）──
# 上游把它挂在推运图族（directedFigures.js 的 timelords 键），所以请求 / 排版 / 目标时刻都走同一条 runner。字段名 = 星运页保存键 =
# 挂载齿轮字段（techniqueMountSettings.js TIMELORD_FIELDS）；值域与缺省 = western_vocab.TIMELORD_VOCABULARIES（逐值锚 vendored 表）。
# 广告层只留方法 tlMethod 与目标日；其余十五个口径键只对各自的方法起作用（表在 horosa_agent_guidance 的 options_keys），一律隐藏。
_TIMELORD_HIDDEN = frozenset({
    "tlYearType", "tlMovingYear", "tlTurnStart", "tlTurnOrder", "tlOrbMode", "tlAnnualDays", "tlAnnualOrder", "tlReleaser", "tlVariant",
    "tlNineTime", "tlNineReverse", "tlRateKind", "tlMovingStart", "tlDevBasis", "tlDiurnalMode",
})


class TimeLordsInput(BirthInput):
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = _DIRECTED_TROPICAL_ONLY | {"targetTime"} | _TIMELORD_HIDDEN
    predictive: bool | None = False
    targetDate: str | None = Field(default=None, description=_TARGET_DATE_DESC + "；月亮日一法不看目标时刻")
    targetTime: str | None = Field(default=None, description=_DIRECTED_TARGET_TIME_DESC)
    tlMethod: str | None = Field(
        default=None,
        description=(
            "方法：turn 轮主（缺省）| orb 轨主 | annual 年度分配 | quarters 月相四分 | monomoiria 月亮单度主 | moonnine 月亮九年 | "
            "nineparts 九分主 | moving 匀速点 | devages 发展年龄 | diurnal 周日象限 | lifetime 对数时标 | moondays 月亮日"
        ),
    )
    tlYearType: str | None = Field(
        default=None,
        description="年长（匀速点 / 年度分配 / 对数时标 / 月亮日以外各法）：solar 回归年（缺省）| sidereal | hellenistic 360 日 | abumashar | mashaallah | bija | bijaClassic",
    )
    tlMovingYear: str | None = Field(default=None, description="[匀速点]年长：sidereal 恒星年（缺省）| 其余同 tlYearType")
    tlTurnStart: str | None = Field(default=None, description="[轮主]起始星：asc 上升主（缺省）| hour 行星时主（昼夜不等时）")
    tlTurnOrder: str | None = Field(default=None, description="[轮主]次序：zodiac 本命黄经序（缺省）| astronomical 天文序 | chaldean 迦勒底序 | house 宫主序")
    tlOrbMode: str | None = Field(default=None, description="[轨主]走法：single 单轮十二年（缺省）| cycle 循环二十四年")
    tlAnnualDays: str | None = Field(default=None, description="[年度分配]子段天数：tableA 甲表（缺省，金 22 火 42 木 34）| tableB 乙表（金 33 火 36 木 30）")
    tlAnnualOrder: str | None = Field(default=None, description="[年度分配]子段次序：natal 本命黄经序（缺省）| return 当年返照盘黄经序")
    tlReleaser: str | None = Field(
        default=None, description="[月相四分]释放星：Moon（缺省）| Sun | Mercury | Venus | Mars | Jupiter | Saturn | Pars Fortuna | Pars Spirit | Syzygy 产前朔望",
    )
    tlVariant: str | None = Field(
        default=None, description="[月亮九年 / 九分主 / 发展年龄按宫位 / 周日象限 / 月亮日]算法：improved 改进（缺省）| classic 经典（传统算表写法）",
    )
    tlNineTime: str | None = Field(default=None, description="[九分主]时间：degree 度数 1° = 1 年（缺省）| ascension 上升时（极圈内不成立，改按度数并写明）")
    tlNineReverse: bool | int | str | None = Field(default=None, description="[九分主]子主：false 不反转（缺省）| true 首段子主反转")
    tlRateKind: str | None = Field(default=None, description="[匀速点]速率：condition 30°/年（缺省）| quadrant28 28 年一周 | age72 72 年一周")
    tlMovingStart: str | None = Field(default=None, description="[匀速点]起点：Asc（缺省）| MC | Sun…Saturn | Syzygy 产前朔望")
    tlDevBasis: str | None = Field(default=None, description="[发展年龄]分段：sign 按星座（缺省）| house 按宫位")
    tlDiurnalMode: str | None = Field(default=None, description="[周日象限]速率：five 每宫 5 年（缺省）| seven 每宫 7 年 | quadrant 四象限 90 年")

    # 十五个枚举键各一张词表（方法 / 选项的中文名也认：tlMethod='月亮九年' → moonnine，解读进 warnings）；认不出 → tool.invalid_option。
    # 上游 normalizeTimeLordOpts 与后端都会把认不出的值静默换成缺省（方法认不出 → 轮主），那是另一张表。
    @field_validator(
        "tlMethod", "tlYearType", "tlMovingYear", "tlTurnStart", "tlTurnOrder", "tlOrbMode", "tlAnnualDays", "tlAnnualOrder", "tlReleaser",
        "tlVariant", "tlNineTime", "tlRateKind", "tlMovingStart", "tlDevBasis", "tlDiurnalMode", mode="before",
    )
    @classmethod
    def _timelord_vocabulary(cls, value: Any, info: Any) -> Any:
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import TIMELORD_VOCABULARIES

        return parse_with(TIMELORD_VOCABULARIES[info.field_name], info.field_name, value)


# ── 上游 v3.11 星运四键（[Q-106/T-10] 星历/回归轴/产前朔望 + [#80] 回归黄道二次推运）──
# date/time/zone/lat/lon 恒是**本命盘**；上游请求体（AstroExtraCommon.chartParams）tradition/predictive 恒 false。
class EphemerisInput(BirthInput):
    predictive: bool | None = False
    startDate: str | None = Field(default=None, description="区间起 YYYY-MM-DD（缺省今天）")
    endDate: str | None = Field(default=None, description="区间止（缺省今天+90天）")
    includeTransits: bool | None = Field(default=None, description="列行运触发（缺省 true）")
    eclipseTimeMode: str | None = Field(default=None, description="食相时刻 max（缺省）|syzygy")
    # 后端本来就认 planets（页面没露出）。长区间里月亮的几百条会把 60 行的表占满，慢星一条也看不到 → 开成两个隐藏键，词表在 guidance。
    planets: Any | None = _unadvertised()
    transitPlanets: Any | None = _unadvertised()


class ReturnTimelineInput(BirthInput):
    predictive: bool | None = False
    startYear: int | None = Field(default=None, description="起始年（缺省今年）")
    count: int | None = Field(default=None, description="年数 1–40（缺省 12）")


class PrenatalSyzygyInput(BirthInput):
    predictive: bool | None = False


class ProgInput(BirthInput):
    predictive: bool | None = False
    targetDate: str | None = Field(default=None, description="目标日 YYYY-MM-DD（缺省今天）")
    targetTime: str | None = Field(default=None, description="目标时刻（缺省 12:00:00）")
    minorVariant: str | None = Field(default=None, description="小推运月长 synodic|sidereal|engine")


class PlanetaryArcInput(BirthInput):
    # 行星弧 (v2.5.0): directs the whole chart by the secondary-progressed arc of arcSource (default Moon).
    predictive: bool | None = True
    datetime: str | None = Field(default=None, description="目标时刻（缺省=明天此刻，上游同律）")
    asporb: float | None = 1.0
    arcSource: str | None = Field(default="Moon", description="弧源：Moon（缺省）/Sun/Mercury/Venus/Mars/Jupiter/Saturn")


class PlanetaryAgesInput(BirthInput):
    # 行星年龄 (v2.5.0): Ptolemy seven ages — reads the natal chart, marks the band of asOf (default: none).
    predictive: bool | None = False
    asOf: str | None = None


class BalbillusInput(BirthInput):
    # Balbillus 129年系统 (v2.5.0): 旺距削减主限 — reads the natal chart, splits life into recursive sub-periods.
    # 可调项 = 上游挂载齿轮（techniqueMountSettings.js:1473-1481，v3.13.0 起四项）→ vendored builder opts。
    predictive: bool | None = False
    startPlanet: str | None = Field(default=None, description="起始星：Sun（缺省）/Moon/Mercury/Venus/Mars/Jupiter/Saturn")
    yearType: str | None = Field(
        default=None,
        description="年制：solar 回归年（缺省）| sidereal 恒星年 | hellenistic 360 日 | abumashar | mashaallah | bija 365.2588 日 | bijaClassic 366.2564 日",
    )
    mode: str | None = Field(default=None, description="距离口径：nearest 最近角距（缺省）| forward 顺黄道距")
    subRule: str | None = Field(default=None, description="子限铺法：once 一轮不填满（缺省）| cycle 循环到父期末 | fill 末段填满")


class TriplicityRulersInput(BirthInput):
    # 三分主星推运 (星阙 v2.6.x): 区间光体所在座的三颗三分主星按昼夜换序，划分人生各阶段。纯前端切分本命盘。
    # 可调项 = 上游挂载齿轮（techniqueMountSettings.js:1237-1248）。
    predictive: bool | None = False
    system: str | None = Field(default=None, description="三分体系：Dorothean（缺省随本盘 triplicity）| Ptolemaic | PtolemaicWaterVariant")
    division: str | None = Field(default=None, description="划分法：thirds 三分（缺省）| halves 两分")
    lifespan: float | None = Field(default=None, description="寿命基准/年龄上限 30–120（缺省 75）")


class KeypointsInput(BirthInput):
    # 数字相位推运 (星阙 v2.6.x): 七星小年数 + 自释放点起第 k 座挂钩，凡年龄为 k 或小年倍数即激活。纯前端切分本命盘。
    predictive: bool | None = False
    mode: str | None = Field(default=None, description="释放点：soul 身·月亮起（缺省）| body 命·上升起")


class LunationPhaseInput(BirthInput):
    # 月相推运 (星阙 v2.6.x): 由本命日月黄经差 + 次限推进率(约12.19°/年)求推运八相时间轴。纯前端切分本命盘。
    predictive: bool | None = False


class ExtraReturnsInput(BirthInput):
    # 多重回归 (星阙 v2.6.x): 土/木/月交三体返照——逐体走后端 /astroextra/planetreturn 取最近数回返照日期。
    predictive: bool | None = False
    # 日月返照年表（v0.33.0 批 I-3，/astroextra/returns）：逐年太阳返照/首月返精确时刻 + 返照上升。
    timelineStartYear: int | None = Field(
        default=None,
        description="日月返照年表起始年（给了本参数或 timelineCount 才加产 [日月返照年表] 段；缺省取出生年）",
    )
    timelineCount: int | None = Field(default=None, description="年表年数（缺省 10，上限 40）")
    # 星阙 v3.15.0 挂载设置（buildExtraReturnsSnapshotText opts）：返照星体（十一体，缺省土 / 木 / 月交）与回数（缺省 5）。
    # 不进 tools/list（预算），词表在 guidance options_keys。
    erBodies: Any | None = _unadvertised()
    erCount: Any | None = _unadvertised()
    erAfter: Any | None = _unadvertised()   # 从这一天起找最近几次（上游只从出生数起、最多 12 回）


class YearSystem129Input(BirthInput):
    # 129年系统: seven planets each rule their 小年 (土30木12火15日19金8水20月25 = 129y). 上游 v3.13.0 起由前端
    # utils/yearSystem129.js 计算（vendored，horosa-core-js progextra）；四项口径 = 挂载齿轮 YEARSYSTEM129_FIELDS
    # （techniqueMountSettings.js:1509-1518，键带 ys129 前缀 = 页面保存键）。
    predictive: bool | None = False
    ys129StartPlanet: str | None = Field(
        default=None, description="起始星：Sun（缺省）| sect 区分光体（昼日夜月）| Moon/Mercury/Venus/Mars/Jupiter/Saturn",
    )
    ys129Order: str | None = Field(default=None, description="次序：zodiacal 本命黄经递增（缺省）| chaldean 迦勒底序")
    ys129YearType: str | None = Field(
        default=None,
        description="年制：solar 回归年（缺省）| sidereal | hellenistic 360 日 | abumashar | mashaallah | bija 365.2588 日 | bijaClassic 366.2564 日",
    )
    ys129SubRule: str | None = Field(
        default=None, description="子限：days 日数法（缺省，不填满主限）| proportional 比例法 | equal 七等分",
    )


class PersianDirectedInput(BirthInput):
    # 波斯向运 (v2.5.0): symbolic 1°/year direction — every planet/point advances +1°/年, natal cusps fixed.
    predictive: bool | None = False
    # 指定日期向运盘（v0.33.0 批 I-2，/predict/persianchart）：给 datetime 时后端整铸该日向运盘
    # （27 directed 点 + 33 directed lots + 向运→本命相位命中），加产 [指定日期向运盘] 段。
    datetime: str | None = Field(
        default=None,
        description=(
            "目标日期 YYYY-MM-DD[ HH:mm:ss]：铸该日的波斯向运盘（directed 点位 + 向运→本命相位命中），"
            "加产 [指定日期向运盘] 段。缺省只出 1°/年应期表。Cast the directed chart at this date."
        ),
    )
    rateKey: str | None = Field(
        default=None,
        description="速率：persian 1°/年（缺省）| prophected 30°/年 | naibod 59′08″/年 | periodic 七龄周期律（十星各按所配年数走一周，交点与阿拉伯点不向运）；驱动应期表与指定日期盘",
    )
    direction: str | None = Field(default=None, description="方向：direct（缺省）| converse 逆向；驱动应期表与指定日期盘")
    maxYears: float | None = Field(default=None, description="应期年数（缺省 90；上游五档 50/90/120/150/200）")
    persianYear: str | None = Field(
        default=None, description="年长：solar 回归年（缺省）| sidereal 恒星年 | hellenistic 360 日 | bija | bijaClassic；定应期日期与当前向运年龄",
    )
    nodeRetrograde: bool | None = Field(default=None, description="交点按逆行处理（缺省 false，上游同默认）")


class FirdariaInput(BirthInput):
    predictive: bool | None = True


class DecennialsInput(BirthInput):
    predictive: bool | None = True
    startMode: str | None = "sect_light"
    orderType: str | None = "zodiacal"
    dayMethod: str | None = "valens"
    calendarType: str | None = "calendar_360"
    aiMode: str | None = "l1_all"

    # 五个口径旋钮各一张词表（western_vocab.DECENNIAL_VOCABULARIES；上游 utils/decennials.js 常量 + AstroDecennials
    # AI_MODE_ITEMS）。此前认不出的值静默回缺省（引擎 `x or 缺省` / `== 'chaldean' else 黄道序`），[十年大运设置] 却照抄原值。
    @field_validator("startMode", "orderType", "dayMethod", "calendarType", "aiMode", mode="before")
    @classmethod
    def _decennial_vocabulary(cls, value: Any, info: Any) -> Any:
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import DECENNIAL_VOCABULARIES

        return parse_with(DECENNIAL_VOCABULARIES[info.field_name], info.field_name, value)
    aiL1Idx: int | None = 0
    aiL2Idx: int | None = 0
    aiL3Idx: int | None = 0
