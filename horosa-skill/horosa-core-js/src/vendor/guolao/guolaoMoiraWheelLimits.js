// 七政四余「命度 → 百六大限」算法闭包 —— 自上游 components/guolao/GuoLaoMoiraWheel.js **逐字**抽出
// （bespoke，derived_from + derived_sha256 看守：上游 GuoLaoMoiraWheel.js 一动即红，复核本文件后 --restamp）。
// 上游该文件是 2485 行的 SVG 轮盘 React 组件，纯算法（buildGuolaoLimitTable / birthYearBasis / currentLimitIndex /
// lifeDegree 及其依赖）与 JSX 同居，整份 vendor 不可行。消费方：guolaoInfoFacts.js（[三主与化曜]/[限法实算] 事实层）
// 与 guolaoSnapshotSections.js（[大限] 段）—— 与上游 GuoLaoMoiraPanel / GuoLaoChartMain 的 import 同源。
// 下方 GUOLAO_LIFE_MODE_* / GUOLAO_DIZHI / normalizeGuolaoLifeMode 逐字取自上游 GuoLaoChartStyle.js；
// getStoredGuolaoLifeMode 是 headless 缺省（上游读 localStorage 偏好，缺省 = 占星上升 asc）。
// v3.11 wave3b 另抽（GuoLaoMoiraWheel.js:291-306 / 1313-1339 逐字）：cleanText / formatGodName / godsFromRuleHits /
// longLifeCharFor —— [神煞] 段 buildRulesGodsSection（GuoLaoChartMain.js:1759-1776）以 moira* 别名 import 这两个函数。
// v3.13.0：birthYearBasis / localTermWallMs / solarTermBoundaryMs 逐字跟进上游「民用历墙钟轴」（utils/civilCalendar
// civilWallMs / civilPartsFromJd / julday：1582-10-15 以前儒略历、公元前历史纪年；1582 以后与旧 Date.UTC 逐位相同），
// 并逐字新增第四来源 birthJdFromFields（盘缺 jd 时按出生字段 DateTime 补算；headless fields 非 DateTime → null，同上游）。
// formatGodName 另以 moiraFormatGodName 导出：上游 main/snapshot.js / main/format.js / GuoLaoMoiraPanel.js 即这样 import
// （guolaoMoira.js 随之删去 GuoLaoChartMain 旧私有副本）。
// v3.13.1：逐字另抽 PLANET_DEFS / MOIRA_ASPECTS / MOIRA_DEFAULT_ASPECTS / moiraHiddenIds / moiraObjSpeed /
// computeMoiraAspectPairs（七政相位单源：盘面连线 · 右栏相位页 · AI 快照 [相位] 同源；入相/离相按与位置同口径的日速判）。
import * as AstroConst from '../../constants/AstroConst.js';
import { childYearsSpan, longLifeMapForYear } from './guolaoMoiraTables.js';
import { buildLocalJieqiYearSeed } from '../utils/localNongliAdapter.js';
import { civilPartsFromJd, civilWallMs, julday as gregJulday } from '../utils/civilCalendar.js';

export const GUOLAO_LIFE_MODE_ASC = 'asc';
export const GUOLAO_LIFE_MODE_YUMAO = 'yumao';       // 日出安命(实际日出)
export const GUOLAO_LIFE_MODE_COTRANS = 'cotrans';
export const GUOLAO_LIFE_MODE_GUMAO = 'gumao';       // 遇卯安命(古法时加太阳顺数至卯)
export const GUOLAO_DIZHI = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
export function normalizeGuolaoLifeMode(val){
	if(val === GUOLAO_LIFE_MODE_YUMAO){
		return GUOLAO_LIFE_MODE_YUMAO;
	}
	if(val === GUOLAO_LIFE_MODE_COTRANS){
		return GUOLAO_LIFE_MODE_COTRANS;
	}
	if(val === GUOLAO_LIFE_MODE_GUMAO){
		return GUOLAO_LIFE_MODE_GUMAO;
	}
	// R2 自定命宫:命度法值=地支(子~亥)即手动命宫,后端按地支当 custom 算。
	if(GUOLAO_DIZHI.indexOf(val) >= 0){
		return val;
	}
	return GUOLAO_LIFE_MODE_ASC;
}
// headless：无 localStorage 偏好 → 上游缺省（GuoLaoChartStyle.getStoredGuolaoLifeMode 读不到键时同此）。
const getStoredGuolaoLifeMode = ()=>GUOLAO_LIFE_MODE_ASC;

const LIMIT_SEQ = [11.0, 10.0, 11.0, 15.0, 8.0, 7.0, 11.0, 4.5, 4.5, 4.5, 5.0, 5.0];

const HOUSE_BRANCH = ['命宫', '财帛', '兄弟', '田宅', '男女', '奴仆', '夫妻', '疾厄', '迁移', '官禄', '福德', '相貌'];

function norm(deg){
	let val = Number(deg);
	if(!Number.isFinite(val)){
		return 0;
	}
	val %= 360;
	if(val < 0){
		val += 360;
	}
	return val;
}

function objectRa(obj, preferLon = false){
	const num = Number(obj && (preferLon && obj.lon !== undefined ? obj.lon : (obj.ra !== undefined ? obj.ra : obj.lon)));
	return Number.isFinite(num) ? num : null;
}

function isZhengSiderealChart(chart){
	const params = chart && chart.params ? chart.params : {};
	return Number(params.doubingSu28) === 4 || Number(params.guolaoZhengSidereal) === 1;
}

// 黄仪/赤仪显示口径(单一真值源=chart.displayCoord,python 按宿度制 byLon/byRA 分派宣告):
// 黄仪(回归今宿/开禧/恒星制/授时历古法)→全黄经显示;赤仪(荀爽/斗柄/赤道恒星/赤道回归)→全赤经。
// 旧 chart 无该字段时回退旧判据(仅恒星制郑式=黄经),平滑兼容。
function isEclipticDisplayChart(chart){
	const coord = chart && chart.displayCoord;
	if(coord === 'ecliptic'){ return true; }
	if(coord === 'equatorial'){ return false; }
	return isZhengSiderealChart(chart);
}

function findObject(chart, id){
	const objects = chart && chart.objects ? chart.objects : [];
	return objects.find((obj)=>obj.id === id);
}

function lifeModeFromFields(fields){
	if(fields && fields.guolaoLifeMode && fields.guolaoLifeMode.value !== undefined && fields.guolaoLifeMode.value !== null){
		return normalizeGuolaoLifeMode(fields.guolaoLifeMode.value);
	}
	return getStoredGuolaoLifeMode();
}

function lifeDegree(chart, fields, forceLon){
	const life = findObject(chart, AstroConst.LIFEMASTERDEG74);
	const asc = findObject(chart, AstroConst.ASC);
	const sun = findObject(chart, AstroConst.SUN);
	const lifeMode = lifeModeFromFields(fields);
	// R: 除「占星上升」外(asc 直接用上升点),日出/赤黄/古法遇卯/自定命宫(地支)均以 BaZi 算出的 LifeMasterDeg74 为命度起宫。
	const useLifeMaster = lifeMode !== GUOLAO_LIFE_MODE_ASC;
	// forceLon=true:恒取黄经命度(供 12 宫/地支/小限飞限用,宫位系黄道划分,不随宿度制显示坐标变)。
	const preferLon = forceLon === true ? true : isEclipticDisplayChart(chart);
	const primary = useLifeMaster ? objectRa(life, preferLon) : objectRa(asc, preferLon);
	const secondary = useLifeMaster ? objectRa(asc, preferLon) : objectRa(life, preferLon);
	const val = primary !== null ? primary : (secondary !== null ? secondary : objectRa(sun, preferLon));
	return val === null ? 0 : val;
}

// 限度逐宫年数:首宫=童限(不四舍,base 由定童限 9/10),其余=limit_seq[1..11](照 Moira addChildYearToBirthDate / limit_seq[i])。
function limitSegments(life, childBase){
	return [childYearsSpan(life, childBase)].concat(LIMIT_SEQ.slice(1));
}

// 年界基准全量:{ frac 出生在年界内已历年分数, yearShift 岁次年号相对公历出生年的偏移 }。
// 立春界:立春前生人岁次属上一年(yearShift=-1);冬至界(天正建子):冬至后生人岁次属下一年(+1);公历元旦恒 0。
// 此前立春/冬至两档要 chart.nongli.jieqi 的 lichun/dongzhi 字段,后端恒 null → 静默回退元旦(死档);
// 现由本地节气表(lunar-javascript,AD1–9999)精算年界时刻,缺表仍回退元旦。
function birthYearBasis(chart, fields, mode){
	let Y; let Mo; let D; let h = 0; let mi = 0; let s = 0;
	const pd = chart && chart.params && chart.params.date;
	const pt = chart && chart.params && chart.params.time;
	if(pd){ const m = `${pd}`.match(/(-?\d+)\D+(\d+)\D+(\d+)/); if(m){ Y = +m[1]; Mo = +m[2]; D = +m[3]; } }
	if(pt){ const m = `${pt}`.match(/(\d+):(\d+)(?::(\d+))?/); if(m){ h = +m[1]; mi = +m[2]; s = +(m[3] || 0); } }
	if(!Number.isFinite(Y) && fields && fields.date && fields.date.value && typeof fields.date.value.year === 'function'){
		// moment 的年月日是外推格里历 + 天文年:落到儒略日上再按民用历拆(1582 以后恒等)
		const dv = fields.date.value;
		const tv = fields.time && fields.time.value;
		const th = tv && typeof tv.hour === 'function' ? [tv.hour(), tv.minute(), tv.second()] : [0, 0, 0];
		const p = civilPartsFromJd(gregJulday(dv.year(), dv.month() + 1, dv.date(), th[0] + th[1] / 60 + th[2] / 3600, true));
		Y = p.year; Mo = p.month; D = p.day; h = p.hour; mi = p.minute; s = p.second;
	}
	// 🔴 第三来源(最可靠·后端排盘产出):chart.date = {jd, date:{jdn}, time:{value}, utcoffset:{value}}。
	// wheel 收到的 chart 常无 params(root.params 缺→graft 落空)、fields.date.value 也非 moment,
	// 前两路都取不到出生日 → birthFrac 静默算成 0 → 百六大限整体差 1 岁(寅卯宫界/环最大岁数)。
	// jd 为 UT 儒略日,+utcoffset 得当地民用时刻,按民用历(1582-10-15 以前儒略历、历史纪年)拆成年月日时分秒,
	// 与第一来源的日期串同一口径(照 Moira work_cal:Java GregorianCalendar 在 1582 以前本就按儒略历)。
	// 第四来源:盘里缺 jd(无头重算拿到的盘不带出生时刻)时,按出生字段(日期 / 时间 / 时区 / 公元前后)补算 ——
	// 与起盘请求同取 date.value / time.value / zone / ad(fieldsToParams 同源),儒略日走 DateTime.calcJdn
	// (1582-10-15 起格里历、此前儒略历,与后端民用历法口径同),再按下面同一条 jd → 民用历字段的换法,
	// 所以带 jd 与缺 jd 的同一张盘结果逐字相同(此前缺 jd → 岁份恒 0,三种年界算成一样)。
	let jdSrc = null;
	if(!Number.isFinite(Y) && chart && chart.date && Number.isFinite(Number(chart.date.jd))){
		jdSrc = {
			jd: Number(chart.date.jd),
			off: chart.date.utcoffset && Number.isFinite(Number(chart.date.utcoffset.value)) ? Number(chart.date.utcoffset.value) : 0,
		};
	}
	if(!Number.isFinite(Y) && !jdSrc){ jdSrc = birthJdFromFields(fields); }
	if(!Number.isFinite(Y) && jdSrc){
		const jd = jdSrc.jd;
		const off = jdSrc.off;
		const localJd = jd + off / 24;
		if(Number.isFinite(localJd)){
			const p = civilPartsFromJd(localJd);
			Y = p.year; Mo = p.month; D = p.day; h = p.hour; mi = p.minute; s = p.second;
		}
	}
	if(!Number.isFinite(Y) || !Number.isFinite(Mo) || !Number.isFinite(D)){ return { frac: 0, yearShift: 0 }; }
	const MS_YEAR = 365.25 * 24 * 60 * 60 * 1000;
	// 出生与年界都落在同一条民用历墙钟轴上(civilWallMs:1582 以后 = Date.UTC,此前儒略历,年份按历史纪年)。
	const birthMs = civilWallMs(Y, Mo, D, h, mi, s);
	// 年界起点(默认民用历元旦;立春/冬至由 solarTermBoundaryMs 提供,缺则元旦)。
	let boundaryMs = civilWallMs(Y, 1, 1, 0, 0, 0);
	let yearShift = 0;
	if(mode === 'lichun' || mode === 'dongzhi'){
		const b = solarTermBoundaryMs(chart, Y, birthMs, mode, chartZoneHours(chart, fields));
		if(Number.isFinite(b.ms)){ boundaryMs = b.ms; yearShift = b.yearShift; }
	}
	let frac = (birthMs - boundaryMs) / MS_YEAR;
	if(!Number.isFinite(frac)){ return { frac: 0, yearShift: 0 }; }
	// 归一到 [0,1)(立春/冬至基准时出生可能落在年界前)。
	frac = ((frac % 1) + 1) % 1;
	return { frac, yearShift };
}

// 出生字段 → { jd 世界时儒略日, off 时区小时 };字段不是 DateTime(或缺)时返回 null。
function birthJdFromFields(fields){
	const dv = fields && fields.date && fields.date.value;
	if(!dv || typeof dv.calcJdn !== 'function' || typeof dv.clone !== 'function'){ return null; }
	const t = dv.clone();
	const tv = fields.time && fields.time.value;
	if(tv && Number.isFinite(Number(tv.hour))){
		t.hour = Number(tv.hour); t.minute = Number(tv.minute) || 0; t.second = Number(tv.second) || 0;
	}
	if(fields.zone && typeof fields.zone.value === 'string' && fields.zone.value){ t.zone = fields.zone.value; }
	if(fields.ad && (fields.ad.value === 1 || fields.ad.value === -1)){ t.ad = fields.ad.value; }
	if(![t.year, t.month, t.date].every((v)=>Number.isFinite(Number(v)))){ return null; }
	const jd = t.calcJdn();
	const off = t.getZoneJdn() * 24;
	return Number.isFinite(jd) && Number.isFinite(off) ? { jd, off } : null;
}

// 盘时区(小时):params.zone '+08:00' → fields.zone/date.zone → chart.date.utcoffset;缺则 +8(本地节气表基准,零换算)。
function chartZoneHours(chart, fields){
	const parseZone = (z)=>{
		if(z == null || z === ''){ return NaN; }
		if(typeof z === 'number'){ return z; }
		const m = `${z}`.match(/^([+-])?(\d{1,2})(?::?(\d{2}))?$/);
		if(!m){ return NaN; }
		const v = Number(m[2]) + (m[3] ? Number(m[3]) / 60 : 0);
		return m[1] === '-' ? -v : v;
	};
	const cands = [
		chart && chart.params && chart.params.zone,
		fields && fields.zone && fields.zone.value,
		fields && fields.date && fields.date.value && fields.date.value.zone,
		chart && chart.date && chart.date.utcoffset && chart.date.utcoffset.value,
	];
	for(let i = 0; i < cands.length; i++){
		const v = parseZone(cands[i]);
		if(Number.isFinite(v)){ return v; }
	}
	return 8;
}

// 本地节气表取某公历年的立春/冬至时刻(表值为 +08:00 墙钟)→ 换到盘时区墙钟毫秒(与 birthMs 同域,UTC 读取)。
function localTermWallMs(year, term, zoneHours){
	// 本地表按「农历年」建表:键「冬至」= 该年之前一个冬至(Y−1 年 12 月),故取公历 Y 年 12 月冬至须查 Y+1 年表(实证 2005–2007 三年)。
	const seedYear = term === '冬至' ? year + 1 : year;
	let seed = null;
	try{ seed = buildLocalJieqiYearSeed(seedYear, null); }catch(e){ seed = null; }
	const t = seed && seed[term] && seed[term].time ? `${seed[term].time}` : '';
	const m = t.match(/(-?\d+)-(\d+)-(\d+)\D+(\d+):(\d+)(?::(\d+))?/);
	if(!m){ return NaN; }
	// 节气表的时刻串是民用历标签(1582 以前儒略历),按民用历墙钟轴读(与 birthMs 同轴)
	const cstMs = civilWallMs(+m[1], +m[2], +m[3], +m[4], +m[5], +(m[6] || 0));
	return cstMs + (zoneHours - 8) * 3600000;
}

// 立春/冬至 年界(增强项):chart.nongli 若给出 lichun/dongzhi 时刻优先;否则本地节气表精算;皆缺返回 NaN 让调用方回退公历元旦。
// 返回 { ms 年界墙钟毫秒, yearShift 岁次年号偏移 }:立春界取「≤出生」的最近一次立春(立春前生人=上一年立春,yearShift −1);
// 冬至界取「≤出生」的最近一次冬至(冬至后生人年界=本年冬至,天正岁次属下一年 +1;冬至前生人=上一年冬至,岁次=本年 0)。
function solarTermBoundaryMs(chart, year, birthMs, mode, zoneHours){
	const key = mode === 'dongzhi' ? 'dongzhi' : 'lichun';
	const term = mode === 'dongzhi' ? '冬至' : '立春';
	const jq = chart && chart.nongli && (chart.nongli.jieqi || chart.nongli.solarTerms);
	const parse = (v)=>{
		if(v == null){ return NaN; }
		if(typeof v === 'number'){ return v; }
		const m = `${v}`.match(/(-?\d+)\D+(\d+)\D+(\d+)(?:\D+(\d+)\D+(\d+))?/);
		return m ? civilWallMs(+m[1], +m[2], +m[3], +(m[4] || 0), +(m[5] || 0), 0) : NaN;
	};
	const zh = Number.isFinite(zoneHours) ? zoneHours : 8;
	// 本年该节气时刻:chart 显式字段优先,否则本地节气表。
	let cur = (jq && typeof jq === 'object') ? parse(jq[key]) : NaN;
	if(!Number.isFinite(cur)){ cur = localTermWallMs(year, term, zh); }
	if(!Number.isFinite(cur)){ return { ms: NaN, yearShift: 0 }; }
	if(cur <= birthMs){
		// 出生在本年节气之后:年界=本年节气。冬至界天正岁次属下一年。
		return { ms: cur, yearShift: mode === 'dongzhi' ? 1 : 0 };
	}
	// 出生在本年节气之前:年界=上一年节气(本地表精算;缺表回退 −365.25 日近似)。
	let prev = localTermWallMs(year - 1, term, zh);
	if(!Number.isFinite(prev)){ prev = cur - 365.25 * 24 * 60 * 60 * 1000; }
	return { ms: prev, yearShift: mode === 'lichun' ? -1 : 0 };
}

// 大限表（古度限度法，与年龄环同一套 limitSegments → 二者必然一致）：
// 自命宫起逐宫一段，每段年数取 limitSegments(life)，首段=命度入宫度推算。
// [Q-188/T-125] birthFrac(年界内已历年分数,照 Moira val=age−1−birthFrac)可选:与岁数带同口径;缺省 0 = 旧表逐字不变。
// birthYear 由调用方按年界基准传入岁次年号(公历年 + yearShift)。
function buildGuolaoLimitTable(life, birthYear, childBase, birthFrac){
	const segs = limitSegments(life, childBase);
	const rows = [];
	let age = 1 + (Number.isFinite(Number(birthFrac)) ? Number(birthFrac) : 0);
	for(let k = 0; k < 12; k++){
		const span = Math.max(0.5, segs[k] || 0);
		const fromAge = Math.round(age);
		const toAge = Math.round(age + span) - 1;
		rows.push({
			index: k + 1,
			palace: HOUSE_BRANCH[(12 - k) % 12],
			years: Math.round(span * 10) / 10,
			fromAge,
			toAge,
			fromYear: birthYear + fromAge - 1,
			toYear: birthYear + toAge - 1,
		});
		age += span;
	}
	return rows;
}

function currentLimitIndex(rows, age){
	if(!Array.isArray(rows) || !Number.isFinite(age)){
		return -1;
	}
	for(let i = 0; i < rows.length; i++){
		if(age >= rows[i].fromAge && age <= rows[i].toAge){
			return i;
		}
	}
	return -1;
}

// ── GuoLaoMoiraWheel.js:291-306（逐字）──
function cleanText(text){
	return `${text || ''}`.replace(/\s+/g, '');
}

function formatGodName(name){
	let val = cleanText(name);
	if(!val){
		return '';
	}
	val = val.split(/[\/／]/)[0];
	const aliases = {
		天乙贵人: '天贵',
		玉堂贵人: '玉贵',
	};
	return aliases[val] || val;
}

// ── GuoLaoMoiraWheel.js:1311-1339（逐字）──
// 神煞数据源=rules 引擎(godHits/transitGodHits,Moira prop 规则本尊,与筛选清单一一对应);
// 返回 null 表示 rules 未到(调用方回退历法 ziGods,渐进不空盘)。
function godsFromRuleHits(rules, zi, kind){
	const hits = rules ? (kind === 'transit' ? rules.transitGodHits : rules.godHits) : null;
	if(!hits || !hits.length){
		return null;
	}
	const one = hits.find((h)=>h && h.zi === zi) || {};
	const raw = [].concat(one.gods || [], one.goodGods || [], one.neutralGods || [], one.badGods || [], one.taisuiGods || []);
	const seen = new Set();
	const names = [];
	raw.forEach((item)=>{
		const val = formatGodName(item);
		if(val && !seen.has(val)){
			seen.add(val);
			names.push(val);
		}
	});
	return names;
}

// 十二长生字(照 Moira getStarSigns:本命/流年各按自家年柱纳音起)。
function longLifeCharFor(rules, zi, kind){
	const ys = (rules && rules.yearStars) || {};
	const ctx = kind === 'transit' ? ys.transit : ys.birth;
	const map = longLifeMapForYear(ctx && ctx.yearPole);
	return map ? (map[zi] || '') : '';
}


// ── GuoLaoMoiraWheel.js:124-144 PLANET_DEFS / :167-240 MOIRA_ASPECTS · computeMoiraAspectPairs（v3.13.1，逐字）──
// 七政相位单源：上游盘面连线、右栏「相位」页（main/aspectsNodeMode.js buildGuolaoAspectRows）与 AI 快照 [相位]
// （main/snapshot.js buildGuolaoAspectSection）同取此函数；guolaoMoira.js 的 [相位] 段由此 import。
const PLANET_DEFS = [
	{id: AstroConst.SUN, label: '日'},
	{id: AstroConst.MOON, label: '月'},
	{id: AstroConst.VENUS, label: '金'},
	{id: AstroConst.JUPITER, label: '木'},
	{id: AstroConst.MERCURY, label: '水'},
	{id: AstroConst.MARS, label: '火'},
	{id: AstroConst.SATURN, label: '土'},
	{id: AstroConst.SOUTH_NODE, label: '计'},
	{id: AstroConst.NORTH_NODE, label: '罗'},
	{id: AstroConst.PURPLE_CLOUDS, label: '炁'},
	{id: AstroConst.DARKMOON, label: '孛'},
	// 天海冥(天王/海王/冥王):后端 chart.objects 本就返回,加入可显示星曜(星曜选择器可开关、进星曜带/表/相位/AI);
	// 七政四余传统无此三星,但用户钦定加入;色按顺逆留+庙旺派生(planetColor),无需专属色。
	{id: AstroConst.URANUS, label: '天'},
	{id: AstroConst.NEPTUNE, label: '海'},
	{id: AstroConst.PLUTO, label: '冥'},
	// 升(Asc)/顶(MC):本命与流年行星带均画,进星曜选择器可开关,并与 Moira 同款参与相位。
	{id: AstroConst.ASC, label: '升'},
	{id: AstroConst.MC, label: '顶'},
];

// 相位（會衝刑合半合半刑四合）：度 / 容许度 / 色 / 线型，照 Moira aspects 表
const MOIRA_ASPECTS = [
	{key: '會', angle: 0, orb: 12, color: '#00b35a', dash: '5 3'},
	{key: '衝', angle: 180, orb: 6, color: '#8a4bff', dash: '8 3 2 3'},
	{key: '刑', angle: 90, orb: 3, color: '#e07a18', dash: ''},
	{key: '合', angle: 120, orb: 4, color: '#d23b3b', dash: '10 4'},
	{key: '半合', angle: 60, orb: 2, color: '#c79a1e', dash: '2 3'},
	{key: '半刑', angle: 45, alt: 135, orb: 1.5, color: '#c64fb8', dash: '2 3'},
	{key: '四合', angle: 30, alt: 150, orb: 1, color: '#8a8a3a', dash: '2 3'},
];
const MOIRA_DEFAULT_ASPECTS = ['會', '衝', '刑', '合', '半合'];

// 七政相位单源(盘面连线 / 右栏「相位」页 / AI 快照同用):会照角度按盘面显示口径(黄仪取黄经、赤仪取赤经),
// 只认已勾选的相位药丸(aspectSet)与容许度设置(aspectOrbs,缺项取上表内置值);隐藏的曜不参与。
// 一对星按上表次序取第一个命中的相位(與盘面连线逐条一致)。状态(入相 / 离相)按两星日速推下一时刻误差增减判,无速度给「—」;
// 日速与位置同口径:黄仪取黄经日速 lonspeed,赤仪取赤经日速 raspeed(曾赤仪也拿黄经日速推赤经位置,近合 / 慢星对子会判反)。
function moiraHiddenIds(hiddenPlanets){
	const hidden = hiddenPlanets || [];
	if(!hidden.length){ return null; }
	const ids = new Set();
	PLANET_DEFS.forEach((def)=>{ if(hidden.indexOf(def.label) >= 0){ ids.add(def.id); } });
	return ids;
}
function moiraObjSpeed(obj, preferLon = false){
	if(!obj){ return null; }
	const lonSpeed = Number(obj.lonspeed !== undefined ? obj.lonspeed : obj.speed);
	if(!preferLon && obj.raspeed !== undefined && obj.raspeed !== null){
		const raSpeed = Number(obj.raspeed);
		// 后端合成点(福点 / 紫炁等)raspeed 恒写 0、不是真日速:此时若有黄经日速就退回黄经日速。
		if(Number.isFinite(raSpeed) && (raSpeed !== 0 || !Number.isFinite(lonSpeed) || lonSpeed === 0)){ return raSpeed; }
	}
	return Number.isFinite(lonSpeed) ? lonSpeed : null;
}
export function computeMoiraAspectPairs(chart, opts){
	const o = opts || {};
	const set = o.aspectSet || MOIRA_DEFAULT_ASPECTS;
	if(!set || !set.length){ return []; }
	const objects = (chart && chart.objects) || [];
	const preferLon = isEclipticDisplayChart(chart);
	const hiddenIds = moiraHiddenIds(o.hiddenPlanets);
	const orbs = o.aspectOrbs || {};
	const items = PLANET_DEFS.map((def)=>{
		if(hiddenIds && hiddenIds.has(def.id)){ return null; }
		const obj = objects.find((x)=>x && x.id === def.id);
		const deg = objectRa(obj, preferLon);
		return (obj && deg !== null) ? { id: def.id, label: def.label, deg: norm(deg), speed: moiraObjSpeed(obj, preferLon) } : null;
	}).filter(Boolean);
	const sepOf = (a, b)=>{ let g = Math.abs(a - b) % 360; if(g > 180){ g = 360 - g; } return g; };
	const out = [];
	for(let i = 0; i < items.length; i++){
		for(let j = i + 1; j < items.length; j++){
			const gap = sepOf(items[i].deg, items[j].deg);
			let hit = null;
			let target = 0;
			for(let k = 0; k < MOIRA_ASPECTS.length; k++){
				const sp = MOIRA_ASPECTS[k];
				if(set.indexOf(sp.key) < 0){ continue; }
				const orb = Number.isFinite(Number(orbs[sp.key])) ? Number(orbs[sp.key]) : sp.orb;
				if(Math.abs(gap - sp.angle) <= orb){ hit = sp; target = sp.angle; break; }
				if(sp.alt !== undefined && Math.abs(gap - sp.alt) <= orb){ hit = sp; target = sp.alt; break; }
			}
			if(!hit){ continue; }
			const err = Math.abs(gap - target);
			let state = '—';
			if(items[i].speed !== null && items[j].speed !== null){
				const dt = 0.01;   // 天
				const next = Math.abs(sepOf(items[i].deg + items[i].speed * dt, items[j].deg + items[j].speed * dt) - target);
				state = err < 1e-6 ? '精确' : (next < err ? '入相' : '离相');
			}
			out.push({ a: items[i], b: items[j], aspect: hit, angle: target, gap, orb: err, state });
		}
	}
	return out;
}

export {
	buildGuolaoLimitTable as moiraBuildLimitTable,
	birthYearBasis as moiraBirthYearBasis,
	currentLimitIndex as moiraCurrentLimitIndex,
	lifeDegree as moiraLifeDegree,
	godsFromRuleHits as moiraGodsFromRuleHits,
	longLifeCharFor as moiraLongLifeCharFor,
	formatGodName as moiraFormatGodName,
};
