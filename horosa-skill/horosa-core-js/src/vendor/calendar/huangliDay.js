// huangliDay.js — 老黄历日课聚合器（纯前端 · 零后端往返 · 零新增外部依赖）。
//
// 内部复用优先（决策5）：
//   · 建除十二神 / 黄黑道十二神 / 二十八宿值日 → fengshui/zeri.dayCourse（与 lunar 交叉校验）。
//   · 年家凶煞（太岁/岁破/三煞/五黄/十二岁君神）→ fengshui/zeri.yearGods。
//   · 纯通书日课（宜忌/彭祖/胎神/冲煞/吉神凶煞/五方位/时辰宜忌/物候/六曜/数九三伏/日禄/九星）
//     → 既有依赖 lunar-javascript（已被 baziLunarLocal/河洛/一掌经 import；非新增 GitHub 库）。
//
// 入参 (y,m,d,hour?) 皆公历；返回规范化 day 对象，供老黄历卡片 / 吉日榜 / 日子馆 / AI 快照复用。
import { Solar, NineStar } from 'lunar-javascript';
import { lunarYearSafe } from '../utils/lunarText.js';
import { dayCourse, yearGods, liChunYearOf } from '../fengshui/zeri.js';
import { dayCenter } from '../fengshui/zibai.js';
import { flagEnabled } from '../utils/perfFlags.js';
import { fixXiuAnimal } from './tongshuData.js';

// lunar 各 get*() 有的返回单值、有的返回数组、偶有空串 —— 统一成干净数组。
function asArr(v) {
	if (Array.isArray(v)) { return v.filter((x)=> x != null && x !== ''); }
	if (v == null || v === '') { return []; }
	return [v];
}
function safe(fn, fallback = null) {
	try { const v = fn(); return v == null ? fallback : v; } catch (e) { return fallback; }
}

// 九星值日：形状沿用 lunar NineStar 对象（getNumber/getColor/getWuXing/getPosition）。
function normalizeNineStar(ns) {
	if (!ns) { return null; }
	const number = safe(()=> ns.getNumber(), '');
	const color = safe(()=> ns.getColor(), '');
	const wuxing = safe(()=> ns.getWuXing(), '');
	const position = safe(()=> ns.getPosition(), '');
	return { number, color, wuxing, position, name: `${number}${color}${wuxing}`.trim() };
}

// 九星值日口径 = 本软件日紫白（风水紫白飞星 / 东亚诸术同一函数 zibai.dayCenter）：离冬至 / 夏至最近的甲子换遁，
// 阳遁一白·七赤·四绿顺行、阴遁九紫·三碧·六白逆行，遇闰在甲午换遁。lunar 的 getDayNineStar 在闰期那 30 日
// （如 2008-12-20 ~ 2009-01-18、2020-06-20 ~ 07-19、2031-12-20 ~ 2032-01-18）与此不同，曾令黄历与风水同日两说。
// 只借 lunar 的 NineStar 取数 / 色 / 五行 / 方位的字（与旧版逐字同形，卡片、快照、择日条件的值域都不变）。
export function dayNineStarOf(y, m, d) {
	const dc = safe(()=> dayCenter(y, m, d), null);
	if (!dc || !Number.isFinite(dc.center)) { return null; }
	return normalizeNineStar(safe(()=> NineStar.fromIndex(dc.center - 1), null));
}

// 时辰宜忌：getTimes() 返回 13 段（早/晚子时分列），每段自带干支/黄黑道值神/宜忌/冲煞。
function normalizeTimes(lunar) {
	const times = safe(()=> lunar.getTimes(), []) || [];
	return times.map((t)=>({
		ganzhi: safe(()=> t.getGanZhi(), ''),
		range: `${safe(()=> t.getMinHm(), '')}-${safe(()=> t.getMaxHm(), '')}`,
		tianshen: safe(()=> t.getTianShen(), ''),          // 时家黄黑道值神
		luck: safe(()=> t.getTianShenLuck(), ''),          // 吉 / 凶
		yi: asArr(safe(()=> t.getYi(), [])),
		ji: asArr(safe(()=> t.getJi(), [])),
		chong: safe(()=> t.getChong(), ''),
		sha: safe(()=> t.getSha(), ''),
	}));
}

// 全局 memo（buildHuangliDay 为纯函数·同日恒同结果）：网格逐格/吉日榜全年扫描/日子馆逐候选
// 常对同一日反复调用，每次 2 次 getLunar（重）。memo 令跨模块复用，显著降本；返回值只读不改。
const _dayMemo = new Map();
// 清过几次:「某一年已经逐日算过」只在这个数没变时才算数(见 yearAuspicious.isYearScanReady)
let _dayMemoClears = 0;
export function huangliDayMemoClears() { return _dayMemoClears; }

// 聚合一日全通书日课。hour 影响时辰高亮聚焦（默认午时 12 时，日级字段与 hour 无关）。
export function buildHuangliDay(y, m, d, hour = 12) {
	const key = `${y}-${m}-${d}-${hour}`;
	const cached = _dayMemo.get(key);
	if (cached) { return cached; }
	const result = computeHuangliDay(y, m, d, hour);
	if (_dayMemo.size > 6000) { _dayMemo.clear(); _dayMemoClears += 1; }   // 防无限增长（跨多年扫描）
	_dayMemo.set(key, result);
	return result;
}

function computeHuangliDay(y, m, d, hour = 12) {
	const h = Number.isFinite(hour) ? hour : 12;
	const solar = Solar.fromYmdHms(y, m, d, h, 0, 0);
	const lunar = solar.getLunar();
	// 九星值日与时辰宜忌懒算:两项占逐日成本约九成,而全年扫描(吉日榜 / 日子馆 / 年度榜)逐日评分都不读它们。
	// 首次读取才算并记住;懒算只捕获 (y, m, d, h),用到时当场重建同一时刻的 lunar(约 0.1 ms),
	// 不让日 memo 里的每条记录长期挂着整份 Lunar 对象。getter 写在对象字面量原位置 → 键序、JSON、展开、快照逐字节不变。
	// 开关 horosa.perf.huangliLazyDetail=0 → 当场用本日 lunar 算(旧口径)。
	const lazyDetail = flagEnabled('horosa.perf.huangliLazyDetail');
	let detailLunar = lazyDetail ? null : lunar;
	const lunarForDetail = () => detailLunar || (detailLunar = Solar.fromYmdHms(y, m, d, h, 0, 0).getLunar());
	let nineStarVal = null; let nineStarDone = false;
	let timesVal = null; let timesDone = false;
	const readNineStar = () => {
		if (!nineStarDone) { nineStarVal = dayNineStarOf(y, m, d); nineStarDone = true; }
		return nineStarVal;
	};
	const readTimes = () => {
		if (!timesDone) { timesVal = normalizeTimes(lunarForDetail()); timesDone = true; }
		return timesVal;
	};
	if (!lazyDetail) { readNineStar(); readTimes(); }
	const course = dayCourse(y, m, d);   // 内部：建除/黄黑道/28宿
	const yg = safe(()=> yearGods(liChunYearOf(y, lunar)), null);   // 内部：年神方位(立春换年,与本卡年柱 getYearInGanZhiByLiChun 同一年)

	const shujiu = safe(()=> lunar.getShuJiu(), null);
	const fu = safe(()=> lunar.getFu(), null);

	// 值宿吉凶 = 择日「正统古法」三档表(fengshuiData XIU_28,经 dayCourse 取出;与风水日课同一张表),
	// 卡片着色 / 吉日榜加减分 / AI 快照三处都读这一个值。另一通行的两分法(lunar getXiuLuck,只分吉凶)
	// 与它有一处相反(奎)、九处轻重不同,单列 luckTwoGrade:AI 快照附注 + 黄历择日「值宿」条件的两分法档,不参与着色与评分。
	const xiuJx = course.xiu.jx || 'neutral';                 // good / bad / neutral
	const xiuLuck = xiuJx === 'good' ? '吉' : (xiuJx === 'bad' ? '凶' : '平');
	const xiuLuckTwoGrade = safe(()=> lunar.getXiuLuck(), '');   // 两分法:吉 / 凶
	// 当日恰逢节气时取精确交节时刻（时分秒）：老黄历卡纯前端此前只取节气名、缺时刻（农历 tab 走后端已有）。
	// 名与时刻取自同一个对象:按名字去查节气表,「冬至」查到的是上一年的那个(本年的在表里另有键名)。
	const jieqiNow = safe(()=> lunar.getCurrentJieQi(), null);
	const jieqiName = jieqiNow ? jieqiNow.getName() : '';
	const jieqiTime = jieqiNow ? jieqiNow.getSolar().toYmdHms() : '';

	return {
		input: { y, m, d, hour },
		solar: {
			ymd: solar.toYmd(),
			week: safe(()=> solar.getWeekInChinese(), ''),
			festivals: asArr(safe(()=> solar.getFestivals(), [])),
		},
		lunar: {
			text: lunarYearSafe(lunar.toString()),                   // 二〇二四年五月初五(公元前:前二〇二六年…)
			monthCn: safe(()=> lunar.getMonthInChinese(), ''),
			dayCn: safe(()=> lunar.getDayInChinese(), ''),
			yearGZ: safe(()=> lunar.getYearInGanZhiByLiChun(), safe(()=> lunar.getYearInGanZhi(), '')),
			monthGZ: safe(()=> lunar.getMonthInGanZhi(), ''),
			dayGZ: safe(()=> lunar.getDayInGanZhi(), ''),
			shengxiao: safe(()=> lunar.getYearShengXiaoByLiChun(), safe(()=> lunar.getYearShengXiao(), '')),
			jieqi: jieqiName,                                        // 当日恰逢节气名（否则空）
			jieqiTime,                                               // 精确交节时刻 YYYY-MM-DD HH:mm:ss（无节气则空）
		},
		// —— 用事宜忌（纯通书，lunar 全列表）——
		yi: asArr(safe(()=> lunar.getDayYi(), [])),
		ji: asArr(safe(()=> lunar.getDayJi(), [])),
		// —— 建除 / 黄黑道值神 / 值宿（内部 zeri，与 lunar 交叉见 crossCheck）——
		jianchu: course.jianChu,                                    // { name, jx }
		huanghei: course.huangHei,                                  // { shen, dao, jx }（内部值神）
		tianshen: {                                                 // lunar 黄黑道（另一口径，供交叉/时辰对齐）
			name: safe(()=> lunar.getDayTianShen(), ''),
			type: safe(()=> lunar.getDayTianShenType(), ''),        // 黄道 / 黑道
			luck: safe(()=> lunar.getDayTianShenLuck(), ''),        // 吉 / 凶
		},
		xiu: {
			name: course.xiu.name,
			xiang: course.xiu.xiang,                                // 四象（东青龙…）
			zheng: safe(()=> lunar.getZheng(), ''),                 // 七政（日月火水木金土）
			animal: safe(()=> fixXiuAnimal(lunar.getAnimal()), ''), // 禽兽(历法库胃 / 壁两宿误字换通行字,见 tongshuData)
			luck: xiuLuck,                                          // 吉 / 平 / 凶（正统古法三档）
			jx: xiuJx,                                              // good/bad/neutral，同上一个值
			luckTwoGrade: xiuLuckTwoGrade,                          // 两分法(吉 / 凶):快照附注 + 择日条件两分法档
		},
		// —— 彭祖百忌 ——
		pengzu: { gan: safe(()=> lunar.getPengZuGan(), ''), zhi: safe(()=> lunar.getPengZuZhi(), '') },
		// —— 每日吉神宜趋 / 凶煞宜忌 ——
		jishen: asArr(safe(()=> lunar.getDayJiShen(), [])),
		xiongsha: asArr(safe(()=> lunar.getDayXiongSha(), [])),
		// —— 冲煞 ——
		chong: {
			desc: safe(()=> lunar.getDayChongDesc(), ''),           // (己亥)猪
			shengxiao: safe(()=> lunar.getDayChongShengXiao(), ''), // 猪
			sha: safe(()=> lunar.getDaySha(), ''),                  // 煞方
		},
		// —— 胎神占方 ——
		tai: safe(()=> lunar.getDayPositionTai(), ''),
		// —— 吉神方位（喜/福/财/阳贵/阴贵）——
		positions: {
			xi: safe(()=> lunar.getDayPositionXiDesc(), ''),
			fu: safe(()=> lunar.getDayPositionFuDesc(), ''),
			cai: safe(()=> lunar.getDayPositionCaiDesc(), ''),
			yangGui: safe(()=> lunar.getDayPositionYangGuiDesc(), ''),
			yinGui: safe(()=> lunar.getDayPositionYinGuiDesc(), ''),
		},
		// —— 纳音 / 日禄 / 九星 ——
		nayin: safe(()=> lunar.getDayNaYin(), ''),
		lu: safe(()=> lunar.getDayLu(), ''),
		get nineStar() { return readNineStar(); },
		// —— 物候 / 六曜 / 月相 / 数九 / 三伏 ——
		hou: safe(()=> lunar.getHou(), ''),
		liuyao: safe(()=> lunar.getLiuYao(), ''),
		yuexiang: safe(()=> lunar.getYueXiang(), ''),
		shujiu: shujiu ? safe(()=> shujiu.toString(), null) : null,
		fu: fu ? safe(()=> fu.toString(), null) : null,
		// —— 时辰吉凶（12/13 时辰宜忌）——
		get times() { return readTimes(); },
		// —— 年神方位（内部 zeri）——
		yearGods: yg,
	};
}

// 建除 / 28 宿 两口径交叉校验（zeri 内部算法 vs lunar）——golden 用，保两源一致。
export function crossCheckDay(y, m, d) {
	const solar = Solar.fromYmd(y, m, d);
	const lunar = solar.getLunar();
	const course = dayCourse(y, m, d);
	return {
		date: `${y}-${m}-${d}`,
		jianchu: { zeri: course.jianChu.name, lunar: safe(()=> lunar.getZhiXing(), '') },
		xiu: { zeri: course.xiu.name, lunar: safe(()=> lunar.getXiu(), '') },
	};
}

export default buildHuangliDay;
