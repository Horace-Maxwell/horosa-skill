// divination/horary/horarySchools.js
// 卜卦（西洋 Horary）流派轴（七档）+ 多流派可配置参数总表（00§5 全量落地）。
// 单一真值源：排盘请求（宫制/界/守护/双子界序/福点反转）与判读引擎（考量/完成/月亮/太阳/点/恒星/应期）共用。
//
// 设计约束：
//  - 默认 classical = 主流经典口径；其全部参数取「零回归值」——新增参数的 classical 取值
//    必须使引擎行为与参数不存在时逐字节一致（新门全关/新模式取 backend 或 heuristic）。
//  - 参数三作用域（spec.scope）：
//      'global' —— 非卜卦独有,统一在「设置 → 星盘设置」修改（utils/classicalChartGlobals +
//                  utils/divinationJudgeGlobals）,卜卦页不再提供修改入口;
//      'school' —— 流派学理绑定（切流派即变,页面不单独放控件;宫制与下方「盘面参数」重复亦归此类);
//      'horary' —— 卜卦专属判读参数,渲染在卜卦左栏「判读参数」面板。
//  - 优先级（四层,用户拍板）：引擎内建默认(judgeDefaults) < 全局仓(divinationJudgeOverrides)
//    < 流派差异集(SCHOOL_JUDGE_DIFF,学理显式绑定恒压过全局) < 页面 overrides。
//  - 预设 + 高级自定义：有效参数 = 预设值 ∪ extra.horaryOverrides（见 effectiveHoraryParams）。
//  - 术语依据均为「宫制/时代/星历口径」等公有方法名（Regiomontanus/Alcabitius/Placidus/整宫制、
//    Ptolemy/Dorotheus 三分制、埃及界/托勒密界经典传本/校勘本、1647 印本传承等），
//    显示层零内部溯源引用、零在世作者名。

export const HORARY_SCHOOL_ORDER = ['classical', 'renaissance', 'strict', 'sequence', 'hellenistic', 'medieval', 'modern'];

// ── 多流派可配置参数总表（00§5;分组供面板分栏渲染）────────────────────────
// 每项：{ key, group, scope('global'|'school'|'horary'), label, type('select'|'switch'|'number'),
//        options?, default(classical零回归值), sendToBackend(true→patchFields 重排盘;否则仅重跑判读), hint? }
export const HORARY_PARAM_SPEC = [
	// —— 起盘（scope:school/global —— 卜卦页不渲染;流派绑定或全局设置管辖）——
	{ key: 'hsys', group: '起盘', scope: 'school', label: '宫制', type: 'select', sendToBackend: true, default: 2,
		// 数值=后端 perchart.hsys[] 索引(与 AstroConst.HOUSE_SYSTEM_OPTIONS 同表):4=Koch / 9=Porphyry / 10=Campanus;
		// 此前 4/5/7 标 Campanus/Koch/Porphyry,而后端 4/5/7 实为 Koch/Vehlow Equal/Sripati(流派只绑 0–3,页面不可达,但表须说真话)。
		options: [ { value: 0, label: '整宫制' }, { value: 1, label: 'Alcabitius' }, { value: 2, label: 'Regiomontanus' }, { value: 3, label: 'Placidus' }, { value: 4, label: 'Koch' }, { value: 9, label: 'Porphyry' }, { value: 10, label: 'Campanus' } ] },
	{ key: 'termsVariant', group: '起盘', scope: 'global', label: '界系', type: 'select', sendToBackend: true, default: 2,
		options: [ { value: 0, label: '埃及界' }, { value: 1, label: '托勒密界·校勘本' }, { value: 2, label: '托勒密界·经典传本' }, { value: 3, label: '迦勒底界（推演）' } ] },
	{ key: 'geminiBoundEmended', group: '起盘', scope: 'global', label: '双子界序（经典传本）', type: 'select', sendToBackend: true, default: 0,
		options: [ { value: 0, label: '忠原书（♄21–25/♂25–30）' }, { value: 1, label: '校勘对调（♂21–25/♄25–30）' } ],
		hint: '仅作用于托勒密界·经典传本;1647 印本双子末两界与后世校勘本相反,两皆有据。' },
	{ key: 'tradition', group: '起盘', scope: 'school', label: '星群', type: 'select', sendToBackend: true, default: 1,
		options: [ { value: 1, label: '七政（古典）' }, { value: 0, label: '七政＋三王星' } ] },
	// —— 尊贵 ——
	{ key: 'tripSystem', group: '尊贵', scope: 'school', label: '三分制', type: 'select', default: 'ptolemaic',
		options: [ { value: 'ptolemaic', label: 'Ptolemy 二主（水象＝火星）' }, { value: 'dorothean', label: 'Dorotheus 三主（含共主）' } ] },
	{ key: 'accidentalMode', group: '尊贵', scope: 'horary', label: '偶然尊贵计分', type: 'select', default: 'heuristic',
		options: [ { value: 'heuristic', label: '启发式（现行）' }, { value: 'lilly', label: '1647 满分表（±38）' } ] },
	{ key: 'partileDef', group: '尊贵', scope: 'global', label: 'Partile 判据', type: 'select', default: 'same_degree',
		options: [ { value: 'same_degree', label: '同整数度（1647）' }, { value: 'le3', label: '≤3°（1677）' }, { value: 'le1', label: '≤1°（现代）' } ] },
	{ key: 'lotsSet', group: '尊贵', scope: 'horary', label: '阿拉伯点集', type: 'select', default: 'minimal',
		options: [ { value: 'minimal', label: '福点＋精神点' }, { value: 'core15', label: '核心可靠集（15 点）' } ] },
	{ key: 'pofReversal', group: '尊贵', scope: 'school', label: '福点昼夜反转', type: 'switch', default: false },
	// —— 相位 ——
	{ key: 'orbMode', group: '相位', scope: 'horary', label: '容许度模式', type: 'select', default: 'backend',
		options: [ { value: 'backend', label: '按星盘相位表（现行）' }, { value: 'sequence', label: '无-orb 序列（看最终精确）' } ] },
		// backend = 只认星盘相位表(表的收录口径随全局「容许度判据体系」,缺省星体轨 · 任一覆盖 —— 不是半距和;旧标签「半距和」只在整星座半距和那一档成立)
	{ key: 'interferenceTiming', group: '相位', scope: 'horary', label: '抢先判据', type: 'select', default: 'degree',
		options: [ { value: 'degree', label: '按度差（古典近似）' }, { value: 'speed', label: '按速度折算到达时间' } ] },
	{ key: 'detectAbscission', group: '相位', scope: 'horary', label: '光线切断识别', type: 'switch', default: false },
	{ key: 'refranationAsDestruction', group: '相位', scope: 'horary', label: '撤回作独立破坏', type: 'switch', default: false },
	{ key: 'refranationIncludeSignChange', group: '相位', scope: 'horary', label: '撤回含换座变体', type: 'switch', default: false },
	{ key: 'collectionRequireReception', group: '相位', scope: 'horary', label: '汇集须双方容纳', type: 'switch', default: false },
	{ key: 'oppositionVerdict', group: '相位', scope: 'horary', label: '冲相口径', type: 'select', default: 'no',
		options: [ { value: 'no', label: '无接纳即破坏' }, { value: 'yes_but', label: '可成但得而复失' } ] },
	// —— 太阳（阈值三项+同座限制 → 全局「星盘设置」;仅「合日即所求」豁免为卜卦专属）——
	{ key: 'cazimiOrb', group: '太阳', scope: 'global', label: '日心 cazimi', type: 'select', default: 17 / 60,
		options: [ { value: 17 / 60, label: '17′（1647）' }, { value: 16 / 60, label: '16′（中世纪）' }, { value: 1, label: '1°（早期）' } ] },
	{ key: 'combustOrb', group: '太阳', scope: 'global', label: '燃烧上界', type: 'select', default: 8.5,
		options: [ { value: 8.5, label: '8°30′（1647）' }, { value: 8, label: '8°（中世纪）' } ] },
	{ key: 'underBeamsOrb', group: '太阳', scope: 'global', label: '日光束外界', type: 'select', default: 17,
		options: [ { value: 17, label: '17°（1647）' }, { value: 15, label: '15°（较古）' } ] },
	// 缺省改 false:择日只下发 ≠ 缺省的键、判读门要求 === true → 旧缺省 true 时「显示开、引擎关、拨关仍关」=死开关;
	// 卜卦七档流派各自绑定本键(全局值到不了卜卦),故本键实际只作用于择日判读层。缺省关 = 与引擎缺省逐字一致,拨开即真生效。
	{ key: 'combustMitigateSameSign', group: '太阳', scope: 'global', label: '燃烧限同座（择日判读层；卜卦按流派）', type: 'switch', default: false,
	  hint: '开启后异座近日星只算日光束下、不算燃烧(1647 主流口径)。卜卦盘由所选流派决定,不受此项。' },
	{ key: 'combustExemptConjAnswer', group: '太阳', scope: 'horary', label: '合日即所求时豁免', type: 'switch', default: false },
	// —— 月亮（空亡口径/计三王星 → 全局;豁免注记与燃烧之路为卜卦考量专属）——
	{ key: 'vocMode', group: '月亮', scope: 'global', label: '空亡口径', type: 'select', default: 'classic',
		// 标签勘误(2026-07):后端 isVOC 实为「无入相/正合主相位即空」(1647 口径),旧标「后端按座」系误录。
		options: [
			{ value: 'classic', label: '无入相即空（1647 · 现行）' }, { value: 'by_orb', label: '容许度 12°30′' },
			{ value: 'by_sign_perfect', label: '本座内须完成（现代）' }, { value: 'by_sign_orb', label: '出座前逼近容许度（16c）' },
			{ value: 'kenodromia', label: '30° 法（希腊化）' }, { value: 'exempt4', label: '无入相＋四座豁免（中世纪）' },
		] },
	{ key: 'vocIncludeOuter', group: '月亮', scope: 'global', label: '空亡计三王星', type: 'switch', default: false },
	{ key: 'vocMitigateSigns', group: '月亮', scope: 'horary', label: '四座豁免注记', type: 'switch', default: false },
	{ key: 'viaCombustaVariant', group: '月亮', scope: 'global', label: '燃烧之路边界', type: 'select', default: 'standard',
		options: [ { value: 'standard', label: '天秤15°–天蝎15°' }, { value: 'narrow', label: '窄口径（天秤28°–天蝎7°）' }, { value: 'scorpioFull', label: '天秤后15°＋天蝎全宫' }, { value: 'bothFull', label: '天秤＋天蝎全段' } ] },
	// —— 技法（映点/恒星轨 → 全局）——
	{ key: 'antiscia', group: '技法', scope: 'global', label: '映点参与判读', type: 'switch', default: true },
	{ key: 'fixedStarOrb', group: '技法', scope: 'global', label: '恒星容许度(°)', type: 'select', default: 2,
		options: [ { value: 1, label: '1°' }, { value: 1.5, label: '1.5°' }, { value: 2, label: '2°' }, { value: 3, label: '3°' }, { value: 5, label: '5°' } ] },
	{ key: 'fixedStarOrbMode', group: '技法', scope: 'global', label: '恒星轨档', type: 'select', default: 'school',
		options: [ { value: 'school', label: '按流派平轨' }, { value: 'byMagnitude', label: '按星等（1等7°30′…王者≤5°）' } ] },
	// —— 判读 ——
	{ key: 'considerationsMode', group: '判读', scope: 'horary', label: '考量硬度', type: 'select', default: 'warn',
		options: [ { value: 'warn', label: '警示' }, { value: 'strict', label: '严格' }, { value: 'lenient', label: '宽松' }, { value: 'ignore', label: '几乎弃用' } ] },
	{ key: 'ascEarlyDeg', group: '判读', scope: 'horary', label: '命度过早阈值', type: 'select', default: 3,
		options: [ { value: 0, label: '不启用' }, { value: 2, label: '2°' }, { value: 3, label: '3°' }, { value: 5, label: '5°' } ] },
	{ key: 'ascLateDeg', group: '判读', scope: 'horary', label: '命度过晚阈值', type: 'select', default: 27,
		options: [ { value: 30, label: '不启用' }, { value: 28, label: '28°' }, { value: 27, label: '27°' }, { value: 25, label: '25°' } ] },
	{ key: 'hourAgreementVariant', group: '判读', scope: 'horary', label: '时主一致口径', type: 'select', default: 'either',
		options: [ { value: 'either', label: '两口径任一' }, { value: 'lilly', label: '行星统辖版' }, { value: 'bonatti', label: '落座元素版' } ] },
	{ key: 'perfectionStrict', group: '判读', scope: 'horary', label: '完成法严格度', type: 'select', default: 'standard',
		options: [ { value: 'standard', label: '标准' }, { value: 'strict', label: '严格' }, { value: 'lenient', label: '宽松' } ] },
	// —— 完成法新五键(default 全=现状零回归;流派学理差异见 SCHOOL_JUDGE_DIFF) ——
	{ key: 'perfectionCandidates', group: '判读', scope: 'horary', label: '传光候选星集', type: 'select', default: 'withOuter',
		options: [ { value: 'withOuter', label: '含三王星（现行）' }, { value: 'classical7', label: '仅七政（古典）' } ],
		hint: '光线传递/汇集/阻断的第三星池;古典口径三王星不传光。交点/福点任何档皆不入池。' },
	{ key: 'receptionForHardAspects', group: '判读', scope: 'horary', label: '刑冲接纳门槛', type: 'select', default: 'any',
		options: [ { value: 'any', label: '任意接纳（现行）' }, { value: 'strong', label: '庙旺级' }, { value: 'strong_or_double_minor', label: '庙旺或双次尊贵' } ],
		hint: '1647 口径:庙/旺主尊贵接纳才可靠化解四分/对分;界/面次尊贵仅减损。' },
	{ key: 'receptionPerfection', group: '判读', scope: 'horary', label: '互容独立成事', type: 'switch', default: false,
		hint: '庙旺级互容本身即成事路径（无需相位）;弱互容仍仅作证词。' },
	{ key: 'rescueAfterDestruction', group: '判读', scope: 'horary', label: '破后中介可改判', type: 'switch', default: false,
		hint: '判破坏后仍见光线传递/汇集/庙旺互容 → 改判可成（带波折）;关=只作注记。' },
	{ key: 'timingStationAware', group: '判读', scope: 'horary', label: '应期计留驻', type: 'switch', default: false,
		hint: '入相星临留驻/刚回顺时,应期附「事有停滞/渐启动」修正注记。' },
	{ key: 'backendConditionNotes', group: '判读', scope: 'horary', label: '实测状态入证词', type: 'switch', default: false,
		hint: '后端实测字段入单星证词:留驻/度性(光明暗黑烟雾)/特殊度注记+围荣围耀正面证词+临留驻撤回风险。' },
	// —— 徵象星语义四键(default 全=现状零回归;personScope/querentGender 属问事档不绑流派) ——
	{ key: 'personScope', group: '判读', scope: 'horary', label: '问谁的事', type: 'select', default: 'self', questionScoped: true,
		options: [ { value: 'self', label: '自己（默认）' }, { value: 'spouse', label: '配偶（7 起）' }, { value: 'child', label: '子女（5 起）' }, { value: 'parent', label: '父母（随两派）' }, { value: 'sibling', label: '兄弟姊妹（3 起）' }, { value: 'friend', label: '朋友（11 起）' }, { value: 'boss', label: '上司（10 起）' }, { value: 'pet', label: '宠物（6 起）' } ],
		hint: '问他人之事时用事宫经转宫法换算(如问配偶的事业=7 起第 10=本盘 4 宫);征象星/根本性同步吃转换后语义。' },
	{ key: 'querentGender', group: '判读', scope: 'horary', label: '问者性别', type: 'select', default: '', questionScoped: true,
		options: [ { value: '', label: '不指定（默认）' }, { value: 'male', label: '男' }, { value: 'female', label: '女' } ],
		hint: '婚恋类对象自然征象分流:男问者→对象取金/月;女问者→对象取日/火(1647 口径)。不指定=恒金星。' },
	{ key: 'moonPromotion', group: '判读', scope: 'horary', label: '月亮升格', type: 'select', default: 'note',
		options: [ { value: 'note', label: '仅注记（现行）' }, { value: 'apply', label: '真升主象征' } ],
		hint: '四条件命中且主径无完成时,apply 档以月亮×事项星的完成法续判(应期随之)。' },
	{ key: 'naturalSignifEnhanced', group: '判读', scope: 'horary', label: '自然征象增强', type: 'switch', default: false,
		hint: '父/母类自然征象按昼夜分流(昼父=日/夜父=土);用事宫主三重受克凑二时自然征象升 co-quesited 标注。' },
	// —— 裁决双轨(default legacy=旧四源阈值算法逐字节;流派默认翻转推迟 H10 凭双闸拍板) ——
	{ key: 'verdictProfile', group: '判读', scope: 'horary', label: '裁决算法', type: 'select', default: 'legacy',
		options: [ { value: 'legacy', label: '传统四源（现行）' }, { value: 'v2', label: '全证词池＋置信度' } ],
		hint: 'v2=互容/接纳/时主/恒星/映点/almuten/围攻/月亮径/驻星等全证词入天平,去重软封顶,产 0-100 置信度+五档判语;结构护栏保完成法权威。' },
	{ key: 'timingVariant', group: '判读', scope: 'horary', label: '应期基准星', type: 'select', default: 'applier',
		options: [ { value: 'applier', label: '看入相星（现行）' }, { value: 'applied', label: '看被入相星' }, { value: 'byHouse', label: '按宫（皆果→天/皆续→周/皆角→月）' } ] },
	{ key: 'timingUnitTable', group: '判读', scope: 'horary', label: '应期单位表', type: 'select', default: 'graded',
		options: [ { value: 'graded', label: '九格递进（现行）' }, { value: 'sibly', label: 'Sibly 原表（续宫固定座与果宫不给单位）' } ],
		hint: '九格递进:角=天/周/月、续=周/月/年、果=月/年/年(动/变/固);Sibly 原表:角=天/周/月、续=月/年/「希望过后才成」、果宫「几乎不成或希望过后、伴忧虑」——这几格不折算数目。' },
	{ key: 'timingModifiers', group: '判读', scope: 'horary', label: '应期修正链', type: 'switch', default: false },
	{ key: 'timingSecondLaw', group: '判读', scope: 'horary', label: '实时凌犯参考', type: 'switch', default: false },
	{ key: 'onePlanetBoth', group: '判读', scope: 'horary', label: '同主一星裁决', type: 'select', default: '',
		// 标签按作用分两类:A / B / C 只出一条注记、不改征象指派与裁决(C 真查共用星被谁容纳,结论也只写进注记)→「仅注记」;
		// D / E 换掉一方的征象星、完成法与裁决随之重算 →「换征象星」。作用类别写在主名里(「法A·仅注记」),
		// 括号里放这一法的说法:窄栏收起态只显示主名(剥句尾括号),选完也看得出这一档管不管裁决。
		options: [ { value: '', label: '不特别处置（现行）' }, { value: 'A', label: '法A·仅注记（紧连多半成）' }, { value: 'B', label: '法B·仅注记（主动在问者）' }, { value: 'C', label: '法C·仅注记（看容纳）' }, { value: 'D', label: '法D·换征象星（问者改由月亮）' }, { value: 'E', label: '法E·换征象星（almuten 拆分）' } ] },
	{ key: 'parentHousesVariant', group: '判读', scope: 'horary', label: '父母宫', type: 'select', default: 'traditional',
		options: [ { value: 'traditional', label: '传统（4父/10母）' }, { value: 'modern', label: '现代（4母/10父）' } ] },
	{ key: 'includeOuter', group: '判读', scope: 'horary', label: '判读计三王星', type: 'switch', default: false },
];

// 参数 → spec 查表
export const HORARY_PARAM_BY_KEY = {};
HORARY_PARAM_SPEC.forEach((p) => { HORARY_PARAM_BY_KEY[p.key] = p; });
const BACKEND_KEYS = HORARY_PARAM_SPEC.filter((p) => p.sendToBackend).map((p) => p.key);
// 判读域键集（judgeDefaults 的键;全局仓合并时按此白名单收编,防外来键渗入 opts）。
const JUDGE_KEYS = HORARY_PARAM_SPEC.filter((p) => !p.sendToBackend && p.key !== 'tripSystem').map((p) => p.key);
// 🔴 spec 之外的判读消费键必须在此显式收编,否则全局设置对卜卦静默无效
// (antisciaOrb:映点表容许度,消费在 HoraryJudgment.buildAntisciaTable;曾恒 undefined 兜底 1°)。
JUDGE_KEYS.push('antisciaOrb');

// classical 的 judge 零回归基值（= 参数不存在时的引擎行为）。
function judgeDefaults(){
	const out = {};
	HORARY_PARAM_SPEC.forEach((p) => { if(!p.sendToBackend && p.key !== 'tripSystem'){ out[p.key] = p.default; } });
	return out;
}

// ── 各档判读差异集（学理显式绑定;即使与基线同值也算「绑定」,恒压过全局仓）─────────
// 拆出独立常量的目的：horaryJudgeOpts 四层合并需要区分「流派绑定」与「继承基线」——
// 只有此表里的键才压过用户全局设置;表外键随 全局仓>内建默认 走。
export const SCHOOL_JUDGE_DIFF = {
	classical: {
		ascEarlyDeg: 3, ascLateDeg: 27, considerationsMode: 'warn',
		vocMode: 'classic', vocMitigateSigns: false, combustMitigateSameSign: true,
		pofReversal: false, fixedStarOrb: 2, perfectionStrict: 'standard', includeOuter: false,
		// 新五键 classical 一律不绑=零回归锚(参数不存在时=引擎既有行为);
		// 传光候选收七政等学理绑定只落 renaissance/strict/sequence/hellenistic/medieval 五档。
		// classical 默认翻转(verdictProfile v2/receptionPerfection/
		// rescueAfterDestruction 等)本轮一律不翻:分布闸首测健康(180 真盘 legacy↔v2 零强反转、
		// 中位置信度 58、判别力 78%),但教科书真值闸未上线——历史文献卦例时刻须人工核实后录
		// fixture(臆造时刻=学术造假风险)。翻默认推迟至文献闸+真实使用反馈到位后凭证据逐项再议。
	},
	renaissance: {
		ascEarlyDeg: 3, ascLateDeg: 27, considerationsMode: 'warn',
		vocMode: 'by_orb', vocMitigateSigns: true, combustMitigateSameSign: true,
		pofReversal: false, fixedStarOrb: 5, fixedStarOrbMode: 'byMagnitude', perfectionStrict: 'standard', includeOuter: false,
		accidentalMode: 'lilly', lotsSet: 'core15', partileDef: 'same_degree',
		detectAbscission: true, refranationAsDestruction: true, refranationIncludeSignChange: false,
		oppositionVerdict: 'yes_but', combustExemptConjAnswer: true, interferenceTiming: 'speed',
		timingModifiers: true, timingSecondLaw: true, hourAgreementVariant: 'either', onePlanetBoth: 'A',
		perfectionCandidates: 'classical7', receptionForHardAspects: 'strong',
		receptionPerfection: true, rescueAfterDestruction: true, timingStationAware: true,
		backendConditionNotes: true,
	},
	strict: {
		ascEarlyDeg: 3, ascLateDeg: 27, considerationsMode: 'strict',
		vocMode: 'classic', vocMitigateSigns: false, combustMitigateSameSign: true,
		pofReversal: true, fixedStarOrb: 2, perfectionStrict: 'strict', includeOuter: false,
		collectionRequireReception: true, refranationAsDestruction: true,
		perfectionCandidates: 'classical7', receptionForHardAspects: 'strong', rescueAfterDestruction: true,
	},
	sequence: {
		ascEarlyDeg: 0, ascLateDeg: 30, considerationsMode: 'ignore',
		vocMode: 'classic', vocMitigateSigns: false, combustMitigateSameSign: true,
		pofReversal: false, fixedStarOrb: 1, perfectionStrict: 'strict', includeOuter: false,
		orbMode: 'sequence', collectionRequireReception: true, refranationAsDestruction: true,
		refranationIncludeSignChange: true, interferenceTiming: 'speed', combustExemptConjAnswer: true,
		onePlanetBoth: 'D', perfectionCandidates: 'classical7',
	},
	hellenistic: {
		ascEarlyDeg: 2, ascLateDeg: 28, considerationsMode: 'lenient',
		vocMode: 'kenodromia', vocMitigateSigns: false, combustMitigateSameSign: false,
		pofReversal: true, fixedStarOrb: 1.5, perfectionStrict: 'standard', includeOuter: false,
		lotsSet: 'core15', cazimiOrb: 1, underBeamsOrb: 15, perfectionCandidates: 'classical7',
	},
	medieval: {
		ascEarlyDeg: 3, ascLateDeg: 27, considerationsMode: 'warn',
		vocMode: 'exempt4', vocMitigateSigns: true, combustMitigateSameSign: true,
		pofReversal: true, fixedStarOrb: 3, perfectionStrict: 'standard', includeOuter: false,
		cazimiOrb: 16 / 60, combustOrb: 8, underBeamsOrb: 15, hourAgreementVariant: 'bonatti',
		collectionRequireReception: true, timingVariant: 'byHouse',
		perfectionCandidates: 'classical7', receptionForHardAspects: 'strong', receptionPerfection: true,
		backendConditionNotes: true,
	},
	modern: {
		ascEarlyDeg: 0, ascLateDeg: 30, considerationsMode: 'ignore',
		vocMode: 'classic', vocMitigateSigns: false, combustMitigateSameSign: true,
		pofReversal: false, fixedStarOrb: 5, perfectionStrict: 'lenient', includeOuter: true,
		vocIncludeOuter: true, partileDef: 'le1', oppositionVerdict: 'yes_but', parentHousesVariant: 'modern',
		perfectionCandidates: 'withOuter',
	},
};

// hsys: 0=整宫 1=Alcabitius 2=Regiomontanus 3=Placidus（null=不联动，保持用户当前值）
// termsVariant: 0=埃及界 1=托勒密界(校勘本 Tetrabiblos) 2=托勒密界(经典传本,默认档所用) 3=迦勒底界(推演)
// tripSystem: 'ptolemaic'（水象三分主=火星）| 'dorothean'（三主含参与、水象日主=金星）
// tradition: 1=七曜 0=七曜+三王星
// lotReversal: 后端福点昼夜反转(1=反转/0=恒昼式) —— 与本档判读 pofReversal 同值,保证
//   盘面福点(后端算)与判读阿拉伯点(前端算)口径一致(此前默认档盘面反转/判读不反转,潜在错位)。
export const HORARY_SCHOOLS = {
	classical: {
		id: 'classical', cn: '经典主流', short: '经典',
		backend: { hsys: 2, termsVariant: 2, tripSystem: 'ptolemaic', tradition: 1, westNodeType: null, geminiBoundEmended: 0, lotReversal: 0 },
		judge: { ...judgeDefaults(), ...SCHOOL_JUDGE_DIFF.classical },
		desc: 'Regiomontanus 宫制、托勒密界（经典传本）、Ptolemy 三分制；可判性以警示为主，福点不按昼夜反转。',
	},
	renaissance: {
		id: 'renaissance', cn: '文艺复兴', short: '文艺复兴',
		backend: { hsys: 2, termsVariant: 2, tripSystem: 'ptolemaic', tradition: 1, westNodeType: null, geminiBoundEmended: 0, lotReversal: 0 },
		judge: { ...judgeDefaults(), ...SCHOOL_JUDGE_DIFF.renaissance },
		desc: '1647 事实标准基线：Regiomontanus、托勒密界（经典传本）、水象＝火星；空亡按容许度 12°30′，满分表计分、映点恒星全参与，冲相「成而复失」细分。',
	},
	strict: {
		id: 'strict', cn: '当代严谨', short: '严谨',
		backend: { hsys: 2, termsVariant: 0, tripSystem: 'dorothean', tradition: 1, westNodeType: null, geminiBoundEmended: 0, lotReversal: 1 },
		judge: { ...judgeDefaults(), ...SCHOOL_JUDGE_DIFF.strict },
		desc: 'Regiomontanus 宫制、埃及界、Dorotheus 三分制；紧容许度、严格可判性门槛，汇集须容纳、撤回即破坏，福点按昼夜反转。',
	},
	sequence: {
		id: 'sequence', cn: '序列判读', short: '序列',
		backend: { hsys: 2, termsVariant: 2, tripSystem: 'ptolemaic', tradition: 1, westNodeType: null, geminiBoundEmended: 0, lotReversal: 0 },
		judge: { ...judgeDefaults(), ...SCHOOL_JUDGE_DIFF.sequence },
		desc: '无-orb 序列口径：只看相位能否最终精确（线性外推、本座内完成），几乎弃用判前考量；恒星仅取紧轨。',
	},
	hellenistic: {
		id: 'hellenistic', cn: '希腊化', short: '希腊化',
		backend: { hsys: 0, termsVariant: 0, tripSystem: 'dorothean', tradition: 1, westNodeType: null, geminiBoundEmended: 0, lotReversal: 1 },
		judge: { ...judgeDefaults(), ...SCHOOL_JUDGE_DIFF.hellenistic },
		desc: '整宫制、埃及界、宗派为纲；月空按 30° 内无准确相位（不拘星座界），点集全启用，福点按昼夜反转。',
	},
	medieval: {
		id: 'medieval', cn: '中世纪', short: '中世纪',
		backend: { hsys: 1, termsVariant: 0, tripSystem: 'dorothean', tradition: 1, westNodeType: null, geminiBoundEmended: 0, lotReversal: 1 },
		judge: { ...judgeDefaults(), ...SCHOOL_JUDGE_DIFF.medieval },
		desc: 'Alcabitius 宫制、埃及界、Dorotheus 三分制；日心 16′/燃烧 8°、时主按落座元素口径，月在金牛/巨蟹/射手/双鱼豁免空相。',
	},
	modern: {
		id: 'modern', cn: '现代心理', short: '现代',
		backend: { hsys: 3, termsVariant: 2, tripSystem: 'ptolemaic', tradition: 0, westNodeType: null, geminiBoundEmended: 0, lotReversal: 0 },
		judge: { ...judgeDefaults(), ...SCHOOL_JUDGE_DIFF.modern },
		desc: 'Placidus 宫制、含三王星；不以命度早晚拒判，空亡计三王星，恒星容许放宽，福点不反转。',
	},
};

// 星座键 → 中世纪「月不空」豁免（Moon in Taurus/Cancer/Sagittarius/Pisces）。
export const VOC_EXEMPT_SIGNS = ['taurus', 'cancer', 'sagittarius', 'pisces'];

export function schoolOf(id){
	return HORARY_SCHOOLS[id] || HORARY_SCHOOLS.classical;
}

// 判读三分制 → /chart 三分集字段值(盘面尊贵/接纳/互容与前端 almuten 同一口径)。
export function horaryTriplicityOf(tripSystem){
	return tripSystem === 'dorothean' ? 'Dorothean' : 'Ptolemaic';
}

// 取某档下发 /chart 的字段补丁（仅含非 null 后端字段;tripSystem 本身不下发,但映射为 triplicity 随档下发）。
// overrides（可选）：高级面板逐项覆盖（收编 spec 内 sendToBackend 的键 + tripSystem→triplicity 映射）。
export function horaryBackendFields(id, overrides){
	const b = schoolOf(id).backend || {};
	const out = {};
	if(b.hsys !== null && b.hsys !== undefined) out.hsys = b.hsys;
	if(b.termsVariant !== null && b.termsVariant !== undefined) out.termsVariant = b.termsVariant;
	if(b.tradition !== null && b.tradition !== undefined) out.tradition = b.tradition;
	if(b.westNodeType !== null && b.westNodeType !== undefined) out.westNodeType = b.westNodeType;
	if(b.geminiBoundEmended) out.geminiBoundEmended = b.geminiBoundEmended;
	// 福点反转随档下发（0=恒昼式,与判读 pofReversal 对齐;买通盘面与判读的福点口径）。
	if(b.lotReversal !== null && b.lotReversal !== undefined) out.lotReversal = b.lotReversal;
	// 三分集随档下发:此前 tripSystem 只被前端 almuten 消费,盘面尊贵分/接纳/互容按全局
	// triplicity(缺省 Dorothean)算 → 经典主流档(ptolemaic)的力量与接纳实为 Dorotheus 口径。
	out.triplicity = horaryTriplicityOf((overrides && overrides.tripSystem) || b.tripSystem);
	if(overrides){
		BACKEND_KEYS.forEach((k) => {
			if(overrides[k] !== undefined && overrides[k] !== null){ out[k] = overrides[k]; }
		});
	}
	return out;
}

// 取某档传入 runHorary 的判读 opts（含 tripSystem 供尊贵注记 + 四层合并）。
// globals（可选）：utils/divinationJudgeGlobals.divinationJudgeOverrides() 的产物
//   （只含用户改过的键）。divination/ 层保持纯净——不在此处直接读 localStorage,
//   由 UI 调用方（HoraryJudgment/aiAnalysisContext/择日）显式传入;缺省 = 无全局层（现行为）。
export function horaryJudgeOpts(id, overrides, globals){
	const sc = schoolOf(id);
	const base = { school: sc.id, tripSystem: sc.backend.tripSystem, termsVariant: sc.backend.termsVariant, geminiEmended: !!(sc.backend.geminiBoundEmended), ...judgeDefaults() };
	// 第 2 层：全局仓（只收编判读域白名单键,防外来键渗入）。
	if(globals && typeof globals === 'object'){
		JUDGE_KEYS.forEach((k) => {
			if(globals[k] !== undefined && globals[k] !== null){ base[k] = globals[k]; }
		});
	}
	// 第 3 层：流派差异集（学理绑定,恒压过全局）。
	Object.assign(base, SCHOOL_JUDGE_DIFF[sc.id] || {});
	// 第 4 层：页面 overrides。
	if(overrides && typeof overrides === 'object'){
		Object.keys(overrides).forEach((k) => {
			if(overrides[k] === undefined || overrides[k] === null) return;
			if(k === 'geminiBoundEmended'){ base.geminiEmended = !!overrides[k]; return; }
			base[k] = overrides[k];
		});
	}
	return base;
}

// 高级面板「当前有效值」：预设 ∪ overrides（含 backend 键;供控件回显）。
export function effectiveHoraryParams(id, overrides){
	const sc = schoolOf(id);
	const eff = { ...sc.backend, ...sc.judge, ...(overrides || {}) };
	delete eff.westNodeType;
	return eff;
}

// 已自定义项数（与任一预设精确匹配则 0）。
export function overrideCount(overrides){
	return overrides ? Object.keys(overrides).filter((k) => overrides[k] !== undefined && overrides[k] !== null).length : 0;
}

// 反查：给定当前 fields（后端字段）反推最贴合的档（用于「档与手动改动不一致」时的显示回落）。
// 仅按 hsys 主键匹配；匹配不到回落 classical。
export function presetOf(fields){
	const hsys = fields && fields.hsys && fields.hsys.value !== undefined ? fields.hsys.value : null;
	if(hsys === null) return 'classical';
	const hit = HORARY_SCHOOL_ORDER.find((id) => HORARY_SCHOOLS[id].backend.hsys === hsys);
	return hit || 'classical';
}

// 选择器 options（antd Select）。
export function horarySchoolSelectOptions(){
	return HORARY_SCHOOL_ORDER.map((id) => ({ label: HORARY_SCHOOLS[id].cn, value: id }));
}

export default HORARY_SCHOOLS;

// 属「这一问」而不绑流派的判读键(spec 上 questionScoped:true):换流派时逐项判读覆盖回「随流派」,这几项保留。
// 页面换派、AI 挂载齿轮换派(草稿联动 + 剪枝基准)、挂载重算换派三处同用这一个函数(与六爻换派保留占类 / 用神同一思路)。
export const HORARY_QUESTION_SCOPED_KEYS = HORARY_PARAM_SPEC.filter((sp)=>sp.questionScoped).map((sp)=>sp.key);
export function keepQuestionScoped(overrides){
	const src = overrides && typeof overrides === 'object' ? overrides : {};
	const out = {};
	HORARY_QUESTION_SCOPED_KEYS.forEach((k)=>{ if(src[k] !== undefined){ out[k] = src[k]; } });
	return out;
}

// 存档里的卜卦流派(单源):extra.horarySchool 认得就用;没存流派 → 按存档宫制反推(与页面 presetOf 同一判据:
// 整宫 → 希腊化 / Alcabitius → 中世纪 / Placidus → 现代 ……);都没有 → 经典主流。
// 齿轮基线展平、「换没换派」判定、挂载重算三处同用,不各写缺省 'classical'。
export function horaryStoredSchool(payload, settings){
	const p = payload && typeof payload === 'object' ? payload : {};
	const ex = p.extra && typeof p.extra === 'object' ? p.extra : {};
	if(ex.horarySchool && HORARY_SCHOOLS[ex.horarySchool]){ return `${ex.horarySchool}`; }
	const st = settings && typeof settings === 'object' ? settings : (p.settings && typeof p.settings === 'object' ? p.settings : null);
	const raw = st && st.hsys !== undefined && st.hsys !== null && st.hsys !== '' ? st.hsys : undefined;
	const n = raw === undefined ? NaN : Number(raw);
	return presetOf(Number.isFinite(n) ? { hsys: { value: n } } : null);
}
