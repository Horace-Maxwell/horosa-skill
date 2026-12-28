"""中国占卜与三式族输入：大六壬、卦、奇门、太乙、金口诀、小六壬、飞宫、小成图、皇极轨策、神数正传、三式合一、宿占、天文地占、塔罗、灵棋经、六爻。"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import Field, field_validator

from horosa_skill.cn_vocab import cn_field_validator
from horosa_skill.schemas.tools.base import BirthInput, FlexibleModel, SeedText, _AscRaModeKnob, _unadvertised


class LiuRengGodsInput(FlexibleModel):
    date: str
    time: str
    zone: str
    lat: str
    lon: str
    gpsLat: float | None = None
    gpsLon: float | None = None
    # 日界：None=不发送 → Java /liureng/gods 缺省 1=23 点换日（= 上游出厂缺省 dayBoundary.js:39-45）；
    # 此前硬缺省 False 下发 → 六壬（及金口诀前置、三式合一六壬腿）静默按 24 点换日，与同盘奇门/太乙不同日柱。
    after23NewDay: bool | None = None
    # 晚子时时柱开关：None=不发送（沿用后端默认 1=时干按次日日干起子时）；显式 0/1 全链穿透。
    lateZiHourUseNextDay: int | bool | None = None
    yue: str | None = None
    isDiurnal: bool | None = None
    guirengType: int | None = 2
    ad: int | None = 1
    # 占断向导：上游据 zhanCategory 产出整个 [占断向导] 段（hunyin/taichan/jibing/caiyun/…）。
    # 此前 skill 没有这个入口，等于该段永远不出——补上即解锁。
    zhanCategory: str | None = Field(
        default=None,
        description="占断门类（hunyin 婚姻 / taichan 胎产 / jibing 疾病 / caiyun 财运 …）：驱动 [占断向导] 段。",
    )
    # 起课口径（上游 LIURENG_PAGE_SETTINGS：castMethod 26 法 + xuanShiZhi/yanShuNum、yueJiangMethod、fenZhouYe、
    # seHaiMethod、seHaiBoundary、shiRuKe、yearShenShaSort、yinyangSystem、tuWangShuai、wuxing、timeAlg）。
    # tools/list 字节预算吃紧：描述 ≤20 字，词表住 agent_guidance 的 options_keys；JS 按上游词表校验、认不出即报错。
    options: dict[str, Any] | None = Field(default=None, description="起课口径，见 guidance")
    # 问测人出生（星阙 v3.15.0 挂载设置，六壬 / 金口诀）：给了出生日期即按年差法推行年 / 本命支（tools/liureng.js
    # querentRunYearOf），喂起课法本命 / 行年各档、[行年] 段与金口诀属相 / 虚岁；已有行年（行年盘）时不用。说明在 guidance。
    querentBirth: str | None = _unadvertised()
    querentGender: Any | None = _unadvertised()

    @field_validator("querentBirth", mode="before")
    @classmethod
    def _querent_birth(cls, value: Any) -> Any:
        if value in (None, ""):
            return None
        import re

        text = f"{value}".strip()
        if not re.fullmatch(r"\d{1,4}-\d{1,2}-\d{1,2}", text):
            raise ValueError(f"querentBirth 要公历出生日期 YYYY-MM-DD，收到 {value!r} / querentBirth must be a YYYY-MM-DD birth date.")
        return text

    @field_validator("querentGender", mode="before")
    @classmethod
    def _querent_gender(cls, value: Any) -> Any:
        # 上游下拉 male（缺省）/ female；只认这两档与常见写法，认不出报错（不静默按男）。
        if value in (None, ""):
            return None
        key = f"{value}".strip().lower()
        if key in ("male", "1", "男", "m", "true"):
            return "male"
        if key in ("female", "0", "女", "f", "false"):
            return "female"
        raise ValueError(f"querentGender 只收 male / female（或 1 / 0、男 / 女），收到 {value!r} / querentGender must be male or female.")


class LiuRengRunYearInput(LiuRengGodsInput):
    gender: bool | None = None  # 行年男女起点不同，缺省不再是男，没给就拒绝（tool.missing_gender）
    guaYearGanZi: str | None = None
    guaDate: str | None = None
    guaTime: str | None = None
    guaZone: str | None = None
    guaLon: str | None = None
    guaLat: str | None = None
    guaAd: int | None = None
    guaAfter23NewDay: bool | None = None


class GuaNamesInput(FlexibleModel):
    name: list[str]


class GuaDescInput(GuaNamesInput):
    # 卦义查询（/gua/desc）只认六位码；卦名（全名 / 简名 / 繁体）按六十四卦表换成码，认不出的拒（cn_vocab.parse_gua_desc_names）。
    # 描述以前套了「当事人姓名（透传盘头）」的共用文案。
    name: list[str] = Field(description="卦名或六位卦码的列表，如 [\"乾\", \"既济\", \"111111\"]（不是人名）")
    @field_validator("name", mode="before")
    @classmethod
    def _hexagram_codes(cls, value: Any) -> Any:
        from horosa_skill.cn_vocab import parse_gua_desc_names

        return parse_gua_desc_names(value)


class GuaMeiyiInput(GuaNamesInput):
    name: list[str] = Field(description="经卦名或三位卦码的列表，如 [\"乾\", \"☰\", \"111\"]（不是人名）")
    # 梅花易数卦义（/gua/meiyi）只认三爻经卦码（初→上，1 阳）；卦名（乾 / 兌 / ☰ / qian）按引擎自己的码表换成码。
    # 此前别的写法（六爻码、重卦名、乱写）后端回 null、快照印「无」而 ok=true（v0.50.0 六爻同族清扫）。
    @field_validator("name", mode="before")
    @classmethod
    def _trigram_codes(cls, value: Any) -> Any:
        from horosa_skill.cn_vocab import parse_meiyi_names

        return parse_meiyi_names(value)


class QimenInput(BirthInput):
    # after23NewDay None=不发送（ken 权威引擎默认 1=23点起算次日日柱）；显式 0/1 直达 /qimen/pan 与 nongli 前置。
    after23NewDay: bool | None = None
    # 晚子时时柱开关：None=不发送（沿用后端默认 1=时干按次日日干起子时）；显式 0/1 全链穿透。
    lateZiHourUseNextDay: int | bool | None = None
    timeAlg: int | None = 0
    options: dict[str, Any] = Field(default_factory=dict)
    # 三式合一内部给奇门盘的展示时刻（displaySolarTime / isDiurnal）；用户不传。缺省 None：存档的 input 不再带一个空的 "context": {}。
    context: dict[str, Any] | None = None
    nongli: dict[str, Any] | None = None
    jieqi_year_prev: dict[str, Any] | None = None
    jieqi_year_current: dict[str, Any] | None = None
    # 法奇门「相关人员」(星阙 相关人员批)：[{name, yearGan}] 或 [{name, birth}]（birth=公历
    # YYYY-MM-DD[ HH:mm:ss]，skill 经 /nongli/time yearJieqi 按立春界解析年干）。提供后
    # [八门化气大阵] 段逐人多出「生年干·姓名」保护行；缺省不出该类行，段表不变。
    faRelatedPeople: list[dict[str, Any]] | None = None


class TaiyiInput(BirthInput):
    # after23NewDay None=不发送（ken 权威引擎默认 1）；显式 0/1 直达 /taiyi/pan 与 nongli 前置。
    after23NewDay: bool | None = None
    # 晚子时时柱开关：None=不发送（沿用后端默认 1=时干按次日日干起子时）；显式 0/1 全链穿透。
    lateZiHourUseNextDay: int | bool | None = None
    timeAlg: int | None = 0
    gender: str | int | None = None
    # 键：style / tn / timeBasis(direct|trueSolar) / gameTheory / sex / school{六轴}；词表住 agent_guidance options_keys。
    options: dict[str, Any] = Field(default_factory=dict, description="太乙口径（style/tn/timeBasis/school…）")
    nongli: dict[str, Any] | None = None


class JinKouInput(LiuRengGodsInput):
    diFen: str | None = None
    # 快照的贵人/占断层按性别取用（jinkou.js:59 读 payload.gender，Python 整包透传），
    # 但此前无人声明它 —— 能用、agent 却看不见。
    gender: str | int | None = Field(default=None, description="性别：1/男 或 0/女；影响贵人取用与占断行。")
    guirengType: int | None = None
    options: dict[str, Any] = Field(default_factory=dict)
    liureng: dict[str, Any] | None = None


class XiaoLiuRenInput(FlexibleModel):
    # 小六壬：三数起三传（主流六宫 main / 道门九宫 dao，dao 才有五行生克与拜解）。起课为【冻结值】——
    # nums=[月,日,时] 三正整数显式优先；缺 nums 则按占时正统起（date/time/zone+lon+lat → 农历月/日/时支序，
    # 前置 /nongli/time 派生）。askEvent=所问；showOneThree=道门是否列一↔三关系（默认列）。
    nums: list[int] | None = None
    school: str | None = "main"
    showOneThree: bool | None = True
    askEvent: str | None = None
    question: str | None = None
    # 占时起数所需（缺 nums 时必填）：
    date: str | None = None
    time: str | None = None
    zone: str | None = None
    lon: str | None = None
    lat: str | None = None
    ad: int | None = 1
    timeAlg: int | None = None
    # 晚子时双开关（占时影响时支序，见 references/late-zi.md）。
    after23NewDay: int | None = None
    lateZiHourUseNextDay: int | None = None
    # 流派一张词表（cn_vocab）——此前「道家」「bogus」都悄悄按主流六宫起。
    _vocab = cn_field_validator("xiaoliuren", "school")


class FeiGongInput(FlexibleModel):
    # 飞宫小奇门：时上起青龙·甲乘龙飞九宫。局为【冻结值】——起支 + 日干支一经定局即不重起。
    # 起支来源 qiMode：hour 时支（默认，占时）/ manualZhi 选支 / manualNum 数取 / yearZhi 年支；
    # 也可直接给已定 qiZhi。命宫随 mingAge/mingGender 重排；koujing=河魁口径（zheng 正 / yi 异两说）。
    qiMode: str | None = "hour"
    qiZhi: str | None = None
    zhi: str | None = None
    num: int | None = None
    yearZhi: str | None = None
    hourZhi: str | None = None
    dayGan: str | None = None
    dayZhi: str | None = None
    mingAge: int | None = None
    # 命主性别：同一个性别解析器（1 / 男 / male / 乾造…、0 / 女 / female / 坤造…）；缺省时读 `gender`，都没给按男（上游缺省）。
    # 此前只认字面 "female"：「女」「Female」「0」都按男排命宫。
    mingGender: int | str | None = None
    gender: int | str | None = _unadvertised()  # mingGender 的别名（同一解析器；两者不同 → tool.field_conflict）
    liuYueMonth: int | None = None
    koujing: str | None = "zheng"
    askEvent: str | None = None
    question: str | None = None
    # 占时起局所需（缺 dayGan/dayZhi 或 hour 模式缺 hourZhi 时）：
    date: str | None = None
    time: str | None = None
    zone: str | None = None
    lon: str | None = None
    lat: str | None = None
    ad: int | None = 1
    timeAlg: int | None = None
    after23NewDay: int | None = None
    lateZiHourUseNextDay: int | None = None
    _vocab = cn_field_validator("feigong", "qiMode", "koujing")

    @field_validator("mingGender", mode="before")
    @classmethod
    def _ming_gender(cls, value: Any) -> Any:
        from horosa_skill.input_fields import field_validator_for, parse_gender

        return field_validator_for(parse_gender, "mingGender")(value)


class XiaoChengTuInput(FlexibleModel):
    # 小成图：洛书九宫佈局·正旁推·四象·应期·股市研判。卦为【冻结值】——起卦一经起出即不重起。
    # qiguaFa：manual 手动(上/下卦 up/lo + 动爻 dongYaos) / number 两数(upNum/loNum + qiguaShu 天地数
    # tiandi/先天 xiantian) / stock 股价(open/close 字符串保末尾 0) / dayan 大衍蓍草 · yaoqian 摇钱（v3.15.0 同上游页面：
    # 不给 seed / manualCounts 即以系统随机源当场起卦，回传 counts 作 manualCounts 传回即原样重开）/ time 占时梅花卦
    # (date/time → 年支序+月+日=上数、+时支序=下数)。yongGong 用宫(1-9 非5)。
    qiguaFa: str | None = "manual"
    up: str | None = None
    lo: str | None = None
    dongYaos: list[int] | None = None
    upNum: int | None = None
    loNum: int | None = None
    qiguaShu: str | None = "tiandi"
    open: str | None = None
    close: str | None = None
    seed: int | None = Field(default=None, description="大衍 / 摇钱的确定性种子（可选）；不给即真随机。")
    manualCounts: list[int] | None = Field(default=None, description="大衍 / 摇钱六爻之数（6/7/8/9，初→上）：传回上次的 counts 即原样重开。")
    yongGong: int | None = 1
    # 闢卦细判口径（上游挂载 schema xiaochengtu.piKoujing）：'zheng'★ 正传 得配害·失配利 | 'yiwen' 异文 → [四象]
    piKoujing: str | None = Field(default=None, description="闢卦口径 zheng/yiwen")
    kline: dict[str, Any] | None = None
    askEvent: str | None = None
    question: str | None = None
    # 占时(qiguaFa='time')所需：
    date: str | None = None
    time: str | None = None
    zone: str | None = None
    lon: str | None = None
    lat: str | None = None
    ad: int | None = 1
    timeAlg: int | None = None
    after23NewDay: int | None = None
    lateZiHourUseNextDay: int | None = None
    _vocab = cn_field_validator("xiaochengtu", "qiguaFa", "qiguaShu", "piKoujing")


class GuiceInput(FlexibleModel):
    # 皇极轨策：十二法起卦 + 演数四位 + 卦变断法 + 三要十应 + 元会运世 + 大定起数。卦为【冻结值】。
    # 起卦法 qiguaFa：time 年月日时 / baoshu 报数 / wushu 物数 / shengyin 声音 / zizhan 字占 /
    # zhangchi 丈尺 / chicun 尺寸 / weiren 为人 / ziji 自己 / dongwu 动物·五方 / jingwu 惊悟 / duanfa 端法。
    # 十开关流派（默认心易发微本）：school/yanshuFa(策 ce/轨 gui)/jiGongMode/qiguaShu/shenSha/shiFang/
    # shuXi(周易 zhouyi/梅花 meihua)/dadingTable/shiyingSet。FlexibleModel 额外接受各法专属起卦字段。
    qiguaFa: str | None = "time"
    school: str | None = None
    yanshuFa: str | None = None
    jiGongMode: str | None = None
    qiguaShu: str | None = None
    shenSha: bool | None = None
    shiFang: bool | None = None
    shuXi: str | None = None
    dadingTable: str | None = None
    shiyingSet: str | None = None
    # 法专属起卦输入（按 qiguaFa 取用；FlexibleModel 亦接受未列字段）：
    nums: list[int] | None = None
    wuShu: int | None = None
    shengShu: int | None = None
    text: str | None = None
    shu: int | str | None = None
    shu2: int | None = None
    strokes: list[int] | None = None   # 字占两三个字的画数（不给按康熙笔画自动数）；一个字给 [左, 右]
    timeYear: str | None = _unadvertised()   # 起卦年数从哪天换年：lichun 立春（缺省）/ lunar 正月初一（上游与六爻时间起卦共用一项）
    hourZhi: str | None = None
    # 免起课路径（guice.js:29-39 逐键读取；样例载荷一直这样调）：给了四柱/农历月日就不再从 date/time 起课。
    yearZhi: str | None = None
    monthZhi: str | None = None
    lunarMonth: int | None = None
    lunarDay: int | None = None
    year: int | None = None
    dayGan: str | None = None
    pillars: list[str] | None = None
    # 十应之录（占时耳目所及，机不能代）+ 方位 + 所问：
    shiyingInputs: dict[str, Any] | None = None
    fangKey: str | None = None
    askEvent: str | None = None
    question: str | None = None
    # 占时四柱（缺显式 ctx 时由 date/time 起；ctx 立春界年柱 + 农历月日 + 时支）：
    date: str | None = None
    time: str | None = None
    zone: str | None = None
    lon: str | None = None
    lat: str | None = None
    ad: int | None = 1
    timeAlg: int | None = None
    after23NewDay: int | None = None
    lateZiHourUseNextDay: int | None = None
    _vocab = cn_field_validator("guice", "timeYear")


class ZhengChuanInput(FlexibleModel):
    # 神数正传：五流派——tieban 铁板神数 / shaozi 邵子神数 / dading 大定数 / liuqin 六亲数 / xinyi 铁算心易。
    # 除 xinyi（查询层，不需生辰）外，四柱走 /nongli/time 权威口径（立春界年柱 + 农历月日）。gender 男/女 或 1/0。
    school: str | None = "tieban"
    # 十进制坐标别名（与 BirthInput 同：后端载荷候选会回退到 gpsLat/gpsLon；此前 MCP 扁平面静默丢弃）。
    gpsLat: float | None = None
    gpsLon: float | None = None
    gender: str | int | None = None
    # 生辰（tieban/shaozi/dading/liuqin 起四柱所需；dading 另需 date/time 建 bazi 推运表）：
    date: str | None = None
    time: str | None = None
    zone: str | None = None
    lon: str | None = None
    lat: str | None = None
    ad: int | None = 1
    timeAlg: int | None = None
    after23NewDay: int | None = None
    lateZiHourUseNextDay: int | None = None
    # 流派专属：tieban askGz（占问干支）；shaozi fatherAge/motherAge/yuan（上/中/下元）；
    # liuqin askHourZhi/env（晴阴雨雪/明晦）；dading dadingYear（所推流年）+ 可手填 dayun/xiaoyun/suijun/age。
    askGz: str | None = None
    fatherAge: int | None = None
    motherAge: int | None = None
    yuan: str | None = None
    askHourZhi: str | None = None
    env: str | None = None
    dadingYear: int | None = None
    dayun: str | None = None
    xiaoyun: str | None = None
    suijun: str | None = None
    age: int | None = None
    # xinyi 查询层（铁算心易·条文秘数/性情项查询，任一即可）：
    # 上游挂载缺省（aiAnalysisContext.js:3240-3243，F-53）父母/日/一刻/乾/子；ke 收 1–8 或 一刻…八刻
    # （查表键是「一刻…八刻」，此前 int 直送 → 八刻分命恒空）；简体项目/宫/声音归一到表内繁体。
    item: str | None = None
    sound: str | None = None
    ke: int | str | None = None
    gong: str | None = None
    xqZhi: str | None = None
    xqYushu: int | None = None
    _vocab = cn_field_validator("zhengchuan", "school", "yuan")


class SanShiUnitedInput(FlexibleModel, _AscRaModeKnob):
    # 外圈「星盘 / 人事宫位」分宫坐标（上游 SANSHI_PAGE_SETTINGS.outerCoord，组件 state；快照 [十二宫详细] 的宫位行 / 星盘行随之）：
    # ecliptic 黄道（缺省）| equatorial 赤道（按赤经落支、度数标「（赤经）」）。ascRaMode（_AscRaModeKnob）只在 equatorial 下生效。
    # 两键都声明而不广告（tools/list 预算），说明在 guidance。
    outerCoord: str | None = _unadvertised()
    # 问测人性别（太乙命法 / 紫微四化）、外圈星盘的宫制与黄道、太乙区三键（上游 SANSHI_TAIYI_RENAME 的页面键名）：runner 一直在读，
    # 没声明时入口却告诉调用方「没有哪个设置读它们」。守卫 tests/test_read_keys_are_declared.py。
    gender: int | None = _unadvertised()
    hsys: int | None = _unadvertised()
    zodiacal: int | None = _unadvertised()
    siderealAyanamsa: str | None = _unadvertised()
    taiyiTimeBasis: str | None = _unadvertised()
    taiyiYearBound: str | None = _unadvertised()
    taiyiDayConst: str | None = _unadvertised()

    @field_validator("outerCoord", mode="before")
    @classmethod
    def _outer_coord_vocabulary(cls, value: Any) -> Any:
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import SANSHI_OUTER_COORD

        return parse_with(SANSHI_OUTER_COORD, "outerCoord", value)

    date: str
    time: str
    zone: str
    lat: str
    lon: str
    gpsLat: float | None = None
    gpsLon: float | None = None
    ad: int | None = 1
    # after23NewDay None=不发送（三式权威引擎默认 1）；显式 0/1 透传三式子工具。
    after23NewDay: bool | None = None
    # 晚子时时柱开关：None=不发送（沿用后端默认 1）；显式 0/1 透传到三式子工具。
    lateZiHourUseNextDay: int | bool | None = None
    timeAlg: int | None = 0
    qimen_options: dict[str, Any] = Field(default_factory=dict)
    taiyi_options: dict[str, Any] = Field(default_factory=dict)
    # 六壬层口径（同 liureng_gods options；castMethod 锁 zheng、timeAlg 走顶层共享）。tools/list 预算：描述 ≤20 字。
    liureng_options: dict[str, Any] | None = Field(default=None, description="六壬层口径，见 guidance")
    liureng_yue: str | None = None
    liureng_isDiurnal: bool | None = None
    # [紫微四化]：上游由紫微子页签的 UI 状态驱动，headless 开成显式入参（下标越界回退末项，同上游钳制）。
    ziweiSihua: dict[str, Any] | None = Field(default=None, description="紫微四化层选择 {daxianIdx, liunianIdx}；给了才产 [紫微四化] 段。")


# 宿占的死键（上游 utils/techniqueMountSettings.js:1722-1726 SUZHAN_DEAD_CLASSICAL_KEYS @06f25f21，逐值同序；
# tests/test_sync3131_suzhan_dead_keys.py 对上游逐值看守）：宿占快照只读宫位 / 星曜宿度 / 农历时支
# （SuZhanMain.buildSuzhanSnapshotText），这 41 个西占古典判读键对宿占正文零消费 → 上游挂载齿轮隐去、
# recordPayloadKeys（:1774）不带。skill 照收（BirthInput 共享键，老调用方传了不报错），但不下发后端
# （runners/guolao._run_suzhan_tool）、技法卡不回显（reports/technique_card._FIELD_DEAD_FOR_TOOLS）——同上游「隐去」，不出警告。
SUZHAN_DEAD_CLASSICAL_KEYS: tuple[str, ...] = (
    "termsVariant", "sectBuffer", "leoBoundFirst", "triplicity", "lotReversal", "lotsDocReverse", "nodeExaltation",
    "geminiBoundEmended", "cazimiOrb", "combustOrb", "underBeamsOrb", "vocMode", "vocIncludeOuter", "fixedStarOrbMode",
    "fixedStarOrb", "antisciaOrb", "viaCombustaVariant", "combustOwnChariotExempt", "stationMarking", "hermeticLotsReversal",
    "erosConstruction", "lotFortuneVariant", "lotFatherCombustAlt", "lotProjection", "dignityDebilities", "almutenTripMode",
    "planetaryHourMethod", "sunriseMode", "orbSystem", "luminaryOrbBonus", "aspectIncludeCusps", "aspectIncludeLots",
    "aspectIncludeMidpoints", "solarReturnVariant", "returnLatitudeMode", "vulcanCalc", "strongRecption", "simpleAsp",
    "virtualPointReceiveAsp", "orbScale", "useStoredOrbs",
)


class SuZhanInput(BirthInput, _AscRaModeKnob):
    # ascRaMode（_AscRaModeKnob，上游 v3.14.0）：只在 houseStartMode=1（ASC 起盘）时生效——八字公式起盘不读上升赤经。
    # F11（上游 SuZhanMain.js:396-428 + models/astro.js）：宫制缺省 1（页面共享 astro 模型 DefaultHouseSystem=1）；
    # 外盘/盘型只影响快照两行标签（上游缺省不带键 → 不出那两行，故缺省 None）；人事十二宫缺省 0=八字公式起盘
    # （:312-316，1=ASC）；宿度制 0–8 缺省 0（newChartSeeds.js:48）。bool 旧写法照收（True→1 斗柄）。
    hsys: int | None = 1
    szchart: int | None = None
    szshape: int | None = None
    houseStartMode: int | None = 0
    doubingSu28: int | None = 0

    @field_validator("houseStartMode", mode="before")
    @classmethod
    def _house_start_vocabulary(cls, value: Any) -> Any:
        # 只有 0 / 1 两档（runner 曾 `in (1, True, "1") else 0`，2 静默按 0）；western_vocab.SUZHAN_HOUSE_START。
        from horosa_skill.input_fields import parse_with
        from horosa_skill.western_vocab import SUZHAN_HOUSE_START

        return parse_with(SUZHAN_HOUSE_START, "houseStartMode", value)
    # 农历四柱时间算法（Java ChartController [Q-419/T-383]：0 真太阳时缺省 / 1 直接时间 / 3 平太阳时）——只作用于
    # 八字公式起盘所读的农历时支。
    nongliTimeAlg: Any | None = _unadvertised()


class GeomancyInput(BirthInput):
    # 天文地占 (astronomical geomancy)。起卦（v3.15.0 同上游页面缺省 seedMode 'random'）：random = 当场取 192 字节系统随机记录
    # tr1-… 作种子，后端逐位读它揲出四母卦；dice/coins/sand/tablets 皮肤四法走同一随机源、castMethod 如实回传；time_seed = 起卦时刻派生
    # timeSeed（同刻同盘）；seed 显式（整数 / 回传的 tr1- 记录）= 手动档原样重开；options.castNumbers = 报数起卦。
    # 后端由 4 母卦推 16 图形 + 十二宫图形入宫 + 判官/见证/解读技法 + 转宫派生 + 定局落星。question 为所问，
    # questionType 择 11 类问类。
    question: str | None = None
    seedMode: Literal["random", "time_seed", "dice", "coins", "sand", "tablets"] | None = Field(
        default=None, description="起卦方式：random 真随机（缺省，同上游页面）/ dice 掷骰 / coins 抛硬币 / sand 沙痕 / tablets 掷片（四法同一随机源，"
                                   "如实记所用之法）/ time_seed 按起卦时刻派生（同刻同盘）。给了 seed 或报数时不看本项。")
    seed: SeedText = Field(default=None, description="手动种子：整数，或回传的真随机记录 tr1-…（原样重开同一盘）。")
    # 问类（后端 _QTYPES 十一类，webgeomancysrv.py:42-46）：custom/life/health/wealth/marriage/career/children/
    # journey/religion/enemy/death；其它值结构化报错。
    questionType: str | None = "custom"
    # 十六卦目录（v0.33.0 批 I-5，/geomancy/catalog）：includeCatalog=true 加产 [十六卦目录] 段（16 图形属性总表）。
    includeCatalog: bool | None = Field(default=None, description="附十六图形属性总表（五行/主星/星座/性/象意，agent grounding 用）")
    # 传本流派：european_classical/european_planetary/european_modern/arabic_raml/india_ramal/sikidy/
    # hakata/greek（8 家占断传本）。ifa（西非同族结构对照）为结构对照模式、不产占断，本 skill 不暴露 ——
    # 传 ifa 会以 tool.geomancy_structural_only_unsupported 明确拒绝并说明。
    profile: str | None = "european_classical"
    tradition: bool | None = None  # 通用古典盘开关（chart 族共享，geomancy 不使用；保留以兼容 chart_birth 透传）
    # 黄道体系(classical/planetary)、判读深度(L1/L2/L3)、所问宫(1-12，显式优先于问类查表)、
    # 转宫(turnTo：以某宫为新命宫重算，问他人/事中之事时用)。
    zodiacSystem: str | None = None
    readingScope: str | None = None
    quesitedHouse: int | None = None
    turnTo: int | None = None
    # 传本粒度覆盖 passthrough（markStyle/direction/houseProjection/wrapHouses/reconciler/reconcilerMode/
    # haltEnabled/compoundMode/numberSystem/chartMode/houseSystem/ascSource/namesSystem/parityScope +
    # housePlacement 图形入宫 / castNumbers 报数起卦十六数 / planetaryChart* 行星地占盘四键）；
    # 未传=None → 内核回落 profile 默认，旧盘字节零变；认不出的键回执 data.params_ignored。
    options: dict[str, Any] | None = None
    # 传本 / 判读深度 / 黄道体系各一张词表（cn_vocab）——此前认不出的传本悄悄换成 european_classical。
    _vocab = cn_field_validator("geomancy", "profile", "readingScope", "zodiacSystem")


class TarotInput(BirthInput):
    # 塔罗抽牌（v3.15.0 起同上游页面缺省：真随机）。seedMode：random（缺省）= 当场取 1344 字节系统随机记录 tr1-… 洗牌
    # （上游 newTarotRandomSeed）；birth = 上游「生辰」种子来源 seedFromFields（name|date|time|lat|lon，空项跳过）——同人同刻同地同牌。
    # seed 显式给（整数或桌面版 / 上次回传的 tr1- 真随机记录）= 手动档，原样重开那一副牌，优先于 seedMode。
    # spread 牌阵（缺省 three；须在该牌组 caps.spreads 允许表内，键名见 guidance：single/relation/celtic…），
    # deck 牌系（默认 rws 韦特），question 所问。
    question: str | None = None
    spread: str | None = None
    deck: str | None = "rws"
    seed: SeedText = Field(default=None, description="手动种子：整数，或回传的真随机记录 tr1-…（原样重开同一副牌）。")
    seedMode: Literal["random", "birth"] | None = Field(
        default=None, description="抽牌方式：random 真随机（缺省，同上游页面）/ birth 按姓名·出生时刻·地点派生（同人同刻同地同牌）。给了 seed 时不看本项。")
    # 上游 v3.16.0 实体牌（逐张录入）：用户自己抽的牌按牌阵位序报出（牌名如「权杖五 逆位」/ The Emperor，或 {card, reversed}），
    # 给了就不洗牌、不取种子；张数、重复、指示牌、大牌子集阵由引擎 drawnFits 核（不合即 tool.tarot_invalid_cards）。
    cards: list[Any] | None = Field(default=None, description="实体牌：按牌阵位序报出的牌（名或 {card,reversed}）；给了就不洗牌")
    # 缺省随牌组（deck.usesReversals）；显式 true/false 一律下发。
    usesReversals: bool | None = None
    # dignities 元素尊位强弱、variant 对应体系（A/B/C），影响逐牌详解与综合断语。
    dignities: bool | None = None
    variant: str | None = None
    # 定局法（引擎 YESNO_MODES 八法）：majority/orientation/single/numeric/polarity/weighted_center/anchor/single3。
    verdictMode: str | None = "majority"
    # 生命牌：给出生年月日（+可选 refYear 流年）才产出[生命牌]段；不传则该段自然不出。
    birth: dict[str, Any] | None = None

    @field_validator("birth", mode="before")
    @classmethod
    def _birth_as_year_month_day(cls, value: Any) -> Any:
        """引擎只认 {year, month, day[, refYear]}；与别的技法同样写成 "1990-05-15" / {date: …} 的照收（以前报错）。"""
        text = value if isinstance(value, str) else value.get("date") if isinstance(value, dict) and not value.get("year") else None
        match = re.match(r"\s*(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})", str(text or ""))
        if not match:
            return value
        rest = {"refYear": value["refYear"]} if isinstance(value, dict) and value.get("refYear") else {}
        return {**dict(zip(("year", "month", "day"), map(int, match.groups()), strict=True)), **rest}

    # 引擎其余判读设置（sync311 F9，锚引擎 resolveSettings 键集）：meaningSystem/reversalMode/timingMethod/
    # timingUnit/majorsOverlay/sig/includeBlank/…；认不出的键回执 data.params_ignored，值不被引擎接受即报错。
    options: dict[str, Any] | None = Field(default=None, description="引擎判读设置（键表见 guidance）")


class LingqiInput(BirthInput):
    # 灵棋经（上游 v3.9.0）：十二棋子（上4/中4/下4）一时掷之成卦，古法「不可再擲」——一问一掷，要重看同一卦就传回结果。
    # 起卦档（v3.15.0 同上游页面缺省）：random 真随机（缺省，系统随机源）/ time_seed 占时种子（同刻同卦）；
    # seed 显式（整数串 / 回传的 tr1- 记录）或 counts 冻结 = 原样重开。
    question: str | None = None
    seedMode: Literal["random", "time_seed"] | None = Field(
        default=None, description="起卦方式：random 真随机（缺省，同上游页面）/ time_seed 按起卦时刻派生（同刻同卦）。给了 seed 或 counts 时不看本项。")
    seed: SeedText = Field(default=None, description="手动种子：整数串，或回传的真随机记录 tr1-…（原样重开同一卦）。")
    # 问类：general 通用 / career 仕途 / wealth 求财 / marriage 婚姻 / health 疾病 /
    # travel 行人 / lawsuit 官讼 / home 家宅。只影响[起盘信息]的问类标注。
    category: str | None = "general"
    # 冻结卦：读档或复算时传入 [上,中,下] 三层正面枚数（各 0–4），传了就照它复排，绝不重掷。
    counts: list[int] | None = None
    # 注家显示（yan 颜氏/he 何氏/chen 陈氏/liu 刘氏 + ke 课断 + shi 断诗）。段头恒出，
    # 开关只影响段内行——段集恒定是上游 parityAll 哨兵口径，不要拿它当条件段。
    zhuVisible: dict[str, Any] | None = None
    _vocab = cn_field_validator("lingqi", "category")


class SixYaoLineInput(FlexibleModel):
    # value：0 阴 / 1 阳，或铜钱值 6 老阴（动）/ 7 少阳 / 8 少阴 / 9 老阳（动）（v0.50.0，service/text/chinese.resolve_sixyao_cast）。
    value: int | bool
    change: bool | None = None  # None = 没给（铜钱值自带动静）；0/1 爻缺省静
    god: str | None = None
    name: str | None = None


class SixYaoInput(FlexibleModel):
    date: str
    time: str
    zone: str
    lat: str
    lon: str
    gpsLat: float | None = None
    gpsLon: float | None = None
    ad: int | None = 1
    question: str | None = None
    # 求测人性别：只进 [起盘信息]「求测人性别」行（上游 GuaZhanMain.buildGuaSnapshotText:232-236，引擎不据此取用神）；
    # None = 上游 buildCaseSnapshotFields 缺省 gender ?? 1（男）。
    gender: int | None = Field(default=None, description="求测人性别 1男(缺省)/0女，仅随盘记录")
    gua_code: str | None = None
    changed_code: str | None = None
    lines: list[SixYaoLineInput] = Field(default_factory=list)
    # 起卦法（都不给 lines / gua_code 时；v3.15.0 同上游 castRandomCase 代摇）：yarrow 大衍蓍草（缺省）/ coins 三钱 —— 系统随机源，
    # 起出的六爻随结果回传（作 lines 传回即原样重开）；time = 以时起卦（buildTimeGua，同刻同卦）。
    castMethod: str | None = Field(
        default=None, description="起卦法（不给 lines / gua_code 时）：yarrow 大衍蓍草（缺省，真随机）/ coins 三钱（真随机）/ time 以时起卦；报数 baoshu、三数 mi、"
                                  "字占 zizhan、见物 duanfa 等配 castInput，见 guidance。")
    numbers: list[int] | int | None = Field(default=None, description="用户报的数：一两个 = 报数，三个 = 上卦、下卦、动爻")
    # v3.18.0：要填东西的起卦法的输入 / 随卦的梅花那一份（看哪种盘、问哪一占、坐站走、外应、取法）/ 时间起卦三项。说明在 guidance。
    castInput: dict[str, Any] | None = _unadvertised()
    meihua: dict[str, Any] | None = _unadvertised()
    timeYear: str | None = _unadvertised()
    timeLeap: str | None = _unadvertised()
    timeDayRoll: str | None = _unadvertised()
    _vocab = cn_field_validator("sixyao", "castMethod", "timeYear", "timeLeap", "timeDayRoll")
    # 占时时间算法（上游 [Q-390/T-372]：页面 > 全局 > 缺省真太阳时 0）；None = 按 0 发送。
    timeAlg: int | None = Field(default=None, description="占时时间算法：0=真太阳时（缺省）1=直接时间")
    # 日界/晚子时：None = 不发送（后端 1/1 = 星阙出厂全局默认）；显式 0/1 直达 /nongli/time。
    after23NewDay: int | None = Field(default=None, description="日界 1=23点换日(缺省)")
    lateZiHourUseNextDay: int | None = Field(default=None, description="晚子时干 1=次日(缺省)")
    # 判读口径 = 上游六爻挂载齿轮 SIXYAO_FIELDS 26 键（扁平形，JS 侧按上游 mergeLiuyaoGearSettings 合并）。
    liuyaoSettings: dict[str, Any] | None = Field(
        default=None,
        description=(
            "判读口径（上游六爻齿轮 26 键）：school 流派预设 / askType 占测事项(用神) / yongOverride / benming / "
            "tuChangsheng / bianyaoScope / fushen / yuepoMode / shishen / jinTuiTu / tianshiSchool / yearBoundary / "
            "guashen / sixGods / yuqi / yingqi / doctrine / gufa / yueLiushen / guirenFa / shenshaOn / shenshaBase / "
            "shenshaSet / shenshaExOn / 梅花 multiDong / tiRule；取值见 horosa_agent_guidance。"
        ),
    )
