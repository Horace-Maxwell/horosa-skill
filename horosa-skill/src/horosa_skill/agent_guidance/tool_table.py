"""TOOL_GUIDANCE：每个技法工具一条指引，以及注入到条目里的 options_keys 文档与记忆 / 报告门面的指引。"""
from __future__ import annotations

import json
from typing import Any

from horosa_skill.agent_guidance.base import (
    _AFTER23_DEFAULT_MEANING,
    COMMON_BIRTH_FIELDS,
    COMMON_LOCATION_FIELDS,
    WINDOW_SEARCH_LOCATION_FIELDS,
)
from horosa_skill.agent_guidance.policies import (
    _QIMEN_QIJU_QUESTION,
    _QIMEN_SAFE_DEFAULTS,
    AGEPOINT_POLICY,
    ASTRO_BIRTH_POLICY,
    ASTRO_CHART_POLICY,
    BALBILLUS_POLICY,
    BEZZAFIGURE_POLICY,
    DISTRIBUTIONS_POLICY,
    EPHEMERIS_POLICY,
    EXTRARETURNS_POLICY,
    JAYNESPROG_POLICY,
    JAYPROFECTION_POLICY,
    KEYPOINTS_POLICY,
    MICHON_POLICY,
    NEROMAN_POLICY,
    PD_POLICY,
    PDCHART_POLICY,
    PERSIANDIRECTED_POLICY,
    PLANETARYAGES_POLICY,
    PLANETARYARC_POLICY,
    PREDICTIVE_POLICY,
    PRENATALSYZYGY_POLICY,
    PROFECTION_POLICY,
    PROG_POLICY,
    RETURNTIMELINE_POLICY,
    SHENSHU_GENDER_POLICY,
    SHENSHU_GENDER_ZONE_POLICY,
    SHENSHU_PLACE_POLICY,
    SHENSHU_POLICY,
    SHENSHU_ZONE_POLICY,
    SOLARARC_POLICY,
    SOLARRETURN_POLICY,
    TIMELORDS_POLICY,
    TRIPLICITYRULERS_POLICY,
    VEDICPROG_POLICY,
    YEARSYSTEM129_POLICY,
    ZERI_SNAPSHOT_SAFE_DEFAULTS,
    ZR_POLICY,
    _policy,
)
from horosa_skill.auxlab_vocab import (
    TRANSFORM_DEFAULTS,
    TRANSFORM_KIND_LABELS,
    ZODIAC_VERSION_DEFAULT,
    ZODIAC_VERSIONS,
)
from horosa_skill.cn_vocab import MEIHUA_TOPICS, SIXYAO_CAST_INPUTS

# 大六壬起课法全 26 法（键序 = 上游 LiuRengMain.js:3860 QI_METHODS；tests/test_sync311_sanshi.py 对 vendored 表锚定）。
LIURENG_CAST_METHODS: tuple[tuple[str, str], ...] = (
    ("zheng", "正时正将"), ("bake2", "月建加太岁"), ("bake3", "太岁加月建"), ("bake4", "月建加日干"),
    ("bake5", "岁干加正时"), ("bake6", "月将加日干"), ("bake7", "月将加太岁"), ("bake8", "太岁加月将"),
    ("bake9", "月将加本命"), ("bake10", "月将加行年"), ("bake11", "太岁加本命"), ("bake12", "太岁加行年"),
    ("tsjs", "太岁加时"), ("yjjs", "月建加时"), ("xnjs", "行年加时"), ("bmjs", "本命加时"),
    ("cike1", "次客·一筹"), ("cike2", "次客·二筹"), ("cike3", "次客·三筹"),
    ("alnr", "年日对齐"), ("alns", "年时对齐"), ("alyr", "月日对齐"), ("alys", "月时对齐"),
    ("xuanshi", "选时"), ("yanshu", "演数"), ("baoshu", "报数"),
)
# 问测人出生（星阙 v3.15.0，六壬 / 金口诀挂载设置）：顶层键，不在 options 里。
_QUERENT_KEYS = (
    "顶层 querentBirth（问测人公历出生 YYYY-MM-DD，缺省不用）+ querentGender male(缺省)/female：给了即按年差法推行年、"
    "本命支取出生年、出生年柱按正午八字——喂起课法本命 / 行年各档与 [行年] 段（金口诀另出属相 / 虚岁行年）；行年盘已有行年时不用。"
)
_LIURENG_OPTIONS_KEYS = (
    "options（起课口径；缺省 = 上游 LIURENG_PAGE_SETTINGS 出厂值，认不出的值报 tool.liureng_invalid_option）："
    "castMethod 起课法 " + " / ".join(f"{k}={v}" for k, v in LIURENG_CAST_METHODS) + "（缺省 zheng；"
    "xuanshi 需 xuanShiZhi=事发时地支；yanshu/baoshu 需 yanShuNum=整数；bake9-12/xnjs/bmjs 用本命/行年支）；"
    "yueJiangMethod zhongqi 中气过宫(缺省)/jieqi 节气换将/richan 日躔含岁差；"
    "fenZhouYe chenhun 晨昏(缺省)/maoyou 卯酉/yinshen 寅申；"
    "seHaiMethod app(缺省)/standard/mengzhongji；seHaiBoundary app(缺省)/both/neither；shiRuKe false(缺省)/true；"
    "yearShenShaSort sanyuan(缺省)/suigui；yinyangSystem danmu 旦暮(缺省)/yinyang 阳阴系(六壬法贵人甲乙丙辛壬癸昼夜互换)；"
    "tuWangShuai siji(缺省)/huotu；wuxing 十二长生取法 auto 日干五行(缺省)/auto_gan 十干长生(阳顺阴逆)/五行/天干；"
    "timeAlg 0 真太阳时(缺省)/1 直接时间（只作用于 /liureng/gods 四柱与神煞，课盘占时同上游取星历农历）。"
    "顶层 guirengType：0 六壬法 / 1 遁甲法 / 2 星占法(缺省) / 3 甲戊兼牛羊 / 4 干合阳阴贵。"
)
_SANSHI_OPTIONS_KEYS: dict[str, str] = {
    "qimen": (
        "options（盘面口径；缺省 = 上游 DunJiaMain DEFAULT_OPTIONS，认不出报 tool.qimen_invalid_option）："
        "qijuMethod zhirun 置闰(缺省)/chaibu 拆补/maoshan 茅山/wurun 无闰/shuzi 阴盘·报数(需 shuziReportNumber)/yinpan_time 阴盘·时间起局（时家；未给的盘式 / 寄宫 / 八神 / 暗干按阴盘排法补：转盘、中五寄坤、白虎玄武、阴盘隐干）；"
        "paiPanType 3 时家(缺省)/0 年家/1 月家/2 日家/4 刻家/6 日家·金函；school 转盘(缺省)/飞盘/混合；"
        "timeAlg 0 真太阳时(缺省)/1 直接时间；zhiShiType 0 死门(缺省)/1 阴阳遁/2 节气/3 阳遁死门·阴遁生门；zhirunLeapDays 9；"
        "godsPreset baihu_xuanwu；jiGongMode kun 恒寄坤(缺省)/yang_gen_yin_kun/yang_kun_yin_gen 阳寄坤阴寄艮/gen/siwei/bajie；"
        "anGanMode off(缺省)/dipan/zhishi_fei/zhishi_zhuan/manpan_fei 满盘旋转飞·值符地盘宫起甲/manpan_fei_wu 满盘旋转飞·地盘戊宫起甲/tianpan_zhuan 按天盘干序转/zhishi_fei_yiqi·_quan·_tong 六仪三奇序飞布（伏吟入中三说）/yinpan_yingan 阴盘隐干；kongMarkBoth；shiftPalace + "
        "shiftZhiFuMode follow/recalc；kongMode/yimaMode day/time 等。"
        "附加层（v3.15.0，缺省关，开了才进快照、不改排盘）：showJiGan 寄干 / showTianQin 天禽落宫（飞盘无）/ tuiYanView off|fan 翻宫|"
        "zhuan 转宫 + tuiYanGong shigan(缺省)|zhifu|zhishi|洛书宫数 / showJianChu 十二建星（日值按逢节重复，同黄历）。"
        "按盘式才生效的口径：月家（paiPanType 1）yueJiaQiJuType 0 年符头(缺省)/1 年支/2 逐月换局；年家（0）yearJiaJu sanyuan 六十年一局(缺省)/yinian 一年一局；"
        "日家（2）dayJiaJu yiyuan 六十日一局(缺省)/shitian 十日一局/yitian 一日一局；刻家（4）keJiaFenDun zihou 子后阳·午后阴(缺省)/jieqi 按节气、"
        "keZiZhengHuanShi 1 子正换时(缺省 0 = 23 点起)；金函（6）jinhanMenPai book 书表(缺省)/shun 全顺；"
        "飞盘 / 混合：feiXingShun、feiMenShun、feiShenShun 1 = 两遁皆顺飞(缺省 0 阳顺阴逆)，feiMenZhongCan 0 = 八门跳中(缺省 1 九门含中；此时 feiMenZhongShow 1 标「中」字)；"
        "混合盘四层各自 zhuan 转 / fei 飞：mixTian、mixXing(缺省转)，mixMen、mixShen(缺省飞)。"
        "标注：chartCategory shi 事盘(缺省)/ming 命盘；fengJu true 已封局；showAllKong 1 列年月日时四空；showAnZhi 暗支(随暗干)。"
        "路由同上游 isQimenLocalRoute：paiPanType∉{3,5}、飞盘/混合、shuzi，或 zhiShiType/zhirunLeapDays/godsPreset/"
        "jiGongMode/anGanMode/kongMarkBoth/shiftZhiFuMode=recalc 任一非缺省 → 本地 calcDunJia（不打 ken，data.route.local=true，"
        "compute_sources.pan=local_route_calcDunJia）；其余由 ken 算盘。"
    ),
    "qimenzeri": "options 同 qimen（扫描与展示盘吃同一份已校验口径，起局法缺省 zhirun）。",
    "taiyi": (
        "options：style 3 时计(缺省，0 年计/1 月计/2 日计/4 分计/5 命法)；tn 0 统宗(缺省)/1 金镜/2 淘金歌/3 太乙局；"
        "timeBasis direct 直接时间=钟表时(缺省)/trueSolar 真太阳时（ken 按 nongli.birth 真太阳时起局，四柱随之）；"
        "gameTheory 0/1；school 流派五轴对象 {jishen 逆/顺, wenchang 重留/无重留, keJianChen 加一/无加一, "
        "sanji 淘金歌/金镜, youshen 顺/逆}（缺省各轴 default=从盘；也认 options 里平铺的轴键；上游 v3.16.1 撤去 shijiCoord 始击坐标，给了也忽略）。"
        "yearBound 年月计交界 pillar 随四柱(缺省：立春换年、交节换月)/lunar 按农历(正月初一换年、农历月；命法盘不涉)；"
        "dayConst 日计积日 sync 与日辰同步(缺省)/literal 各派原常数(只作用于 style=2 日计)。"
        "顶层 timeAlg 只影响农历前置显示，不改太乙起局。"
    ),
    "taiyizeri": "school：顶层流派五轴对象（同 taiyi options.school），扫描与展示盘同用；认不出的轴/值报错。options.yearBound pillar(缺省)/lunar 年月计交界（五福 / 游神 / 阳九 / 百六随它取年），扫描与展示盘同用。",
    "jinkou": (
        "options：diFen auto=占时支(缺省)/地支；yueJiang、zhanShi auto(缺省)/地支；wuxing 十二长生取法 auto 日干五行(缺省)/auto_gan 十干长生(阳顺阴逆)/五行/天干；"
        "guirengType 0 六壬法(缺省)；流派五键 schoolYueJiang zhongqi(缺省)/jiaojie、schoolGuiTable shiwu 实务派(缺省)/liuren 六壬古法(同大六壬「六壬法贵人」表)/gejue 贵人歌(前支为昼；此前版本的 liuren 就是这一套)、"
        "schoolGuiPan di(缺省)/tian、panShi yang(缺省)/yin、soilChangSheng shen(缺省)/yin；timeBasis direct(缺省)/trueSolar。"
        "路由同上游：五键全缺省且两源日柱对齐 → ken(kinjinkou) 盘；任一非缺省 → 本地 buildJinKouData"
        "（compute_sources.jinkou=local_route_buildJinKouData）。timeBasis 两条路由都生效（v3.12.0：/liureng/gods 按它取四柱 / 占时）；"
        "贵神昼夜按真实地平（未给 isDiurnal 时取 /chart）。"
        "按所问出的段（缺省不出）：topicKey 专题 yunyu 孕育/xuntiangang 寻天罡·失物/jiazhai 家宅/guijian 贵贱/banzhi 瘢痣/dajing 打井/fujiashi 复加时；"
        "askKey 所问类别 qiucai 财/guantu 官/guansi 官司/xueye 功名/jibing 病/hunyue 婚/huaiyun 孕；timeScope default 常规(缺省)/day 日内/year 一年；"
        "shiJianKind year 测一年/month 测一月/day 测一日。"
    ) + _QUERENT_KEYS,
    "liureng_gods": _LIURENG_OPTIONS_KEYS + _QUERENT_KEYS,
    "liureng_runyear": _LIURENG_OPTIONS_KEYS + "行年盘：date/time=问测人出生，guaDate/guaTime=起课时刻（课盘按起课时刻起）。",
    "sanshiunited": (
        "qimen_options 同 qimen options（附加层 showJiGan / showTianQin / tuiYanView / showJianChu 开了进【概览】段，同上游）；taiyi_options 同 taiyi options（上游键 taiyiTimeBasis / taiyiYearBound / taiyiDayConst 亦可放顶层）；"
        "liureng_options = 上游 SANSHI_PAGE_SETTINGS 六壬层：guirengType(或 guireng) 0-4（缺省 2 星占法）/ yueJiangMethod / "
        "fenZhouYe / seHaiMethod / seHaiBoundary / shiRuKe / yearShenShaSort / yinyangSystem / tuWangShuai（词表同 liureng_gods）"
        "+ zhanCategory；castMethod 锁 zheng（同上游），timeAlg 用顶层共享值，其余键（wuxing 等上游三式没有的）报错。"
        "六壬层不另起盘：占日/占时取奇门盘干支（随顶层 timeAlg），月将/昼夜取星盘（顶层 hsys 缺省 1、zodiacal 缺省 0，"
        "同上游共享字段）；gender 0/1 同时作用于奇门/太乙/六壬层（缺省男）。快照正文 = 上游 buildSanShiUnitedSnapshotText（段头【】）。"
        "顶层 outerCoord 外圈分宫坐标：ecliptic 黄道(缺省)/equatorial 赤道（【十二宫详细】的宫位行与星盘行按赤经落支、度数标「（赤经）」）；"
        "顶层 ascRaMode improved(缺省)/classic 只在 outerCoord=equatorial 时生效（第 1 宫那一支写明上升取法）。"
    ),
}

TOOL_GUIDANCE: dict[str, dict[str, Any]] = {
    "export_registry": _policy(
        intent="Inspect Xingque export registry.",
        required_context=[],
        ask_if_missing=[{"field": "technique", "question": "要查看全部导出 registry，还是某个技法？", "options": ["全部", "指定 technique"]}],
        safe_defaults=[{"field": "technique", "value": None, "meaning": "return all techniques"}],
    ),
    "export_parse": _policy(
        intent="Parse Xingque export text.",
        required_context=["technique", "content"],
        ask_if_missing=[
            {"field": "technique", "question": "这段导出正文属于哪个 technique？"},
            {"field": "content", "question": "请提供完整星阙 AI 导出正文。"},
            {"field": "selected_sections", "question": "是否只解析指定 section？", "options": ["全部解析", "指定 section"]},
        ],
        do_not_assume=["technique when content is ambiguous"],
    ),
    "knowledge_registry": _policy(
        intent="List bundled hover knowledge.",
        required_context=[],
        ask_if_missing=[{"field": "domain", "question": "要看全部知识域，还是只看 astro/liureng/qimen？", "options": ["全部", "astro", "liureng", "qimen"]}],
        safe_defaults=[{"field": "domain", "value": None, "meaning": "return all domains"}],
    ),
    "knowledge_read": _policy(
        intent="Read one bundled Xingque knowledge entry, one of the user's own notes (domain=\"user\", key, from_line/max_lines), or a classic text (domain=\"classics\", key = title/volume). Search first with horosa_knowledge_search.",
        required_context=["domain", "category", "key or structured lookup fields"],
        ask_if_missing=[
            {"field": "domain", "question": "要读哪个知识域？", "options": ["astro", "liureng", "qimen"]},
            {"field": "category/key", "question": "请给出分类和 key，例如 planet/日、shen/子、door/休门。"},
        ],
        do_not_assume=["category", "key"],
    ),
    "qimen": _policy(
        intent="奇门遁甲起盘。可选 faRelatedPeople=[{name, yearGan|birth}]（法奇门相关人员：提供后[八门化气大阵]段逐人多出「生年干·姓名」保护行；birth 为公历生日时按立春界自动解析年干；缺省不出该类行）。",
        required_context=COMMON_LOCATION_FIELDS + ["question/topic"],
        ask_if_missing=[
            {"field": "date/time", "question": "奇门用当前时间还是指定时间？", "options": ["当前时间", "指定时间"]},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "question", "question": "这局主要问什么事？"},
            _QIMEN_QIJU_QUESTION,
            {"field": "sex", "question": "如果是命盘/人事局，请确认性别；纯事件局可沿用默认。", "options": ["男", "女", "事件局/不指定"]},
        ],
        safe_defaults=_QIMEN_SAFE_DEFAULTS,
        do_not_assume=["question", "location", "non-default qijuMethod"],
    ),
    "qimenzeri": _policy(
        intent=(
            "奇门择日「找局」：在一段时间窗内扫出满足奇门条件树的时辰，并附命中首刻的完整奇门盘"
            "（17 段奇门 + [择日搜索配置]/[择日条件]/[命中时辰]）。"
            "\n算权：**展示盘与普通 qimen 工具同源同路由**（缺省 ken /qimen/pan；本地路由口径时为本地 calcDunJia，"
            "以 compute_sources.pan 为准），扫描与展示盘吃同一份已校验口径；"
            "**区间搜索用本地引擎**——ken 无区间扫描端点，一个月窗口走 HTTP 是约 44,000 次往返；"
            "上游对本地排盘与后端做过 42,731 点 0 差 parity 锚。结果里 compute_sources 逐项写明。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {type:'<键>', params:{…}}。常用条件类键（完整表见 vendored qimenConditionTypes）："
            "pattern_ji/pattern_xiong（格局，params.names 必填）、tian_gan/di_gan（天/地盘干）、"
            "door（八门）、star（九星）、god（八神）、palace_flag（宫位标记）、men_gong_relation（门宫关系）、"
            "zhifu/zhishi（值符值使）、ju_info（局象：dun/juShu/sanYuan 至少给一项）。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找日子？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？（如某吉格出现、某门某宫等）"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
            _QIMEN_QIJU_QUESTION,
        ],
        safe_defaults=[
            *_QIMEN_SAFE_DEFAULTS,
            {"field": "maxSpanDays", "value": 92, "meaning": "搜索窗上限；更长请分段，否则 JS 引擎会超时"},
            {"field": "options", "value": "扫描口径", "meaning": "展示盘跟随扫描口径：顶层与 options 合并（options 优先）后整包回写展示盘（上游 QimenZeriMain.onPickInterval）"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location", "non-default qijuMethod"],
        output_contract=(
            "intervals 为本地引擎扫出的命中时辰（含 pick/pickEnd 边界安全时刻）；pan 为展示盘（算源见 "
            "compute_sources.pan：kinqimen 或本地路由的 local_route_calcDunJia），"
            "起于 intervals[0].pick。零命中时 [命中时辰] 段仍会出现并写明「时间段内无满足条件的时辰」，"
            "不是缺段。切勿把本地搜索结果说成 ken 算出的。"
        ),
    ),
    "huanglizeri": _policy(
        intent=(
            "黄历择吉：在一段时间窗内扫出满足条件树的日，并附命中首刻的完整黄历日课 10 段"
            "（[择吉搜索配置]/[择吉条件]/[命中日段]）。"
            "\n算权：**区间搜索由本地 vendored 通书引擎计算**；"
            "**展示盘按 huangli 自己的算源铸**（与直接调该工具逐字同段）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n日粒度：命中的是整**日**，不是时辰。通书五流派口径由 school 决定，结果敏感。"
            "\n九星值日（nine_star 条件与展示盘的「九星值日」行）按日紫白：离冬至 / 夏至最近的甲子换遁，遇闰在甲午先换"
            "（与风水紫白飞星同一口径，上游 v3.14.0）；闰期那 30 天（如 2020-06-20 … 07-19）与通行历算库的九星不同。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "yi_has（宜含事项） / ji_not（忌避事项） / jianchu（建除十二神） / tianshen_dao（黄黑道） / zhixiu（值宿(廿八宿)） / jishen_has（吉神宜趋） / xiongsha_not（凶煞回避） / nine_star（九星值日） / chong_shengxiao（冲煞生肖） / day_ganzhi（日干支） / nayin_wuxing（日纳音五行） / liuyao（六曜）；…共 26 类，完整表见 vendored huangliZeriConditionTypes。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 366, "meaning": "搜索窗上限；更长请分段"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "bazizeri": _policy(
        intent=(
            "八字择时：在一段时间窗内扫出满足条件树的时辰，并附命中首刻的完整八字盘（四柱/大运/神煞/五行力量/格局）"
            "（[择时搜索配置]/[择时条件]/[命中时段]）。"
            "\n算权：**区间搜索由本地 vendored 八字引擎计算**；"
            "**展示盘按 bazi_birth 自己的算源铸**（与直接调该工具逐字同段）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n起局三开关（timeAlg/after23NewDay/lateZiHourUseNextDay）顶层与 options 双读，options 优先；真太阳时会改时支，改它命中集就变。"
            "\n内嵌八字页四键（southMonth none|chong · minggongMethod tongxing|shufa|fengyou · tianyiSchool xieji|ziping · jieqiFrame apparent|absolute，"
            "词表同 bazi_birth）同样双读：扫描按它起盘 / 查神煞，展示盘同口径（星阙 v3.13.1 BAZI_PAGE_SCAN_KEYS）。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "day_ganzhi（日柱干支） / hour_ganzhi（时柱干支） / month_year_gz（年月柱干支） / zhi_relation（支间关系） / gan_wuhe（天干五合） / sanhe_ju（地支三合局） / shensha_has（吉神在柱） / shensha_not（凶煞回避） / nayin_wuxing（柱纳音五行） / changsheng（日干长生态） / xunkong（旬空） / wuxing_day（日主五行）；…共 26 类，完整表见 vendored baziZeriConditionTypes。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 92, "meaning": "搜索窗上限；更长请分段"},
            {"field": "options", "value": {"timeAlg": 0, "after23NewDay": 1, "lateZiHourUseNextDay": 1, "godKeyPos": "年", "phaseType": 0}, "meaning": "八字择时页出厂扫描口径（BaziZeriMain.js:80），调用方未给的键以此打底；展示盘（bazi_birth）同跟这五键"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "taiyizeri": _policy(
        intent=(
            "太乙择时：在一段时间窗内扫出满足条件树的时辰，并附命中首刻的完整太乙盘（十六宫/十精/分野）"
            "（[择时搜索配置]/[择时条件]/[命中时段]）。"
            "\n算权：**区间搜索由本地 vendored 太乙引擎计算**；"
            "**展示盘按 taiyi 自己的算源铸**（与直接调该工具逐字同段）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n太乙时基是**钟表时**（上游口径，与后端 kentang 太乙一致），故 timeAlg 在本技法不改盘。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "yinyang_ju（阴阳遁） / ju_num（局数） / taiyi_gong（太乙落宫） / wenchang_gong（文昌(天目)落宫） / shiji_gong（始击落宫） / jishen_gong（计神/合神落宫） / youshen_gong（游神落宫(五福/大游/小游)） / geju_kind（格局(掩迫关囚格对提挟击)） / victory_side（主客胜负） / suan_range（主客算区间） / suan_parity（算数阴阳(奇偶)） / dajiang_gong（主客大将宫）；…共 24 类，完整表见 vendored taiyiZeriConditionTypes。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 92, "meaning": "搜索窗上限；更长请分段"},
            {"field": "options", "value": {"tn": 0}, "meaning": "太乙择时页出厂扫描口径（TaiyiZeriMain.js:47）；展示盘同跟 tn/sex 与日界（缺省 0 = 扫描引擎缺省）"},
            {"field": "school", "value": "六轴全 default", "meaning": "星阙默认：从盘；给了对象则扫描与展示盘同用"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "ziweizeri": _policy(
        intent=(
            "紫微择时：在一段时间窗内扫出满足条件树的时辰，并附命中首刻的完整紫微斗数盘（十二宫方盘）"
            "（[择时搜索配置]/[择时条件]/[命中时段]）。"
            "\n算权：**区间搜索由本地 vendored 紫微引擎计算**；"
            "**展示盘按 ziwei_birth 自己的算源铸**（与直接调该工具逐字同段）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n格局条件含**破格**判定；宫干四化与来因宫都可作条件。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "wuxing_ju（五行局） / ming_gong_zhi（命宫地支） / ming_zhu_xing（命宫正曜） / shen_zhu_xing（身宫正曜） / ming_changsheng（命宫长生态） / star_in_gong（星落宫名） / star_in_zhi（星落地支） / star_tong_gong（两星同宫） / sihua_star（生年四化为星） / sihua_in_gong（生年四化入宫） / sihua_dui_ming（四化会命宫(同宫/对照)） / star_brightness（星曜亮度）；…共 28 类，完整表见 vendored ziweiZeriConditionTypes。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
            {"field": "gender", "question": "紫微择时按男命还是女命起盘？（扫描按性别起命盘，影响阴阳局与宫位条件）", "options": ["男", "女"], "values": [1, 0]},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 92, "meaning": "搜索窗上限；更长请分段"},
            {"field": "options", "value": {"timeAlg": 1, "gender": 1}, "meaning": "紫微择时页出厂扫描口径（ZiweiZeriMain.js:72：钟表时、男）；顶层 gender/timeAlg 与 options 双读，展示盘（ziwei_birth）同跟"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "liurengzeri": _policy(
        intent=(
            "六壬择时：在一段时间窗内扫出满足条件树的时辰，并附命中首刻的完整六壬盘（天地盘/四课/三传）"
            "（[择时搜索配置]/[择时条件]/[命中时段]）。"
            "\n算权：**区间搜索由本地 vendored 六壬引擎计算**；"
            "**展示盘按 liureng_gods 自己的算源铸**（与直接调该工具逐字同段）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n贵人昼夜会切分区间；不涉贵人的条件不会被日出日落切碎（上游的行粒度折叠）。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "ke_name（课名(九宗门)） / chuan_zhi（三传含支） / chuan_jiang（三传天将） / chuan_liuqin（三传六亲） / chuan_kong（三传旬空） / chuan_ju（三传合局） / fa_yong（发用(初传)神煞） / tianpan_at（天盘乘临） / guiren_pos（贵人临支·顺逆） / jiang_at（天将临支） / yue_jiang_is（月将） / zhou_ye（昼占/夜占）；…共 27 类，完整表见 vendored liurengZeriConditionTypes。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 92, "meaning": "搜索窗上限；更长请分段"},
            {"field": "options", "value": {"guirengType": 2, "yueMode": "zhongqi", "after23NewDay": 1, "lateZiHourUseNextDay": 1}, "meaning": "六壬择时页出厂扫描口径（LiurengZeriMain.js:79；贵人 2 = 星阙默认取法，扫描引擎自身缺省是 0）；展示盘（liureng_gods）同跟贵人、日界、yueMode（→ yueJiangMethod，jieqi=节气换将）与 yinyangSystem（上游 applyWorkbenchCalibre）"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "sanshizeri": _policy(
        intent=(
            "三式合一择时：在一段时间窗内扫出满足条件树的时辰，并附命中首刻的完整三式合一盘"
            "（[择时搜索配置]/[择时条件]/[命中时段]）。"
            "\n算权：**区间搜索由本地 vendored 三式引擎（六壬+奇门+太乙同跑）计算**；"
            "**展示盘按 sanshi_united 自己的算源铸**（与直接调该工具逐字同段）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n70 个条件类，前缀标明来自哪一式：lr_=六壬、qm_=奇门、ty_=太乙，可跨式自由组合。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "lr_ke_name（六壬·课名(九宗门)） / lr_chuan_zhi（六壬·三传含支） / lr_chuan_jiang（六壬·三传天将） / lr_chuan_liuqin（六壬·三传六亲） / lr_chuan_kong（六壬·三传旬空） / lr_chuan_ju（六壬·三传合局） / lr_fa_yong（六壬·发用(初传)神煞） / lr_tianpan_at（六壬·天盘乘临） / lr_guiren_pos（六壬·贵人临支·顺逆） / lr_jiang_at（六壬·天将临支） / lr_yue_jiang_is（六壬·月将） / lr_zhou_ye（六壬·昼占/夜占）；…共 70 类，完整表见 vendored sanshiZeriConditionTypes。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 92, "meaning": "搜索窗上限；更长请分段"},
            {"field": "options", "value": {"guirengType": 2, "yueMode": "zhongqi", "taiyiAccum": 0, "after23NewDay": 1, "lateZiHourUseNextDay": 1, "timeAlg": 0}, "meaning": "三式择时页出厂扫描口径（SanshiZeriMain.js:80）；展示盘（sanshiunited）同跟扫描实际吃的三家口径（vendored splitSanshiOptions）：时间三键、奇门键、taiyiAccum→tn、六壬 guirengType / yueMode（→ yueJiangMethod）/ yinyangSystem"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "qizhengzeri": _policy(
        intent=(
            "七政择时：在一段时间窗内扫出满足条件树的分钟级区间，并附命中首刻的完整七政四余/果老盘"
            "（[择时搜索配置]/[择时条件]/[命中时段]）。"
            "\n算权：**区间搜索由astropy 后端（swisseph 直连）计算**；"
            "**展示盘按 guolao_chart 自己的算源铸**（与直接调该工具逐字同段）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n判定与搜索**都在后端**，不是本地重算；窗口超 93 天时 skill 自动按月切分再缝合。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "body_in_gong（曜落地支宫） / body_in_xiu（曜落二十八宿） / dignity（曜庙旺状态） / dignity_seven（曜七态(殿垣庙旺乐喜怒)） / deg_lord（所在宿度主） / speed_state（曜行度态） / combust（合日伏焦） / day_night（昼占/夜占） / asc_gong（命宫(上升)落支） / body_rel（两曜宫位关系） / hua_lu（化曜(年干禄主)落处）。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 731, "meaning": "搜索窗上限；更长请分段"},
            {"field": "su28Mode", "value": 2, "meaning": "宿度制回归今宿（七政择时页出厂，QizhengZeriMain.js:56）；扫描只支持 2/3（3=开禧宿度）"},
            {"field": "nodeType", "value": "mean", "meaning": "罗计平交点（页面出厂）；true=真交点，展示盘同跟（guolaoNodeType）"},
            {"field": "nodeMode", "value": "northKetuSouthRahu", "meaning": "罗计南北（上游 v3.16.0，与七政页同值同义）：北计南罗（缺省，计都在升交点）；northRahuSouthKetu=北罗南计。扫描判读与展示盘同跟（guolaoNodeMode；guolaoNodeMode 也作本键别名）"},
            {"field": "lilithType", "value": "mean", "meaning": "月孛平远地点（页面出厂）；true=真远地点，展示盘同跟（guolaoLilithType）；宿度制尚不能随到展示盘"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "indiazeri": _policy(
        intent=(
            "印度择时（Muhurta）：在一段时间窗内扫出满足条件树的分钟级区间，并附命中首刻的完整印度律盘"
            "（[择时搜索配置]/[择时条件]/[命中时段]）。"
            "\n算权：**区间搜索由astropy 后端计算**；"
            "**展示盘按 india_chart 自己的算源铸**（与直接调该工具逐字同段，岁差制 / 罗计交点跟扫描口径）；"
            "结果里 compute_sources 逐项写明，切勿把搜索结果说成别的引擎算的。"
            "\n正文 = 印占全文 + 择时三段（上游 v3.14.0 起；此前只有择时三段）。展示盘的分宫制是印占缺省整宫，过运日 / 年盘年份取今天。条件覆盖 Panchanga 五肢（tithi/vara/nakshatra/yoga/karana）+ Lagna + 日凶段 + 三十须臾等。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {kind:'leaf', type:'<键>', negate?, params:{…}}。条件类键（引擎自带词表，非本文件手抄）："
            "tithi（Tithi(月相日)） / vara（Vara(曜日·日出界)） / nakshatra（Nakshatra(月宿)） / yoga（Yoga(日月合行)） / karana（Karana(半日)） / lagna（Lagna(上升星座)） / planet_sign（曜落星座） / retro（曜顺逆） / day_kalam（日凶段(Rahu Kalam 类)） / tara_bala（Tara Bala(宿力)） / chandra_bala（Chandra Bala(月力)） / muhurta_seg（三十须臾(Muhurta/Abhijit)）；…共 18 类，完整表见 vendored indiaZeriConditionTypes。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "择日条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找？（起止日期）"},
            {"field": "conditions", "question": "择日要满足什么条件？"},
            {"field": "location", "question": "起盘地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？（搬家/开业/婚嫁…）"},
        ],
        safe_defaults=[
            {"field": "maxSpanDays", "value": 731, "meaning": "搜索窗上限；更长请分段"},
            {"field": "indiaAyanamsa", "value": "lahiri", "meaning": "扫描岁差制（IndiaScanContext 读 ayanamsa，缺省 lahiri；indiaAyanamsa 为同词表别名，显式 ayanamsa 优先）；展示盘同跟"},
            {"field": "nodeType", "value": "mean", "meaning": "罗睺计都平交点（印度择时页出厂，IndiaZeriMain.js:57）；true=真交点，展示盘同跟"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "择日条件", "location"],
        output_contract=(
            "intervals 是命中区间（含 pick/pickEnd 边界安全时刻，取盘请用 pick 而非 start——"
            "start 会落到时辰边界的另一侧）。零命中时三段仍会出现并写明范围内无满足条件的时段，不是缺段。"
        ),
    ),
    "tianxing": _policy(
        intent=(
            "天星择日·征象搜索：在一段时间窗内扫出满足西占征象条件树的时段"
            "（[起盘信息]/[征象搜索配置]/[征象条件]/[命中区间]）。搜索由 Python 端 /electionscan/scan 计算；"
            "窗口超 93 天时 skill 自动按月切分再缝合。"
            "\n条件树形状：组 {kind:'group', joiner:'all'|'any'|'xor', negate?, children:[…]}；"
            "叶 {type:'<键>', params:{…}}。32 个条件类键（运行时孪生：GET /electionscan/conditiontypes）："
            "aspect(planetA,planetB,angle,orb)、in_sign(planet,signs=星座序号 0-11)、"
            "numeric(planet,field,op,value)、midpoint(a,b,target,modulus,orb)、"
            "point_relation(planet,point,relation)、in_house(planet,houses)、reception(planetA,planetB)、"
            "mutual_reception、rulership、dignity_state、degree_state、decan_state、fixed_star、"
            "besieged、antiscia、moon_phase、void_of_course、considerations、chart_shape、"
            "almuten_is、eminence_level、light_dynamics、distribution_state、lifespan_state、"
            "classical_pattern、aspect_pattern、dispositor_cycle、accidental_score、day_window、"
            "mansion、sect_joy、royal_slot 等。星座/宫位一律用**序号**，不是英文名。"
            "\n单时判读：传 explainAt='YYYY-MM-DD HH:mm[:ss]' 可对该时刻逐叶判读（[单时判读] 段，"
            "每叶「设定/实际 ✓✗」，与扫描求值器绝对同源）——用于回答「为什么这个时刻中/不中选」。"
        ),
        required_context=WINDOW_SEARCH_LOCATION_FIELDS + ["搜索窗 startDate/endDate", "征象条件 conditions", "用事主题"],
        ask_if_missing=[
            {"field": "startDate/endDate", "question": "要在哪段时间里找吉时？（起止日期）"},
            {"field": "conditions", "question": "要满足什么天象条件？（如月亮拱木星、日在白羊等）"},
            {"field": "location", "question": "择日地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "topic", "question": "这次择日是为什么事？"},
            {"field": "hsys", "question": "宫制是否沿用默认？", "options": ["默认", "指定宫制"]},
        ],
        safe_defaults=[
            {"field": "lotReversal/lotFortuneVariant/hermeticLotsReversal", "value": "1/standard/1",
             "meaning": "希腊点口径与主排盘同式（上游缺省：福点昼夜反转、标准福点式、六星点反转）；顶层或 options 传入即进扫描与 [选中时刻星盘]"},
            {"field": "userAyanT0/userAyanDeg", "value": None,
             "meaning": "siderealAyanamsa='user' 档的历元 JD 与该历元岁差度（缺参按 Lahiri）；进扫描与 [选中时刻星盘]"},
            {"field": "orbScale", "value": 1, "meaning": "容许度按星阙默认表、不缩放（orbs 可逐星改）；只改 [选中时刻星盘] 的相位，扫描判定不读"},
            {"field": "orbs", "value": None, "meaning": "逐星容许度：不给 = 星阙默认表"},
            *ZERI_SNAPSHOT_SAFE_DEFAULTS,
        ],
        do_not_assume=["搜索时间窗", "征象条件", "location"],
        output_contract=(
            "intervals 为命中时段（含 pick/pickEnd 边界安全时刻）。零命中时 [命中区间] 段仍会出现并写明"
            "「时间段内无满足全部条件的时刻」，不是缺段。条件不合法会明确报错（details 附服务端支持的"
            "条件类型表），不会退化成零命中。给了 explainAt 时结果多一个 explain 键与 [单时判读] 段。"
        ),
    ),
    "planet_cycles": _policy(
        intent=(
            "行星周期：任意两星（木土/土冥/天海/火木…）在给定年区间内合(0°)或冲(180°)的精确时间轴——"
            "世运周期研究的骨架数据；支持地心/日心/站心坐标系。无出生盘概念，事件时刻为 UT。"
        ),
        required_context=["星对 p1/p2（或接受木土默认）", "年区间 startYear/endYear"],
        ask_if_missing=[
            {"field": "p1/p2", "question": "看哪两颗星的周期？", "options": ["木土（默认，20 年会合）", "指定星对"]},
            {"field": "startYear/endYear", "question": "看哪段年区间？", "options": ["1900–2100（默认）", "指定区间"]},
            {"field": "aspect", "question": "合还是冲？", "options": ["合 0°（默认）", "冲 180°", "指定角度"]},
        ],
        safe_defaults=[
            {"field": "center", "value": "geo", "meaning": "地心（上游缺省；日心 helio 用于纯周期研究）"},
        ],
        do_not_assume=["星对", "年区间"],
        output_contract=(
            "cycles.events 为逐次事件（jd/年月日/UT 小时/黄经/宫）；快照 [会合事件] 行 = 时刻(UT) + 黄经度分。"
            "地心模式下外行星合冲附近可因逆行三次经过——多行同年是真实现象不是重复。"
        ),
    ),
    "jieqi_birth": _policy(
        intent=(
            "出生节气窗：给出出生时刻前后各节气（节/气标注）的精确时刻，并标出出生所落的区间——"
            "八字起运数窗的同源数据（BirthJieQi）。"
        ),
        required_context=COMMON_LOCATION_FIELDS,
        ask_if_missing=[
            {"field": "date/time", "question": "出生的公历日期和时间？"},
            {"field": "location", "question": "出生地点用哪里？"},
        ],
        safe_defaults=[
            {"field": "useLocalMao/byLon", "value": 0, "meaning": "上游缺省（不开真太阳时卯正/经度修正）"},
        ],
        do_not_assume=["location"],
        output_contract=(
            "jieqi 为节气行表（ord/名/节气性/精确时刻）；[出生节气窗] 末行标出出生落于哪两个节气之间"
            "（纯时刻比较）。起运天数换算属八字断法，请交给 bazi 工具而非自行推算。"
        ),
    ),
    "india_rectify": _policy(
        intent=(
            "印度 KP 法出生时间校正：以给定 date/time 为锚，±半窗内扫描候选出生时刻并按判据打分排序"
            "（RP 命中 / Pranapada / gandanta 边界预警；录入 rectifyEvents 后事件评分才参评）。"
            "输出证据与排序（候选榜 / Lagna 子主区段 / 步长诊断），**是否采用由用户决定**。"
        ),
        required_context=COMMON_LOCATION_FIELDS + ["锚点出生时刻（待校正）", "扫描半窗与步长（或接受默认）"],
        ask_if_missing=[
            {"field": "date/time", "question": "大致的出生时间是？（作为扫描锚点）"},
            {"field": "location", "question": "出生地点用哪里？"},
            {"field": "rectifyWindowMinutes", "question": "扫描半窗多大？", "options": ["30 分钟（默认）", "自定（≤240 分）"]},
            {"field": "rectifyEvents", "question": "有已知人生大事可供参评吗？（可选，录入后事件判据才生效）"},
        ],
        safe_defaults=[
            {"field": "rectifyWindowMinutes", "value": 30, "meaning": "锚点前后各 30 分钟"},
            {"field": "rectifyStepSeconds", "value": 60, "meaning": "60 秒步长（诊断不充分时按建议改小）"},
            {"field": "rectifyRpSource", "value": "anchor", "meaning": "RP 按原始钟表时刻取（无自指）"},
        ],
        do_not_assume=["出生时刻已准确", "location", "事件列表"],
        output_contract=(
            "rectify 键为后端原始响应（top/samples/runs/vara/resolution/criteriaActive）。判据常态为三项"
            "（rp/pranapada/boundary），事件评分仅在请求携 rectifyEvents 时参评——criteriaActive 如实回显，"
            "勿宣称五判据。候选榜是打分排序不是二值判定；免责声明原样在 [声明] 段，采用与否由用户决定。"
            "步长诊断 adequate=false 时须按 suggestedStepSeconds 建议用户改小步长重扫。"
        ),
    ),
    "qizhengelection": _policy(
        intent=(
            "七政择日动盘（果老「择日双轮」headless 版）：候选时刻的十一曜黄道地支度 / 二十四山方位"
            "（山分度+地平上下）/ 顺逆 + 真太阳时·均时差·日月出没·命度。action=eclipses 搜未来日月食；"
            "action=azimuthsearch 搜星曜到达指定罗盘方位（0=北顺时针）的时刻。date/time 是**候选择日"
            "时刻**，不是出生时间。"
        ),
        required_context=COMMON_LOCATION_FIELDS + ["候选时刻（或搜索起点）", "用事主题"],
        ask_if_missing=[
            {"field": "date/time", "question": "要评估哪个候选时刻？（择日用时，非出生时间）"},
            {"field": "location", "question": "用事地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "plate", "question": "二十四山用哪套盘？", "options": ["地盘（默认）", "天盘(+7.5°)", "人盘(−7.5°)"]},
            {"field": "ziZheng", "question": "子正用真北还是磁北？", "options": ["真北（默认）", "磁北（请提供当地磁偏角）"]},
        ],
        safe_defaults=[
            {"field": "plate", "value": "di", "meaning": "地盘（上游缺省）"},
            {"field": "ziZheng", "value": "true", "meaning": "真北（不套磁偏）"},
            {"field": "nodeType/lilithType", "value": "mean", "meaning": "平均罗计/月孛（上游缺省）"},
            {"field": "nodeMode", "value": "northKetuSouthRahu", "meaning": "罗计南北（上游 v3.16.0 后端按它标升交点）：北计南罗（缺省，计都在升交点）；northRahuSouthKetu=北罗南计；guolaoNodeMode 作别名"},
            {"field": "eleLifeMode", "value": "sunrise", "meaning": "命度从日出起（上游缺省）"},
        ],
        do_not_assume=["候选时刻", "location", "磁偏角"],
        output_contract=(
            "pan 键为后端原始动盘数据（十一曜/宫位系/28宿界/日月出没）；快照 [择日动盘] 每行 = "
            "星：黄道地支度 | 山分度±地平 | 方位/高度 | 顺逆。升殿失垣列依赖 /qizheng/moira——开源栈"
            "无此路由（排除台账），故不产。eclipses/hits 为搜索行表，附 [日月食搜索]/[方位搜索] 段。"
            "问「下一次日食 / 某年有几次月食」：action=eclipses + kind=solar/lunar，date 填从哪天搜起（不必问用事和地点）；时刻是全球食甚，不代表当地可见。"
            "方位搜索行自带实测 azimuth 列——上游粗扫在与目标差 180° 的对冲方位也会报行（±180 回绕），"
            "取用时以 azimuth 列为准。"
            "紫炁与天海冥不在默认十一曜内，需经 extraBodies 透传（照上游从流年盘取黄经）。"
        ),
    ),
    "taiyi": _policy(
        intent="太乙起盘。",
        required_context=COMMON_LOCATION_FIELDS + ["question/topic"],
        ask_if_missing=[
            {"field": "date/time", "question": "太乙用当前时间还是指定时间？", "options": ["当前时间", "指定时间"]},
            {"field": "location", "question": "起盘地点用哪里？"},
            {"field": "gender/options", "question": "是否需要指定性别或太乙参数（盘式/积年/时间基准/流派）？", "options": ["沿用星阙默认", "指定参数"]},
        ],
        safe_defaults=[
            {"field": "options.timeBasis", "value": "direct", "meaning": "星阙默认：直接时间（钟表时起局；trueSolar 改按真太阳时）"},
            {"field": "options.style", "value": 3, "meaning": "星阙默认：时计太乙"},
            {"field": "options.tn", "value": 0, "meaning": "星阙默认：太乙统宗积年"},
            {"field": "options.school", "value": "六轴全 default", "meaning": "星阙默认：从盘（kintaiyi 原盘，不覆盖）"},
        ],
        do_not_assume=["location", "custom options"],
    ),
    "jinkou": _policy(
        intent="金口诀起课。",
        required_context=COMMON_LOCATION_FIELDS + ["question/topic", "diFen/地分 when the method requires it"],
        ask_if_missing=[
            {
                "field": "diFen",
                "question": "金口诀地分/方位用哪一支？星阙默认「自动」= 取占时支。",
                "options": ["自动（占时支，星阙默认）", "子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"],
                "values": ["auto", "子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"],
            },
            {"field": "guirengType", "question": "贵人体系用哪一种？", "options": ["六壬法贵人（星阙金口诀默认）", "星占法贵人", "遁甲法贵人"]},
            {"field": "question", "question": "这课主要问什么事？"},
        ],
        safe_defaults=[
            {"field": "guirengType", "value": 0, "meaning": "金口诀星阙默认（六壬法贵人）"},
            {"field": "diFen", "value": "auto", "meaning": "星阙默认：自动取占时支"},
            {"field": "options.wuxing", "value": "日干五行", "meaning": "星阙默认：十二长生五行随日干"},
            {"field": "options.流派五键", "value": "全缺省", "meaning": "星阙默认：中气换将/实务贵人表/地盘起贵/阳盘/水土同宫 → ken 盘"},
            {"field": "options.timeBasis", "value": "direct", "meaning": "星阙默认：直接时间（四柱 / 占时按钟表时；ken 与本地路由同口径）"},
        ],
        do_not_assume=["diFen"],
    ),
    "liureng_gods": _policy(
        intent="大六壬正盘：四课、三传、贵神、神煞。",
        required_context=COMMON_LOCATION_FIELDS + ["question/topic"],
        ask_if_missing=[
            {"field": "date/time", "question": "大六壬用当前时间还是指定时间？", "options": ["当前时间", "指定时间"]},
            {"field": "location", "question": "起课地点用哪里？", "options": ["当前位置/客户端位置", "指定城市或经纬度"]},
            {"field": "question", "question": "这课主要问什么事？"},
            {"field": "guirengType", "question": "贵人体系用哪一种？", "options": ["星占法贵人（星阙默认/推荐）", "六壬法贵人", "遁甲法贵人", "甲戊兼牛羊", "干合阳阴贵"], "values": [2, 0, 1, 3, 4]},
            {"field": "isDiurnal", "question": "昼夜贵人是否由 Horosa 自动判定？", "options": ["自动判定", "指定昼贵", "指定夜贵"]},
            {"field": "options", "question": "起课口径是否沿用星阙默认（正时正将 / 中气过宫 / 晨昏分昼夜 / 涉害仅下贼上）？", "options": ["沿用星阙默认", "指定起课法或换将等（见 options_keys）"]},
        ],
        safe_defaults=[
            {"field": "guirengType", "value": 2, "meaning": "星占法贵人 / Xingque default"},
            {"field": "isDiurnal", "value": None, "meaning": "由本地 runtime 根据时间判定"},
            {"field": "options.castMethod", "value": "zheng", "meaning": "星阙默认：正时正将"},
            {"field": "options.timeAlg", "value": 0, "meaning": "星阙默认：真太阳时（后端缺省，不传即此档）"},
            {"field": "options.wuxing", "value": "日干五行", "meaning": "星阙默认：十二长生五行随日干"},
            {"field": "after23NewDay", "value": 1, "meaning": _AFTER23_DEFAULT_MEANING},
        ],
        do_not_assume=["question", "location", "non-default guirengType", "non-default castMethod"],
    ),
    "liureng_runyear": _policy(
        intent="大六壬行年/年运。",
        required_context=COMMON_LOCATION_FIELDS + ["gender", "target year/date when different from base time"],
        ask_if_missing=[
            {"field": "gender", "question": "行年需要性别，请选择。", "options": ["男", "女"], "values": [1, 0]},
            {"field": "guaDate/guaYearGanZi", "question": "要看哪一年/哪一段行年？"},
            {"field": "guirengType", "question": "贵人体系是否沿用星阙默认星占法贵人？", "options": ["星占法贵人", "六壬法贵人", "遁甲法贵人", "甲戊兼牛羊", "干合阳阴贵"], "values": [2, 0, 1, 3, 4]},
        ],
        safe_defaults=[
            {"field": "guirengType", "value": 2, "meaning": "星占法贵人"},
            {"field": "options.castMethod", "value": "zheng", "meaning": "星阙默认：正时正将（行年加时/本命加时等见 options_keys）"},
        ],
        do_not_assume=["gender", "target year"],
    ),
    "sanshiunited": _policy(
        intent="三式合一：奇门、太乙、大六壬聚合。",
        required_context=COMMON_LOCATION_FIELDS + ["question/topic"],
        ask_if_missing=[
            {"field": "date/time/location", "question": "三式合一用当前时间地点还是指定时间地点？", "options": ["当前时间地点", "指定时间地点"]},
            {"field": "question", "question": "这次要三式合参判断什么事？"},
            {"field": "submethod settings", "question": "子技法设置是否沿用星阙默认？", "options": ["全部沿用默认", "指定奇门/太乙/六壬参数"]},
        ],
        safe_defaults=[
            {"field": "liureng_options.guirengType", "value": 2, "meaning": "星阙默认：星占法贵人（上游三式 SANSHI_PAGE_SETTINGS.guireng 出厂 2）"},
            {"field": "qimen_options.qijuMethod", "value": "zhirun", "meaning": "星阙默认：置闰"},
            {"field": "taiyi_options.timeBasis", "value": "direct", "meaning": "星阙默认：直接时间（不随顶层 timeAlg 串改，同上游）"},
            {"field": "liureng_options.castMethod", "value": "zheng", "meaning": "三式合一锁正时正将（同上游）"},
        ],
        do_not_assume=["question"],
    ),
    "sixyao": _policy(
        intent=(
            "六爻/易卦。"
            "\n判读口径 liuyaoSettings = 上游六爻挂载齿轮 26 键（扁平形；选 school 即按上游 mergeLiuyaoGearSettings "
            "套该派细项，其余键再叠上；v3.13.0 起任一细项偏离该派预设即回报 school=custom）：school=default 通用·卜筮正宗口径（缺省）/zengshan 增删卜易/yiyin 易隐/"
            "xinpai 邵伟华新派/mangpai 盲派/tianji 断易天机；askType 占测事项(定用神)=self（缺省）、opponent、wealth、"
            "career、marriage_m、marriage_f、illness、parents、children、doctor、sibling、thief、weather_rain、weather_sun、"
            "lost、travel、lawsuit、home、guishen、study、guochao；yongOverride ''(跟占测事项)/父母/兄弟/子孙/妻财/官鬼/世/应；"
            "benming ''(不用)/子…亥；tuChangsheng water（缺省）/fire/off；bianyaoScope traditional（缺省）/blind；"
            "fushen missing（缺省）/all；yuepoMode inMonth（缺省）/always；shishen off（缺省）/standard/lichunfeng；"
            "jinTuiTu chain（缺省）/break（考据声明项，两档输出恒同）；tianshiSchool fumu（缺省）/ancient；"
            "yearBoundary lichun（缺省）/lunar；开关（1/0）guashen=1 sixGods=1 yuqi=0 yingqi=1 doctrine=1 gufa=0 "
            "yueLiushen=0 shenshaOn=1 shenshaExOn=0；guirenFa standard（缺省）/geng_ma_hu；shenshaBase day（缺省）/year；"
            "shenshaSet=神煞名数组（缺省 天乙贵人/禄神/羊刃/驿马/桃花/将星/华盖/劫煞/亡神）。"
            "\n整份快照 = vendored 上游 buildGuaSnapshotText（同 AI 挂载无头路径 regenerateSixyaoSnapshot）：[起盘信息]（含旬空、"
            "求测人性别）/[卦象]（本/互/之/错/综）/[六爻与动爻]（含关联卦逐爻）/[断卦结构]/[卦辞与断语]/[判语库·参考诀表]"
            "（默认关段）/[断诀命中]/[占类断语]（含《断易天机》断语摘要）；shishen/tianshiSchool/yuqi/gufa/yueLiushen/shenshaExOn "
            "只改后两段。无头卦不带卦辞 → [卦辞与断语] 只有段头（上游同形），卦辞原文在 data.descriptions。"
            "认不出的键/不在词表的值回执在 warnings。"
            "\n不给 lines/gua_code = 软件真随机起卦（castMethod：yarrow 大衍蓍草缺省 / coins 三钱，系统随机源；上游 castRandomCase 同口径），"
            "起出的六爻在 data.lines / data.cast.replay.lines，作 lines 传回即原样重开；castMethod=time 才以时起卦（上游 buildTimeGua："
            "年支序 + 农历月数 + 农历日数 + 时柱支序，时柱随 timeAlg）。"
        ),
        required_context=COMMON_LOCATION_FIELDS + ["question", "lines or gua_code"],
        ask_if_missing=[
            {"field": "question", "question": "这卦要问什么事？"},
            {"field": "lines/gua_code", "question": "卦怎么来？", "options": ["用户给六爻阴阳动静", "用户给本卦/变卦", "软件替用户真随机起一卦（不给 lines）", "用户报数 / 写字 / 看见听见了什么（castMethod + castInput）", "按此刻的年月日时起（castMethod=time）"]},
            {"field": "liuyaoSettings.askType", "question": "所问归哪一类？（决定用神取用）", "options": ["自身/综合 self", "求财 wealth", "功名/工作 career", "婚姻（男测 marriage_m / 女测 marriage_f）", "疾病 illness", "其他（见 intent 全表）"]},
            {"field": "liuyaoSettings.school", "question": "断卦流派沿用星阙默认吗？", "options": ["通用·卜筮正宗口径（默认）", "增删卜易 zengshan", "易隐 yiyin", "邵伟华新派 xinpai", "盲派 mangpai", "断易天机 tianji"]},
            {"field": "timeAlg", "question": "占时用真太阳时还是直接时间？", "options": ["真太阳时（星阙默认）", "直接时间（钟表时）"]},
        ],
        safe_defaults=[
            {"field": "timeAlg", "value": 0, "meaning": "真太阳时（上游 [Q-390/T-372]：页面 > 全局 > 缺省真太阳时）"},
            {"field": "after23NewDay", "value": 1, "meaning": "23 点后归次日（不发送 = 后端默认 = 星阙出厂全局默认）"},
            {"field": "lateZiHourUseNextDay", "value": 1, "meaning": "晚子时时干按次日日干起（不发送 = 后端默认 = 星阙出厂全局默认）"},
            {"field": "liuyaoSettings.school", "value": "default", "meaning": "通用（卜筮正宗口径），上游 DEFAULT_LIUYAO_SETTINGS"},
            {"field": "liuyaoSettings.askType", "value": "self", "meaning": "自身/综合运势；问事明确时应按所问改"},
            {"field": "gender", "value": 1, "meaning": "求测人性别：只印进 [起盘信息]「求测人性别」行、不改取用神（婚占男女看 askType）；缺省 1=男 = 上游 buildCaseSnapshotFields gender ?? 1"},
        ],
        do_not_assume=["lines", "gua_code", "question"],
    ),
    "tongshefa": _policy(
        intent="统摄法。",
        required_context=["taiyin", "taiyang", "shaoyang", "shaoyin or explicit acceptance of defaults"],
        ask_if_missing=[
            {"field": "four symbols", "question": "统摄法四象参数用默认还是指定？", "options": ["沿用默认", "指定太阴/太阳/少阳/少阴"]},
        ],
        safe_defaults=[
            {"field": "taiyin/taiyang/shaoyang/shaoyin", "value": "巽/坤/震/震", "meaning": "current contract default; ask if user expects custom setup"}
        ],
    ),
    "canping": _policy(
        intent="邵子参评数 / 金锁银匙：以年纳音定部、四柱起数、查本命/大运/流年歲運条文。",
        required_context=["birth date", "birth time", "longitude (真太阳时可选)", "gender", "method (明法/古法)"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间、经度（真太阳时用）和性别。"},
            {"field": "method", "question": "取法用明法还是古法？", "options": ["明法（月支反向取日宫·默认）", "古法（八字日支为日宫）"]},
            {"field": "gender", "question": "性别？（男命 / 女命取法不同）", "options": ["男", "女"], "values": [1, 0]},
            {"field": "timeAlg", "question": "用真太阳时还是钟表时？", "options": ["真太阳时（星阙默认，按经度+均时差校正）", "钟表时 timeAlg=1"]},
        ],
        safe_defaults=[
            {"field": "method", "value": "ming", "meaning": "明法·月支反向取日宫（星阙默认）"},
            {"field": "timeAlg", "value": 0, "meaning": "真太阳时：上游 AI 挂载无头 buildFieldObject timeAlg ?? 0；页面全局字段出厂亦 0（CanPingMain 的 fieldVal 回退 1 从不生效）"},
            {"field": "after23NewDay", "value": 1, "meaning": "23 点后归次日（星阙出厂全局日界；影响 23 点档生人的日柱/日支）"},
        ],
        do_not_assume=["gender", "method"],
    ),
    "heluo": _policy(
        intent="河洛理数：以四柱天地数起先天/后天卦与元堂，推命运篇与大限·岁运（含元堂爻辞）。",
        required_context=["birth date", "birth time", "longitude (真太阳时可选)", "gender"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间、经度（真太阳时用）和性别。"},
            {"field": "timeAlg", "question": "用真太阳时还是钟表时？", "options": ["真太阳时（星阙默认，按经度+均时差校正）", "钟表时 timeAlg=1"]},
            {"field": "quHuaGong", "question": "取化工法用哪一档？（只在四立前十八日土用期生人有差）", "options": ["土王寄坤艮（星阙默认）", "直取四方伯 siFangBoOnly"]},
            {"field": "gender", "question": "性别？（男命 / 女命取法不同）", "options": ["男", "女"], "values": [1, 0]},
        ],
        safe_defaults=[
            {"field": "timeAlg", "value": 0, "meaning": "真太阳时：上游 AI 挂载无头 buildFieldObject timeAlg ?? 0；页面全局字段出厂亦 0（HeLuoMain 的 fieldVal 回退 1 从不生效）"},
            {"field": "after23NewDay", "value": 1, "meaning": "23 点后归次日（星阙出厂全局日界；影响 23 点档生人的日柱）"},
            {"field": "quHuaGong", "value": "tuWangKunGen", "meaning": "土王寄坤艮：土用期补坤艮/反乾兑（上游挂载 schema 缺省）；改 siFangBoOnly 只动 [命运篇] 化工/反化工行"},
            {"field": "huangdiOffset", "value": 2697, "meaning": "纪年基准（公历=黄帝纪元−2697，上游缺省）；只动 [断验] 纪年行"},
        ],
        do_not_assume=["gender"],
    ),
    "yizhangjing": _policy(
        intent=(
            "一掌经：农历生辰四宫十二星（六道），排命宫/人事十二宫/格局/重犯/大限/小限流年十二神，可叠神煞合参层。"
            "\n排盘选项 = 上游 KinAstroMain.buildYizhangjingOpts 同键，缺省 = 桌面出厂档（「秘传口诀」预设）："
            "shunniRule yangNanYinNv/menShunNvNi；mingGongMethod shiShang/shuZhiMao；dingYue lunar/jieqi；"
            "dayunLength 7/10；dayunStartAge mi/age1；xiaoxianStart ri/yue；xiaoxianDir chart/always；"
            "annualMethod xiaoxian（只出小限）/liunian（只出流年十二神，同时出 [流年总论]）/未设（两法并列 + [流年总论]，"
            "同上游 AI 挂载无头重算缺省；桌面页出厂为小限）；flowShenSet A/B/C；"
            "leapRule half/midnight；zaoZiAdjust；starNaming A/B/C；daoTerm gui/edao；gradeSet standard/variant；"
            "chongfanKou alpha/beta；tongxianShow（童限，出厂开）；shenshaLayer（神煞合参层，出厂关）。"
        ),
        required_context=["birth date", "birth time", "gender"],
        ask_if_missing=[
            {"field": "date/time", "question": "请提供出生日期、时间和性别（一掌经按农历口径排盘）。"},
            {"field": "gender", "question": "性别？（男命 / 女命取法不同）", "options": ["男", "女"], "values": [1, 0]},
            {"field": "dingYue", "question": "定月用农历月还是节气月？", "options": ["农历月（默认，闰月十五折半）", "节气月（按八字月支序）"]},
            {"field": "annualMethod", "question": "逐年看小限还是流年十二神？（文献明训两法只用一套；不指定则两法并列）", "options": ["小限 xiaoxian", "流年十二神 liunian", "两法并列（不指定，同星阙 AI 挂载缺省）"]},
        ],
        safe_defaults=[
            {"field": "dingYue", "value": "lunar", "meaning": "农历月，闰月十五折半归属"},
            {"field": "dayunLength", "value": 7, "meaning": "大限一宫 7 年（通行口径）"},
            {"field": "annualMethod", "value": None, "meaning": "未设 = 小限与流年十二神两法并列（星阙 AI 挂载无头重算的缺省：record 不带该键；桌面页出厂档 yizhangjingAnnual 为小限）"},
            {"field": "shenshaLayer", "value": False, "meaning": "神煞合参层关（星阙桌面出厂档 yizhangjingShensha=false；开则多出 [神煞合参] 段）"},
            {"field": "after23NewDay", "value": 1, "meaning": "23 点后归次日（星阙出厂全局日界；影响 23 点档生人的日柱与农历日）"},
            {"field": "timeAlg", "value": 0, "meaning": "真太阳时：上游 AI 挂载无头 buildFieldObject timeAlg ?? 0；页面全局字段出厂亦 0（YiZhangJingMain 的 fieldVal 回退 1 从不生效）；改它会改生时支"},
        ],
        do_not_assume=["gender"],
    ),
    # 命 · 其他两个「一工具多子术」（上游 v3.14.0）。每段一个子术；只要其中几段用通用的 response_sections（段名或序号）。
    "dongya": _policy(
        intent=(
            "东亚诸术：一次出八段，每段一个子术——[藏历]（浦派时轮历：出生藏历日 / 年五行生肖 / 胜生周）、[藏占]（流年八卦 Parkha · "
            "九宫 Mewa · 魂命煞）、[蒙古 Zurkhai]（年支月支相位）、[算命学]（三柱 / 藏干 / 天中杀）、[九星气学]（本命星 / 月命星 / 日命星）、"
            "[洛书流年]、[五运六气]（出生那一运气年与所在运步气步、流年的中运 / 司天在泉；大寒换年）、[易卦星盘]（七政度卦 / 座卦 / 宫卦与合卦，另出易卦推运）。前七段只读出生资料、本机算；易卦星盘另读本命盘七政的黄经与宫位。"
            "\n只要其中几段：response_sections=[\"藏历\", \"九星气学\"]（段名或序号）。问藏历 / 九星气学 / 算命学 / 易卦星盘中的任何一个都用本工具。"
            "\n干支历按直接时间、0 点换日、年按立春月按节（技法定义，不随 timeAlg / 日界设置）；藏历民用日从当地平太阳时 5 点起算（随经度变）。"
            "流年缺省 = 今年（藏占按藏历年、洛书 / 天中杀按盘时区的公历年），易卦推运的环位按今天算——同一张盘隔天 / 隔年再排，这几行会变。"
        ),
        required_context=COMMON_BIRTH_FIELDS + ["gender"],
        ask_if_missing=[
            {"field": "birth data", "question": "请提供出生日期、时间和出生地（城市即可；藏历日界按当地经度算，易卦星盘读本命盘）。"},
            {"field": "gender", "question": "性别？（藏占流年八卦男命起离顺行、女命起坎逆行）", "options": ["男", "女"], "values": [1, 0]},
            {"field": "flowYear", "question": "流年看哪一年？（藏占流年八卦 / 当年九宫、洛书流年、天中杀近年都跟它走）", "options": ["今年（默认）", "指定年份（flowYear，1–9999）"]},
            {
                "field": "fenyeVersion/ichingMerge/hsys",
                "question": "算命学藏干表、易卦星盘合卦方式与宫制是否沿用星阙默认？",
                "options": ["沿用默认（藏干通行版 · 按地平上下合卦 · 宫制 1 Alcabitius）", "指定（键见 options_keys）"],
            },
        ],
        safe_defaults=[
            {"field": "flowYear", "value": None, "meaning": "未给 = 今年（上游页面流年框留空 / 挂载齿轮「留空 = 今年」）；实际用的年份在 data.dongya.settings.flowYear"},
            {"field": "fenyeVersion", "value": "common", "meaning": "算命学藏干表通行版（上游 EAST_ASIA_PAGE_SETTINGS 出厂值；fajue = 法诀版，改 [算命学] 藏干行）"},
            {"field": "ichingMerge", "value": "horizon", "meaning": "星卦按地平上下合入：7–12 宫合上卦、1–6 宫合下卦（upper 恒合上卦 / lower 恒合下卦；改 [易卦星盘] 各行「→」后的卦）"},
            {"field": "hsys", "value": 1, "meaning": "宫制 1 Alcabitius（星阙 DefaultHouseSystem）：决定七政落宫 → [易卦星盘] 的宫卦与按地平合卦"},
            {"field": "zodiacal", "value": 0, "meaning": "回归黄道；1 = 恒星黄道（[易卦星盘] 的度卦 / 座卦按恒星黄经取，同上游页面读当前盘）"},
        ],
        do_not_assume=["gender", "flow year when the user asks about a specific year"],
    ),
    "zhufang": _policy(
        intent=(
            "诸方杂术：一次出四段，每段一个子术——[玛雅历]（长计历 / 卓尔金 / 哈布 / 九夜神 / 十三日组）、[十三月亮历]（Dreamspell Kin / 调性 / 图腾 / 波符）、"
            "[人类图]（类型 / 内在权威 / 人生角色 / 轮回交叉 / 中心 / 通道 / 个人与设计两组闸门）、[灵名字母]（五要点投字 / 十一宫与象限四宫度数主星）。"
            "玛雅历与十三月亮历只读出生日期、本机算；人类图与灵名字母由本地后端按出生时刻与地点算。"
            "\n只要其中几段：response_sections=[\"人类图\"]（段名或序号）。问玛雅历 / 十三月亮历 / 人类图 / 灵名字母中的任何一个都用本工具。"
            "\n公元前日期不排两种历（段内写明）；后端没算出某块时该段写「未算出」并进 warnings。人类图按定义用回归黄经，zodiacal=1 不生效。"
        ),
        required_context=COMMON_BIRTH_FIELDS,
        ask_if_missing=[
            {"field": "birth data", "question": "请提供出生日期、时间和出生地（城市即可；人类图按出生时刻算，灵名字母读上升与宫头）。"},
            {
                "field": "mayanCorrelation/hdTrueNode/spiritQuadrant/hsys",
                "question": "玛雅历关联常数、人类图交点、灵名字母象限与宫制是否沿用星阙默认？",
                "options": ["沿用默认（584283 · 真交点 · 象限 1（1·4·7·10 宫）· 宫制 1 Alcabitius）", "指定（键见 options_keys）"],
            },
        ],
        safe_defaults=[
            {"field": "mayanCorrelation", "value": 584283, "meaning": "GMT 关联常数（2012-12-21 = 13.0.0.0.0）；584285 / 584286 让长历日数与卓尔金 / 哈布各退 2 / 3 日"},
            {"field": "hdTrueNode", "value": True, "meaning": "人类图用真交点（false = 平交点；只改个人 / 设计两组的北交 / 南交闸门，可能连带改通道与类型）"},
            {"field": "spiritQuadrant", "value": 1, "meaning": "灵名字母象限取 1·4·7·10 宫（2 = 2·5·8·11 宫，3 = 3·6·9·12 宫）"},
            {"field": "hsys", "value": 1, "meaning": "宫制 1 Alcabitius（星阙 DefaultHouseSystem）：决定十一宫与象限四宫的宫头 → [灵名字母] 的度数主星行"},
        ],
    ),
    "acg": _policy(
        intent="占星地图（AstroCartoGraphy）：本命时刻行星地理投影线（MC/IC 经度、天顶点、偕升纬度带、线交点）。",
        required_context=COMMON_BIRTH_FIELDS,
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间和出生地（城市名或坐标）。"},
            {"field": "mode", "question": "投影口径沿用默认吗？", "options": ["默认（mundo 真黄纬 + 大圆 + Sepharial 地理等价）", "指定 mode/lsMode/geodetic"]},
        ],
        safe_defaults=[
            {"field": "mode", "value": "mundo", "meaning": "真黄纬本体（Jim Lewis 原版口径）"},
            {"field": "lsMode", "value": "great", "meaning": "本地空间线取大圆"},
            {"field": "pointOrb", "value": 2.0, "meaning": "落点命中容许度（上游缺省）"},
        ],
        output_contract=(
            "问「某城市对我如何」时传 clickPlace（城市名，自动换成坐标）或 clickLat/clickLon（十进制，西经为负）→ [落点分析] 段给该地"
            "命中线（临角的星+距离）/重置四角/敏感点（宿命点/东升点/共升点/极地上升/映点）。"
            "传 eventKind（日月食/朔望/四至入境）→ [事件时刻] 段给 UTC 时刻（CCG 事件线用）。"
            "传 eclipse=prenatal/postnatal（可配 eclipseFilter=central）→ [占星地图] 加「◆ 日食路径」（出生前 / 后最近一次日食的"
            "食甚时刻、地点、食分、食带宽、中心线起止）；传 climes=klimata/parallels（可配 climesObliquity）→ 加「◆ 七气候带 / 托勒密纬圈」。"
            "两层缺省都关。上游 v3.16.0 另有两块：showLots=true →「◆ 阿拉伯点线」（福点 / 精神点 / 古典点 / lotsCustom 自定义点的中天 / 天底经线）；"
            "showTreasure=true（须 clickPlace 或 clickLat/clickLon 落点）→「◆ 寻宝图评分」（离线 8° 内行星线的透明加权分）。缺省都关。"
        ),
    ),
    "xuanshi": _policy(
        intent="玄史（中国玄学史知识库）：7900+ 玄学事件（原文/白话/解读/引证）、27000+ 史书天象、人物图谱、朝代/术数/天象名词与时间线。纯检索，只读。",
        required_context=["action 或 q"],
        ask_if_missing=[
            {"field": "q", "question": "要查什么？（人物 / 事件关键词 / 术数名 / 天象类别皆可；也可给 action 走结构视图）"},
        ],
        safe_defaults=[
            {"field": "action", "value": "search", "meaning": "缺省走全文检索"},
            {"field": "limit", "value": 30, "meaning": "默认返回前 30 条"},
        ],
        output_contract=(
            "q 是短词（人名 / 天象 / 术数名），不是整句话：整句恒为 0 条。查某朝某类天象用 action=celestial：omen（日食 / 月食 / 彗孛 / 流星 / 客星 / 五星 / 月犯 / 云气）"
            "+ dynasty（天象按单个朝代：西汉、东汉、西晋、唐、北宋…）或 history（晋书、宋史…，简繁都认）或 year_from / year_to（公元前为负），可再加 q（如 荧惑守心）。"
            "查玄学事件用 action=events：dynasty 是大段（先秦两汉、东汉、三国、两晋、南北朝、隋、唐、五代、宋、辽金、元、明）+ technique / q。"
        ),
    ),
    "bazi_inverse": _policy(
        intent="八字反查：四柱干支 → 候选公历出生时刻（逐年回推）。纯反查，无结果敏感设置。",
        required_context=["pillars (四柱干支)"],
        ask_if_missing=[
            {"field": "pillars", "question": "四柱干支是什么？（年/月/日/时各一组，如 甲子 丙寅 戊辰 庚申）"},
            {"field": "fromYear", "question": "从哪一年开始回推？（缺省=今年）"},
        ],
        safe_defaults=[
            {"field": "count", "value": 3, "meaning": "默认给 3 个候选"},
            {"field": "desc", "value": True, "meaning": "默认向过去回推"},
        ],
    ),
    "astrodata": _policy(
        intent="名人星盘数据库（离线只读检索，5.9 万人）：按姓名 / 简介（职业等）/ 太阳·月亮·上升星座 / 性别 / 出生年 / 生日 / 出生地 / Rodden 评级筛选；"
        "单人详情含可直接排盘的出生数据、生平事件与人际关系。",
        required_context=["query、personTitle 或任一筛选条件"],
        ask_if_missing=[
            {"field": "query", "question": "要检索哪位名人或哪个关键词？（库内条目以英文为主）"},
        ],
        safe_defaults=[
            {"field": "limit", "value": 20, "meaning": "默认返回前 20 条"},
        ],
        output_contract=(
            "筛选可以叠加：sun / moon / asc（星座中英文都认；asc 只查有出生时刻的）、personGender（male / female）、birthYear 或 birthYearFrom / birthYearTo、"
            "category（库里的分类只有几种：「生日:5月15日」「出生地:巴黎」「1947年出生」「太阳 5° 双鱼座」）、categories（多个分类取交集）、rodden、hasTimeOnly。"
            "职业不是分类：写进 query 并传 scope=bio（只查简介），如 query=物理学家。scope=name 只查姓名。sort：relevance（缺省）/ name / birth_asc / birth_desc。"
            "给用户看人时带上 Rodden 评级；要排这个人的盘，用 personTitle 取详情里的「排盘入参」。"
        ),
    ),
    "suzhan": _policy(
        intent="宿占/宿盘（人事十二宫缺省按八字公式起盘，读 Java /chart 农历时支；ASC 档不需要）。",
        required_context=COMMON_BIRTH_FIELDS,
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生/事件日期、时间和地点（城市即可）。"},
            {
                "field": "doubingSu28/houseStartMode",
                "question": "宿法与人事十二宫起法是否沿用星阙默认？（宿法改二十八宿度数，起法改宫序）",
                "options": ["沿用默认（宿法 0 荀爽距星 · 八字公式起盘）", "指定宿法 0–8 / ASC 起盘"],
            },
        ],
        # 上游 models/astro.js:117-119（doubingSu28 新盘种子缺省 0）/ :312-316（houseStartMode 0）/ :81-83（hsys=DefaultHouseSystem 1）。
        safe_defaults=[
            {"field": "doubingSu28", "value": 0, "meaning": "星阙默认：宿法 0（荀爽距星）；0–8 九档见 options_keys"},
            {"field": "houseStartMode", "value": 0, "meaning": "星阙默认：八字公式起盘（1=ASC 起盘）"},
            {"field": "hsys", "value": 1, "meaning": "星阙页面缺省宫制 1（Alcabitius）"},
        ],
    ),
    "hellen_chart": ASTRO_CHART_POLICY,
    "guolao_chart": ASTRO_BIRTH_POLICY,
    "germany": ASTRO_BIRTH_POLICY,
    "agepoint": AGEPOINT_POLICY,
    "distributions": DISTRIBUTIONS_POLICY,
    "jaynesprog": JAYNESPROG_POLICY,
    "vedicprog": VEDICPROG_POLICY,
    "ephemeris": EPHEMERIS_POLICY,
    "returntimeline": RETURNTIMELINE_POLICY,
    "prenatalsyzygy": PRENATALSYZYGY_POLICY,
    "prog": PROG_POLICY,
    "planetaryarc": PLANETARYARC_POLICY,
    "planetaryages": PLANETARYAGES_POLICY,
    "balbillus": BALBILLUS_POLICY,
    "yearsystem129": YEARSYSTEM129_POLICY,
    "persiandirected": PERSIANDIRECTED_POLICY,
    "triplicityrulers": TRIPLICITYRULERS_POLICY,
    "keypoints": KEYPOINTS_POLICY,
    "lunationphase": ASTRO_BIRTH_POLICY,
    "extrareturns": EXTRARETURNS_POLICY,
    "neroman": NEROMAN_POLICY,
    "bezzafigure": BEZZAFIGURE_POLICY,
    "jayprofection": JAYPROFECTION_POLICY,
    "michon": MICHON_POLICY,
    "timelords": TIMELORDS_POLICY,
    "horary": _policy(
        intent="卜卦 / horary：盘的时刻是「提问的当下」（占者收到问题、心中疑问成形的那一刻），不是当事人的出生时间。按问题类别取事项宫。",
        required_context=["提问时刻 date/time/zone", "提问地点 lon/lat", "问题类别 category"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供「提问当下」的日期、时间和地点（城市即可；卜卦以提问时刻起盘，不是出生时间）。"},
            # 上游 CATEGORY_DEF 20 类；中文名/事项宫全表见 options_keys.category。
            {
                "field": "category",
                "question": "问的是哪一类事？",
                "options": [
                    "综合 general", "财物 wealth", "兄弟/亲属 family", "房产/田宅 property", "父亲 father", "母亲 mother",
                    "子嗣 pregnancy", "疾病 health", "婚姻/对象 marriage", "官非/对手 lawsuit", "盗窃/失物 theft",
                    "死亡/遗产 death", "旅行 travel", "事业/职位 career", "愿望 hope", "私敌 enemy", "消息/书信 message",
                    "失物(非盗) lost", "走失活物 lost_animal", "买卖 trade",
                ],
                "values": [
                    "general", "wealth", "family", "property", "father", "mother", "pregnancy", "health", "marriage",
                    "lawsuit", "theft", "death", "travel", "career", "hope", "enemy", "message", "lost", "lost_animal", "trade",
                ],
            },
            # 流派同时定起盘字段（宫制/界系/三分集/福点反转/星群，上游 horaryBackendFields）→ 结果敏感，缺省不静默。
            {
                "field": "school",
                "question": "卜卦按哪一派判？（流派同时决定宫制、界系、三分集等起盘口径）",
                "options": ["经典主流 classical（默认）", "文艺复兴 renaissance", "当代严谨 strict", "序列判读 sequence", "希腊化 hellenistic", "中世纪 medieval", "现代心理 modern"],
                "values": ["classical", "renaissance", "strict", "sequence", "hellenistic", "medieval", "modern"],
            },
        ],
        safe_defaults=[
            {"field": "category", "value": "general", "meaning": "综合判断：事项守护星取月亮下一个入相的星（命主星本身除外）/ 相关宫主"},
            {"field": "school", "value": "classical", "meaning": "经典主流：Regiomontanus（hsys 2）· 托勒密界经典传本 · 托勒密三分 · 七政"},
            {"field": "orbScale", "value": 1, "meaning": "容许度按星阙默认表、不缩放（orbs 可逐星改，键表见 options_keys）；相位全览、成相、月亮的故事随它变"},
            {"field": "orbs", "value": None, "meaning": "逐星容许度：不给 = 星阙默认表"},
        ],
        do_not_assume=["提问时刻（绝不可编造，必须是占者真实收到问题的时刻）", "问题类别"],
    ),
    "election": _policy(
        intent="择日 / electional：评估某个「候选时刻」适不适合做某事；盘的时刻是被评估的候选时间，topicId 决定用事规则包与红线。",
        required_context=["候选时刻 date/time/zone", "举事地点 lon/lat", "用事类型 topicId"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供要评估的候选日期、时间和举事地点（城市即可）。"},
            {"field": "topicId", "question": "做什么事（用事类型）？", "options": ["结婚 marriage", "开业/创业 business", "入宅/迁居 move_in", "购屋 buy_property", "买卖交易 trade", "购车 buy_car", "签约 contract", "手术 surgery", "出行 travel", "求职 job_hunt", "其它（37 类全表见 options_keys.topicId）"]},
        ],
        safe_defaults=[
            {"field": "topicId", "value": "marriage", "meaning": "默认按结婚用事规则包评估"},
            {"field": "orbScale", "value": 1, "meaning": "容许度按星阙默认表、不缩放（orbs 可逐星改，键表见 options_keys）；只作用于择日盘本身"},
            {"field": "orbs", "value": None, "meaning": "逐星容许度：不给 = 星阙默认表"},
        ],
        # natal 可选：给了才加产 [本命合参] 与 [回归与主限]（择日前最近日/月返 + ±240 日主限命中）。
        do_not_assume=["候选时刻", "用事类型", "本命出生资料 natal（只在用户给出时传，不可编造）"],
    ),
    "geomancy": _policy(
        intent="天文地占 / astronomical geomancy：缺省由软件以系统随机源起卦（seedMode random，192 字节真随机记录作种子，同上游页面；dice/coins/sand/tablets 皮肤四法同源），回传 data.seed 传回即原样重开；seedMode=time_seed 按起卦时刻派生（同刻同盘）。由 4 母卦推 16 图形入十二宫，取判官/见证/解读技法断吉凶。",
        required_context=["起卦时刻 date/time/zone", "起卦地点 lon/lat", "所问 question", "问类 questionType"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供起卦的日期、时间和地点（城市即可；随盘记录，起卦本身由软件真随机，也可传回上次的 seed 重开）。"},
            {"field": "question", "question": "所问何事？请给出具体问题。"},
            # 后端 _QTYPES 十一类（webgeomancysrv.py:42-46）；此前给的 lawsuit/theft/pregnancy/property/travel/hope
            # 后端不认、静默改回 custom。
            {"field": "questionType", "question": "问的是哪一类？", "options": ["综合/自定 custom", "命主/性格 life", "疾病 health", "财物 wealth", "婚姻/合伙 marriage", "事业/名誉 career", "子女/恋爱 children", "远行 journey", "宗教/学问 religion", "对手/暗敌 enemy", "死亡/遗产 death"]},
        ],
        safe_defaults=[
            {"field": "questionType", "value": "custom", "meaning": "自定问类：按主问句判事项宫"},
            # 上游页面与 AI 挂载复算恒发这三项（GeomancyMain.js:1150-1158 / :808-817），换流派不改。
            {"field": "quesitedHouse", "value": None, "meaning": "所问宫缺省 = 问类预设宫（custom/life 一宫、wealth 二宫、career 十宫…）"},
            {"field": "readingScope", "value": "L3", "meaning": "读取范围 L3（不随流派回落；arabic_raml 内核默认 L2 也按 L3 发）"},
            {"field": "zodiacSystem", "value": "classical", "meaning": "黄道体系 classical（不随流派回落；european_planetary 内核默认行星黄道也按 classical 发）；可选 planetary 行星归属 / planetary_alt 行星归属·乙（另一传本表）"},
        ],
        do_not_assume=["起卦时刻（须是真实起卦当下）", "所问内容", "不要替用户编种子：要重开同一盘只能用上次回传的 seed"],
        output_contract=(
            "includeCatalog=true 附 [十六卦目录] 段（16 图形五行/主星/星座/性/象意总表，判读 grounding 用）。"
        ),
    ),
    "tarot": _policy(
        intent="塔罗 / tarot：缺省由软件以系统随机源洗牌（seedMode random，1344 字节真随机记录，同上游页面），回传 data.seed 传回即原样重开同一副牌；seedMode=birth 按姓名·出生时刻·地点派生；用户用自己的牌抽好了 → 传 cards（按牌阵位序报牌名，逆位写「逆位」，星阙 v3.16 实体牌局），不洗牌只按报出的成阵。按牌阵逐位取牌 + 正逆位 + 花色/元素/大牌统计 + Yes/No 定局与精华牌。",
        required_context=["起卦时刻 date/time（随盘记录）", "所问 question", "牌阵 spread"],
        ask_if_missing=[
            {"field": "date/time", "question": "请提供起卦的日期与时间（随盘记录；抽牌由软件真随机，也可传回上次的 seed 重开同一副牌）。"},
            {"field": "question", "question": "想问什么？请给出具体问题。"},
            # 键名 = 引擎 SPREADS 真键（spreads.js）；此前给的 one / relationship 不存在，被静默换成 three。
            {"field": "spread", "question": "用哪种牌阵？", "options": ["三张·过去现在未来 three", "凯尔特十字 celtic", "单张 single", "关系 relation", "马蹄 horseshoe", "其它（见 guidance options_keys.spread）"]},
        ],
        safe_defaults=[
            {"field": "spread", "value": "three", "meaning": "默认三张牌阵（过去·现在·未来）"},
            {"field": "deck", "value": "rws", "meaning": "默认韦特-史密斯牌（RWS 78 张）"},
        ],
        do_not_assume=["起卦时刻（随盘记录，须真实）", "所问内容", "不要替用户编种子：要重开同一副牌只能用上次回传的 seed"],
    ),
    "lingqian": _policy(
        intent=(
            "灵签 / 求签 lingqian：缺省由软件以系统随机源摇签、掷筊确认（不得圣筊就放回重求），落一支签，出签题、签诗、解签（圣意 / 东坡解 / 碧仙注 / 解曰 / 释义）、"
            "分类断、典故。四部签谱：guandi 关帝灵签（100 签，注解最全，缺省）、jiangdong 江东王灵签（100）、hongen 洪恩真君灵签（53，只有签诗）、"
            "zhusheng 注生堂灵签（64，专问生育，只有签诗）。用户在庙里已求得签：传 no（签号）+ set，只查签文、不再摇签。观音、黄大仙、妈祖等签谱没有，不要拿关帝签号去顶替。"
        ),
        required_context=["所问 question（求签先说事）", "签谱 set", "已求得签时的签号 no"],
        ask_if_missing=[
            {"field": "question / no", "question": "想求什么事？（心里默念一件具体的事；已经在庙里求到签，就告诉我是哪家的第几签）"},
            {"field": "set", "question": "用哪一部签谱？", "options": ["关帝灵签 guandi（默认）", "江东王灵签 jiangdong", "洪恩真君灵签 hongen", "注生堂灵签 zhusheng（只问生育）"]},
        ],
        safe_defaults=[
            {"field": "set", "value": "guandi", "meaning": "关帝灵签"},
            {"field": "jiao", "value": "one", "meaning": "掷得一次圣筊即算数；three = 连三圣筊，none = 不掷"},
            {"field": "category", "value": "general", "meaning": "通用；问类只决定 [分类断] 里先列哪一条"},
        ],
        do_not_assume=["所问之事", "签号（只有用户报出来的才填 no）", "不要替用户编 seed：重看同一签用上次回传的 seed"],
        output_contract="七段恒出：起盘信息 / 求签 / 签题 / 签诗 / 解签 / 分类断 / 典故；签文是繁体原书文字，讲解时照原文引、再用白话说。原书没有的部分段内会写明。",
    ),
    "xingming": _policy(
        intent=(
            "姓名学 xingming（熊崎健翁五格剖象法）：按康熙字典笔画（简体先换繁体）算天 / 人 / 地 / 外 / 总五格、八十一数理、三才，逐句注原书页码。"
            "三种用法：看一个名字（name + gender）；几个候选名并排（name + candidates）；还没定名、只给姓（surname + pickLen 1/2），列出四格全吉的笔画组合与每个笔画的常用字。"
            "只算笔画数理，不看字义读音、不结合八字喜用；只收中文姓名。"
        ),
        required_context=["中文姓名（含姓），或起名时的姓 + 名几个字", "性别"],
        ask_if_missing=[
            {"field": "name / surname + pickLen", "question": "要看哪个名字？请给中文姓名（含姓）。还没定名、想起名就告诉我姓什么、名要一个字还是两个字。"},
            {"field": "gender", "question": "是男孩 / 男士，还是女孩 / 女士？（有几个「头领数」原书判男命吉、女命大凶）", "options": ["男", "女", "未定（按男命判，并提醒哪几格会变）"]},
        ],
        safe_defaults=[
            {"field": "surnameMode", "value": "auto", "meaning": "自动认《百家姓》复姓；single = 一律按单姓"},
            {"field": "detail", "value": "brief", "meaning": "简要；full = 逐格附吉凶依据与特别数"},
            {"field": "pickSancai", "value": "any", "meaning": "起名只要求四格全吉；noXiong = 三才也不落凶"},
        ],
        do_not_assume=["姓名用字（同音字不能代填）", "性别", "一简对多繁的字按哪个繁体数（正文 [提醒] 会列出来，请用户确认后用 trad 指定）"],
        output_contract="[姓名与笔画] [五格] [八十一数理] [三才] [提醒]；给了 candidates 加 [候选比较]，给了 pickLen 加 [起名参考]。同一个名字各派说法不同，这里只是熊崎一派。",
    ),
    "fengshui": _policy(
        intent=(
            "风水理气（看房子 / 店铺 / 坟墓的坐向）：给坐向或向首罗盘度数 + 建成（入住）年，按所选流派起盘。18 派：玄空飞星、八宅、三合水法、"
            "金锁玉关、乾坤国宝、紫白飞星、辅星水法、净阴净阳、玄空大卦、形势峦头、择日选择、玄空六法、命理派、综合罗经、大玄空、水龙平洋、"
            "改造化煞、阳宅判断；可一次多派。各派互不相同是常态，分开讲、不要平均。形势类（形势峦头 / 水龙 / 化煞 / 阳宅判断）只评用户亲口描述的"
            "现场。在户型图上点位标注的那半边（纳气盘 / 八卦阳宅）要在星阙桌面版做。"
        ),
        required_context=["坐向或向首度数", "建成 / 入住年（玄空各派）", "流派"],
        ask_if_missing=[
            {"field": "facing", "question": "房子坐向是什么？最好报大门 / 阳台向外的罗盘度数（0–360），或二十四山（如坐子向午）；只知道朝南朝东也可以先起。"},
            {"field": "builtYear", "question": "房子哪一年建成或入住（大修过按大修年）？玄空各派按这一年定元运。实在不知道可以只看八宅。"},
            {"field": "school", "question": "想看哪一派？可多选。", "options": ["八宅 + 玄空飞星（默认）", "三合水法", "金锁玉关", "紫白飞星（流年 / 流月）", "综合罗经", "其它（18 派全表见说明）"]},
        ],
        safe_defaults=[
            {"field": "school", "value": ["bazhai", "xuankong"], "meaning": "八宅 + 玄空飞星（最常用的两派）；给了命主生年和性别再加命理派（以命配宅）"},
            {"field": "year", "value": None, "meaning": "流年缺省 = 今年（立春换年）；给 targetDate 就按那一天"},
            {"field": "options.xkDeep.school", "value": "shen", "meaning": "玄空门派沈氏（无锡）；另有 wuchang 无常 / zhongzhou 中州 / guangdong 广东"},
            {"field": "options.jian", "value": False, "meaning": "下卦盘；向首偏离山心属兼向时会提示，要替卦盘传 options.jian=true"},
        ],
        do_not_assume=["坐向（不要拿「一般都朝南」代填）", "建成年", "命主性别", "现场形势（水口、砂水、煞、门灶床位）"],
        output_contract=(
            "一派一段【风水·<派名>】，前面【起盘信息】写明坐向 / 元运 / 流年 / 命主的来历。只给八方时按该方正中一山起，warnings 会提醒量度数；"
            "参数对结果没有影响、或这一派不读，也在 warnings 里说明。"
        ),
    ),
    "lingqi": _policy(
        intent=(
            "灵棋经 / lingqi：缺省由软件以系统随机源掷十二棋（上四·中四·下四，一时掷之，古法「不可再擲」——要重看同一卦就传回上次的 seed / counts），"
            "上中下三层正面枚数成六十四卦之一，出 棋势（三才层位·耦敌·阴阳）/ 卦象 / 繇辞 / 诸家注（颜何陈刘）/ 课断 / 断诗。"
        ),
        required_context=["起卦时刻 date/time（随盘记录；seedMode=time_seed 时据此派生种子）", "所问 question"],
        ask_if_missing=[
            {"field": "date/time", "question": "请提供起卦的日期与时间（随盘记录；掷棋由软件真随机，也可传回上次的 seed / counts 重开）。"},
            {"field": "question", "question": "想问什么？请给出具体问题。"},
            {
                "field": "category",
                "question": "属于哪一类问事？（只影响问类标注，不改卦）",
                "options": ["通用 general", "仕途 career", "求财 wealth", "婚姻 marriage", "疾病 health", "行人 travel", "官讼 lawsuit", "家宅 home"],
            },
        ],
        safe_defaults=[
            {"field": "category", "value": "general", "meaning": "默认按通用问类标注"},
        ],
        do_not_assume=["起卦时刻（决定掷出的卦，须真实）", "所问内容", "counts（冻结卦只在复算既有盘时传，不许自造）"],
    ),
    "xiaoliuren": _policy(
        intent="小六壬 / xiaoliuren：任取三数（月/日/时）作一顺数自大安起，推三传（主流六宫 / 道门九宫）。起课为冻结值——三数一经起出即不重起，改流派只重排判读。占时可起（农历月/日/时支序三数）。",
        required_context=["起课三数 nums 或 起课时刻 date/time", "所问 askEvent", "流派 school"],
        ask_if_missing=[
            {"field": "nums / date-time", "question": "如何起课？给三个数 nums=[月,日,时]，或提供起课的日期/时间（按占时以农历月/日/时支序起）。"},
            {"field": "askEvent", "question": "所问何事？请给出具体问题。"},
            {"field": "school", "question": "用哪一派？", "options": ["主流六宫 main（大安/留连/速喜/赤口/小吉/空亡，各宫吉凶直断）", "道门九宫 dao（+病符/桃花/天德，含五行生克与拜解）"]},
        ],
        safe_defaults=[{"field": "school", "value": "main", "meaning": "默认主流六宫（六宫直断，无五行生克）"}],
        do_not_assume=["起课三数/起课时刻（决定三传，须真实）", "所问内容"],
    ),
    "feigong": _policy(
        intent="飞宫小奇门 / feigong：时上起青龙，甲乘龙飞九宫，布八门九星，看主（日干）客（日支）宫。局为冻结值——起支一经定局即不重起。占时可起（时支作起支 + 日干支）。",
        required_context=["起支 qiMode/qiZhi 或 起局时刻 date/time", "日干支 dayGan/dayZhi", "所问 askEvent", "命宫 mingAge/mingGender（可选）"],
        ask_if_missing=[
            {"field": "qiZhi / date-time", "question": "如何起局？给起支（时支/选支/数取/年支），或提供起局的日期/时间（按占时以时支起局）。"},
            {"field": "dayGan/dayZhi", "question": "日干支是什么？（主=日干、客=日支落宫）。占时可由起局时刻自动取。"},
            {"field": "askEvent", "question": "所问何事？"},
            {"field": "koujing", "question": "河魁口径用哪说？", "options": ["正说 zheng", "异说 yi"]},
        ],
        safe_defaults=[
            {"field": "qiMode", "value": "hour", "meaning": "默认按占时（时支）起局"},
            {"field": "koujing", "value": "zheng", "meaning": "默认河魁正说"},
        ],
        do_not_assume=["起支/起局时刻（决定全局，须真实）", "日干支", "所问内容"],
    ),
    "xiaochengtu": _policy(
        intent="小成图 / xiaochengtu：得一卦排入洛书九宫，正推旁推演事，四象定性、数占/三分两分定应期，股市模式研判开收盘。卦为冻结值——起卦一经起出即不重起，改用宫只重排推演。",
        required_context=["起卦法 qiguaFa + 该法之输入", "用宫 yongGong", "所问 askEvent"],
        ask_if_missing=[
            {"field": "qiguaFa", "question": "用哪种起卦法？", "options": ["手动上下卦 manual（up/lo + 动爻）", "两数 number（upNum/loNum + 天地数/先天数）", "股价 stock（open/close，字符串保末尾0）", "大衍蓍草 dayan（须给 seed 或 6 个 counts）", "占时梅花卦 time（date/time 起）"]},
            {"field": "cast-input", "question": "请给该起卦法所需的输入（手动=上下卦、两数=两数、股价=开收价、大衍=种子/蓍草数、占时=日期时间）。"},
            {"field": "askEvent", "question": "所问何事？"},
        ],
        safe_defaults=[
            {"field": "yongGong", "value": 1, "meaning": "默认用宫 1（坎宫）"},
            {"field": "qiguaShu", "value": "tiandi", "meaning": "两数模式默认天地数"},
            {"field": "piKoujing", "value": "zheng", "meaning": "闢卦细判口径=正传（得配害·失配利，上游缺省）；yiwen=异文（得配利·失配害），只改 [四象] 的闢卦判读"},
        ],
        do_not_assume=["起卦法与起卦输入（决定卦，须真实；大衍 / 摇钱不给 seed 即软件真随机，回传 counts 可原样重开）", "所问内容"],
    ),
    "guice": _policy(
        intent="皇极轨策 / guice：十二法之一起一卦，演策数（或轨数）成四位卦，取体用生克断吉凶，兼三要十应、元会运世、大定起数。卦为冻结值——起卦一经起出即不重起，改流派/十开关只重排断法。",
        required_context=["起卦法 qiguaFa + 该法之输入", "起卦时刻 date/time（元会运世/时方所需四柱）", "流派/十开关（可选）", "所问 askEvent"],
        ask_if_missing=[
            {"field": "qiguaFa", "question": "用哪种起卦法？", "options": ["年月日时 time", "报数 baoshu(nums)", "物数 wushu(wuShu)", "声音 shengyin(shengShu)", "字占 zizhan(text+shu+tones)", "丈尺 zhangchi / 尺寸 chicun", "为人 weiren / 自己 ziji(qu+shu)", "动物·五方 dongwu / 端法 duanfa(wuGuaNum+fangGuaNum)", "惊悟 jingwu(kind)"]},
            {"field": "cast-input + date/time", "question": "请给该起卦法所需的输入，并给起卦的日期/时间（元会运世、时方需四柱）。"},
            {"field": "school", "question": "用哪一流派预设？", "options": ["默认·心易发微 default", "梅花 meihua", "周易数 zhouyishu", "大定 dading", "自定 custom"]},
            {"field": "askEvent", "question": "所问何事？"},
        ],
        safe_defaults=[
            {"field": "qiguaFa", "value": "time", "meaning": "默认年月日时起例"},
            {"field": "school", "value": "default", "meaning": "默认心易发微本"},
        ],
        do_not_assume=["起卦法与起卦输入（决定卦，须真实）", "起卦时刻", "所问内容"],
    ),
    "zhengchuan": _policy(
        intent="神数正传 / zhengchuan：铁板/邵子/大定/六亲/铁算心易 五流派共一入口。除铁算心易（查询层）外，以生辰四柱（立春界年柱 + 农历月日）起数装卦、查条文、推大运死月。",
        required_context=["流派 school", "生辰 date/time/zone+lon+lat（除 xinyi 外）", "性别 gender", "流派专属参数"],
        ask_if_missing=[
            {"field": "school", "question": "用哪一流派？", "options": ["铁板神数 tieban", "邵子神数 shaozi(fatherAge/motherAge/yuan)", "大定数 dading(dadingYear)", "六亲数 liuqin(askHourZhi/env)", "铁算心易 xinyi(查询 item/sound/ke/gong)"]},
            {"field": "gender", "question": "性别？（男命 / 女命取法不同）", "options": ["男", "女"], "values": [1, 0]},
            {"field": "date/time/gender", "question": "请提供出生的日期、时间、时区（+经度）与性别（铁算心易查询层除外）。"},
            {"field": "school-params", "question": "流派专属：邵子的父母年龄/元(上中下)、大定的所推流年、六亲的演算时辰/环境。"},
        ],
        safe_defaults=[{"field": "school", "value": "tieban", "meaning": "默认铁板神数"}],
        do_not_assume=["生辰四柱（决定起数，须真实）", "流派", "性别"],
    ),
    # wangji/cetian 沿用神数家族策略；三法心易起卦与判词库见各自 schema 字段描述（xinyiMethod/textKey）。
    "wangji": SHENSHU_POLICY,
    "wuzhao": SHENSHU_POLICY,
    "taixuan": SHENSHU_ZONE_POLICY,
    "jingjue": SHENSHU_POLICY,
    "shenyishu": SHENSHU_POLICY,
    "shaozi": SHENSHU_GENDER_ZONE_POLICY,
    "tieban": SHENSHU_GENDER_ZONE_POLICY,
    # 鬼谷分定经：性别/时区只改 [起盘] 展示行（live 实测条文与四柱不变）→ 不问，免假闸门。
    "fendjing": SHENSHU_POLICY,
    # 北极（大运顺逆）/南极（大运干支）/蠢子数（乾/坤码）按性别出不同盘（live 实测），此前从不问。
    "beiji": SHENSHU_GENDER_POLICY,
    "nanji": SHENSHU_GENDER_POLICY,
    "chunzi": SHENSHU_GENDER_ZONE_POLICY,
    # 演禽 live 实测（v0.36.0 收尾）：输出无时区/经纬度行，上海↔乌鲁木齐、timeAlg 翻转全部逐字节相同——
    # 它只按钟表时间换农历 + 性别取用，问地点就是假闸门（§5.12「改参数结果必变」的反例）。
    "xianqin": SHENSHU_GENDER_POLICY,
    "cetian": SHENSHU_PLACE_POLICY,
    "qizhengkin": SHENSHU_PLACE_POLICY,
    "mundane": _policy(
        intent="世俗盘 / mundane：某年某节气(春分/夏至/秋分/冬至)入宫时刻的盘（缺省），或新月 / 满月 / 日食 / 月食 / 恒星入境 / 地区建置 / 问事时刻的盘（mundaneType）。",
        required_context=["year", "入宫节气(春分/夏至/秋分/冬至)", "观测地点 lon/lat/zone"],
        ask_if_missing=[
            {"field": "year", "question": "要看哪一年的入宫盘？"},
            {"field": "ingressTerm", "question": "用哪个入宫节气？", "options": ["春分（白羊入宫·年盘默认）", "夏至", "秋分", "冬至"]},
            {"field": "location", "question": "观测地点的经纬度与时区？（通常用首都/关切地）"},
        ],
        safe_defaults=[
            {"field": "ingressTerm", "value": "春分", "meaning": "白羊入宫，世俗年盘的标准起点"},
            {
                "field": "mundaneType",
                "value": "ingress",
                "meaning": "入宫盘；其余盘种在各自的时刻起盘：newmoon/fullmoon/solecl/lunecl = date+time 之前最近的一次（只给 year 则以那年入宫为准）；"
                "solunar/vedicmundane = year 的恒星入境；cycles = date+time；mundanehorary（世运卜卦）= 问事时刻，date/time/地点必填；"
                "region（地区盘）= regionKey 的建置时刻与地点（不给就用 date/time/地点），year 为推运目标年",
            },
        ],
        do_not_assume=["year", "location"],
    ),
    "harmonic": _policy(
        intent="调波盘 / harmonic chart：本命各点黄经×调波数取调波位置，并找同频(合相)。",
        required_context=COMMON_BIRTH_FIELDS + ["harmonic number (调波数)"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生/事件日期、时间和地点（城市即可）。"},
            {"field": "harmonic", "question": "用哪个调波数？", "options": ["H9（星阙默认）", "H5", "H7", "指定其它调波数（1–360）"]},
        ],
        safe_defaults=[
            {"field": "harmonic", "value": 9, "meaning": "星阙调波盘默认 H9"},
            {"field": "orb", "value": 2.0, "meaning": "同频合相容许度，星阙默认 2°"},
        ],
        do_not_assume=["harmonic number"],
    ),
    "chart": ASTRO_CHART_POLICY,
    "chart13": ASTRO_CHART_POLICY,
    "huangli": _policy(
        intent="老黄历日课：某一天的宜忌 / 值神值宿 / 彭祖百忌 / 吉神凶煞 / 冲煞胎神方位 / 时辰吉凶 / 物候 / 流年年神方位。",
        required_context=["date"],
        ask_if_missing=[
            {"field": "date", "question": "要看哪一天的黄历？（公历 YYYY-MM-DD）"},
        ],
        do_not_assume=[
            # 上游 v3.14.0 huangliDay.dayNineStarOf：九星值日 = 日紫白 zibai.dayCenter，不再是 lunar-javascript 的排法。
            (
                "「九星值日」按星阙日紫白排：离冬至 / 夏至最近的甲子换遁，置闰年在甲午换遁；闰期约 30 日"
                "（如 2020-06-20 ~ 07-19、2031-12-20 ~ 2032-01-18）与部分万年历不同，别拿别家的九星去改结果。"
            ),
        ],
        output_contract=["今日宜忌", "值神值宿", "冲煞·胎神·方位", "时辰吉凶"],
    ),
    "tongshu": _policy(
        intent="通书择日：按五流派各自的断语表判某日某用事的吉凶。",
        required_context=["date", "school", "event"],
        ask_if_missing=[
            {"field": "date", "question": "要择的是哪一天？（公历 YYYY-MM-DD）"},
            {
                # 键 = 引擎词表 tongshuSchools.js TONGSHU_SCHOOLS（上游 techniqueMountSettings.js:2086-2095）：
                # sanyuan 是「三元玄空大卦」、三垣列宿是 sanyuanliexiu（v0.40 前这里写反，照传 xuankong 得空结论）。
                "field": "school",
                "question": "用哪一派通书？（同一天在不同流派下结论可以完全相反，必须指定）",
                "options": [
                    "donggong 董公择日（星阙默认）",
                    "qimen 奇门叠数",
                    "sanyuanliexiu 三垣列宿",
                    "wutu 天元乌兔",
                    "sanyuan 三元玄空大卦",
                ],
                "values": ["donggong", "qimen", "sanyuanliexiu", "wutu", "sanyuan"],
            },
            {"field": "event", "question": "要择的用事是什么？（嫁娶 / 开市 / 安葬 / 动土 …）"},
        ],
        output_contract=["通书择日", "方法说明"],
    ),
    "babylon": _policy(
        intent="巴比伦占星：恒星黄道·毕宿锚盘（无宫位/无相位/无上升），解读装置是「位」三法与行星神性。",
        required_context=COMMON_BIRTH_FIELDS,
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {
                "field": "scheme/solstice",
                "question": "实位派系与分至规范取哪一套？（派系改「位」的落点、分至规范改春分度数）",
                "options": ["swissA10 + A10（春分白羊 10°，默认）", "systemA", "systemB", "B8（春分白羊 8°）"],
            },
        ],
        # [天象实算]（上游 v3.14.0）：七曜三道 / ziqpu 星钟 / 目标年取数 / 周期现象，随出生时刻与地点实算，没有自己的设置项。
        output_contract=["起盘信息", "七曜按宫", "分至天狼星", "位三法", "行星神性", "微黄道", "天象实算"],
    ),
    # 十二分盘/龙盘：与本命盘同一套出生资料，无额外结果敏感设置 → 沿用同一策略。
    "chart12": ASTRO_CHART_POLICY,
    "draconic": ASTRO_CHART_POLICY,
    "relocation": _policy(
        intent="重置盘(relocation)：保留出生时刻，按新居住地重算十二宫与上升/中天（行星黄经不变）。",
        required_context=COMMON_BIRTH_FIELDS + ["relocPlace（城市名；或 relocLat + relocLon）"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间和出生地点（城市即可）。"},
            {
                "field": "relocPlace / relocLat + relocLon",
                "question": "重置到哪个城市？（说城市名就行，如 伦敦；也可给经纬度 relocLat / relocLon，如 51n30 / 0w07）",
            },
        ],
        output_contract=["起盘信息", "宫位宫头", "星与虚点", "相位"],
    ),
    # 上游 v3.14.0 辅盘两页（词表单源 auxlab_vocab，对 vendored transformCharts.js 逐项锚定）。
    "transformchart": _policy(
        intent="变换盘：把本命盘按一种规则换算成一张新盘（旋转与翻转 / 分度重排 / 地方盘 / 换中心与换时刻 / 行星根数 / 坐标类比，共 33 种），"
        "出变换后的整盘与各点变换前后的黄经。",
        required_context=COMMON_BIRTH_FIELDS + ["transformKind (变换种类)"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {
                "field": "transformKind",
                "question": "做哪一种变换？（旋转与翻转 / 分度重排 / 地方盘 / 换中心与换时刻 / 行星根数 / 坐标类比 六组共 33 种，每种是一张不同的盘；星阙默认倒置盘）",
                "options": [f"{label}（{value}）" + ("（星阙默认）" if value == TRANSFORM_DEFAULTS["kind"] else "") for value, label in TRANSFORM_KIND_LABELS.items()],
                "values": list(TRANSFORM_KIND_LABELS),
            },
        ],
        safe_defaults=[
            {"field": "transformKind", "value": TRANSFORM_DEFAULTS["kind"], "meaning": "星阙变换盘页默认：倒置盘"},
            {"field": "transformVariant", "value": TRANSFORM_DEFAULTS["variant"], "meaning": "口径默认改进档（倒置盘 / 日升盘 / 九分盘 / 北交宫盘用；classic=经典档，四轴留在本命）"},
            {"field": "transformPlanet", "value": TRANSFORM_DEFAULTS["planet"], "meaning": "基准星默认月亮（叠置盘 / 行星中心盘 / 人格盘用）"},
            {"field": "transformShift", "value": TRANSFORM_DEFAULTS["shift"], "meaning": "叠置盘默认宫位与四轴不动"},
            {"field": "transformHouse", "value": TRANSFORM_DEFAULTS["house"], "meaning": "受孕盘默认对应本命第 1 宫头"},
        ],
        do_not_assume=["transformKind"],
        output_contract=["起盘信息", "宫位宫头", "星与虚点", "相位", "变换盘"],
    ),
    "zodiacsystems": _policy(
        intent="黄道制：黄经不变、只换分段——各点落在所选黄道版本（十三星座 / 十四星座 / 十二段不等分，共 19 种）的哪一段，"
        "并列真实星座（官方边界）、银河黄道、上次与下次换星座、十三宫。",
        required_context=COMMON_BIRTH_FIELDS + ["zodiacVersion (黄道版本)"],
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {
                "field": "zodiacVersion",
                "question": "用哪个黄道版本？（十三星座 / 十四星座 / 十二段不等分，共 19 种；各版本的座头与座长不同；星阙默认十三星座·甲本）",
                "options": [f"{label}（{value}）" + ("（星阙默认）" if value == ZODIAC_VERSION_DEFAULT else "") for value, label in ZODIAC_VERSIONS],
                "values": [value for value, _label in ZODIAC_VERSIONS],
            },
        ],
        safe_defaults=[{"field": "zodiacVersion", "value": ZODIAC_VERSION_DEFAULT, "meaning": "星阙黄道制页默认：十三星座·甲本"}],
        do_not_assume=["zodiacVersion"],
        output_contract=["黄道制"],
    ),
    "india_chart": _policy(
        intent="印度占星(Vedic)恒星黄道盘：分宫制全 24 制(indiaHsys 0–24) + 黄道岁差全 47(indiaAyanamsa)。",
        required_context=COMMON_BIRTH_FIELDS,
        ask_if_missing=[
            {"field": "date/time/place", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {
                "field": "indiaHsys",
                "question": "分宫制取哪一种？（共 24 制，缺省整宫/Rashi）",
                "options": [
                    "0 整宫/Rashi（默认）",
                    "5 等宫 / Lagna Bhava",
                    "7 Sripati（Bhāva Chalit）",
                    "3 KP / Placidus",
                    "其它（2 Regio / 4 Koch / 6 Vehlow / 8 Alcabitius / 10 Campanus / 13 Topocentric 等，见 INDIA_HOUSE_SYSTEM_LABELS）",
                ],
            },
            {
                "field": "indiaAyanamsa",
                "question": "黄道岁差(ayanāṃśa)取哪一制？（共 47 制，缺省 lahiri）",
                "options": [
                    "lahiri（默认）",
                    "raman",
                    "krishnamurti / KP",
                    "yukteshwar / true_citra / fagan_bradley",
                    "其它（共 47 制，见 SIDEREAL_AYANAMSA_LABELS）",
                ],
            },
        ],
        safe_defaults=[
            {"field": "indiaHsys", "value": 0, "meaning": "整宫制 / Rashi"},
            {"field": "indiaAyanamsa", "value": "lahiri", "meaning": "印占缺省 Lahiri"},
            {"field": "ad", "value": 1, "meaning": "公历纪年"},
            # 上游 v3.14.0 [穿界时刻]（utils/indiaExtraTables.js TRANSIT_DEFAULT_SELECTION）；起始日 = transitDate（缺省今天）。
            {"field": "indiaTransitPlanet", "value": "all", "meaning": "[穿界时刻] 看七星；也可只看 Sun/Moon/Mercury/Venus/Mars/Jupiter/Saturn 之一"},
            {"field": "indiaTransitKind", "value": "sign", "meaning": "[穿界时刻] 入星座；nakshatra 入星宿 / pada 入足 / kakshya 入 Kakshya"},
            {"field": "indiaTransitDays", "value": 90, "meaning": "[穿界时刻] 自过运日起 90 天；可选 30 / 90 / 180 / 366，段内最多列 200 行"},
        ],
        do_not_assume=["birth time", "birthplace", "timezone"],
        output_contract=(
            "[Yoga 判定表] 列 111 条规则里成立的（改进 / 经典两档各一列，两档都写，无需选档）；[印占补充表] = Graha Samaya / Dirah Bala"
            "（另附经典口径合计与西占版）/ 七个 Sphuta；[穿界时刻] 是另取的一张表（取不到时该段缺席并在 warnings 说明）。"
        ),
    ),
    "relative": _policy(
        intent="Relationship / relative chart.",
        required_context=["inner person birth data", "outer person birth data"],
        ask_if_missing=[
            {"field": "inner/outer", "question": "请分别提供双方出生日期、时间和地点（城市即可）。"},
            # 上游 AstroRelative.js hook 表 relative 0–4。
            {
                "field": "relative",
                "question": "关系盘类型用哪一种？",
                "options": ["比较盘（默认）", "组合盘", "影响盘", "时空中点盘", "马克斯盘"],
                "values": [0, 1, 2, 3, 4],
            },
        ],
        safe_defaults=[{"field": "relative", "value": 0, "meaning": "比较盘（星阙默认）"}],
        # [八重合] 的男方：两人的 gender 给了就按它；都没给或同性 = 星盘 A（上游同）。正文首行写明按谁算的——别替用户猜性别。
        do_not_assume=["either party's birth time/place", "either party's gender (it only sets the 八重合 groom side; unknown → chart A)"],
    ),
    "solarreturn": SOLARRETURN_POLICY,
    "lunarreturn": SOLARRETURN_POLICY,
    "solararc": SOLARARC_POLICY,
    "givenyear": SOLARRETURN_POLICY,
    "profection": PROFECTION_POLICY,
    "pd": PD_POLICY,
    "pdchart": PDCHART_POLICY,
    "zr": ZR_POLICY,
    "firdaria": PREDICTIVE_POLICY,
    "decennials": _policy(
        intent="Decennials / 十年大运 timeline.",
        required_context=COMMON_BIRTH_FIELDS,
        ask_if_missing=[
            {"field": "birth data", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {"field": "timeline settings", "question": "十年大运算法设置是否沿用星阙默认？", "options": ["沿用默认", "指定起算/历法/排序/日法"]},
        ],
        safe_defaults=[
            {"field": "startMode", "value": "sect_light", "meaning": "sect light"},
            {"field": "orderType", "value": "zodiacal", "meaning": "zodiacal order"},
            {"field": "dayMethod", "value": "valens", "meaning": "Valens day method"},
        ],
        do_not_assume=["birth time"],
    ),
    "otherbu": _policy(
        intent="西洋游戏 / 占星骰子：星、座、宫三颗骰子，哪颗没给就由软件以系统随机源掷（同上游 DiceMain，v3.15.0 真随机），掷出的值在 data.dice / data.cast.replay，传回即重开同一盘。",
        required_context=["question"],
        ask_if_missing=[
            {"field": "question", "question": "这次占问的问题是什么？"},
        ],
        safe_defaults=[
            {"field": "sign/house/planet", "value": None, "meaning": "不给 = 软件真随机掷（用户自己掷好了就照传三值）"}
        ],
        do_not_assume=["用户自己掷出的骰子值（给了就照用，不要替用户编）"],
    ),
    "ziwei_birth": _policy(
        intent="紫微斗数命盘（四化流派 + 22 个传本/排盘开关 + 流派叠层，键表见 options_keys；任一传本开关非缺省即走本地 ZiweiCalc 重排，同星阙）。",
        required_context=COMMON_BIRTH_FIELDS + ["gender"],
        ask_if_missing=[
            {"field": "birth data", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {"field": "gender", "question": "紫微需要性别，请选择。", "options": ["男", "女"], "values": [1, 0]},
            {"field": "after23NewDay/lateZiHourUseNextDay/timeAlg", "question": "子时换日、晚子时时柱和时间算法是否沿用星阙默认？", "options": ["沿用默认", "指定"]},
            {
                "field": "sihuaSchool/传本",
                "question": "四化流派与传本设置（大限跨度/天马/星集/三盘/闰月/晚子时/定年界线/火铃/亮度…）是否沿用星阙默认？",
                "options": ["沿用默认（通用·飞星 + 全缺省传本）", "指定流派或传本（键见 options_keys）"],
            },
        ],
        safe_defaults=[
            {"field": "after23NewDay", "value": 1, "meaning": _AFTER23_DEFAULT_MEANING},
            {"field": "sihuaSchool", "value": "beipai", "meaning": "星阙默认：通用·飞星四化"},
        ],
        do_not_assume=["gender", "birth time", "non-default sihuaSchool / 传本"],
    ),
    "ziwei_rules": _policy(
        intent="Fetch Ziwei rule metadata.",
        required_context=[],
        ask_if_missing=[],
        safe_defaults=[{"field": "request", "value": {}, "meaning": "rules have no required input"}],
    ),
    "bazi_birth": _policy(
        intent="八字命盘（同星阙八字页：本地 lunar.js 引擎起盘，公元前等域外日期与 byLon 走 Java；盘法/流派键见 options_keys）。",
        required_context=COMMON_BIRTH_FIELDS,
        ask_if_missing=[
            {"field": "birth data", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {"field": "timeAlg/after23NewDay/lateZiHourUseNextDay", "question": "真太阳时、子时换日、晚子时时柱是否沿用星阙默认？", "options": ["沿用默认", "指定设置"]},
            {"field": "gender", "question": "排大运需要性别，请选择。", "options": ["男", "女"], "values": [1, 0]},
            {
                "field": "godKeyPos/minggongMethod/school",
                "question": "神煞主位、命宫起法、断命流派是否沿用星阙默认？",
                "options": ["沿用默认（神煞按年柱 · 命宫通行版 · 传统综合）", "指定（键见 options_keys）"],
            },
            # v3.11.2：南纬出生月令口径会改月柱（胎元/命宫/大运随之）——只在出生地在南半球时才问，北纬不问。
            {
                "field": "southMonth",
                "question": "出生地在南半球：月令是否对冲？（只对南纬生效；星阙默认不对冲，月柱同北半球）",
                "options": ["不对冲（星阙默认）", "对冲（月支取对冲之支）"],
                "values": ["none", "chong"],
                "when": "lat < 0 / 纬度串带 s",
            },
        ],
        # 上游 BaZi.js:1058-1087 genParams + techniqueMountSettings.js:1692-1740 缺省。
        safe_defaults=[
            {"field": "timeAlg", "value": 0, "meaning": "星阙默认：真太阳时"},
            {"field": "after23NewDay", "value": 1, "meaning": _AFTER23_DEFAULT_MEANING},
            {"field": "godKeyPos", "value": "年", "meaning": "星阙默认：按年柱查神煞"},
            {"field": "minggongMethod", "value": "tongxing", "meaning": "星阙默认：命宫通行版"},
            {"field": "southMonth", "value": "none", "meaning": "星阙默认：南半球月令不对冲（北纬出生无影响）"},
            {"field": "byLon", "value": False, "meaning": "星阙默认（给 true 则整盘走 Java，本地引擎无此算法）"},
        ],
        do_not_assume=["birth time", "timezone", "birthplace"],
    ),
    "bazi_direct": _policy(
        intent="八字大运/流年/direct flow（与 bazi_birth 同源本地引擎，盘法/流派键见 options_keys）。",
        required_context=COMMON_BIRTH_FIELDS + ["gender"],
        ask_if_missing=[
            {"field": "birth data", "question": "请提供出生日期、时间和地点（城市即可）。"},
            {"field": "gender", "question": "排大运需要性别，请选择。", "options": ["男", "女"], "values": [1, 0]},
        ],
        safe_defaults=[
            {"field": "adjustJieqi", "value": False, "meaning": "星阙默认：不按纬度调整节气"},
            {"field": "after23NewDay", "value": 1, "meaning": _AFTER23_DEFAULT_MEANING},
        ],
        do_not_assume=["gender"],
    ),
    "jieqi_year": _policy(
        intent="节气年盘。",
        required_context=["year", "zone", "lat/lon"],
        ask_if_missing=[
            {"field": "year", "question": "要生成哪一年的节气盘？"},
            {"field": "location", "question": "地点/经纬度用哪里？"},
            {"field": "jieqis", "question": "要哪几个节气的盘？", "options": ["春分 / 夏至 / 秋分 / 冬至（默认）", "指定节气", "不要盘，只要二十四节气时刻表"]},
        ],
        safe_defaults=[{"field": "jieqis", "value": ["春分", "夏至", "秋分", "冬至"], "meaning": "四张分至盘；只要交节时刻表就传 seedOnly=true"}],
    ),
    "nongli_time": _policy(
        intent="农历/干支时间。",
        required_context=["date", "time", "zone", "lon", "lat when available"],
        ask_if_missing=[
            {"field": "date/time", "question": "请提供要换算的日期、时间和时区。"},
            {"field": "location", "question": "请提供经度；如需真太阳时也请提供纬度。"},
            {"field": "after23NewDay/lateZiHourUseNextDay/timeAlg", "question": "子时换日、晚子时时柱和时间算法是否沿用默认？", "options": ["沿用默认", "指定"]},
        ],
        do_not_assume=["timezone", "longitude"],
    ),
    "calendar_month": _policy(
        intent="黄历/万年历：整月农历/干支/节气/朔望月历，可选选中日详情。",
        required_context=["date (月份内任一天) 或 year + month"],
        ask_if_missing=[
            {"field": "date", "question": "要查询哪个月份的黄历？请给出该月内任一公历日期（或公历年、月）。"},
        ],
        safe_defaults=[{"field": "lon", "value": "120e00", "meaning": "东经 120 度标准历算经度（节气/朔望真时刻按此）"},
                       {"field": "zone", "value": "+08:00", "meaning": "农历按东八区定"}],
        do_not_assume=["timezone"],
    ),
    "gua_desc": _policy(
        intent="卦辞/卦义查询。",
        required_context=["name list"],
        ask_if_missing=[{"field": "name", "question": "要查询哪些卦名？请给出一个或多个卦名。"}],
        do_not_assume=["hexagram name"],
    ),
    "gua_meiyi": _policy(
        intent="梅易卦义查询。",
        required_context=["name list"],
        ask_if_missing=[{"field": "name", "question": "要查询哪些卦名？请给出一个或多个卦名。"}],
        do_not_assume=["hexagram name"],
    ),
}

# 三式口径词表挂到各工具策略上（horosa_agent_guidance 按工具回报 `options_keys`）：tools/list 字节预算吃紧，
# 长词表不进 schema 描述，住这里（sanshi chunk）。
# 写时复制：好几组工具共用同一个策略 dict（如 chart / chart12 / chart13 / draconic / hellen_chart），原地写 options_keys
# 会悄悄挂到同组每个工具上（tests/test_agent_guidance.py 锁）。
for _tool_name, _options_text in _SANSHI_OPTIONS_KEYS.items():
    TOOL_GUIDANCE[_tool_name] = {**TOOL_GUIDANCE[_tool_name], "options_keys": {"options": _options_text}}


# ── 命理盘法/流派键表（v0.40 mingli）──────────────────────────────────────────────────────────
# 这些键已在输入模型里声明（MCP 顶层按名直传），但**不进 tools/list 广告层**（x-horosa-hidden，预算见
# verify_mcp_list_budget）——键表与取值只在这里给。取值的唯一真值是引擎自带词表（紫微 = vendored
# ziweiOptions.js 各 *_OPTIONS；八字 = BaZi.js genParams + techniqueMountSettings.js:1692-1740；宿法 = guolaoData
# SU28_MODE_LABEL），认不出的值按缺省起盘并进 warnings；这里的文字只是说明，漂移不影响校验。
_CN_ZONE_KEY = "cnUnifiedZone: 缺省 true=Asia/Urumqi 且日期≥1949-10-01 按北京时间（Asia/Shanghai）折算；false=保留新疆地理时区（或直接给 +06:00）"
_MINGLI_OPTIONS_KEYS: dict[str, dict[str, str]] = {
    "ziwei_birth": {
        "sihuaSchool": "beipai 通用·飞星（缺省）| zhongzhou 中州派 | quanshu 全书系 | beixiang 北派(天相忌) | custom（配 sihuaCustomTable）",
        "sihuaCustomTable": '{"甲":["廉贞","破军","武曲","太阳"],…} 每干 [禄,权,科,忌]；旧入参 sihua 等同 custom',
        "daxianSpan": "10（缺省）| ju 局数年(出处待考)",
        "tianmaBasis": "year 生年支三合马（缺省·《全书》，v3.16.0 起）| month 月马",
        "starSet": "full（缺省）| north18 精简18星(河洛)",
        "sanPan": "tian（缺省）| di 地盘(身宫起) | ren 人盘(福德起)",
        "sanPanLifeMaster": "三盘命主（只在地盘 / 人盘起作用）：tian 固定取天盘命主（缺省）| follow 随观察盘命宫重取",
        "shangShi": "fixed（缺省）| yinyang 中州阴阳互换",
        "leapMonth": "mid_split（缺省）| next | prev | split_days | solar_term | split_star_month",
        "lateZi": "global（缺省=跟随 after23NewDay/lateZiHourUseNextDay；柱随全局、安星按当日）| zi_chu | midnight_split | zi_zheng | dual | quanshu_hai（上游 v3.16.1 照《全书》卷三：23 点段不换日、安星按亥时，四柱时柱仍随全局）",
        "yearBoundary": "lunar_1_1 正月初一（缺省）| lichun 立春",
        "huoling": "sanhe（缺省）| nanpai",
        "kongNaming": "modern 地空地劫（缺省）| book 天空地劫",
        "brightnessSource": "zi_jian（缺省）| quanshu | quanshu_full | custom（配 brightnessCustomTable {星:{支:档}}）",
        "lifeMasterBy": "ming_branch 命宫支（缺省·《全书》，v3.16.0 起）| year_branch 生年支",
        "changshengStart": "shui_tu（缺省）| huo_tu",
        "changshengDirection": "yinyang（缺省）| always_forward | gender 男顺女逆(《全书》)",
        "kongwangStyle": "double（缺省）| single",
        "kuiYue": "jia_wu_geng（缺省）| geng_ma_hu | liu_xin_hu_ma | geng_xin_hu_ma",
        "liuYueBasis": "doujun（缺省）| taisui（只影响 [运限] 流月）",
        "liunianSihuaGan": "year_gan（缺省）| ming_gong_gan（只影响 [运限] 流年）",
        "xiaoxianMode": "'0' 男顺女逆（缺省）| '1' 阳男阴女顺（= ziweiXiaoxianYinyang；只影响流年段小限行）",
        "开关(0/1，缺省 0)": "childLimit, zhongxian, huoPan, qishuWei, borrowPalace, taiSuiRuGua, flowLuanXi, flowHuoLing, flowShenshaOnChart, feihuaTable（宫干飞化表）, showDaySihua / showYearAges / showXiaoxianAges（宫位总览加日干四化括注 / 流年岁数列 / 小限岁数列）",
        "taijiPalace": "活盘太极点（配 huoPan=1）：宫名如 官禄 / 财帛，以该宫为新命宫逆布十二人事宫名（星曜不动）",
        "taiSuiRelatives": "「午:母:female 子」或 [{branch,role,sex}]（配 taiSuiRuGua=1）",
        "period": "公历日期 {from:'2027-03-01', to:'2027-03-07'} 或 {liuri:['2027-03-15']}（自动换成农历的年月日）；也可按序号 {daxian:[宫序0–11], daxianOrd:[第几限1–12], liunian:[公历年], liuyue:[农历月1–12], liuri:[农历日1–30], liushi:[0–11]} → [运限] 段",
        "规则": "任一传本开关非缺省（亮度/命主/流月/流年四化/小限/叠层开关除外）即本地 ZiweiCalc 重排盘并重算格局（同星阙）；旧入参 schools{…} 仍收，平铺键优先",
        "cnUnifiedZone": _CN_ZONE_KEY,
    },
    "bazi_birth": {
        "godKeyPos": "年（缺省）| 日 | 年日",
        "minggongMethod": "tongxing 通行版（缺省）| shufa 子平数法 | fengyou 星命式（逢酉安身）",
        "jieqiFrame": "交节比较，只在真 / 平太阳时档（timeAlg 0 / 3）有区别：apparent 按真太阳时（缺省：年柱、月柱、起运都拿换算后的出生时刻比交节）| "
        "absolute 按绝对时刻（拿钟表时刻比，真太阳时只定日柱、时柱；v0.54–v0.55 的固定算法）。出生在交节前后一小时内才会换柱",
        "luRenGe": "禄刃定格：luren 按禄刃位（缺省，《三命通会》：禄位建禄、阳干刃位阳刃，阴干逢劫月劫、四库按杂气）| benqi 按月令本气比劫（比肩即建禄、劫财即阳刃）",
        "guaScheme": "卦释配卦：najia 天干按纳甲（缺省）| fangwei 天干按方位（甲乙震 丙丁离 庚辛兑 壬癸坎，戊己按月令寄四维）",
        "dayunPrecision": "precise 精确（缺省）| integer 取整岁（[大运] 起运行）",
        "school": "zonghe 传统综合（缺省）| fuyi | geju | tiaohou | bingyao | tongguan | mangpai | nayin（只切 [格局·用神] 主用流派标注）",
        "ageStyle": "nominal 虚岁（缺省）| real 周岁（[大运] 小运表年龄列）",
        "zodiacBoundary": "lichun 立春（缺省）| lunar 正月初一（[起盘信息] 生肖行）",
        "southMonth": "none 不对冲（缺省）| chong 对冲（只对南纬出生生效：月支取对冲之支、月干五虎遁重起；[起盘信息] 南半球月令行）",
        "cangVersion/fenyeVersion": "common（缺省）| fenye 分野加权 / fajue 法诀版",
        "tianyiSchool": "xieji 协纪辨方书（缺省：天医正月起戌顺行、地医为其对冲）| ziping 子平（月支退一位、无地医）；[神煞（四柱与三元）] 首行天医口径",
        "phaseType": "0 长生火土同（缺省）| 1 水土同 | 2 阳顺阴逆",
        "timeAlg": "0 真太阳时（缺省）| 1 直接时间 | 3 平太阳时（2 春分定卯时上游未实现，报错）",
        "byLon": "true → 整盘走 Java /bazi/*（本地引擎不实现；五行力量等本地派生段随之不出）",
        "adjustJieqi": "节气按纬度调整：0 不调整（缺省）| 1 以南北纬 35° 为准每度平移 2 天（纬度 23.5°–66.5° 之间才动），年柱、月柱、起运随之；[起盘信息] 写实际平移天数",
        "period": "公历日期 {from:'2027-03-01', to:'2027-03-07'} 或 {liuri:['2027-03-15']}（自动换成节气月）；也可按序号 {liunian:[公历年], liuyue:[节气月1–12], liuri:[公历几号], liushi:[0–11]} → [多运限·指定时段]",
        "cnUnifiedZone": _CN_ZONE_KEY,
    },
    "suzhan": {
        "doubingSu28": "0 荀爽距星（缺省）| 1 斗柄定房法 | 2 回归今宿 | 3 回归古制开禧 | 4 恒星制 | 5 恒星制·现代天赤 | 6 授时历古法 | 7 赤道回归(元明) | 8 赤道回归(实时)",
        "houseStartMode": "0 八字公式起盘（缺省，读 Java /chart 农历时支）| 1 ASC 起盘（此档下 ascRaMode 生效：[起盘信息] 多一行「上升取法：…」，"
        "命宫与「上升」所落宿度随档位；data.ascRaMode = 实际生效档）",
        "nongliTimeAlg": "0 真太阳时（缺省）| 1 直接时间 | 3 平太阳时（只作用于八字公式所读的农历时支）",
        "szchart/szshape": "外盘 0–7（决定正文里的「外盘对照」表；缺省星座外盘）/ 盘型 0 圆 1 方（缺省方形，只进 [起盘信息] 标签行）",
        "hsys": "缺省 1（星阙页面缺省宫制）",
        "cnUnifiedZone": _CN_ZONE_KEY,
    },
    "jieqi_year": {
        "wuyun": "true = 加 [五运六气]：那一年（大寒换年）的中运、司天在泉、五步运、六步气与客主加临；只看它就同时传 seedOnly=true。问自己出生那年的运气用东亚诸术 dongya",
        "doubingSu28": "0–8（缺省 0；同 suzhan）",
        "siderealAyanamsa": "zodiacal=1 时生效：逐节气 /chart 重排分至盘（Python /jieqi/year 不读此键）",
        "after23NewDay": "不适用：[二十四节气] 四柱由 Java 以 after23NewDay=false 硬编码起算（上游同）",
        "houseStartMode": "[X宿盘] 人事十二宫起法：0 八字公式（缺省；分至盘无农历时支 → 按上升赤经起，上游同一回退）| 1 ASC 起盘（段首写明上升取法，ascRaMode 在此档生效）",
    },
    "nongli_time": {
        "timeAlg": "0 真太阳时（缺省）| 1 直接时间（/nongli/time 只认这两档，其余夹回 0）",
        "cnUnifiedZone": _CN_ZONE_KEY,
    },
}
_MINGLI_OPTIONS_KEYS["bazi_direct"] = _MINGLI_OPTIONS_KEYS["bazi_birth"]
# 命 · 其他（上游 v3.14.0）：口径旋钮已在输入模型声明、不进广告层；词表唯一真值 = vendored 页面设置表
# （EAST_ASIA_PAGE_SETTINGS / ZHUFANG_PAGE_SETTINGS，tests/test_sync314_mingother_contract.py 与 cn_vocab 互锚）。
_MINGLI_OPTIONS_KEYS["dongya"] = {
    "flowYear": "流年，1–9999 的整数；缺省 = 今年。藏占（流年八卦 / 当年九宫）按藏历年，洛书流年 / 天中杀近年按公历年；早于出生的年份段内写明「早于出生」",
    "fenyeVersion": "算命学藏干表：common 通行版（缺省）| fajue 法诀版（与八字页「月律分野」同一张表）",
    "ichingMerge": "易卦星盘星卦合入：horizon 地平上（7–12 宫）合上卦、地平下合下卦（缺省）| upper 恒合上卦 | lower 恒合下卦",
    "hsys": "宫制（缺省 1 Alcabitius）：七政落宫 → 宫卦与按地平合卦；全表同西占 hsys",
    "zodiacal / siderealAyanamsa": "缺省 0 回归黄道；1 = 恒星黄道（易卦星盘的度卦 / 座卦按恒星黄经取）",
    "response_sections": "只取其中几段：[\"藏历\", \"藏占\", \"蒙古 Zurkhai\", \"算命学\", \"九星气学\", \"洛书流年\", \"易卦星盘\"] 的子集（段名或序号 1–7）",
}
_MINGLI_OPTIONS_KEYS["zhufang"] = {
    "mayanCorrelation": "玛雅历关联常数：584283（GMT，缺省）| 584285 | 584286",
    "hdTrueNode": "人类图交点：true 真交点（缺省）| false 平交点（也收 mean）",
    "spiritQuadrant": "灵名字母象限：1 = 1·4·7·10 宫（缺省）| 2 = 2·5·8·11 宫 | 3 = 3·6·9·12 宫",
    "hsys": "宫制（缺省 1 Alcabitius）：灵名字母读上升与宫头；全表同西占 hsys。人类图不读宫位",
    "zodiacal": "不生效：人类图按定义用回归黄经，灵名字母后端固定回归黄道（给 1 进 warnings）",
    "response_sections": "只取其中几段：[\"玛雅历\", \"十三月亮历\", \"人类图\", \"灵名字母\"] 的子集（段名或序号 1–4）",
}
for _tool, _keys in _MINGLI_OPTIONS_KEYS.items():
    TOOL_GUIDANCE[_tool] = {**TOOL_GUIDANCE[_tool], "options_keys": _keys}  # 写时复制，同上

# 星阙 v3.15.0 新挂载设置里 skill 以隐藏键接上的（不进 tools/list，键表只在这里）。与已有 options_keys 合并，不覆盖。
_V315_OPTIONS_KEYS: dict[str, dict[str, str]] = {
    "ephemeris": {
        "planets": "入座 / 留逆 / 行运只列这些星（列表；缺省十颗全列）：Sun 太阳 | Moon 月亮 | Mercury 水星 | Venus 金星 | Mars 火星 | Jupiter 木星 | "
                   "Saturn 土星 | Uranus 天王星 | Neptune 海王星 | Pluto 冥王星。每张表最多 60 行：超过一个月的区间建议去掉 Moon",
        "transitPlanets": "只给「行运触发本命」另定星体（同一词表；缺省同 planets）。看一整年时给 Mars 到 Pluto 六颗，全年都能列完",
    },
    "extrareturns": {
        "erBodies": "返照星体（列表；缺省土星 / 木星 / 月交三体）：Saturn 土星 | Jupiter 木星 | Node 月交 | Sun 太阳 | Moon 月亮 | "
                    "Mercury 水星 | Venus 金星 | Mars 火星 | Uranus 天王星 | Neptune 海王星 | Pluto 冥王星；按此表顺序出，认不出报错",
        "erCount": "每体取前几回（从出生数起）：1 | 2 | 3 | 4 | 5（缺省）| 6 | 8 | 10 | 12",
        "erAfter": "YYYY-MM-DD：另列从这一天起两年内的回归时刻（问「下一次金星 / 太阳 / 火星回归」时给今天的日期），加 [指定日期后的回归] 段",
    },
    "election": {
        "scanMode": "择优扫描（用户问「今天几点最好 / 这两周哪天好」时给）：hours = date 当日 6–22 点逐时 | days = 从 date 起 14 日的同一 time；"
                    "每个候选按同一口径打分排名，第 1 名时刻出完整判读，排名在末尾 [择优扫描] 段",
        "scanLimit": "择优扫描列前几名：1–17（缺省 5）；只在给了 scanMode 时有效",
    },
}
for _tool, _keys in _V315_OPTIONS_KEYS.items():
    TOOL_GUIDANCE[_tool] = {**TOOL_GUIDANCE[_tool], "options_keys": {**(TOOL_GUIDANCE[_tool].get("options_keys") or {}), **_keys}}


REPORT_AND_MEMORY_GUIDANCE: dict[str, dict[str, Any]] = {
    "horosa_report_template": _policy(
        intent="Prepare a structured report template for an existing run.",
        required_context=["run_id", "tool_name when a run has multiple results"],
        ask_if_missing=[
            {"field": "run_id", "question": "要基于哪一次计算生成报告？请提供 run_id 或先查询 memory。"},
            {"field": "tool_name", "question": "如果这个 run 有多个工具结果，要为哪个工具生成报告？"},
        ],
    ),
    "horosa_report_render": _policy(
        intent="Render JSON/DOCX/PDF report artifact.",
        required_context=["run_id", "format", "AI analysis text/structured answer for final human report"],
        ask_if_missing=[
            {"field": "format", "question": "报告格式要哪一种？", "options": ["PDF", "DOCX", "JSON"]},
            {"field": "ai_answer_text/ai_report", "question": "是否已经有针对用户问题的 AI 解读正文？没有的话先写解读再渲染。"},
        ],
        safe_defaults=[{"field": "format", "value": "pdf", "meaning": "默认 PDF；用户要可编辑文档时用 DOCX"}],
    ),
    "horosa_memory_query": _policy(
        intent="Search local Horosa memory.",
        required_context=["one of run_id/tool/entity/text/artifact_kind/time range"],
        ask_if_missing=[{"field": "query", "question": "要按 run_id、技法、对象名、关键词还是 artifact 类型检索？"}],
    ),
    "horosa_memory_show": _policy(
        intent="Show one local memory run.",
        required_context=["run_id"],
        ask_if_missing=[{"field": "run_id", "question": "要查看哪一次记录？请提供 run_id，或先用 memory_query 查找。"}],
    ),
}


# 非神数工具的 options 键说明（键集锚引擎；此处只是给 agent 看的索引，取值裁决在引擎侧）。
_EXTRA_OPTIONS_DOC: dict[str, dict[str, str]] = {
    "sixyao": {
        "castMethod + castInput": "不给 lines / gua_code 时怎么起卦。yarrow 大衍蓍草（缺省，真随机）/ coins 三钱（真随机）/ time 年月日时，这三种不用 castInput。"
                                  "其余照用户说的填 castInput：" + " · ".join(f"{key} {label} {json.dumps(example, ensure_ascii=False)}" for key, (label, example) in SIXYAO_CAST_INPUTS.items()),
        "timeYear / timeLeap / timeDayRoll": "用到年月日时之数的起法：timeYear lichun 立春换年（缺省）/ lunar 正月初一；timeLeap same 闰月按本月（缺省）/ half 过十五算下月；"
                                             "timeDayRoll none 23 点后仍算当日（缺省）/ follow 跟随 after23NewDay",
        "meihua": "梅花易数那一份（正文 [梅花体用] / [梅花断语] / [梅花应期]）：{topic 看成哪一占 " + "/".join(f"{key} {name}" for key, name in MEIHUA_TOPICS.items()) + "，"
                  "posture zuo 坐/li 站（缺省）/xing 走（应期折算），ying 当时看见听见的（至多 3 条）[{kind 天时/地理/人事/时令/方卦/动物/静物/言语/声音/五色, gua 八卦名, note}]，"
                  "multiDong 不止一爻动 auto 同在一半一起变、否则按卦数取（缺省）/shu 按卦数取一爻/top 取最上动爻/pick 自选（配 pick 1–6），"
                  "tiRule jing 动者为用（缺省）/dong 动者为体，ziShi 字占动爻加时辰 true/false}；multiDong / tiRule 也可写在 liuyaoSettings 里",
    },
    "tarot": {
        "options.clarifier": "true = 解读后再抽一张澄清牌（缺省不抽）",
        "spread": "牌阵键（引擎 SPREADS）：single/three/three_sit/three_mbs/three_pcs/three_choice/horseshoe/celtic/relation/croix/tree_of_life/zodiac/annual…；须在该牌组 caps.spreads 允许表内",
        "verdictMode": "定局法（YESNO_MODES）：majority/orientation/single/numeric/polarity/weighted_center/anchor/single3",
        "options.meaningSystem": "manual/waite/degrees", "options.reversalMode": "stored/blocked/internal/opposite/reduced/excess/delayed/projection/misuse/negation/breakthrough/re_words/retreat",
        "options.timingMethod": "suit_unit/major_number/major_zodiac/decan_full/ace_hunt", "options.timingUnit": "天/周/月",
        "options.<其余>": "showCorrespondences/sig/suitElementSwap/ookTable/reversalGen/crossingUpright/quintMode/showBottomCard/edVersion/astroModern/majorsOverlay/showCutCard/includeBlank/courtElementSystem/courtZodiacSystem（引擎 resolveSettings 键集；值不被接受即报错）",
        "birth": "生命牌 / 流年牌用的出生日期：1990-05-15，或 {year, month, day, refYear 哪一年的流年牌} → [生命牌] 段；不给就没有这一段",
        "seed": "显式种子；缺省 = name|date|time|lat|lon（上游「生辰」种子）",
    },
    "lingqi": {
        "category": "问哪一类：general 通用（缺省）/ career 仕途 / wealth 求财 / marriage 婚姻 / health 疾病 / travel 行人 / lawsuit 官讼 / home 家宅",
        "zhuVisible": "{yan 颜幼明注, he 何承天注, chen 陈师凯解, liu 刘基注, ke 课断, shi 断诗: true/false}：各家注显不显示，缺省都显示",
        "counts": "用户自己掷的十二棋：[上, 中, 下] 各层正面枚数 0–4；给了就照这一卦排",
    },
    "lingqian": {
        "category": "general 通用 / career 功名 / wealth 求财 / marriage 婚姻 / child 六甲 / health 疾病 / lawsuit 官司 / travel 出行 / lost 失物 / home 家宅 / farm 农牧 / fortune 时运",
        "seedMode": "random 真随机（缺省）/ time_seed 按求签时刻派生（要给 date + time；同一分钟同签）",
        "show": "{shengyi, dongpo, bixian, jieyue, shiyi, zhanyan, fenlei, gushi: true/false}：解签各段显示开关，缺省全开",
    },
    "xingming": {
        "surnameLength": "1 / 2：手动指定姓几个字",
        "trad": "{\"g:叶\": \"葉\"}：指定按哪个繁体数笔画；s: 是姓里的字，g: 是名里的字",
        "strokes": "{\"g:某\": 12}：查不到笔画或原书另有数法时手填（1–99）",
        "pickFrom": "只从这些字里挑（一串汉字）；缺省是国标一级常用字",
        "pickSancai": "any / noXiong", "surnameMode": "auto / single", "detail": "brief / full",
    },
    "fengshui": {
        "options": "单选一派时直接写该派的键；一次多派时按派分开写：{\"xuankong\": {…}, \"bazhai\": {…}}。方位写八方 / 卦名 / 宫号都行，山写二十四山。坐向、元运、流年、命主走顶层字段，这里不用重复",
        "options（xuankong 玄空飞星）": "jian 替卦盘 true/false · tiVariant 替星诀 shen/youbi/bengong（只在 jian=true 时有用）· xkDeep{school 门派 shen 沈氏/wuchang 无常/zhongzhou 中州/guangdong 广东 · jianBoundary 兼向度界 3/4.5/6 · wuHuangSplit 五黄运 xiagua/liangyuan · yinYangZhai yang/yin · shousha 八方实况 {方位: shan 山/shui 水/kong 空/gao 高}（给了才判收山出煞）}",
        "options（bazhai 八宅）": "zhaiMode 按 zhai 宅卦 / ming 命卦 · bazhaiDeep{doorGua 门 · mainGua 主 · stoveGua 灶（八卦名）· zhaiType jing 静/dong 动/bian 变/hua 化 · faMai 发脉 zuoshan/menshang/sanyuan · lunMing 论不论命卦 true/false}",
        "options（sanhe 三合水法）": "shuiKou 水口（必填：辛戌乾癸丑艮乙辰巽丁未坤）· waterFlow leftToRight/rightToLeft · sands {八方: sand/water/flat} · sanheDeep{boshaVariant 拨砂 shuangshan/zuo/laigong · xiangFaType 立向取法（正生向 / 正旺向 …）· zuoDeg 坐山度数 · laiLong 来龙山}",
        "options（jinsuo 金锁玉关）": "sectors {八方: sand 高/water 低/flat 平}（与 jsShans 至少给一样）· jsShans {二十四山: sand/water/flat} · jsXings {二十四山: 形态名}",
        "options（qiankun 乾坤国宝）": "waters {xianTian 先天位/houTian 后天位/anJie 案劫/tianJie 天劫/diXing 地刑/bin 宾/ke 客/fu 辅卦/zhengQiao 正窍: come 来/go 去}",
        "options（zibai 紫白飞星）": "zbDate{hour 钟点 0–23}：要时盘才给，须同时给 targetDate；年 / 月 / 日盘由 year、month、targetDate 定",
        "options（fuxing 辅星水法）": "fx{qiFrom 起辅弼 xiang/zuo/shuikou · benGua 缺省取向卦} · fxWaters {八方: come/go}",
        "options（jingyin 净阴净阳）": "jy{long 来龙山 · water 水山（两项必填）· xiang 缺省取坐向}",
        "options（dagua 玄空大卦）": "dg{lower/upper 向首六十四卦的下 / 上卦（没有精确度数时用）· yunScheme 卦运 struct/input · xiangYun/zuoYun 自报卦运 1–9（yunScheme=input）· longLower/longUpper 来龙卦 · chouYao 抽爻 1–6}",
        "options（xingshi 形势峦头）": "xs{longSheng 生龙 true/false（缺省 true）· longStar 龙星九星 · boHuan 剥换 · guoXiaGood 过峡束气 · xueType 窝穴/钳穴/乳穴/突穴 · dingXue 定穴法 · zhengXue [证穴] · daoZhang 倒杖 · shaYouQing 砂有情 true/false · guiSha [贵砂] · xiongSha [凶砂] · shuiCheng 金城/水城/木城/火城/土城 · laiShuiKai 天门开 · quShuiGuan 地户闭 · xiangChaoJi 向朝迎吉 · xiangChongSha 向冲煞}（至少一项）",
        "options（zeri 择日选择）": "zr{yongShi 用事 dongtu 动土/xingqiang 行墙/anmen 安门/zuozao 作灶/ruzhai 入宅/yixi 移徙/xiuzheng 修整/fangshui 放水/kaishan 开山/potu 破土/anzang 安葬/libei 立碑/qizan 启攒/jimu 祭墓 · hourGanZhi 时柱 · laiLong 来龙山 · zibaiA/zibaiB 紫白两星 1–9 · chongFuStar/chongFuGong 重复星与宫 · dongCombo 动处凶组合（21 / 51 / 57 / 79 …）}；日期给 targetDate",
        "options（liufa 玄空六法）": "无：坐向 + 元运即可",
        "options（mingli 命理派）": "无：坐向 + ownerBirth + ownerGender",
        "options（luopan 综合罗经）": "lp{panType sanhe 三合盘/sanyuan 三元盘/zonghe 综合盘 · layers 要读的层 · jianShan 兼山 · jianDeg 兼出度数 0–15 · jianSchool xuankong/sanhe · trueDeg 地图量的真方位角 + city 城市（换算磁方位）· decSource book/wmm · 定向：isDanyuan 单元住宅 · hasWater 前有真水 · hasMingtang 前有明堂 · mingtangDominant · fourSidesSimilar 四面相当 · innerOuterMatch 内外一致 · outerStrong 外局强（均 true/false）}；最好给 degree",
        "options（daxuankong 大玄空）": "wuYunHalf 五运 first/second · zhaiType yang/yin · envs {八方: man 满实/kong 空/lai 来水/qu 去水}",
        "options（shuilong 水龙平洋）": "dixing 山区/丘陵/平冈/平原/水乡 · pingGangJianShui 平冈见水 true/false · ji 大干龙/小干龙/大枝龙/小支流 · xuanwu rao 绕/ge 割 · chanRao 缠护重数 · jiZi [眷恋廻环交锁织结] · xiongZi [穿牵割射反直斜冲] · xueXing 节苞珠乳窝钳 · geKey zuoshui 坐水/xielong 挟龙/xiangshui 向水 · xidao 漏道/息道/开洋/胎息 · huanbao 环抱面数 · zhuanzhe 转折数 · xiuchi 秀龙/痴龙 · houKong 穴后空 true/false · zhaoshen 照神 · jiGe / xiongGe 吉凶格键 · wuxing 金水土木火（至少一项）",
        "options（huasha 改造化煞）": "zhaiType yang/yin · env {八方: jing 静/dong 动/eshan 恶山恶水} · xingSha [{key: qiang 枪煞/tianqian 天斩/fangong 反弓/jianshe 剪刀 …, gong: 方位}] · lingXingUse zao 灶/wei 厕/chu 储藏 · lingXingShangShan 令星上山 true/false · lishiGong 力士 / duTianGong 都天 / anJianGong 暗建 所在方位 · zuoShanForRike 日课所论坐山（缺省取坐向）",
        "options（zhaiduan 阳宅判断）": "isCity 城市 true/false · waiJu {八方: shan 山/shui 水} · qiaoGong 桥 / 路口方位 · neiJu {menhu 门/wofang 卧/chufang 厨/keting 厅/yuce 厕: 方位} · xiongGe [外形凶格键] · neiXiong {内形凶格键: [条目序号]}",
    },
    "geomancy": {
        "options.housePlacement": "图形入宫：sequential/angular/golden_dawn",
        "options.castNumbers": "报数起卦：十六个正整数（奇=单点/偶=双点，母一至母四火风水土序）；options.seed 定辅助随机（缺省=时间种子）",
        "options.planetaryChart": "行星地占盘开关（+planetaryChartZodiac classical/… · planetaryChartNodes · planetaryChartExtras）",
        "options.ascSource / houseProjection": "real_chart / real_ephemeris 按所问时地起真实上升/真实星历（date/time/zone/lat/lon 已随请求下发）",
    },
    "wuzhao": {
        "随机诸式": "dunhuang / qian(qianAuto=true) 按 castSeed 定兆（缺省=当场取 64 字节系统随机记录，每次新兆；显式 castSeed 整数 / tr1- 记录原样重开）；day/hour/minute/tang 由后端当场取系统随机分爻（不吃种子），起出后 data.replay_options 给重开配方（manual + manualSplits / zhushu + zhaoNums / qianThrows，同上游 wuzhaoReplayOptionsFromPan）；存档复现：mode=zhushu + zhaoNums=存档六位兆数",
    },
}
