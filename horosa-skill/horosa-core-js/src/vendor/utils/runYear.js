// 行年与本命支:六壬 / 金口诀 / 六壬择日 / 三式择日 / 助手挂载共用这一份。
// 数法只有一条:按干支年数(立春换年),男一岁起丙寅顺行,女一岁起壬申逆行;出生晚于起课 = 没有行年。
// (此前各处各写:有的按干支年、有的按公历年,一月一日到立春之间同一个人同一刻两处差一位。)
import * as LRConst from '../liureng/LRConst.js';
import { buildLocalNongliLite } from '../bazi/baziLunarLocal.js';
import { civilJdnOfYmd } from './civilCalendar.js';

const ZI = LRConst.ZiList;
const mod = (n, m)=>((n % m) + m) % m;

export function extractGanZi(text){
	const raw = `${text || ''}`.trim();
	for(let i = 0; i < raw.length - 1; i++){
		if(LRConst.GanList.indexOf(raw.charAt(i)) >= 0 && ZI.indexOf(raw.charAt(i + 1)) >= 0){ return raw.substr(i, 2); }
	}
	return '';
}

export const JiaZiList = Array.from({ length: 60 }, (_, i)=>`${LRConst.GanList[i % 10]}${ZI[i % 12]}`);
const runList = (start, step)=>JiaZiList.map((_, i)=>JiaZiList[mod(JiaZiList.indexOf(start) + step * i, 60)]);
export const MaleRunYearList = runList('丙寅', 1);
export const FemaleRunYearList = runList('壬申', -1);
const listOf = (gender)=>(`${gender}` === '0' ? FemaleRunYearList : MaleRunYearList);
export const runYearOfAge = (age, gender)=>({ age, ageCycle: mod(age, 60), year: listOf(gender)[mod(age, 60)] });

function resolveCycleYear(ganzi, approxYear){
	const base = 1984 + JiaZiList.indexOf(ganzi);   // 1984 = 甲子
	const c1 = base + Math.floor((approxYear - base) / 60) * 60;
	return Math.abs(c1 + 60 - approxYear) < Math.abs(c1 - approxYear) ? c1 + 60 : c1;
}

export function calcRunYearLocal(birthGanZi, guaGanZi, gender, birthYear, guaYear){
	const b = extractGanZi(birthGanZi);
	const g = extractGanZi(guaGanZi);
	if(!b || !g || JiaZiList.indexOf(b) < 0 || JiaZiList.indexOf(g) < 0){ return null; }
	const ageCycle = mod(JiaZiList.indexOf(g) - JiaZiList.indexOf(b), 60);
	let age = ageCycle;
	if(Number.isFinite(birthYear) && Number.isFinite(guaYear)){
		const diff = resolveCycleYear(g, guaYear) - resolveCycleYear(b, birthYear);
		if(diff >= 0){ age = diff; }
	}
	return { age, ageCycle, year: listOf(gender)[ageCycle] || '' };
}

// 带符号的历史年(公元前为负),只用来比先后
export function getSolarYearFromField(field){
	const dt = field && field.value;
	const y = dt ? Number(dt.year) : NaN;
	if(!Number.isFinite(y)){ return NaN; }
	return Number(dt.ad || 1) >= 0 ? y : -y;
}
const dayNoOf = (dt)=>(dt && dt.month && dt.date ? civilJdnOfYmd((Number(dt.ad || 1) < 0 ? -1 : 1) * Number(dt.year), dt.month, dt.date) : NaN);

// 出生晚于起课(没填出生时缺省就是此刻,翻看从前的时刻便会这样):没有行年可排。同一年里比到日;
// 两边时区不同时同一刻可能差一个日期,差一天不算晚
export function birthAfterCast(birth, guaFields){
	const b = birth && birth.date ? birth.date : null;
	const g = guaFields && guaFields.date ? guaFields.date : null;
	const by = getSolarYearFromField(b);
	const gy = getSolarYearFromField(g);
	if(!Number.isFinite(by) || !Number.isFinite(gy)){ return false; }
	if(by !== gy){ return by > gy; }
	const late = dayNoOf(b.value) - dayNoOf(g.value);
	return late > (`${b.value.zone || ''}` === `${g.value.zone || ''}` ? 0 : 1);
}

// 干支年(立春换年)的天文年号:立春前归上一年。只有年头几个月要看柱(上古的儒略历日期里立春落在三月),其余月份就是公历年
const pillarMemo = [];
function yearPillarOf(fields){
	const dt = fields.date.value;
	const tm = fields.time && fields.time.value && typeof fields.time.value.format === 'function' ? fields.time.value : null;
	const p2 = (n)=>`${n}`.padStart(2, '0');
	const params = {
		date: `${Number(dt.ad || 1) < 0 ? '-' : ''}${`${dt.year}`.padStart(4, '0')}-${p2(dt.month)}-${p2(dt.date)}`,
		time: tm ? tm.format('HH:mm:ss') : '12:00:00',
		zone: dt.zone || '+08:00', lon: fields.lon && fields.lon.value ? fields.lon.value : undefined, gender: 1, timeAlg: 0,
	};
	const key = JSON.stringify(params);
	const hit = pillarMemo.find((m)=>m.key === key);
	if(hit){ return hit.gz; }
	let gz = '';
	try{
		const lite = buildLocalNongliLite(params);
		const col = ((lite && lite.bazi && lite.bazi.fourColumns) || {}).year || {};
		gz = extractGanZi(col.ganzi || col.ganZhi);
	}catch(e){ gz = ''; }
	pillarMemo.unshift({ key, gz });
	pillarMemo.length = Math.min(pillarMemo.length, 8);
	return gz;
}
export function ganzhiYearOf(fields){
	const dt = fields && fields.date ? fields.date.value : null;
	const y = dt ? Number(dt.year) : NaN;
	if(!Number.isFinite(y)){ return NaN; }
	const astro = Number(dt.ad || 1) < 0 ? 1 - y : y;
	if(!dt.month || !dt.date || dt.month > 4){ return astro; }
	return yearPillarOf(fields) === JiaZiList[mod(astro - 5, 60)] ? astro - 1 : astro;
}
export function benmingZhiOf(birth){
	const y = ganzhiYearOf(birth);
	return Number.isFinite(y) ? ZI[mod(y - 4, 12)] : '';
}

// 只凭两边的日期推行年(等后端回来之前、后端不可用时、没有后端的挂载)
export function runYearByDates(birth, guaFields){
	const by = ganzhiYearOf(birth);
	const gy = ganzhiYearOf(guaFields);
	if(!Number.isFinite(by) || !Number.isFinite(gy) || birthAfterCast(birth, guaFields) || gy < by){ return null; }
	return runYearOfAge(gy - by, birth.gender ? birth.gender.value : 1);
}

// 显示与快照共用的收口:手上这份行年(可能是上一课留下的、或后端还没回来)对不上这两个日期 → 按日期重推。
// 同样内容还回同一引用:它进中栏重绘签名,每次给新对象会让切页签也整盘重画
const merged = [];
export function resolveDisplayRunYear(runyear, birth, guaFields){
	if(birthAfterCast(birth, guaFields)){ return null; }   // 上一课留下的行年不许接着显示,也不许进快照
	const fallback = runYearByDates(birth, guaFields);
	if(!fallback){ return runyear; }
	const has = (v)=>v !== undefined && v !== null && Number.isFinite(Number(v));
	const age = runyear && has(runyear.age) ? Number(runyear.age) : NaN;
	const cycle = runyear && has(runyear.ageCycle) ? mod(Number(runyear.ageCycle), 60) : NaN;
	const cycleGap = Number.isFinite(cycle) ? Math.min(mod(cycle - fallback.ageCycle, 60), mod(fallback.ageCycle - cycle, 60)) : 0;
	// 自相矛盾(岁数与行年对不上号)或差两岁以上 = 不是这一课的;差一岁容得下(立春交界那一刻两边时刻略有出入)
	const own = Number.isFinite(age) && listOf(birth.gender ? birth.gender.value : 1)[mod(age, 60)] === `${runyear.year || ''}`;
	if(own && Math.abs(age - fallback.age) < 2 && cycleGap < 2){ return runyear; }
	const next = { ...(runyear || {}), ...fallback };
	const key = JSON.stringify(next);
	const hit = merged.find((m)=>m.key === key);
	if(hit){ return hit.val; }
	merged.unshift({ key, val: next });
	merged.length = Math.min(merged.length, 4);
	return next;
}

// 某一年支上的行年支(择日逐时刻判):与上面同一数法,只差十二支一轮
export function runYearZhi(male, mingZhi, yearZhi){
	const b = ZI.indexOf(mingZhi);
	const g = ZI.indexOf(yearZhi);
	if(b < 0 || g < 0){ return ''; }
	const steps = mod(g - b, 12);
	return ZI[male ? mod(2 + steps, 12) : mod(8 - steps, 12)];
}
