"""西洋占星族输入：本命 / 印度 / 合盘 / 七政四余 / 占星地图 / 名人库 / 汉堡 / 泛音 / 巴比伦 / 龙头 / 迁移 / 世俗盘 / 骰子。"""
from __future__ import annotations

from typing import Any, ClassVar, Literal

from pydantic import Field, field_validator

from horosa_skill.astro_rulers import DRACONIC_HOUSE_MODES
from horosa_skill.auxlab_vocab import ZODIAC_UNUSED_CHART_KEYS
from horosa_skill.errors import bilingual
from horosa_skill.schemas.tools.base import (
    _LIFESPAN_METHOD_DESC,
    BirthInput,
    FlexibleModel,
    _AscRaModeKnob,
    _ChartDayBoundaryKnobs,
    _ChartDetailKnobs,
    _unadvertised,
)


def _read_life_events(tool: str, value: Any) -> Any:
    from horosa_skill.input_fields import field_validator_for
    from horosa_skill.western_vocab import life_events_parser

    return field_validator_for(life_events_parser(tool), "rectifyEvents")(value)


class AstroChartInput(BirthInput, _ChartDayBoundaryKnobs):
    """本命/盘面族（chart/chart13/chart12/hellen_chart）：在 BirthInput 上加 [寿命格局] 取主法。"""

    lifespanMethod: str | None = Field(default=None, description=_LIFESPAN_METHOD_DESC)


class NatalChartInput(AstroChartInput, _ChartDetailKnobs):
    """本命盘（chart）：盘面族输入 + [盘面细节] 五项口径与「当前表」（上游 v3.14.0）。十三分 / 十二分 / 希腊分盘仍用 AstroChartInput——
    上游 pipeline.js 的 CLASSICAL_SKIP_KEYS 不给它们挂按本命参数算的派生段，旋钮挂上去就是死键。"""


class IndiaChartInput(BirthInput):
    HSYS_FAMILY: ClassVar[str] = "india"  # 印占宫制索引表（astro_sidereal.INDIA_HOUSE_SYSTEM_LABELS）
    hsys: int | None = 0  # 印占宫制走 indiaHsys；本键只作 indiaHsys 缺席时的回退 = INDIA_HOUSE_SYSTEM_DEFAULT 0（整宫/Rashi）
    # 印度占星 (星阙 v2.6.4)：分宫制 4→全 24 制(indiaHsys 0–24)、黄道岁差 6→全 47(indiaAyanamsa)。
    # 印占恒星黄道引擎 pyswisseph，与西洋 siderealAyanamsa 共用 47 套岁差键。缺省 hsys=0(整宫)/lahiri。
    # 后端 webindiasrv 读 indiaHsys/indiaAyanamsa（亦兼容 hsys/ayanamsa/siderealMode）。
    indiaHsys: Any | None = None
    indiaAyanamsa: Any | None = None
    # 印占大扩容（星阙 v3.6.0）：KP 完整化 / SBC / 七新大运体系 / Ayurdaya / 纳迪 / Tajika / Prashna。
    # 后端 webindiasrv 已读这些键（本仓经 FlexibleModel extra 早已能透传），此处声明只为让 agent 看得见。
    dashaVariants: Any | None = Field(default=None, description="大运流派 21 开关（Vimśottarī/Kālachakra/Yogini… 的分派选项）。")
    dashaYearLength: Any | None = Field(default=None, description="大运年长档：五档（360日/365.25日/恒星年…）。")
    vargaVariant: Any | None = Field(default=None, description="分割盘(varga)流派：Parāśara / Jaimini 等口径。")
    karakaScheme: Any | None = Field(default=None, description="Chara Kāraka 取法（7/8 星制）。")
    yuddhaCriterion: Any | None = Field(default=None, description="行星战(graha yuddha)胜负判据。")
    # 上游 v3.11.0 挂载齿轮（techniqueMountSettings.js:1030-1039）：
    indiaExtraVargas: Any | None = Field(
        default=None,
        description="附加分盘（简表，最多 4 张）：如 [9, 7] 或 '9,7'。可选 2/3/4/7/9/10/12/16/20/24/27/30/40/45/60；每张只出宫头 + 星曜落宫 + 行星，进 [附加分盘] 段。缺省=只挂主盘。",
    )
    indiaTripataki: bool | None = Field(
        default=None,
        description="Tripataki 三旗盘（opt-in，后端多建 12 盘约 0.3–0.8s）：true 时产 [Tripataki 三旗盘逐月净分] 段（月心/土心逐月净分）。",
    )
    # 上游印度盘页 / 挂载齿轮（techniqueMountSettings.js:1000-1051 → IndiaChart.fieldsToParams :79-143）的其余口径：
    # 照常声明（校验 + MCP 扁平面收顶层键），不进 tools/list 广告层（预算）；值域词表见 agent_guidance。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({
        "dashaSystem", "indiaSchool", "dashaSeed", "sthiraStart", "transitDate", "tajakaYear", "annualChartType",
        "varshaLat", "varshaLon", "prashnaTime", "prashnaNumber", "prashnaMatter", "prashnaSchools",
        "prashnaCuspMode", "prashnaPrimaryHouse", "panelBasis",
        "indiaTransitPlanet", "indiaTransitKind", "indiaTransitDays",
    })
    dashaSystem: str | None = Field(default=None, description="大运体系（15 档，缺省 vimshottari）：决定 [大运Dasha] 段所列体系。")
    indiaSchool: str | None = Field(default=None, description="流派：parashari（缺省）/jaimini/tajika/kp/nadi/western_sidereal；未给岁差 / 宫制 / 大运体系时按派补预设。")
    dashaSeed: str | None = Field(default=None, description="大运起点：moon（缺省）/七政/节点/上升/特殊上升/副星。")
    sthiraStart: str | None = Field(default=None, description="Sthira 座运起座：lagna（缺省）| brahma。")
    transitDate: str | None = Field(default=None, description="过运日期 YYYY/MM/DD（缺省今日）。")
    tajakaYear: int | None = Field(default=None, description="年度盘年份（缺省当前年）。")
    annualChartType: str | None = Field(default=None, description="年盘口径：varsha（缺省）| tithi。")
    varshaLat: Any | None = Field(default=None, description="年盘异地纬度（须与 varshaLon 同给）。")
    varshaLon: Any | None = Field(default=None, description="年盘异地经度（须与 varshaLat 同给）。")
    prashnaTime: str | None = Field(default=None, description="问事起卦时刻 YYYY/MM/DD HH:mm:ss（给了才产 [问事 Praśna]）。")
    prashnaNumber: int | None = Field(default=None, description="KP 问时数 1–249（缺省 1）。")
    prashnaMatter: str | None = Field(default=None, description="所问事项（career/marriage/…）。")
    # 后端 webindiasrv._compute_prashna 读 `str(prashnaSchools).split(',')`：数组会被 str() 成 "['kp']" 而整段 KP 静默不算。
    # 上游页面同样是数组状态、下发前 `arr.join(',')`（IndiaChartMain.js:3441）→ runner 在下发前把数组并成逗号串。
    prashnaSchools: Any | None = Field(default=None, description="问事流派，逗号分隔：kp / parashari / tajika（缺省 kp）；数组照收、并成逗号串下发。")
    prashnaCuspMode: str | None = Field(default=None, description="问事宫始定法（缺省 asc_driven_placidus）。")
    prashnaPrimaryHouse: int | None = Field(default=None, description="问事主宫 1–12（缺省按事项）。")
    # 上游 359773e4 右栏取盘：画分盘（chartnum≠1）时 KP 意义者 / 卡拉卡 / 星战 / 补救 / 敌友 / 燃烧 / 月相等取哪张盘。
    # 🔴 缺省跟着上游改成「跟显示盘」——此前（v3.16.1）这些量恒取本命 D1；要旧结果传 d1。
    panelBasis: str | None = Field(default=None, description="画分盘时右栏各项取哪张盘：display 跟显示盘（缺省）| time_d1 | d1。")
    # 上游 v3.14.0 [穿界时刻]（行运页穿界表；挂载齿轮 techniqueMountSettings.js:1267-1276 的 indiaTransit* 三项，
    # 缺省 = utils/indiaExtraTables.js TRANSIT_DEFAULT_SELECTION）。起始日 = transitDate（缺省本盘时区的今天）。
    # 三键只进 /astroextra/transitevents，不进 /india/chart 请求体；词表 india_vocab.INDIA_TRANSIT_VOCABULARIES。
    indiaTransitPlanet: str | None = Field(default=None, description="[穿界时刻] 看哪颗星：all 七星（缺省）| Sun | Moon | Mercury | Venus | Mars | Jupiter | Saturn。")
    indiaTransitKind: str | None = Field(default=None, description="[穿界时刻] 事件：sign 入星座（缺省）| nakshatra 入星宿 | pada 入足 | kakshya 入 Kakshya。")
    indiaTransitDays: int | None = Field(default=None, description="[穿界时刻] 范围（自 transitDate 起的天数）：30 | 90（缺省）| 180 | 366；段内最多列 200 行。")

    @field_validator("panelBasis", mode="before")
    @classmethod
    def _panel_basis_vocabulary(cls, value: Any) -> Any:
        from horosa_skill.india_vocab import PANEL_BASIS
        from horosa_skill.input_fields import parse_with

        return parse_with(PANEL_BASIS, "panelBasis", value)

    @field_validator("indiaTransitPlanet", "indiaTransitKind", "indiaTransitDays", mode="before")
    @classmethod
    def _transit_vocabulary(cls, value: Any, info: Any) -> Any:
        from horosa_skill.india_vocab import INDIA_TRANSIT_VOCABULARIES
        from horosa_skill.input_fields import parse_with

        return parse_with(INDIA_TRANSIT_VOCABULARIES[info.field_name], info.field_name, value)


class PlanetCyclesInput(FlexibleModel):
    """行星周期：任意两星的合/冲时间轴（世运周期研究的骨架数据；无出生盘概念）。"""

    startYear: int | None = Field(default=None, description="起始年（缺省 1900）")
    endYear: int | None = Field(default=None, description="结束年（缺省 2100；区间上限 3400 年）")
    p1: str | None = Field(default=None, description="星一（英文名，缺省 Jupiter）：Jupiter/Saturn/Uranus/Neptune/Pluto/Mars…")
    p2: str | None = Field(default=None, description="星二（英文名，缺省 Saturn）")
    aspect: float | None = Field(default=None, description="相位角：0=合（缺省）/ 180=冲（任意角度亦可）")
    center: str | None = Field(default=None, description="坐标系：geo=地心（缺省）| helio=日心 | topo=站心")
    response_view: str | None = None

    # 星名 / 坐标系过词表（western_vocab.PLANET_CYCLE_VOCABULARIES）——后端对认不出的星名静默换木 / 土、坐标系换地心，
    # [周期配置] 行却照抄原值。
    @field_validator("p1", "p2", "center", mode="before")
    @classmethod
    def _cycle_vocabulary(cls, value: Any, info: Any) -> Any:
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import PLANET_CYCLE_VOCABULARIES

        return parse_with(PLANET_CYCLE_VOCABULARIES[info.field_name], info.field_name, value)


class IndiaRectifyInput(BirthInput):
    """印度（KP 法）出生时间校正：以给定时刻为锚，在 ±半窗内扫描候选并按判据打分排序。

    date/time 是**待校正的出生时刻锚点**；判据 = RP（Ruling Planets 命中）/ Pranapada /
    边界（gandanta 甘丹塔预警）+ 可选事件评分（rectifyEvents 录入后才参评）。
    输出证据与排序，是否采用由用户决定（上游免责声明原样带回）。
    """
    HSYS_FAMILY: ClassVar[str] = "india"  # 印占宫制索引表（astro_sidereal.INDIA_HOUSE_SYSTEM_LABELS）
    hsys: int | None = 0  # 同 IndiaChartInput：印占家族整宫缺省

    rectifyWindowMinutes: float | None = Field(default=None, description="扫描半窗（分钟），缺省 30，上限 240（锚点前后各半窗）")
    rectifyStepSeconds: int | None = Field(default=None, description="扫描步长（秒），缺省 60，上限 600；过粗会整段跳过 KP 子主（响应带步长诊断）")
    rectifyTopK: int | None = Field(default=None, description="返回候选榜条数，缺省 3，上限 10")
    rectifyRpSource: str | None = Field(default=None, description="RP 取法：anchor（缺省，按原始钟表时刻取 RP，无自指）|candidate（字面读法，自动消解自指）")
    rectifyEvents: list[dict[str, Any]] | None = Field(
        default=None,
        description="人生事件（可选，给了才参评）[{date, kind: marriage|wealth|children|career|illness|travel, label}]",
    )

    @field_validator("rectifyEvents", mode="before")
    @classmethod
    def _life_events(cls, value: Any) -> Any:
        return _read_life_events("india_rectify", value)
    indiaHsys: Any | None = Field(default=None, description="印占分宫制 0–24（缺省 0=整宫）")
    indiaAyanamsa: Any | None = Field(default=None, description="印占岁差键（缺省 lahiri，47 套同西洋 siderealAyanamsa）")
    # ↓ INDIA_RECTIFY_DEAD_KEYS：/india/rectify 不读（见常量注释）。照收、不广告、不下发、技法卡不回显，给了就在 warnings 说一声。
    tripataki: Any | None = Field(default=None, description="（校时不读）Tripatāki 三旗盘：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    prashnaTime: Any | None = Field(default=None, description="（校时不读）问事盘时刻：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    prashnaSchools: Any | None = Field(default=None, description="（校时不读）问事流派：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    prashnaMatter: Any | None = Field(default=None, description="（校时不读）问事事项：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    prashnaNumber: Any | None = Field(default=None, description="（校时不读）KP 问时数：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    prashnaCuspMode: Any | None = Field(default=None, description="（校时不读）问事宫始定法：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    prashnaPrimaryHouse: Any | None = Field(default=None, description="（校时不读）问事主宫：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    tajakaYear: Any | None = Field(default=None, description="（校时不读）Tājika 年盘年份：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    annualChartType: Any | None = Field(default=None, description="（校时不读）年盘口径：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    varshaLat: Any | None = Field(default=None, description="（校时不读）年盘异地纬度：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})
    varshaLon: Any | None = Field(default=None, description="（校时不读）年盘异地经度：请用 india_chart。", json_schema_extra={"x-horosa-hidden": True})


# india_rectify 的死键（上游 v3.13.2 @10fb75de 逐层核过，tests/test_india_rectify_dead_keys.py 对上游源看守）：
# 上游校时器把整套印度盘参数随校时参数一起发（IndiaChartMain.js:3721-3727 `fieldsToParams(…)` + rectify*），
# Java IndiaChartController.rectify（:47-75）走与 /chart 共用的 getParams（:77-244）照转这些键，
# 但 Python webindiasrv.rectify（:457-467）→ rectify_core（:85-422）只读 indiaHsys / indiaAyanamsa（:109-110）、
# rectify*（:113-119、:193）、zone / date / ad / time 与 IndiaChartKernel(d)（:122，内核不读这些键）。
# 这 11 键的读取方全在 /chart 那条路上：_compute_tajaka（:1290，:585 调）/ _compute_tripataki（:819，:594 调）/
# _compute_prashna（:917，:598 调）。→ 照收（老调用方传了不报错）、不广告（字段级 x-horosa-hidden）、
# 不下发（runners/western._run_india_rectify_tool）、技法卡不回显（reports/technique_card._FIELD_DEAD_FOR_TOOLS），
# 与宿占死键同一套；不同的是给了会在 envelope.warnings 说一声（它们曾在 tools/list 上广告过，调用方可能以为有效）。
INDIA_RECTIFY_DEAD_KEYS: tuple[str, ...] = (
    "tripataki", "prashnaTime", "prashnaSchools", "prashnaMatter", "prashnaNumber", "prashnaCuspMode",
    "prashnaPrimaryHouse", "tajakaYear", "annualChartType", "varshaLat", "varshaLon",
)


class RelativePartyInput(FlexibleModel):
    date: str
    time: str
    zone: str
    lat: str
    lon: str
    ad: int | None = 1
    name: str | None = None
    # v3.14.0 [八重合]：上游按两张命盘记录的性别定男方（utils/indiaExtraTables.js maleSideOf）。不给 = 性别不明。
    gender: Any | None = Field(default=None, description="性别（可选）：1/男/male | 0/女/female；只用来定 [八重合] 的男方。")


class RelativeInput(FlexibleModel):
    inner: RelativePartyInput
    outer: RelativePartyInput
    # 无头挂载 aiAnalysisContext.js:1228 `recordA.hsys ?? 1`（页面 AstroRelative.js:553 硬钉 0；缺省冲突跟无头路径）。
    hsys: int | None = 1
    zodiacal: int | None = 0
    siderealAyanamsa: Any | None = None
    relative: int | None = 0
    # 容许度设置随合盘走（上游 v3.14.0：AstroRelative.relativeClassicalParamsFromFields 加 chartOrbOverridesFromFields；后端
    # webmodernsrv 把 orbs / orbScale 灌进两盘、modern/chartcomp.cross_orb = 1° × 整体倍率决定跨盘相位 / 映点 / 中点接触的容许度；
    # 「关系量化」另调 /astroextra/relative，同带这两键——service/enrich._attach_relative_score）。声明而不广告（tools/list 预算）。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({"orbs", "orbScale", "ashtakootaMaleSide", "modes", "baziOptions", "ziweiOptions"})
    orbs: dict[str, Any] | None = Field(default=None, description="逐星容许度覆盖（星体 id → 度；两盘同一套，只影响各盘盘内相位）。缺省用默认表。")
    orbScale: float | None = Field(
        default=None,
        description="容许度整体倍率（缺省 1）：跨盘相位、映点 / 反映点、中点接触的容许度 = 1° × 倍率，「关系量化」的分数与连接表同认这个倍率。",
    )

    @field_validator("orbScale", mode="after")
    @classmethod
    def _orb_scale_positive(cls, value: Any) -> Any:
        # 后端 cross_orb 对非法倍率（≤ 0 / NaN / inf）静默按 1° 算（chartcomp.py:14-24）——在入口就拒。
        import math

        if value is None:
            return None
        if not math.isfinite(value) or value <= 0:
            raise ValueError(bilingual(f"orbScale 要是大于 0 的有限数（收到 {value!r}）", f"orbScale must be a finite number > 0 (got {value!r})"))
        return value
    # v3.14.0 [八重合]（Ashtakoota，/astroextra/ashtakoota）：哪张盘是男方。上游合盘页可在页内亲手改（AstroAshtakoota 的「男方」下拉），
    # 无头路径按记录性别（pair.js pairAshtakootaMaleSide → maleSideOf）；skill 里页内改 = 这个显式入参，不给 = 按 inner/outer.gender。
    ashtakootaMaleSide: str | None = Field(
        default=None,
        description="[八重合] 男方：inner（星盘 A）| outer（星盘 B）。不给 = 按两人的 gender 定；两人性别都不明或同性 = 星盘 A（上游同）。",
    )

    @field_validator("ashtakootaMaleSide", mode="before")
    @classmethod
    def _male_side_vocabulary(cls, value: Any) -> Any:
        from horosa_skill.india_vocab import ASHTAKOOTA_MALE_SIDE
        from horosa_skill.input_fields import parse_with

        return parse_with(ASHTAKOOTA_MALE_SIDE, "ashtakootaMaleSide", value)


    # 双人中式合参（上游 AI 助手 cast_relative 的 modes；service/runners/pair.py）。
    modes: list[str] | str | None = Field(
        default=None,
        description="要哪几门（可多选）：western 西洋合盘（缺省）| bazi 八字合婚对照（年命、四柱逐柱、两人地支合局、日柱夫妻宫、喜忌互补）| "
        "ziwei 紫微合盘对照（双方生年四化与命宫 / 身宫入对方宫位、命宫 / 夫妻宫主星）。后两门只列对照事实、不打分，纯本地计算。",
    )
    baziOptions: dict[str, Any] | None = Field(default=None, description="八字合婚用的起盘设置（两人同用；键同 bazi_birth，如 timeAlg / school / minggongMethod）。")
    ziweiOptions: dict[str, Any] | None = Field(default=None, description="紫微合盘用的起盘设置（两人同用；键同 ziwei_birth，如 sihuaSchool / yearBoundary / sanPan）。")

    @field_validator("modes", mode="before")
    @classmethod
    def _modes_vocabulary(cls, value: Any) -> Any:
        from horosa_skill.engine.pair_modes import parse_modes

        return parse_modes(value)


class GuoLaoInput(BirthInput, _AscRaModeKnob):
    # ascRaMode（_AscRaModeKnob，上游 v3.14.0）：只在赤仪宿度制（0/1/5/7/8，chart.displayCoord=equatorial）下生效——黄仪各环取黄经。
    hsys: int | None = 0  # 上游 GuoLaoChartMain.js:2345 genParams 恒 hsys 0（七政按地支宫域，不随 DefaultHouseSystem）
    # 七政起盘口径长尾键：照常声明（校验 + MCP 扁平面收顶层），不进 tools/list 广告层（词表见 agent_guidance）。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({
        "guolaoNodeMode", "guolaoTrueSolarTime", "guolaoNodeType", "guolaoLilithType",
        "guolaoAyanamsa", "guolaoTuibianMethod", "guolaoGufaPrecess", "guolaoEqTropicalAnchor",
        "guolaoLimitYearBoundary", "guolaoAspects", "guolaoAspectOrbs", "guolaoHiddenPlanets",
        "guolaoElectionWheel", "guolaoEleDynMode", "guolaoEleZiZheng", "guolaoElePlate", "guolaoEleLifeMode", "guolaoEleZuoShan",
    })
    # 宿度制（上游 GuoLaoChartStyle.js:19 缺省 0 荀爽距星——v3.13.0 由 2 改；值域 guolaoData.SU28_MODE_LABEL 0–8）。BirthInput 那个是 bool
    # （宿占用），这里放宽成 int —— 2–8 此前被 pydantic 拒；旧 true/false 照后端 parseSu28Mode 解释为 1/0。
    doubingSu28: int | bool | None = Field(default=None, description="宿度制 0–8（缺省 0 荀爽距星；2 回归今宿；4 恒星制；全表见 guidance）。")
    # 七政四余：Java /qizheng/moira 规则层入参 + 流年盘时刻。缺省与上游 UI 默认一致。
    guolaoLifeMode: str | None = Field(default=None, description="命度法：asc 上升（缺省）| yumao 日出 | gumao 遇卯 | cotrans 赤黄 | 子–亥自定。")
    guolaoBodyMode: str | None = Field(default=None, description="身宫法：taiyin（太阴落宫，默认）| youjin（逢酉·琴堂）| 指定地支。")
    moiraTransitDate: str | None = Field(default=None, description="流年盘日期 YYYY-MM-DD（[流年流曜] 段的流年时刻；缺省=今天）。")
    moiraTransitTime: str | None = Field(default=None, description="流年盘时间 HH:mm:ss（缺省 12:00:00）。")
    moiraRules: bool | None = Field(default=None, description="false=跳过 /qizheng/moira（不产 [虚实]/[本命化曜]/[流年流曜]，省一次流年铸盘）。")
    # 显示层口径（上游 v3.11.0 挂载齿轮 techniqueMountSettings.js:1159-1175；缺省 = 上游全局缺省
    # GuoLaoChartStyle.GUOLAO_DEFAULT_DISPLAY：gong / 古度限度法 / tong10 / 9）。四键逐字打印进快照并改段结构。
    guolaoLifeMasterMode: str | None = Field(default=None, description="命主取法：gong=宫主（缺省）| du=度主 | dudegrade=贬宫主专度主（果老）。改 [三主与化曜] 的命主与难仇恩用「度」行。")
    guolaoMinorLimitType: str | None = Field(default=None, description="行运法：''=古度限度法（缺省）| minor=小限 | month=月限 | tong=童限 | dongwei=洞微大限。改 [大限] 所附行运法结构与 [限法实算] 的实算行。")
    guolaoTongxianBase: str | None = Field(default=None, description="童限基数（行运法=tong 时生效）：tong10=通行十年（缺省）| gu9=古九岁 | xu11=虚十一。")
    guolaoLimitChildBase: int | None = Field(default=None, description="定童限：9=九年起（缺省）| 10=十年起。改 [大限] 首限年数与各限起讫岁、[限法实算] 的童限/限度。")
    # 上游页面显示偏好 horosaGuolaoDisplay.limitYearBoundary（GuoLaoInput.js:850；GuoLaoChartStyle.GUOLAO_LIMIT_YEAR_BOUNDARIES），
    # 无头复算读同一份全局偏好（_buildGuolaoSnapshotTextV2Core:2058 getStoredGuolaoDisplay）。
    guolaoLimitYearBoundary: str | None = Field(default=None, description="大限年界：gregorian 公历元旦（缺省，Moira）| lichun 立春 | dongzhi 冬至（本地节气表精算）。改 [大限] 首限起点与各限起讫年（立春前生人岁次上一年、冬至后生人下一年）。")
    # 七政相位显示偏好（上游页面显示偏好 horosaGuolaoDisplay.aspects / aspectOrbs / hiddenPlanets，GuoLaoChartStyle.js:355-407；
    # 无头复算同读 getStoredGuolaoDisplay → main/snapshot.js:1221 buildGuolaoAspectSection(result, _gDisp)）。只改 [相位]，
    # 挂载齿轮不收、快照也不印设置行（同上游）；缺省不下发 = 出厂（會衝刑合半合、内置容许度、全显示）。校验在 runners/guolao。
    guolaoAspects: list[str] | str | None = Field(default=None, description="[相位] 只列哪些七政相位：會 衝 刑 合 半合 半刑 四合 中任选（列表或逗号串；缺省 會衝刑合半合；[] = 不列，段为「无」）。")
    guolaoAspectOrbs: dict[str, Any] | None = Field(default=None, description="[相位] 各相位容许度覆盖 {相位: 0–30}（缺省内置 會12 衝6 刑3 合4 半合2 半刑1.5 四合1）。")
    guolaoHiddenPlanets: list[str] | str | None = Field(default=None, description="[相位] 不参与的曜（按盘面标签）：日 月 金 木 水 火 土 计 罗 炁 孛 天 海 冥 升 顶（也收 Sun / North Node 等 id）。")
    # 起盘口径（上游页面左栏 / 挂载齿轮 techniqueMountSettings.js:1123-1181；缺省 = GuoLaoChartStyle.js getStored* 缺省）。
    guolaoNodeMode: str | None = Field(default=None, description="罗计命名：northKetuSouthRahu 北计南罗（缺省）| northRahuSouthKetu 北罗南计（整盘换位）。")
    guolaoTrueSolarTime: str | None = Field(default=None, description="报时星太阳时：true 真太阳时（缺省）| mean 平太阳时 | off 钟表时。")
    guolaoNodeType: str | None = Field(default=None, description="罗计取法：mean 平交点（缺省）| true 真交点。")
    guolaoLilithType: str | None = Field(default=None, description="月孛取法：mean 平远地点（缺省）| true 真远地点。")
    # 上游 v3.16.0 [天星择日双轮]（挂载齿轮「天星择日」组，astroFields.js:490-505）：择时时刻 = 流年时刻（moiraTransitDate/Time）。
    # headless 无「七政页停在双轮盘式」这一页面状态 → 只在 guolaoElectionWheel=1 时出；其余各项空 = 上游七政页出厂值。
    guolaoElectionWheel: int | bool | str | None = Field(default=None, description="[天星择日双轮] 段：1 出 / 0 不出（缺省不出）。")
    guolaoEleDynMode: str | None = Field(default=None, description="双轮动盘：horizon 地平动盘（缺省）| quick 黄道动盘。")
    guolaoEleZiZheng: str | None = Field(default=None, description="双轮子正：true 正北（缺省）| magnetic 磁北（WMM 自动求磁偏）。")
    guolaoElePlate: str | None = Field(default=None, description="双轮二十四山盘：di 地盘（缺省）| tian 天盘 | ren 人盘。")
    guolaoEleLifeMode: str | None = Field(default=None, description="双轮立命时刻：sunrise 日出（缺省）| noon 正午 | sunset 日落。")
    guolaoEleZuoShan: float | str | None = Field(default=None, description="双轮座山度数（罗盘方位 0–359.99，缺省 0）。")
    guolaoAyanamsa: str | None = Field(default=None, description="恒星制岁差（仅宿度制 4）：47 制键，缺省郑氏。")
    guolaoTuibianMethod: str | None = Field(default=None, description="推变黄道术（仅宿度制 6）：jiyuan 纪元（缺省）| jintui 进退 | huiyuan 会圆。")
    guolaoGufaPrecess: int | bool | None = Field(default=None, description="古宿随岁差（仅宿度制 6）：0 钉死元时（缺省）| 1 东移。")
    guolaoEqTropicalAnchor: str | None = Field(default=None, description="赤道回归锚点（仅宿度制 7/8）：dongzhi 牛前冬至（缺省）| chunfen 春分。")


class ACGInput(BirthInput, _ChartDetailKnobs):
    # 占星地图（AstroCartoGraphy）：本命时刻的行星地理投影线（MC/IC 恒定经度、ASC/DESC 曲线、
    # 天顶点、偕升纬度带、线交点）。口径开关：mode=mundo 真黄纬（Jim Lewis 原版，默认）/zodiac
    # 黄道度；lsMode=great 大圆（默认）/rhumb 等角航线；geodetic 地理等价流派 sepharial（默认）
    # /mcrae/johndro，变体 longitude（默认）/ra。地图渲染属 UI，无头输出为结构化线表。
    mode: str | None = "mundo"
    lsMode: str | None = "great"
    geodetic: str | None = "sepharial"
    geodeticVar: str | None = "longitude"
    # 落点分析（v0.33.0 批 I-4，/location/acgpoint）：给 clickLat/clickLon（或 clickPlace 城市名，技法入口解析）时加产 [落点分析] 段。
    clickPlace: str | None = _unadvertised()
    clickLat: float | None = Field(default=None, description="落点纬度（十进制；给了 clickLat+clickLon 才产 [落点分析] 段：该地命中线/重置四角/敏感点）")
    clickLon: float | None = Field(default=None, description="落点经度（十进制，西经为负）")
    pointOrb: float | None = Field(default=None, description="落点命中容许度（度，缺省 2.0）")
    pointHsys: str | None = Field(default=None, description="落点/宫尖线宫制（缺省 placidus）")

    @field_validator("pointHsys", mode="before")
    @classmethod
    def _point_hsys_vocabulary(cls, value: Any) -> Any:
        # 后端 ACGraph.hsys_code 认不出的名静默按整宫（western_vocab.ACG_POINT_HSYS，上游 AstroAcg.js HSYS_OPTIONS）。
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import ACG_POINT_HSYS

        return parse_with(ACG_POINT_HSYS, "pointHsys", value)

    # 事件时刻（/location/acgevent）：给 eventKind 时加产 [事件时刻] 段（CCG 事件线时刻）。
    eventKind: str | None = Field(
        default=None,
        description=(
            "世运事件类型：solar_eclipse|lunar_eclipse|newmoon|fullmoon|aries_ingress|cancer_ingress|"
            "libra_ingress|capricorn_ingress（给了才产 [事件时刻] 段，返回 UTC 时刻）"
        ),
    )
    eventDirection: str | None = Field(default=None, description="事件查找方向：next（缺省）|prev")
    eventFromDate: str | None = Field(default=None, description="从哪一天找起 YYYY-MM-DD（缺省今天）")
    # 上游 AstroAcg.genParams（AstroAcg.js:347-371）的其余引擎口径 + CCG + 关系盘 + 快照图层：照常声明（校验 + MCP
    # 扁平面收顶层键），不进 tools/list 广告层（预算）；值域见 agent_guidance，后端认不出的值经 meta 回显比对后告警。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({
        "geodeticZero", "cuspLines", "coord", "posType", "horizon", "nodeType", "lilithType", "draconic", "harmonic",
        "vibration", "midpointMode", "lotsCustom", "asteroids", "ayanamsa", "stars", "ccgDate", "ccgTime", "ccgMix",
        "relMode", "relDate", "relTime", "relZone", "relLat", "relLon", "paranMode", "showLS", "showGeodetic",
        "showStarParans", "eclipse", "eclipseFilter", "climes", "climesObliquity", "showLots", "showTreasure",
    })
    geodeticZero: float | None = Field(default=None, description="地理等价 0°♈ 子午线（东经度；缺省流派默认）。")
    cuspLines: bool | None = Field(default=None, description="十二宫尖线（opt-in，按 pointHsys 宫制）。")
    coord: str | None = Field(default=None, description="坐标系：geo（缺省）| helio | topo。")
    posType: str | None = Field(default=None, description="位置类型：apparent（缺省）| true | j2000。")
    horizon: str | None = Field(default=None, description="地平：geometric（缺省）| apparent（折射）。")
    nodeType: str | None = Field(default=None, description="交点：mean（缺省）| true。")
    lilithType: str | None = Field(default=None, description="Lilith：mean（缺省）| true | intp | body。")
    draconic: str | None = Field(default=None, description="龙黄道：off（缺省）| mean | true。")
    harmonic: int | None = Field(default=None, description="谐波 H（1=关，缺省）。")
    vibration: bool | None = Field(default=None, description="Cochrane 5/7/9 振动线。")
    midpointMode: str | None = Field(default=None, description="中点线：zodiac（缺省）| mundo。")
    lotsCustom: str | None = Field(default=None, description="自定义阿拉伯点 'A,B,C[,sect]'。")
    asteroids: bool | None = Field(default=None, description="含小行星（Ceres/Pallas/Juno/Vesta/Eris）。")
    ayanamsa: str | None = Field(default=None, description="恒星黄道读数（47 制键；缺省回归）。")
    stars: bool | None = Field(default=None, description="固定星线（opt-in）。")
    ccgDate: str | None = Field(default=None, description="CCG 时间地图日期 YYYY-MM-DD（给了才画）。")
    ccgTime: str | None = Field(default=None, description="CCG 时刻（缺省 12:00:00）。")
    ccgMix: str | None = Field(default=None, description="CCG 口径：mixed（缺省）| transit | progressed。")
    relMode: str | None = Field(default=None, description="关系盘：davison | composite | synastry（须配 relDate）。")
    relDate: str | None = Field(default=None, description="B 盘出生日期 YYYY-MM-DD。")
    relTime: str | None = Field(default=None, description="B 盘出生时间（缺省 12:00:00）。")
    relZone: str | None = Field(default=None, description="B 盘时区（缺省随 A 盘）。")
    relLat: str | None = Field(default=None, description="B 盘纬度（缺省同 A 地）。")
    relLon: str | None = Field(default=None, description="B 盘经度（缺省同 A 地）。")
    paranMode: str | None = Field(default=None, description="快照交映子块：off（缺省）| lum | all。")
    showLS: bool | None = Field(default=None, description="快照含本地空间线子块。")
    showGeodetic: bool | None = Field(default=None, description="快照含地理等价线子块。")
    showStarParans: bool | None = Field(default=None, description="快照含固定星交映（须 stars）。")
    # 上游 v3.16.0 snapshotUiState（AstroAcg.js:281-283）：开着才进 [占星地图] 正文的两个 ◆ 子块（后端 lots 恒随盘回）。
    showLots: bool | None = Field(default=None, description="快照含阿拉伯点线子块（福点/精神点/古典点/自定义）。")
    showTreasure: bool | None = Field(default=None, description="快照含寻宝图评分（须落点 clickLat/clickLon）。")
    # 上游 v3.14.0 两层（AstroAcg.js ACG_PAGE_SETTINGS :148-151；词表 western_vocab.ACG_LAYER_VOCABULARIES ← utils/acgLayers.js）。
    # eclipse / eclipseFilter 是后端重算（ACGraph._eclipse → acg/eclipse_path.py），开了才下发；climes / climesObliquity 是快照
    # 图层（纬度由 vendored acgLayers 按最长昼推，黄赤交角取后端 meta.obliquity 或托勒密值）。都进 [占星地图] 段的 ◆ 子块。
    eclipse: str | None = Field(
        default=None,
        description="日食路径：off（缺省）| prenatal 出生前最近一次 | postnatal 出生后最近一次；开了才产 [占星地图] 的「◆ 日食路径」（食甚时刻 / 地点 / 食分 / 食带宽 / 中心线起止）。",
    )
    eclipseFilter: str | None = Field(default=None, description="日食路径食型：any 任何日食（缺省）| central 只找中心食（全 / 环 / 全环）；须配 eclipse。")
    climes: str | None = Field(
        default=None,
        description="气候带 / 纬圈：off（缺省）| klimata 七气候带 | parallels 托勒密纬圈（按最长昼推纬度）；开了才产 [占星地图] 的「◆ 七气候带 / 托勒密纬圈」。",
    )
    climesObliquity: str | None = Field(default=None, description="气候带用的黄赤交角：date 改进·出生时刻的值（缺省）| ptolemy 经典·托勒密值 23°51′20″；须配 climes。")

    @field_validator("eclipse", "eclipseFilter", "climes", "climesObliquity", mode="before")
    @classmethod
    def _acg_layer_vocabulary(cls, value: Any, info: Any) -> Any:
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import ACG_LAYER_VOCABULARIES

        return parse_with(ACG_LAYER_VOCABULARIES[info.field_name], info.field_name, value)

class AstrodataInput(FlexibleModel):
    # 名人星盘数据库（离线只读检索）：query 按姓名 / 条目 / 出生地 / 简介包含匹配，category 按分类过滤（出生地 / 生日 / 出生年 /
    # 日月升度数），rodden 按可信度评级过滤（AA/A/B/C/DD/X/XX，可传多个），personTitle 精确取单人详情（含可直接转排盘的出生数据）。
    # 纯查询不改结果 → 免确认门。
    # 下面这组筛选与上游 search_celebrities 同口径；性别叫 personGender，免得把存档里用户自己的 gender 当成筛选条件。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({"scope", "personGender", "birthYear", "sun", "moon", "asc", "categories", "sort"})
    query: str | None = None
    personTitle: str | None = None
    category: str | None = None
    rodden: str | list[str] | None = None
    birthYearFrom: int | None = None
    birthYearTo: int | None = None
    hasTimeOnly: bool | None = False
    limit: int | None = 20
    offset: int | None = 0
    scope: str | None = Field(default=None, description="query 查哪里：any 全部（缺省）/ name 只查姓名 / bio 只查简介。")
    personGender: str | None = Field(default=None, description="名人的性别：male / female。")
    birthYear: int | None = Field(default=None, description="出生年（恰为这一年）。")
    sun: str | None = Field(default=None, description="太阳星座（金牛 / Taurus / tau 均可）。")
    moon: str | None = Field(default=None, description="月亮星座。")
    asc: str | None = Field(default=None, description="上升星座（只查有出生时刻的）。")
    categories: list[str] | None = Field(default=None, max_length=8, description="多个分类取交集（分类全名）。")
    sort: str | None = Field(default=None, description="relevance（缺省）/ name / birth_asc / birth_desc。")

    @field_validator("scope", "personGender", "sun", "moon", "asc", "sort", mode="before")
    @classmethod
    def _known_filter(cls, value: Any, info: Any) -> Any:
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import CELEBRITY_VOCABULARIES

        return parse_with(CELEBRITY_VOCABULARIES[info.field_name], info.field_name, value)


class GermanyInput(BirthInput):
    predictive: bool | None = False
    # 量化盘口径（上游挂载齿轮 GERMANY_FIELDS → 显示口径 disp → AstroMidpoint.buildGermanySnapshotForFields；正文整份由那个函数出）。
    # 照常声明（校验 + MCP 扁平面收顶层键），不进 tools/list 广告层（预算）；说明见 agent_guidance options_keys。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset(
        {"school", "orb", "personalOrb", "strictFactors", "frames", "declination", "davison", "mpCoord",
         "transitAt", "showDiffList", "diffTargetAge", "saKey", "dialBase", "ephemStart", "ephemEnd",
         "showTnp", "showEastPoint", "showVertex", "focusFactor", "formula", "progressedAt",
         "partner", "showComposite", "showDavison"}
    )
    school: Literal["classic", "pure", "uranian", "cosmo"] | None = Field(
        default=None, description="汉堡流派：classic 原始汉堡（缺省）| pure 纯净派 | uranian 美国对称 | cosmo 宇宙生物学（不用虚星，缺省容许度 1.5°）。"
    )
    orb: float | None = Field(default=None, gt=0, le=10, description="中点容许度（°；缺省 1，选了流派用该派的值：pure 0.5 / cosmo 1.5）。")
    personalOrb: float | None = Field(default=None, gt=0, le=10, description="个人点容许度（°；缺省 1，选了流派用该派的值：uranian 1.5 / cosmo 5）。")
    strictFactors: bool | None = Field(default=None, description="严格汉堡因子集：true 剔黑月/紫气（缺省 false）。")
    frames: bool | None = Field(default=None, description="六宫框（[六宫框落宫] 段）：缺省 true（pure / cosmo 两派缺省 false）。")
    declination: bool | None = Field(default=None, description="赤纬平行/反平行接触：缺省 true。")
    # 星阙 v3.18.0 [叠盘接触]：对方因子落本命单点 / 中点轴；组合盘 / 戴维森盘是同一个叠盘对象的两个开关。
    partner: dict[str, Any] | None = Field(
        default=None, description="叠盘对象 {date,time,zone,lat,lon[,name]}：产 [叠盘接触]（对方因子落本命单点 / 中点轴）。"
    )
    showComposite: bool | None = Field(default=None, description="给了 partner 时另出 [组合盘]（两盘逐因子近中点）；缺省 false。")
    showDavison: bool | None = Field(default=None, description="给了 partner 时另出 [戴维森盘]（时空中点真实起盘）；缺省 false。")
    davison: dict[str, Any] | None = Field(default=None, description="旧键：= partner + showDavison:true。")
    # v3.13.0 挂载齿轮 GERMANY_FIELDS.mpCoord（techniqueMountSettings.js）→ germanyMidpointRequestParams 只在 ra/decl 时下发
    # /germany/midpoint（后端 germany/coord_midpoint.py 另算 coordMidpoints）→ 快照 [中点坐标] 段。lon/缺省 = 不成段。
    mpCoord: Literal["lon", "ra", "decl"] | None = Field(
        default=None, description="中点坐标：lon 黄经（缺省，不另成段）| ra 赤经 | decl 赤纬（后两者产 [中点坐标] 段）。"
    )
    # 星阙 v3.15.0 挂载齿轮 GERMANY_FIELDS「时间层」七键（AstroMidpoint.buildGermanySnapshotForFields）：给了才出段，缺省逐字同旧。
    transitAt: str | None = Field(default=None, description="行运时刻 YYYY-MM-DD[ HH:MM[:SS]]：产 [行运接触]（行运因子落本命单点 / 中点轴）。")
    showDiffList: bool | None = Field(default=None, description="差值表（太阳弧到期）：true 进 [汉堡学派要素]。")
    diffTargetAge: float | None = Field(default=None, ge=0, le=120, description="差值表目标年龄（岁；缺省 30）：命中的行标 ★到期 并排前。")
    saKey: Literal["naibod", "true", "oneDeg", "cardan"] | None = Field(
        default=None, description="太阳弧换算：naibod 均日弧（缺省）| true 真太阳弧（推运太阳 − 本命太阳）| oneDeg 1°/年 | cardan 59′12″/年。"
    )
    dialBase: float | None = Field(default=None, description="盘基：90（缺省）| 45 | 22.5 | 11.25（行星图 / 映点 / 公式求解 / 时间层各段；图形星历只认 90 / 45 / 22.5）。")
    ephemStart: str | None = Field(default=None, description="图形星历起 YYYY-MM-DD：与 ephemEnd 都给才产 [图形星历]（相隔 ≤366 天，超出截到起点后 366 天）。")
    ephemEnd: str | None = Field(default=None, description="图形星历止 YYYY-MM-DD。")
    # 星阙 v3.16.0 挂载齿轮新键（AstroMidpoint.uranianGearOverride / buildGermanySnapshotText）：缺省 = 逐字同旧。
    showTnp: bool | None = Field(default=None, description="TNP（八颗汉堡虚星）进不进盘面与读数：缺省 true；false = 中点 / 中点相位 / 折叠盘 / 行星图都剔虚星（白羊点照留）。")
    showEastPoint: bool | None = Field(default=None, description="东点（赤道上升）入点集：true 进折叠盘 / 行星图 / 映点 / 中点列表与汉堡要素（缺省 false）。")
    showVertex: bool | None = Field(default=None, description="宿命点入点集：true 同上（缺省 false）。")
    formula: str | None = Field(default=None, max_length=120, description="敏感点公式（如 日+月−火）：产 [公式求解]；空 = 不求解。")
    focusFactor: str | None = Field(default=None, description="聚焦因子 id（如 Sun / MC / Kronos）：公式命中与行星图只列含它的项。")
    progressedAt: str | None = Field(default=None, description="次限推运推至时刻 YYYY-MM-DD[ HH:MM[:SS]]：产 [次限推运接触]（一天 = 一年；推运因子落本命单点 / 中点轴）。")

    @field_validator("transitAt", "ephemStart", "ephemEnd", "progressedAt", mode="before")
    @classmethod
    def _germany_time_layer_dates(cls, value: Any, info: Any) -> Any:
        if value in (None, ""):
            return None
        import re

        text = f"{value}".strip()
        pattern = r"-?\d{1,5}-\d{1,2}-\d{1,2}([ T]\d{1,2}:\d{2}(:\d{2})?)?" if info.field_name in ("transitAt", "progressedAt") else r"-?\d{1,5}-\d{1,2}-\d{1,2}"
        if not re.fullmatch(pattern, text):
            raise ValueError(f"{info.field_name} 要 YYYY-MM-DD{'[ HH:MM[:SS]]' if info.field_name == 'transitAt' else ''}，收到 {value!r} / "
                             f"{info.field_name} must be a date{' (optionally with time)' if info.field_name == 'transitAt' else ''}.")
        return text

    @field_validator("saKey", mode="before")
    @classmethod
    def _germany_sa_key(cls, value: Any) -> Any:
        return "true" if value is True else value   # JSON 里写成布尔 true 也是「真太阳弧」

    @field_validator("partner", "davison")
    @classmethod
    def _germany_partner(cls, value: Any, info: Any) -> Any:
        missing = [k for k in ("date", "time", "lat", "lon") if value is not None and value.get(k) in (None, "")]
        if missing:
            raise ValueError(f"{info.field_name} 缺 {' / '.join(missing)} / {info.field_name} needs {', '.join(missing)}.")
        return value

    @field_validator("dialBase", mode="before")
    @classmethod
    def _germany_dial_base(cls, value: Any) -> Any:
        if value in (None, ""):
            return None
        try:
            number = float(f"{value}".strip())
        except ValueError:
            number = float("nan")
        if number not in (90.0, 45.0, 22.5, 11.25):
            raise ValueError(f"dialBase 只收 90 / 45 / 22.5 / 11.25，收到 {value!r} / dialBase must be 90, 45, 22.5 or 11.25.")
        return number

    # 上游 v3.11 [Q-442/T-405]「校时」页签（只读预览）：待校事件 → 太阳弧（Naibod）推进 MC/Asc 看是否触动本命因子。
    rectifyEvents: list[dict[str, Any]] | None = Field(
        default=None,
        description="校时预览事件（可选）：[{date:'YYYY-MM-DD', type:marriage|children|career|move|loss|accident|other, label}]；给了才产 [校时预览]（推进 MC/Asc 看是否触动本命因子，只预览不改盘）。",
    )

    @field_validator("rectifyEvents", mode="before")
    @classmethod
    def _life_events(cls, value: Any) -> Any:
        return _read_life_events("germany", value)


class HarmonicInput(BirthInput, _ChartDayBoundaryKnobs):
    # 调波盘 (harmonic chart) is a backend chart-extra computation (POST /astroextra/harmonic on the
    # Python chart service). harmonic = the H-number (1–360, 星阙 default 9); orb = conjunction orb.
    predictive: bool | None = False
    lifespanMethod: str | None = Field(default=None, description=_LIFESPAN_METHOD_DESC)
    harmonic: int | None = 9
    orb: float | None = 2.0

    # 1–360 整数，越界 / 非整数拒（tool.invalid_option）——此前 runner 静默夹成 H1 / H360（0、-3 → H1，1000 → H360）。
    @field_validator("harmonic", mode="before")
    @classmethod
    def _harmonic_range(cls, value: Any) -> Any:
        from horosa_skill.input_fields import field_validator_for
        from horosa_skill.western_vocab import parse_harmonic

        return field_validator_for(parse_harmonic, "harmonic")(value)


class BabylonInput(BirthInput):
    # 巴比伦占星（美索不达米亚天象体系）：恒星黄道 · 毕宿锚（Aldebaran = 金牛 15°）。
    # 本体系无十二宫位、无相位、无上升点——盘面是数据清单，解读装置是「位」(三分+日段) 与行星神性。
    # 派系口径直接改分至规范与「位」的落点 → 结果敏感，缺省不静默切换。
    predictive: bool | None = False
    scheme: str | None = Field(default=None, description="实位派系：swissA10（默认）/ systemA / systemB。")
    solstice: str | None = Field(default=None, description="分至规范：A10（春分白羊 10°）/ B8（春分白羊 8°）；缺省跟派系档。")
    # 真正的判读参数：
    dodecaVariant: str | None = Field(default=None, description="十二分变体：A（加于宫起点）/ B（加于点本身·楔文）；缺省跟派系档。")
    cubitDeg: float | None = Field(default=None, description="肘度（1 cubit 折合黄经度数），缺省跟派系档（2.2）。")
    # v3.11：era 进 [起盘信息] 纪元行（babylonAiSnapshot.js:219-221）；ephemerisSource 选 [数理星历] 木星阶梯/锯齿函数（:120）。
    # 不进 tools/list 广告层（预算），词表见 agent_guidance。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({"era", "ephemerisSource"})
    era: str | None = Field(default=None, description="纪元显示：seleucid 塞琉古 S.E.（缺省）| arsacid 安息（= S.E.−64）。")
    ephemerisSource: str | None = Field(default=None, description="数理星历位置源：swiss（缺省）| systemA 阶梯 | systemB 锯齿（木星）；缺省跟派系档。")


class DraconicInput(BirthInput, _ChartDayBoundaryKnobs):
    # 龙盘 (draconic chart)：把命盘各点黄经减去北交点黄经（POST /astroextra/draconic）。
    # 后端返回 {nodeLon, positions, conjunctions, chart}，chart 与 /chart 同形。
    predictive: bool | None = False
    lifespanMethod: str | None = Field(default=None, description=_LIFESPAN_METHOD_DESC)
    orb: float | None = 2.0
    # v3.13.1 龙盘「宫位口径」（AstroDraconicLab.js:19-25/69；后端 progressions.py:441 + Java AstroExtraController 白名单）。
    # 词表单源 astro_rulers.DRACONIC_HOUSE_MODES；缺省 whole 不下发（runner 只在 shift 时带键），不进广告层（预算）。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({"draconicHouses"})
    draconicHouses: str | None = Field(
        default=None,
        description="宫位口径：whole=整宫·随龙盘上升（缺省）| shift=本命宫头平移·保留分宫制（各星落宫与本命一致，只换星座）。",
    )

    @field_validator("draconicHouses", mode="before")
    @classmethod
    def _draconic_houses_known(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        text = f"{value}".strip()
        if text not in DRACONIC_HOUSE_MODES:
            raise ValueError(bilingual(f"draconicHouses 只能取 {'/'.join(DRACONIC_HOUSE_MODES)}（收到 {value!r}）",
                                        f"draconicHouses must be one of {'/'.join(DRACONIC_HOUSE_MODES)} (got {value!r})"))
        return text


class RelocationInput(BirthInput, _ChartDayBoundaryKnobs, _ChartDetailKnobs):
    # 重置盘 (relocation)：保留出生 UT，仅用新经纬重算十二宫与上升/中天（POST /astroextra/relocation）。
    # 行星黄经由 UT 决定故不变，宫位/角点随地点变 —— 迁居占星的标准做法。
    # 新地点必给：relocPlace（城市名，技法入口解析）或 relocLat + relocLon。后端缺省回退出生地 = 本命盘，所以没给就拒绝。
    relocPlace: str | None = _unadvertised()
    predictive: bool | None = False
    lifespanMethod: str | None = Field(default=None, description=_LIFESPAN_METHOD_DESC)
    relocLat: Any | None = Field(default=None, description="重置地纬度（如 51n30），或传 relocPlace 城市名")
    relocLon: Any | None = Field(default=None, description="重置地经度（如 0w07）")


class TransformChartInput(BirthInput, _ChartDayBoundaryKnobs):
    # 变换盘（上游 v3.14.0 辅盘页 AstroTransformLab / 无头 derivedLabsHeadless.js，POST /astroextra/transformchart）：
    # 把本命盘按一种规则换算成一张新盘。入参键 = 后端请求键（Java AstroExtraController 白名单同名）；值域单源
    # auxlab_vocab（对 vendored 上游 transformCharts.js 逐项锚定）。后端对认不出的变换静默退回倒置盘，所以在这里拒。
    # 广告层只留变换种类；四个专属选项声明而不广告（预算），全表在 guidance。
    predictive: bool | None = False
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset(
        {"transformPlanet", "transformShift", "transformHouse", "transformVariant", "lifespanMethod"}
    )
    lifespanMethod: str | None = Field(default=None, description=_LIFESPAN_METHOD_DESC)
    transformKind: str | None = Field(default=None, description="变换种类，33 种（缺省 inverted 倒置盘）；全表与各自选项见 guidance")
    transformPlanet: str | None = Field(
        default=None, description="基准星（叠置盘 / 行星中心盘 / 人格盘用）：Sun…Pluto 十星，缺省 Moon。"
    )
    transformShift: bool | None = Field(default=None, description="宫位同转（叠置盘用）：false 宫位与四轴不动（缺省）| true 随之旋转。")
    transformHouse: int | None = Field(default=None, description="对应本命宫头（受孕盘用）：1–12，缺省 1。")
    transformVariant: str | None = Field(
        default=None, description="口径（倒置盘 / 日升盘 / 九分盘 / 北交宫盘用）：improved 改进（缺省）| classic 经典（四轴留在本命）。"
    )

    @field_validator("transformKind", "transformPlanet", "transformHouse", "transformVariant", mode="before")
    @classmethod
    def _transform_option_known(cls, value: Any, info: Any) -> Any:
        from horosa_skill import auxlab_vocab as vocab
        from horosa_skill.input_fields import parse_with

        table = {
            "transformKind": vocab.TRANSFORM_KIND_VOCAB, "transformPlanet": vocab.TRANSFORM_PLANET_VOCAB,
            "transformHouse": vocab.TRANSFORM_HOUSE_VOCAB, "transformVariant": vocab.TRANSFORM_VARIANT_VOCAB,
        }[info.field_name]
        return parse_with(table, info.field_name, value)


class ZodiacSystemsInput(BirthInput):
    # 黄道制（上游 v3.14.0 辅盘页 AstroZodiacLab，POST /astroextra/zodiacsystems）：黄经不变，只换分段——各点落在所选版本
    # （十二段不等分 / 十三星座 / 十四星座）的哪一段、落哪个星座、银河黄道、上次与下次换星座、十三宫。
    # 后端一律回到回归黄经上分段（zodiac_systems._body_rows），宫制不参与：这三个域核心键不改结果，声明而不广告。
    predictive: bool | None = False
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset(ZODIAC_UNUSED_CHART_KEYS)
    zodiacVersion: str | None = Field(default=None, description="黄道版本，19 种（缺省 z13a 十三星座·甲本）；全表见 guidance")

    @field_validator("zodiacVersion", mode="before")
    @classmethod
    def _zodiac_version_known(cls, value: Any) -> Any:
        from horosa_skill.auxlab_vocab import ZODIAC_VERSION_VOCAB
        from horosa_skill.input_fields import parse_with

        return parse_with(ZODIAC_VERSION_VOCAB, "zodiacVersion", value)


# 世俗盘也吃的 F17 快照口径键（BirthInput 上「send:'never'——不进 /chart，只改导出段」的那组里，世俗盘正文真消费的部分：
# [信息] 互容接纳过滤 + [埃及历] 七轴；[古典·显赫计分] 四键不列——该段上游只在本命 astro 快照路径产，世俗盘无）。
MUNDANE_SNAPSHOT_KEYS: tuple[str, ...] = (
    "showOnlyRulExaltReception",
    "egypt_decanRuler", "egypt_decanAnchor", "egypt_decanNaming", "egypt_starClock",
    "egypt_calendarAnchor", "egypt_petosirisMod", "egypt_godEdition",
)


class MundaneInput(FlexibleModel):
    # 世俗盘：每个盘种在自己的时刻起盘（上游 regenMundane.resolveMundaneMoment）。入宫盘的时刻由 year + 入宫节气求出；
    # 新满月 / 日月食取 date + time 之前最近的一次；世运卜卦 = 问事时刻本身。year / date 缺了由 questions.place_fields_required 报。
    year: int | str | None = Field(default=None, description="年份：入宫盘的入宫年；mundaneType=region（地区盘）时为推运目标年（[地区盘推运] 盘龄 = year − 建置年）。")
    ingressTerm: str | None = "春分"  # 春分 / 夏至 / 秋分 / 冬至 (the four cardinal ingresses)
    date: str | None = Field(default=None, description="起课 / 问事日期 YYYY-MM-DD：世运卜卦（mundanehorary）必填；newmoon / fullmoon / solecl / lunecl 取这一刻之前最近的一次，cycles 与没给 regionKey 的 region 就在这一刻起盘；只看年份的盘种不用给。")
    time: str | None = Field(default=None, description="起课 / 问事时间 HH:mm（缺省 12:00）。")
    name: str | None = Field(default=None, description="地区名（region 没给 regionKey 时写进段头）。")
    lifespanMethod: str | None = Field(default=None, description=_LIFESPAN_METHOD_DESC)
    # 不给 → runner 按上游世运页缺省（+08:00、116e23 / 23n26）起盘并在 warnings 里说明（questions.ZONE_DOCUMENTED_DEFAULTS）。
    zone: str | None = None
    lat: str | None = None
    lon: str | None = None
    gpsLat: float | None = None
    gpsLon: float | None = None
    ad: int | None = 1
    hsys: int | None = 0
    tradition: bool | None = False
    mundaneType: str | None = Field(
        default=None,
        description="盘型：ingress（默认）/ newmoon / fullmoon / solecl / lunecl / cycles / solunar / vedicmundane / mundanehorary / region（地区盘，配 regionKey）。",
    )
    mhKind: str | None = Field(default=None, description="世运卜卦问类：war 战争（默认）/ weather 天候 / price 物价。")

    @field_validator("mhKind", mode="before")
    @classmethod
    def _mundane_horary_kind(cls, value: Any) -> Any:
        # vendored mundaneHorary.js 认不出的问类静默按 war（western_vocab.MUNDANE_HORARY_KIND）。
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import MUNDANE_HORARY_KIND

        return parse_with(MUNDANE_HORARY_KIND, "mhKind", value)

    solunarType: str | None = Field(default=None, description="恒星派入境盘型：capsolar（默认）/arisolar/cansolar/libsolar/caplunar/arilunar/canlunar/liblunar。")
    solunarWeights: str | None = Field(default=None, description="恒星派权重方案：scheme_a（默认）/ scheme_b（原始口径）。")
    solunarOrb: float | None = Field(default=None, description="角化容许度（默认 3°）。")
    vedicYear: int | None = Field(default=None, description="吠陀世运年份（缺省取 year）。")
    # 星阙 v3.15.0 挂载设置：吠陀世运入境盘 ingress_0 梅沙（缺省）/ ingress_90 夏 / ingress_180 秋 / ingress_270 冬；
    # 地区盘推运目标年（缺省取 year）。隐藏键，值域见 guidance。
    vedicEvent: str | None = Field(default=None, description="吠陀世运入境盘：ingress_0 梅沙入境·年度主盘（缺省）/ ingress_90 夏季盘 / ingress_180 秋季盘 / ingress_270 冬季盘；认不出报错。")
    regionTargetYear: int | str | None = Field(default=None, description="地区盘推运目标年（[地区盘推运] 的盘龄 = 目标年 − 建置年；缺省取 year）。")
    # 世运口径（上游页面设置 MundaneMain.js:519-526 + 吠陀世运 :1330-1340）与入宫盘的黄道口径：照常声明（校验 + MCP 扁平面
    # 收顶层键），不进 tools/list 广告层（预算）；值域见 agent_guidance。古典全局键（cazimiOrb…）经 request 整包透传进 /chart。
    ADVERTISE_HIDDEN: ClassVar[frozenset[str]] = frozenset({
        "mundaneRuleset", "mundaneOrbScheme", "mundaneIngressRule", "vedicDashaYearLen", "vedicFoundingYear",
        "vedicNatalAsc", "zodiacal", "siderealAyanamsa", "regionKey", "regionCandidate", "vedicEvent", "regionTargetYear", "name",
        *MUNDANE_SNAPSHOT_KEYS,
        # v3.14.0 行星周期盘型（mundaneType=cycles）的页面设置：世运周期表 15 键 + 年份 + Barbault 两键。
        "cycleTable", "conjKind", "meanTable", "flood", "cycleYear", "firdariaLevel", "firdariaYears", "profRate", "profBase",
        "dawrStart", "eraKind", "ingressPoint", "cycleVariant", "mpdKey", "weatherMonths", "cycleStartYear", "cycleEndYear",
        "bbSet", "bbHarm",
    })
    mundaneRuleset: str | None = Field(default=None, description="规则集：ptolemaic / medieval / modern（缺省）/ barbault；[定局·年主/盘主]（界/三分变体定年主）与 [地理分野]（数据集）随之。")
    mundaneOrbScheme: str | None = Field(default=None, description="受冲容许度覆盖：auto（缺省随规则集）/ moiety / by_aspect。")
    mundaneIngressRule: str | None = Field(default=None, description="入境主管制覆盖：auto（缺省）/ quarterly / aries_annual / capricorn_year。")
    vedicDashaYearLen: float | None = Field(default=None, description="世运大运年长：365.2425（缺省）/ 360。")
    vedicFoundingYear: int | None = Field(default=None, description="建国年（Muntha 敏感点用，须配 vedicNatalAsc）。")
    vedicNatalAsc: str | None = Field(default=None, description="建国盘上升星座键（aries…pisces）。")
    zodiacal: int | None = Field(default=None, description="黄道：0 回归（缺省）/ 1 恒星（配 siderealAyanamsa）。")
    siderealAyanamsa: str | None = Field(default=None, description="恒星黄道岁差制（zodiacal=1 时）。")
    # 地区盘（上游 MUNDANE_TYPES 'region' + divination/data/regionCharts.js 预置建置盘；MundaneMain.applyRegion :715-733）。
    regionKey: str | None = Field(
        default=None,
        description="地区盘建置盘键（mundaneType=region；不给就以 date / time / 地点为建置）：vendored regionCharts.js 预置 london_1066 / philadelphia_1776 / paris_1792；认不出的键报错并列出可选键。",
    )
    regionCandidate: str | None = Field(
        default=None,
        description="地区盘候选建置时刻键（a/b/c；缺省首候选 = 最通行者。philadelphia_1776：a 17:10 / b 02:13 / c 12:00；paris_1792：a 12:00 / b 09:00 / c 15:00；london_1066：a 12:00 / b 13:30）。",
    )
    # 行星周期盘型（mundaneType=cycles）的页面设置，上游 v3.14.0。键名照上游 utils/mundaneCycles.js 的 MUNDANE_CYCLE_SETTINGS
    # （页面设置库 horosa.mundane.cycles.v1）与 MundaneMain.js 的 MUNDANE_PAGE_SETTINGS（bbSet / bbHarm）；值域由 runner 交
    # JS 按引擎自带表（MUNDANE_CYCLE_TABLES / MUNDANE_CYCLE_OPTIONS / BARBAULT_SETS）校验，认不出即 tool.mundane_invalid_setting
    # ——后端对认不出的表 / 选项 / 谐波都是静默取缺省。只作用于 [世运周期表] / [Barbault 聚散指数] 两段。
    cycleTable: str | None = Field(
        default=None,
        description=(
            "世运周期表（[世运周期表] 段列哪一张，缺省 conjunctions）：conjunctions 大中小合 | meanConjunctions 平均大合 | turns 千年轮转 | "
            "firdaria 世运法达 | profections 世俗小限 | thousands 千年表 | worldYears 世界年表 | dawr 周期年表 | era 纪元小限 | "
            "parts 世俗希腊点 | revolution 年度回归 | weather 气象占 | lunations 默冬月相族 | directions 世俗主限。"
            "各表只认自己的选项（下列键），给了不起作用的键会在 warnings 里说明。"
        ),
    )
    conjKind: str | None = Field(default=None, description="大中小合·合：great 大合(木土，缺省) | middle 中合(火土) | lesser 小合(火木)。")
    meanTable: str | None = Field(default=None, description="平均大合·古表：table1（缺省）… table8（八张等差表，周期与每合进度各不同）。")
    flood: str | None = Field(default=None, description="千年轮转·洪水起点：a 公元前 3381 年起（缺省）| b 公元前 3102 年起。")
    cycleYear: str | None = Field(default=None, description="千年轮转 / 世运法达·年长：sidereal 恒星年（缺省）| solar 回归年 | world 世界年(365.2583 日)。")
    firdariaLevel: str | None = Field(default=None, description="世运法达·档：big 大(按座，缺省) | middle 中(75 年) | lesser 小(小期)。")
    firdariaYears: Any | None = Field(default=None, description="世运法达·列多少年：100 | 200（缺省）| 500 | 1000。")
    profRate: str | None = Field(
        default=None,
        description=(
            "世俗小限·速率（每座年数）：big 100 年 | great 80 年（缺省）| qisma 30 年 | solar 30.44 年 | middle20 20 年 | middle 10 年 | "
            "monarchy 5 年 | malefic 2.5 年 | lesser20 20 个月 | lesser 1 年 | degree 1 个月。"
        ),
    )
    profBase: str | None = Field(
        default=None,
        description=(
            "世俗小限·起点：greatSign 大合所在座（缺省）| greatAsc 大合年入白羊上升 | greatMc 大合年入白羊天顶 | changeSign 换组所在座 | "
            "changeAsc 换组年入白羊上升 | changeMc 换组年入白羊天顶 | ingress 入白羊。"
        ),
    )
    dawrStart: str | None = Field(default=None, description="周期年表·起点：a 1648 年起（缺省）| b 1660 年起。")
    eraKind: str | None = Field(default=None, description="纪元小限·纪元：hijra 伊斯兰纪元（缺省）| change 1980 年换组合。")
    ingressPoint: Any | None = Field(default=None, description="年度回归·入点（黄经度）：0 白羊（缺省）| 90 巨蟹 | 180 天秤 | 270 摩羯。")
    cycleVariant: str | None = Field(
        default=None,
        description="周期表算法档：improved 改进（缺省）| classic 经典。只对大合、世运法达小档、世俗小限的非天顶起点、气象占有差别。",
    )
    mpdKey: str | None = Field(default=None, description="世俗主限·时间键：Ptolemy 1°=1 日（缺省）| Naibod | Cardano | Umar。")
    weatherMonths: Any | None = Field(default=None, description="气象占·列几个月：3（缺省）| 6 | 12。")
    cycleStartYear: Any | None = Field(
        default=None,
        description=(
            "周期表起始年 / 年份（非 0 整数，公元前为负）：区间表（大中小合、平均大合）的起始年，年表（千年表、世界年表、周期年表、纪元小限、"
            "年度回归）的首年；缺省以盘面年份为中心 / 为首年。"
        ),
    )
    cycleEndYear: Any | None = Field(default=None, description="周期表结束年（非 0 整数；只有区间表大中小合 / 平均大合用，缺省盘面年份 + 后端默认跨度）。")
    bbSet: str | None = Field(default=None, description="Barbault 指数·慢星组合：slow5 五慢星 ♃♄♅♆♇（缺省）| outer3 仅外三星 ♅♆♇ | slow4 土外四星 ♄♅♆♇。")
    bbHarm: Any | None = Field(
        default=None,
        description="Barbault 指数·谐波 1–12（缺省 1 = 原指数；每对角距先乘 h 再折半圆：2 看合冲、3 看三分、4 看刑。上游页面下拉列 1–4，排盘引擎收 1–12）。",
    )
    # F17 快照口径键（与 BirthInput 同名同义、描述单源）：[信息] 互容接纳过滤 + [埃及历] 七轴。世俗盘正文是同一套本命段 builder，
    # 这些键此前未在本模型声明 → MCP 扁平面按广告签名静默丢弃（CLI / tool_run / request 整包不丢），见 test_mcp_flat_surface_keys。
    showOnlyRulExaltReception: Any | None = Field(default=None, description=BirthInput.model_fields["showOnlyRulExaltReception"].description)
    egypt_decanRuler: str | None = Field(default=None, description=BirthInput.model_fields["egypt_decanRuler"].description)
    egypt_decanAnchor: str | None = Field(default=None, description=BirthInput.model_fields["egypt_decanAnchor"].description)
    egypt_decanNaming: str | None = Field(default=None, description=BirthInput.model_fields["egypt_decanNaming"].description)
    egypt_starClock: str | None = Field(default=None, description=BirthInput.model_fields["egypt_starClock"].description)
    egypt_calendarAnchor: str | None = Field(default=None, description=BirthInput.model_fields["egypt_calendarAnchor"].description)
    egypt_petosirisMod: int | None = Field(default=None, description=BirthInput.model_fields["egypt_petosirisMod"].description)
    egypt_godEdition: str | None = Field(default=None, description=BirthInput.model_fields["egypt_godEdition"].description)


class OtherBuInput(BirthInput):
    tradition: bool | None = False
    # 骰子三颗（v3.15.0 同上游 DiceMain：星、座、宫各在自己的面数上等概率掷，系统随机源）：哪颗没给就由软件真随机掷，
    # 掷出的值随结果回传（data.dice / data.cast.replay）；给了就照用（重开同一盘 = 把三个值传回）。
    sign: str | None = Field(default=None, description="骰子·星座（Aries…Pisces）；不给 = 真随机掷。")
    house: int | None = Field(default=None, description="骰子·宫位（0–11，0 = 第 1 宫）；不给 = 真随机掷。")
    planet: str | None = Field(default=None, description="骰子·星体（不给 = 真随机掷；古典开着从 7 星 + 交点 / 暗月 / 紫炁池取，否则从 10 星 + 交点 / 暗月 / 紫炁池取）。")
    question: str | None = None
