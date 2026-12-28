// 梅花易数 · 年月日时起卦要用的四个数(年支数、农历月、农历日、时支数)。
// 页面、无头重算、皇极轨策都从这里取,同一时刻只会起出同一卦。
//
// 农历对象有三种来路,字段口径不一:
//   · 后端农历:year = 农历年干支(正月初一换),yearJieqi = 立春年干支
//   · 本地兜底:year 已被写成立春年干支,农历年在 yearGZByLunar
//   · 占时草稿:year 是「二〇二四」这样的汉字,农历年在 yearGZByLunar
// 所以年支不能直接读 year:立春到正月初一之间,联网与断网会差一年。
import { ZHI, zhiNum } from './bagua.js';

// 从哪天换年:原书只写「子年一數」,没说从哪天起。缺省立春(与四柱年柱同一天换),可改成正月初一
export const YEAR_BOUNDARIES = ['lichun', 'lunar'];
// 闰月:原书没写。缺省按本月数(闰六月算六);half = 过了十五算下一个月
export const LEAP_MODES = ['same', 'half'];
// 23 点以后:原书没写。缺省日数不进位;follow = 跟随「23 点算第二天」的设置
export const DAY_ROLLS = ['none', 'follow'];
export const DEFAULT_CAST_NUMBER_OPTS = { yearBoundary: 'lichun', leapMonth: 'same', dayRoll: 'none' };

const zhiOfGz = (gz)=>{
	const t = `${gz === undefined || gz === null ? '' : gz}`.trim();
	return t.length === 2 && ZHI.indexOf(t[1]) >= 0 ? t[1] : null;
};
const firstZhi = (list)=>{ for(let i = 0; i < list.length; i++){ const z = zhiOfGz(list[i]); if(z){ return z; } } return null; };

/** 起卦用的年支。boundary:lunar 正月初一换年 / lichun 立春换年;取不到返 null */
export function castYearZhi(nongli, boundary){
	const n = nongli || {};
	const baziYear = n.bazi && n.bazi.year ? n.bazi.year.ganzi : null;
	const four = n.bazi && n.bazi.fourColumns && n.bazi.fourColumns.year ? n.bazi.fourColumns.year.ganzi : null;
	const lichun = [n.yearJieqi, n.yearGanZi, baziYear, four];
	return boundary === 'lichun'
		? firstZhi([...lichun, n.year])
		: firstZhi([n.yearGZByLunar, n.year, ...lichun]);
}

/** 起卦用的时支 */
export function castHourZhi(nongli){
	const n = nongli || {};
	const b = n.bazi || {};
	return firstZhi([n.time, n.timeGanZi, n.hourGanZi, b.time && b.time.ganzi, b.fourColumns && b.fourColumns.time && b.fourColumns.time.ganzi]);
}
/** 起卦用的月支(看卦气旺衰) */
export function castMonthZhi(nongli){
	const n = nongli || {};
	const b = n.bazi || {};
	return firstZhi([n.monthGanZi, b.month && b.month.ganzi, b.fourColumns && b.fourColumns.month && b.fourColumns.month.ganzi]);
}

// 随日界进位后的农历年月日:「23 点算第二天」开着、又在 23 点之后,才与当日不同
function rolledLunar(n){
	const d = n.dayBoundaryLunar;
	if(d && d.monthNum && d.dayNum){ return { month: d.monthNum, day: d.dayNum, leap: !!d.leap, yearGZ: d.yearGZ }; }
	if(n.ziweiMonthNum && n.ziweiDayNum){ return { month: n.ziweiMonthNum, day: n.ziweiDayNum, leap: !!n.ziweiLeap, yearGZ: n.ziweiYearGZByLunar }; }
	return null;
}

/**
 * 四个数 + 各自的来历。缺任何一个返 null(不拿半套数起卦)。
 * 返回 { year, month, day, shi, yearZhi, hourZhi, leap }
 */
export function castNumbers(nongli, opts){
	const n = nongli;
	if(!n){ return null; }
	const o = { ...DEFAULT_CAST_NUMBER_OPTS, ...(opts || {}) };
	const num = (a, b)=>{ const v = a !== undefined && a !== null ? a : b; return v === undefined || v === null || v === '' ? NaN : Number(v); };
	let month = num(n.monthInt, n.monthNum);
	let day = num(n.dayInt, n.dayNum);
	let leap = !!n.leap;
	let yearZhi = castYearZhi(n, o.yearBoundary);
	if(o.dayRoll === 'follow'){
		const r = rolledLunar(n);
		if(r){
			month = Number(r.month); day = Number(r.day); leap = r.leap;
			if(o.yearBoundary !== 'lichun'){ yearZhi = zhiOfGz(r.yearGZ) || yearZhi; }
		}
	}
	const hourZhi = castHourZhi(n);
	if(!yearZhi || !hourZhi || !(month >= 1 && month <= 12) || !(day >= 1 && day <= 30)){ return null; }
	if(leap && o.leapMonth === 'half' && day > 15){
		month += 1;
		if(month === 13){   // 闰十二月后半算次年正月(古历才有):按农历年数的话年支也进一位
			month = 1;
			if(o.yearBoundary !== 'lichun'){ yearZhi = ZHI[(ZHI.indexOf(yearZhi) + 1) % 12]; }
		}
	}
	return { year: zhiNum(yearZhi), month, day, shi: zhiNum(hourZhi), yearZhi, hourZhi, leap };
}

export default { castYearZhi, castHourZhi, castMonthZhi, castNumbers };
