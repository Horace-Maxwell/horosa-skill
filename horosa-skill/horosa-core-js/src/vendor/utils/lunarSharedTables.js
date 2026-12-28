// 农历库(lunar-javascript)的年表共用。
// 库里「某农历年的朔望与节气表」只记最近一年,换年就整张重推;节气时刻更是每建一个农历对象就重建 31 个公历对象。
// 八字一张盘要在十来个年份之间来回取节气,择日扫描、黄历年扫要建成千上万个农历对象 —— 同一张表反复重推占了大半时间。
// 这里把年表按年记住、把表内节气 / 朔日时刻对应的公历对象按时刻记住。两者都是纯函数的结果且只读:
//   · 年表对象建好后库内外都不改写(朔望表与节气表两个数组一并冻结,谁改谁立刻报错);
//   · 公历对象没有改写入口,内部字段同样冻结;年月日与时分秒两种写法先算好,反复比较时不再逐次拼串。
// 关(horosa.perf.lunarSharedTables = '0')= 直接走库的原函数,一次不共用。
import { LunarYear, Solar } from 'lunar-javascript';
import { flagEnabled } from './perfFlags.js';
import { registerProcessCache } from './processCacheRegistry.js';

const YEARS_MAX = 64;
const years = new Map();        // 农历年 → 年表对象(先进先出)
const instants = new Map();     // 年表里的时刻(儒略日) → 公历对象;null = 该时刻在册、还没人取过
const stats = { yearBuilds: 0, yearHits: 0 };

const rawFromYear = LunarYear.fromYear;
const rawFromJulianDay = Solar.fromJulianDay;

function instantsOf(yearTable){
	return [...yearTable.getJieQiJulianDays(), ...yearTable.getMonths().map((m)=>m.getFirstJulianDay())];
}

function remember(year, yearTable){
	if(years.size >= YEARS_MAX){
		const oldest = years.keys().next().value;
		instantsOf(years.get(oldest)).forEach((jd)=>instants.delete(jd));
		years.delete(oldest);
	}
	Object.freeze(yearTable.getJieQiJulianDays());
	Object.freeze(yearTable.getMonths());
	instantsOf(yearTable).forEach((jd)=>{ if(!instants.has(jd)){ instants.set(jd, null); } });
	years.set(year, yearTable);
}

function sharedFromYear(year){
	if(typeof year !== 'number' || !flagEnabled('horosa.perf.lunarSharedTables')){
		return rawFromYear(year);
	}
	const hit = years.get(year);
	if(hit){
		stats.yearHits += 1;
		return hit;
	}
	const built = rawFromYear(year);
	stats.yearBuilds += 1;
	remember(year, built);
	return built;
}

function sharedFromJulianDay(jd){
	const slot = instants.get(jd);
	if(slot){ return slot; }
	const solar = rawFromJulianDay(jd);
	if(slot === null){
		const ymd = solar.toYmd();
		const ymdHms = solar.toYmdHms();
		solar.toYmd = ()=>ymd;
		solar.toYmdHms = ()=>ymdHms;
		Object.freeze(solar._p);
		instants.set(jd, solar);
	}
	return solar;
}

export function clearLunarSharedTables(){
	years.clear();
	instants.clear();
	stats.yearBuilds = 0;
	stats.yearHits = 0;
}
export function lunarSharedTablesStats(){
	return { ...stats, years: years.size, instants: instants.size };
}

LunarYear.fromYear = sharedFromYear;
Solar.fromJulianDay = sharedFromJulianDay;
registerProcessCache('lunar.sharedTables', clearLunarSharedTables);
