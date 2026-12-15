import { registerZwEngineOptionsForBrightness } from './data/ziweiTables.js';   // 亮度源单例登记(报告 GT 预装饰)
import { isLunarJsYearReliable } from '../bazi/lunarDomainGuard.js';
// 紫微「传本/流派」排盘开关（可变单例，镜像 ZWConst.ZWSchool 模式；默认＝现状零回归）。
// 任一项非默认 → ZiWeiMain.requestZiWei 走本地 ZiweiCalc 引擎(Java 不支持这些开关);全默认 → 仍走 Java(字节零回归)。
export const ZWEngineOptions = {
	daxianSpan: 10,        // 10=十年一限(默认) / 'ju'=局数年(出处待考)
	tianmaBasis: 'year',   // year=按生年支起马(默认,《全书》卷二「安天马星诀 论本生年支」) / month=月马
	starSet: 'full',       // full=全星(默认) / north18=精简18星(河洛)
	sanPan: 'tian',        // tian=天盘(默认) / di=地盘 / ren=人盘(中州三盘观察法)
	sanPanLifeMaster: 'tian', // 三盘命主:tian=命主固定取天盘(默认) / follow=随观察盘命宫支重取(《全书》安命主按命宫支)。只在地盘 / 人盘且命主取法=命宫支时起作用;deriveSanPan 后处理,不进 needsLocalEngine
	shangShi: 'fixed',     // fixed=天伤交友/天使疾厄(默认) / yinyang=中州派阴阳互换(仅阴男阳女对调,古法§6)
	leapMonth: 'mid_split',// 闰月归月:mid_split 十五分界(默认=现状) / next 整月归下月 / prev 整月归上月(§1.5)
	lateZi: 'global',      // 晚子时:global 跟随全局(默认;日柱随全局换日,安星按当日农历日) / zi_chu 强制子初换日 / midnight_split 夜子折中 / zi_zheng 子正换日 / quanshu_hai 照《全书》23 点安星作亥时(柱随全局)(§1.3)
	yearBoundary: 'lunar_1_1',// 定年界线:lunar_1_1 正月初一(默认=缺省 Java 盘同源,紫微正统;起) / lichun 立春(八字口径)(§1.6)
	huoling: 'sanhe',      // 火铃:sanhe 三合通行(默认=现状,年支+生时顺数) / nanpai 南派(忽略生时·固定子)(§1.6)
	kongNaming: 'modern',  // 空劫命名:modern 地空地劫(默认) / book 时系逆行星作天空(古本《全书》,互斥去年支独立天空)(§5)
	brightnessSource: 'zi_jian', // 亮度源:zi_jian 自建(默认=现状,=中州五档) / quanshu《全书》煞星改订 / quanshu_full《全书》七档全表(§4.5/A.7)
	lifeMasterBy: 'ming_branch', // 命主取法:ming_branch 命宫支(默认,《全书》卷二「安命主」,Java 同源) / year_branch 生年支。纯派生标量,不进 needsLocalEngine(见下 ⚠️)
	liunianSihuaGan: 'year_gan', // 流年四化取干:year_gan 流年干支之干(默认=现状) / ming_gong_gan 流年命宫宫干(飞星系用法)。运限推演层,不进 needsLocalEngine
	liuYueBasis: 'doujun',       // 流月起法:doujun 斗君宫起正月(默认=现状,三合/四化主流) / taisui 太岁宫起正月。运限推演层,不进 needsLocalEngine
	kuiYue: 'jia_wu_geng',       // 魁钺歌诀:jia_wu_geng 甲戊庚牛羊(默认=现表,庚→丑未) / geng_ma_hu 庚辛逢马虎(庚→午寅)。真移星,进 needsLocalEngine
	kongwangStyle: 'double',     // 截空旬空:double 正副双星(默认=现状) / single 只安正空支(正名无副)。改安星,进 needsLocalEngine
	xiaoxianMode: '0',     // 小限顺逆:'0'=男顺女逆(默认) / '1'=阳男阴女顺、阴男阳女逆(出处待考;中州派预设并不用它)。进 FORWARD(本地引擎 smallDirection 同口径);不进 needsLocalEngine(渲染层 xiaoxianAgesOf 单源现算,绝不为它翻引擎)
	changshengDirection: 'yinyang', // 长生十二神顺逆:yinyang 阳男阴女顺/阴男阳女逆(默认=现状) / always_forward 全顺行 / gender 男顺女逆(《全书》)。仅动 phase 环,进 needsLocalEngine
	changshengStart: 'shui_tu',  // 长生十二神起法:shui_tu 水土同宫(默认=现状,土五起申) / huo_tu 火土同宫(土五起寅)。phase 烙盘,进 needsLocalEngine
	// ── 显示层 overlay 开关(纯后处理,不改安星,故【不】进 ziweiNeedsLocalEngine;默认全关=零回归) ──
	childLimit: false,     // 童限:上大限前逐岁本命宫(命财疾妻福官),右栏运限顶轴显示(§8.6)
	zhongxian: false,      // 沈氏三限:大限细分4段中限各2.5年(沈氏派)(§9.14)
	huoPan: false,         // 活盘:点任意宫为太极点重排人事宫名(透派/占验)(§9.9/9.11)
	qishuWei: false,       // 河洛气数位:官禄宫干四化回照+一六共宗(河洛派)(§9.10)
	borrowPalace: false,   // 中州借宫:空宫借对宫十四正曜(中州派)(§9.2.4)
	taiSuiRuGua: false,    // 紫云太岁入卦:关系人生肖落同支宫(紫云派)(§9.3)
	flowShenshaOnChart: false,   // 流年神煞上盘:选中流年时宫内将前/岁前十二神换流年版(绘制期替换,零触数据)。默认关
	flowHuoLing: false,    // 流年火铃:运限流曜追加两颗(流年支代年支+生时,本命火铃内核同式)。默认关=快照/基线字节稳
	flowLuanXi: false,     // 流鸾流喜:运限流曜追加两颗(支系,与本命红鸾天喜同公式)。默认关=快照/基线字节稳(P3d)
	taiSuiRelatives: [],   // 紫云关系人列表 [{branch,role,sex}](随盘存)
};

// 🔴 引擎键转发单一真值表:UI→ZWEngineOptions→ZiWeiMain opts→calcZiwei ctx 的三跳链
//    曾因「三处手抄清单」漏抄断线(changshengStart/kuiYue 真机死开关,金标全走 assembleNatalChart
//    绕过断点没抓到)——此后三消费点全部 spread 此表,新增引擎键只改这一处。
//    显式豁免(不进表,各层自消费):lateZi/yearBoundary(calcZiwei 层自读 options)、
//    ziweiLunarBasis(对拍兼容档)、sanPan / sanPanLifeMaster(deriveSanPan 后处理)。
export const ZW_ENGINE_FORWARD_KEYS = ['daxianSpan', 'tianmaBasis', 'starSet', 'shangShi', 'leapMonth',
	'huoling', 'kongNaming', 'lifeMasterBy', 'changshengStart', 'changshengDirection', 'kuiYue', 'kongwangStyle',
	'xiaoxianMode'];   // 本地引擎 (16) 段消费(smallDirection 口径);不触发 needsLocalEngine
export function collectEngineOpts(src){
	const out = {};
	ZW_ENGINE_FORWARD_KEYS.forEach((k)=>{ out[k] = src[k]; });
	return out;
}

// 是否需要走本地引擎(任一开关非默认,或流派 preset 非现状)。四化版(beipai/zhongzhou/quanshu)单独走 getActiveSiHuaGan，
// 不在此触发本地(四化是前端 getSiHua 渲染层，转/Java 盘皆可)。
export function ziweiNeedsLocalEngine(){
	return ZWEngineOptions.daxianSpan !== 10
		|| ZWEngineOptions.tianmaBasis !== 'year'
		|| ZWEngineOptions.starSet !== 'full'
		|| ZWEngineOptions.sanPan !== 'tian'
		|| ZWEngineOptions.shangShi !== 'fixed'
		|| ZWEngineOptions.leapMonth !== 'mid_split'
		|| ZWEngineOptions.lateZi !== 'global'
		|| ZWEngineOptions.yearBoundary !== 'lunar_1_1'
		|| ZWEngineOptions.huoling !== 'sanhe'
		|| ZWEngineOptions.kongNaming !== 'modern'
		|| ZWEngineOptions.changshengStart !== 'shui_tu'
		|| ZWEngineOptions.kuiYue !== 'jia_wu_geng'
		|| ZWEngineOptions.changshengDirection !== 'yinyang'
		|| ZWEngineOptions.kongwangStyle !== 'double';
	// ⚠️ brightnessSource 不进此判据:亮度是纯显示层(庙旺 delta 覆盖,ZWCommHouse.effStarLight),
	//    绝不触发本地引擎重排——否则会连带把命主等按本地口径重算,切亮度竟改命主(实测坑)。
	// ⚠️ lifeMasterBy 同理不进:命主是纯派生标量(LIFE_MASTER[支],两输入 Java 盘上都有),为一个
	//    标签翻整台引擎会连带换年柱/晚子时口径(同类坑);Java 路径由 applyLifeMasterOption 后处理。
}

// 出生年份在公元 1~9999 年之外:本地排盘(lunar-javascript)不适用,盘按缺省口径排,只在本地排盘生效的开关本盘不起作用。
// fields.date.value 是 DateTime(year 为正、ad = -1 表公元前)。
export function ziweiEngineYearOutOfRange(fields){
	const dv = fields && fields.date && fields.date.value;
	if(!dv){ return false; }
	const y = Number(dv.ad || 1) * Number(dv.year);
	return Number.isFinite(y) && !isLunarJsYearReliable(y);
}

// 选项常量(左栏下拉用)
export const DAXIAN_SPAN_OPTIONS = [
	{ value: 10, label: '10 年(三合·默认)' },
	{ value: 'ju', label: '局数年(出处待考)' },
];
// 天马依据:按生年支起马与年支系「年马」逐支同位、本是同一颗星 —— 按生年支起时「年马」自动跳过(同盘不出两颗马星)。
// 缺省按生年支:《紫微斗数全书》卷二「安天马星诀 论本生年支」:「寅午戌人马居申,申子辰人马居寅,巳酉丑人马居亥,亥卯未人马居巳」。
export const TIANMA_BASIS_OPTIONS = [
	{ value: 'year', label: '生年支三合马(默认·《全书》)' },
	{ value: 'month', label: '月马' },
];
export const STAR_SET_OPTIONS = [
	{ value: 'full', label: '全星系(默认)' },
	{ value: 'north18', label: '精简18星(河洛)' },
];
export const SANPAN_OPTIONS = [
	{ value: 'tian', label: '天盘(本命)' },
	{ value: 'di', label: '地盘(身宫起)' },
	{ value: 'ren', label: '人盘(福德起)' },
];
export const SHANGSHI_OPTIONS = [
	{ value: 'fixed', label: '固定(天伤交友/天使疾厄)' },
	{ value: 'yinyang', label: '阴阳互换(中州·阴男阳女对调)' },
];
export const LEAP_MONTH_OPTIONS = [
	{ value: 'mid_split', label: '十五分界(默认·中州)' },
	{ value: 'next', label: '整月归下月' },
	{ value: 'prev', label: '整月归上月' },
	{ value: 'split_days', label: '前后半分割(按实际天数取中点)' },
	{ value: 'solar_term', label: '按节气分界(过节归下月)' },
	{ value: 'split_star_month', label: '命身下月·月系上月(存疑:仅见匿名转述)' },   // 典籍与主流实现皆命身与月系同移;此档保留为存疑变体
];
export const LATE_ZI_OPTIONS = [
	{ value: 'global', label: '跟随全局(默认:柱随全局,安星按当日)' },
	{ value: 'zi_chu', label: '子初换日(强制)' },
	{ value: 'midnight_split', label: '夜子时折中' },
	{ value: 'zi_zheng', label: '子正换日' },
	{ value: 'dual', label: '双盘(当日/次日各一)' },
	{ value: 'quanshu_hai', label: '照《全书》:23 点作亥时(柱随全局,安星按当日)' },
];
// 晚子时里「柱随全局」的档:跟随全局(缺省)与照《全书》—— 日柱 / 时柱照全局日界与晚子时设置排,
// 安星取日历农历日(不随日柱进位);照《全书》再把 23 点那一段的安星时支作亥(《紫微斗数全书》卷三
// 「论人生时要审的确」:子时上半属昨夜亥时、下半属今日子时)。其余各档安星随日柱进位。
export function lateZiFollowsGlobalPillars(lateZi){
	return !lateZi || lateZi === 'global' || lateZi === 'quanshu_hai';
}
// 由晚子时推得的安星农历基准(calendar 日历日 / ziwei 随日柱进位):页面、择日扫描、AI 择日同读这一条
export function lunarBasisFromLateZi(lateZi){
	return lateZiFollowsGlobalPillars(lateZi) ? 'calendar' : 'ziwei';
}
// 定年界线:紫微斗数是五术里的例外——**正月初一换年是紫微正统**,立春换年是八字口径。
// 生辰落在春节↔立春之间者两口径不同年,会连带改掉十二宫干(五虎遁)/生年四化/年干支系诸星/
// 小限起宫/身主/旬空/大限顺逆。缺省 Java 盘本就按正月初一换年(ZiWeiChart 取 nongli.year),此前左栏
// 却标「立春(默认)」且本地引擎缺省 lichun → 拨任一无关引擎键即整盘翻年;现缺省=正月初一,与缺省盘同源,立春为可选档。
export const YEAR_BOUNDARY_OPTIONS = [
	{ value: 'lunar_1_1', label: '正月初一换年(默认·紫微正统)' },
	{ value: 'lichun', label: '立春换年(八字口径)' },
];
export const HUOLING_OPTIONS = [
	{ value: 'sanhe', label: '三合通行(默认·年支+生时)' },
	{ value: 'nanpai', label: '南派(只按年支·忽略生时)' },
];
export const KONG_NAMING_OPTIONS = [
	{ value: 'modern', label: '地空/地劫(默认)' },
	{ value: 'book', label: '天空/地劫(古本《全书》)' },
];
export const LIUNIAN_SIHUA_GAN_OPTIONS = [
	{ value: 'year_gan', label: '依流年天干(默认)' },
	{ value: 'ming_gong_gan', label: '依流年命宫天干' },
];
export const LIU_YUE_BASIS_OPTIONS = [
	{ value: 'doujun', label: '斗君宫起正月(默认)' },
	{ value: 'taisui', label: '太岁宫起正月' },
];
export const KUIYUE_OPTIONS = [
	{ value: 'jia_wu_geng', label: '甲戊庚牛羊·六辛逢马虎(默认)' },
	{ value: 'geng_ma_hu', label: '庚辛逢马虎(庚随辛→魁午钺寅)' },
	{ value: 'liu_xin_hu_ma', label: '六辛逢虎马(辛→魁寅钺午)' },
	{ value: 'geng_xin_hu_ma', label: '庚辛逢虎马(庚辛→魁寅钺午)' },
];
export const KONGWANG_STYLE_OPTIONS = [
	{ value: 'double', label: '正副双星(默认)' },
	{ value: 'single', label: '只安正空(单星)' },
];
export const CHANGSHENG_DIRECTION_OPTIONS = [
	{ value: 'yinyang', label: '分阴阳顺逆(默认)' },
	{ value: 'always_forward', label: '一律顺行(不分阴阳)' },
	{ value: 'gender', label: '男顺女逆(《全书》)' },   // 《全书》卷二「安长生……男命顺数、女命逆数」
];
export const CHANGSHENG_START_OPTIONS = [
	{ value: 'shui_tu', label: '水土同宫(默认·土五起申)' },
	{ value: 'huo_tu', label: '火土同宫(土五起寅)' },
];
export const SANPAN_LIFE_MASTER_OPTIONS = [
	{ value: 'tian', label: '固定取天盘命主(默认)' },
	{ value: 'follow', label: '随观察盘命宫重取' },
];
// deriveSanPan 第三参(三盘命主口径):从引擎单例 / 扫描口径 / 合盘一方的开关里取
export function sanPanLifeMasterOf(src){
	const s = src || {};
	return { lifeMaster: s.sanPanLifeMaster === 'follow' ? 'follow' : 'tian', lifeMasterBy: s.lifeMasterBy };
}
export const LIFE_MASTER_BY_OPTIONS = [
	{ value: 'ming_branch', label: '命宫支(默认·《全书》)' },
	{ value: 'year_branch', label: '生年支' },
];
export const BRIGHTNESS_SOURCE_OPTIONS = [
	{ value: 'zi_jian', label: '自建亮度(默认·中州五档)' },
	{ value: 'quanshu', label: '《全书》煞星改订(擎羊子酉旺/铃星独立表)' },
	{ value: 'quanshu_full', label: '《全书》七档全表(庙旺得利平不陷)' },
	{ value: 'custom', label: '自定义(逐格编辑,32星×12支)' },
];

// 紫微择日工作台的扫描参数(标签与各档名同紫微页;默认 = Java 兼容口径 = 主页默认态所见)。
// 工作台下拉与择日快照的「扫描口径」行同读这一份,标签与档名不各写一套。
export const ZIWEI_ZERI_SCAN_FIELDS = [
	{ key: 'gender', label: '性别', dv: 1, options: [{ value: 1, label: '男' }, { value: 0, label: '女' }] },
	{ key: 'timeAlg', label: '时间算法', dv: 1, options: [{ value: 1, label: '直接时间' }, { value: 0, label: '真太阳时' }] },
	{ key: 'yearBoundary', label: '定年界线', dv: 'lunar_1_1', options: YEAR_BOUNDARY_OPTIONS },
	{ key: 'ziweiLunarBasis', label: '安星农历', dv: 'calendar', options: [{ value: 'calendar', label: '日历日' }, { value: 'ziwei', label: '随日柱进位' }] },
	// 晚子时缺省「跟随全局」(= 主页缺省);双盘是本命人工比对,扫描恒单方案,不列
	{ key: 'lateZi', label: '晚子时', dv: 'global', options: LATE_ZI_OPTIONS.filter((o)=>o.value !== 'dual') },
	{ key: 'leapMonth', label: '闰月归月', dv: 'mid_split', options: LEAP_MONTH_OPTIONS },
	{ key: 'tianmaBasis', label: '天马依据', dv: 'year', options: TIANMA_BASIS_OPTIONS },
	{ key: 'huoling', label: '火铃起宫', dv: 'sanhe', options: HUOLING_OPTIONS },
	{ key: 'kuiYue', label: '魁钺歌诀', dv: 'jia_wu_geng', options: KUIYUE_OPTIONS },
	{ key: 'kongwangStyle', label: '空亡星式', dv: 'double', options: KONGWANG_STYLE_OPTIONS },
	{ key: 'changshengStart', label: '长生十二神', dv: 'shui_tu', options: CHANGSHENG_START_OPTIONS },
	{ key: 'changshengDirection', label: '长生顺逆', dv: 'yinyang', options: CHANGSHENG_DIRECTION_OPTIONS },
	{ key: 'shangShi', label: '天伤天使', dv: 'fixed', options: SHANGSHI_OPTIONS },
	{ key: 'kongNaming', label: '空劫命名', dv: 'modern', options: KONG_NAMING_OPTIONS },
	{ key: 'starSet', label: '星集', dv: 'full', options: STAR_SET_OPTIONS },
	{ key: 'lifeMasterBy', label: '命主取法', dv: 'ming_branch', options: LIFE_MASTER_BY_OPTIONS },
];

// 紫微择日:工作台只调性别 / 时间算法;其余排盘口径取自内嵌紫微页(扫描读页面,与点开的盘同一口径;
// 见 zeriPageCalibre.ZIWEI_PAGE_SCAN_KEYS)。两份都从上表派生(标签与档名不各写一套)。
export const ZIWEI_ZERI_WORKBENCH_FIELDS = ZIWEI_ZERI_SCAN_FIELDS.filter((f)=>f.key === 'gender' || f.key === 'timeAlg');
export const ZIWEI_ZERI_PAGE_FIELDS = ZIWEI_ZERI_SCAN_FIELDS.filter((f)=>f.key !== 'gender' && f.key !== 'timeAlg');
// 扫描所用的紫微排盘口径里与缺省不同的几项(工作台只读显示与 AI 择日回包同读这一份):[{ key, label, value }]
export const ZERI_EXTRA_CALIBRE_FIELDS = [
	{ key: 'sanPan', label: '三盘', dv: 'tian', options: SANPAN_OPTIONS },
	{ key: 'sanPanLifeMaster', label: '三盘命主', dv: 'tian', options: SANPAN_LIFE_MASTER_OPTIONS },
	{ key: 'daxianSpan', label: '大限跨度', dv: 10, options: DAXIAN_SPAN_OPTIONS },
];
export function ziweiZeriCalibreItems(options){
	// 写的是扫描实际用的口径:扫描恒单方案,晚子时「双盘」按跟随全局扫(ziweiScanCalcArgs 同一条)
	const o = { ...(options || {}) };
	if(o.lateZi === 'dual'){ o.lateZi = 'global'; }
	// 安星农历平常由晚子时推得(跟随全局 → 日历日,其余 → 随日柱进位),不另列;跟推得的不一样(显式给的,或双盘改扫跟随全局后留下的)才列出来。
	// 没给 = 扫描的兼容缺省日历日(ZIWEI_ZERI_DEFAULT_COMPAT,即本字段 dv)
	const basisFromLateZi = lunarBasisFromLateZi(o.lateZi);
	return [...ZIWEI_ZERI_PAGE_FIELDS, ...ZERI_EXTRA_CALIBRE_FIELDS].map((f)=>{
		const v = o[f.key] !== undefined && o[f.key] !== null ? o[f.key] : f.dv;
		if(f.key === 'ziweiLunarBasis'){
			// 照《全书》恒按日历日安星(ZiweiCalc),显式给的安星农历不起作用,不列
			if(`${v}` === basisFromLateZi || o.lateZi === 'quanshu_hai'){ return null; }
			const hitBasis = (f.options || []).find((x)=>`${x.value}` === `${v}`);
			return { key: f.key, label: f.label, value: hitBasis ? hitBasis.label : `${v}` };
		}
		if(`${v}` === `${f.dv}`){ return null; }
		const list = f.key === 'lateZi' ? LATE_ZI_OPTIONS : (f.options || []);
		const hit = list.find((x)=>`${x.value}` === `${v}`);
		return { key: f.key, label: f.label, value: hit ? hit.label : `${v}` };
	}).filter(Boolean);
}
export function ziweiZeriCalibreText(options){
	const items = ziweiZeriCalibreItems(options);
	return items.length ? `紫微设置:${items.map((x)=>`${x.label}${x.value}`).join(' · ')}` : '紫微设置全缺省(正月初一换年 · 日历日安星 · 命宫支命主 · 生年支天马)';
}

// 把亮度源单例登记给 ziweiTables.decorateZiweiChartBrightness(报告 GT 预装饰读当前源)。
registerZwEngineOptionsForBrightness(ZWEngineOptions);
