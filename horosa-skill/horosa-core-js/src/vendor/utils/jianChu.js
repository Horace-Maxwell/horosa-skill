// 建除十二神(十二值神)单一来源:名表、吉凶归类、按「建」位顺数求值神。
// 黄历 / 风水择日 / 三式合一右栏 / 奇门与三式盘面外环共用同一份;演禽另有自家吉凶归类(yanqinConst.JIANCHU_GOOD),属流派差异,不并。
// 口径(正统古法):日值神 = 月建(节气月的月支)位起「建」,顺数到日支,**逢节重复** —— 交节那一天整天按新月建起建
// (于是交节日与前一天同一个值神;与本软件黄历 fengshui/zeri.dayCourse、lunar-javascript getZhiXing 同一口径,
// 不按交节时刻切:盘上的月柱按交节时刻换,交节当天交节前的几个小时会差一位);时值神 = 以日支为建,顺数到时支。
// 「交节那一天」按这一盘所在时区的民用日算(交节时刻落在当地哪一天,就是哪一天整天换新月建);
// 东八区与历法库自己的民用日相同,结果与此前逐日一致。
import { Solar } from 'lunar-javascript';
import { parseDateParts } from '../bazi/dateStrSafe.js';
import { isLunarJsYearReliable } from '../bazi/lunarDomainGuard.js';
import { parseZoneHour } from './zoneText.js';

// 历法库的钟面是东八区。当地民用日的最后一刻(23:59:59)换成库的钟面,问「按交节时刻切」的月支 = 这一天结束时已经交到的那个月:
// 交节时刻落在当地这一天之内(无论几点)→ 新月;没落在这一天 → 旧月。用儒略日加减(不经 JS 日期,免得 1582 年以前的历法对不上)。
function monthZhiAtEndOfLocalDay(solar, tzHours){
	const end = Solar.fromYmdHms(solar.getYear(), solar.getMonth(), solar.getDay(), 23, 59, 59);
	const lib = Solar.fromJulianDay(end.getJulianDay() + (8 - tzHours) / 24);
	if(!isLunarJsYearReliable(lib.getYear())){ return ''; }
	return lib.getLunar().getMonthZhiExact();
}

export const JIANCHU_12 = ['建', '除', '满', '平', '定', '执', '破', '危', '成', '收', '开', '闭'];
export const JIANCHU_JX = {
	建: 'neutral', 除: 'good', 满: 'neutral', 平: 'neutral', 定: 'good', 执: 'good',
	破: 'bad', 危: 'neutral', 成: 'good', 收: 'neutral', 开: 'good', 闭: 'bad',
};
const ZHI12 = '子丑寅卯辰巳午未申酉戌亥';
const zhiOf = (v)=>`${v === undefined || v === null ? '' : v}`.slice(-1);   // 干支取支;单支原样

// jianZhi = 起「建」之支(月建支 / 日支,可传干支),zhi = 要查的支。认不出返回 null。
export function jianChuOf(jianZhi, zhi){
	const za = zhiOf(jianZhi);
	const zb = zhiOf(zhi);
	const a = za ? ZHI12.indexOf(za) : -1;   // 空串 indexOf 恒为 0,会被当成「子」→ 先挡掉
	const b = zb ? ZHI12.indexOf(zb) : -1;
	if(a < 0 || b < 0){ return null; }
	const idx = ((b - a) % 12 + 12) % 12;
	const name = JIANCHU_12[idx];
	return { name, idx, jx: JIANCHU_JX[name] };
}

const JX_TEXT = { good: '吉', bad: '凶', neutral: '平' };
export const jianChuText = (r)=>(r ? `${r.name}（${JX_TEXT[r.jx] || '平'}）` : '—');

const nextZhi = (z)=>{ const i = ZHI12.indexOf(z); return i < 0 ? '' : ZHI12[(i + 1) % 12]; };

// 日值所用的月建支(逢节重复):先认这一盘的日柱落在哪个民用日 —— 在钟面日期前后一天里找日柱干支相同的那天
// (23 点换日、真太阳时跨零点都对得上;六十甲子三天内不会重名),取那一天的节令月支(交节当天即新月;
// 「哪一天交节」按这一盘的时区 zone 算:交节时刻落在当地哪个民用日,那一天整天是新月。zone 缺省 / 认不出 = 东八区)。
// 两道闸,过不了就退回盘上的月柱(= 按交节时刻切,只在交节当天交节前差一位):
//   ① 历法库只在公元 1–9999 年可信,域外不报错但节气错位(公元前的三月会给出亥月)—— 域外的日子一律不采;
//   ② 节令月支只可能等于盘上月支(平日 / 交节之后),或是它的下一支(交节当天交节之前);对不上 = 两边历法不同源
//      (真太阳时跨日等),信盘 —— 外环的「建」不会落到与盘上月柱无关的支上。
// 没给日期 / 日期认不出 / 三天里都对不上日柱时同样退回。
export function jianChuMonthZhi(ganzhi, dateStr, zone){
	const gz = ganzhi || {};
	const fallback = zhiOf(gz.month);
	const dp = parseDateParts(dateStr);
	if(!dp || !gz.day || !isLunarJsYearReliable(dp.year)){ return fallback; }
	const tzParsed = parseZoneHour(zone);
	const tz = Number.isFinite(tzParsed) && Math.abs(tzParsed) <= 16 ? tzParsed : 8;
	try{
		const base = Solar.fromYmd(dp.year, dp.month, dp.day);
		for(const off of [0, 1, -1]){
			const solar = off ? base.next(off) : base;
			if(!isLunarJsYearReliable(solar.getYear())){ continue; }
			const lunar = solar.getLunar();
			if(lunar.getDayInGanZhi() !== `${gz.day}`){ continue; }
			// 东八区 = 历法库自己的民用日:原样取(与此前同一个调用);其它时区按当地这一天的最后一刻换算
			const z = tz === 8 ? lunar.getMonthZhi() : monthZhiAtEndOfLocalDay(solar, tz);
			if(!z){ return fallback; }
			return (!fallback || z === fallback || z === nextZhi(fallback)) ? z : fallback;
		}
	}catch(_e){ /* 历表认不出的日期(如 1582 年 10 月改历空档):退回盘上的月柱 */ }
	return fallback;
}

// 一盘的日值 / 时值(ganzhi = { month, day, time } 干支,dateStr = 这一盘的钟面日期,zone = 这一盘的时区):外环、右栏卡、快照都从这里取
export function jianChuOfChart(ganzhi, dateStr, zone){
	const gz = ganzhi || {};
	const monthZhi = jianChuMonthZhi(gz, dateStr, zone);
	return { monthZhi, day: jianChuOf(monthZhi, gz.day), hour: jianChuOf(gz.day, gz.time) };
}

// 盘面外环一圈:每支按(逢节重复的)月建起建所值的建星;日支那一格就是今日日值。
// 时值以日支为建、另起一圈,不在这一圈上(右栏卡片与快照各有一行)。认不出月建返回 null。
export function jianChuRing(ganzhi, dateStr, zone){
	const gz = ganzhi || {};
	const { monthZhi, day, hour } = jianChuOfChart(gz, dateStr, zone);
	if(!jianChuOf(monthZhi, '子')){ return null; }
	const dayZhi = zhiOf(gz.day);
	const byZhi = {};
	ZHI12.split('').forEach((z)=>{
		const r = jianChuOf(monthZhi, z);
		byZhi[z] = { ...r, isDay: z === dayZhi, title: `${z} 值${r.name}（${JX_TEXT[r.jx] || '平'}）${z === dayZhi ? ' · 今日日值' : ''}` };
	});
	return { monthZhi, dayZhi, byZhi, day, hour };
}

// 快照 / 导出一行:日值以月建起建(逢节重复)、时值以日支为建
export function jianChuLines(ganzhi, dateStr, zone){
	const { day, hour } = jianChuOfChart(ganzhi, dateStr, zone);
	if(!day && !hour){ return []; }
	return [`十二建星：日值${jianChuText(day)}、时值${jianChuText(hour)}（日值以节气月建起建顺数日支，交节当日按新月建；时值以日支为建顺数时支）`];
}
