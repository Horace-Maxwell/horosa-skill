// 「择日」答案那一栏的数据整理(纯函数):按天分组、月历带的深浅、时长与时刻的写法。
// 起止与时长都到秒,照引擎给的写,不凑整;起止都落在整分上的(按钟面算的时辰)不写「:00」。
// 日期一律按民用日历的日序(JDN)算,公元前与五位年照样成立;农历只在历表可靠的年份(公元 1–9999)给。
import { Solar } from 'lunar-javascript';
import { parseDateParts, civilJdnOfDateStr, civilDateStrOfJdn, datePartOf } from '../bazi/dateStrSafe.js';
import { isLunarJsYearReliable } from '../bazi/lunarDomainGuard.js';
import { isUiEnglish } from '../utils/uiEnglish.js';
import { currentScriptMode, UI_JA } from '../utils/scriptMode.js';

const GAN = '甲乙丙丁戊己庚辛壬癸';
const ZHI = '子丑寅卯辰巳午未申酉戌亥';
const WEEK = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];

export function weekdayOfJdn(jdn){
	return WEEK[(((jdn + 1) % 7) + 7) % 7];
}
// 日柱(民用日;子初换日的口径由各技法自己的盘定,这里是「这一天」的日柱)
export function dayGanzhiOfJdn(jdn){
	const i = (((jdn + 49) % 60) + 60) % 60;
	return `${GAN[i % 10]}${ZHI[i % 12]}`;
}
// 农历「冬月初六」(日文「旧暦11月6日」);历表外 / 取不到 = 空串
export function lunarDayText(dateStr){
	const d = parseDateParts(dateStr);
	if(!d || !isLunarJsYearReliable(d.year)){ return ''; }
	try{
		const l = Solar.fromYmd(d.year, d.month, d.day).getLunar();
		if(currentScriptMode() === UI_JA){ return `旧暦${l.getMonth() < 0 ? '闰' : ''}${Math.abs(l.getMonth())}月${l.getDay()}日`; }	// 日文里没有「冬月初六」这种写法
		return `${l.getMonthInChinese()}月${l.getDayInChinese()}`;
	}catch(e){ return ''; }
}

const CLOCK = /(\d{1,2}):(\d{2})(?::(\d{2}))?$/;
// secs = 连秒写(没有秒的老结果照写到分)
export function timePartOf(text, secs){
	const m = CLOCK.exec(`${text || ''}`.trim());
	return m ? `${m[1].padStart(2, '0')}:${m[2]}${secs && m[3] !== undefined ? `:${m[3]}` : ''}` : '';
}
function secondsOfDay(text, dflt){
	const m = CLOCK.exec(`${text || ''}`.trim());
	return m ? Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3] || 0) : dflt;
}
// 起止里有一头不在整分上:这一条(这一批)要连秒写
export function rowHasSeconds(row){
	const odd = (t)=>{ const m = CLOCK.exec(`${t || ''}`.trim()); return !!(m && m[3] && m[3] !== '00'); };
	return !!row && (odd(row.start) || odd(row.end));
}

// 年份的写法:公元前按「公元前 500 年」(存的日期串 -0500 = 公元前 500 年)
export function yearText(year){
	return Number(year) < 0 ? `公元前 ${Math.abs(year)} 年` : `${year}年`;
}

// 「2026年12月」;英文按英语的次序写(Dec 2026)
const MONTH_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
// 结果清单按这一栏的宽排:'' 一行放得下;'tight' 课局另起一行;'narrow' 连日期也放到上头。
// 一行要的宽 = 日期格 + 时刻 + 时长 + 折叠箭头与间隔 + 「看盘」钮 + 留给课局的 150(各格的宽与 zeriFind.less 同一份数);连秒写的两格各放宽
export function rowRoom(width, { flat, long, longLabels, secs } = {}){
	if(!(width > 0)){ return ''; }
	const need = (flat ? 0 : (longLabels ? 214 : 188)) + (flat ? 300 : (long ? 236 : 172)) + 104 + (secs ? 84 : 0) + 58 + 18 + (longLabels ? 112 : 58) + 150;
	return width >= need ? '' : (width < 640 && !flat ? 'narrow' : 'tight');
}

export function monthTitle(year, month, withYear){
	if(isUiEnglish()){ return `${MONTH_EN[month - 1]}${withYear ? ` ${Number(year) < 0 ? `${Math.abs(year)} BC` : year}` : ''}`; }
	return `${withYear ? `${yearText(year)}${Number(year) < 0 ? ' ' : ''}` : ''}${month}月`;
}

// 一条结果的起止:[{ jdn, seconds }] 逐日占了多少秒(跨日的分到各日)
function spanOf(row, dayGrain){
	const a = civilJdnOfDateStr(datePartOf(row.start));
	const b = civilJdnOfDateStr(datePartOf(row.end || row.start));
	if(!Number.isFinite(a) || !Number.isFinite(b) || b < a){ return []; }
	const out = [];
	for(let j = a; j <= b; j += 1){
		if(dayGrain){ out.push({ jdn: j, seconds: 86400 }); continue; }
		const from = j === a ? secondsOfDay(row.start, 0) : 0;
		const to = j === b ? secondsOfDay(row.end, 86400) : 86400;
		out.push({ jdn: j, seconds: Math.max(0, to - from) });
	}
	return out;
}

// 按起始那天分组;每组带星期、农历、日柱
export function groupRowsByDay(rows){
	const groups = [];
	let last = null;
	(rows || []).forEach((row, i)=>{
		const date = datePartOf(row.start);
		if(!last || last.date !== date){
			const jdn = civilJdnOfDateStr(date);
			const p = parseDateParts(date) || {};
			last = {
				date, jdn, year: p.year, month: p.month, day: p.day,
				weekday: Number.isFinite(jdn) ? weekdayOfJdn(jdn) : '',
				lunar: lunarDayText(date), ganzhi: Number.isFinite(jdn) ? dayGanzhiOfJdn(jdn) : '',
				rows: [],
			};
			groups.push(last);
		}
		last.rows.push({ row, i });
	});
	return groups;
}

// 逐日的深浅:0 没有,1 不到 3 小时,2 不到 6 小时,3 不到 12 小时,4 大半天以上;黄历按天 = 3
export function dayLevels(rows, dayGrain){
	const map = new Map();
	(rows || []).forEach((row, i)=>{
		spanOf(row, dayGrain).forEach(({ jdn, seconds })=>{
			if(!seconds){ return; }
			const cur = map.get(jdn) || { seconds: 0, count: 0, first: i };
			cur.seconds += seconds;
			cur.count += 1;
			map.set(jdn, cur);
		});
	});
	map.forEach((v)=>{
		const h = v.seconds / 3600;
		v.level = dayGrain ? 3 : (h < 3 ? 1 : (h < 6 ? 2 : (h < 12 ? 3 : 4)));
	});
	return map;
}

// 起止之间的各个月:[{ year, month, cells: [null 占位 …, { day, jdn, inRange }] }],每周从周一起
export function monthsBetween(startDate, endDate, max = 72){
	const a = civilJdnOfDateStr(startDate);
	const b = civilJdnOfDateStr(endDate);
	if(!Number.isFinite(a) || !Number.isFinite(b) || b < a){ return []; }
	const out = [];
	let j = a;
	const pa = parseDateParts(startDate);
	j -= pa.day - 1;   // 该月一日(十月改历那个月由逐日换算兜住,不假定每月天数)
	let first = parseDateParts(civilDateStrOfJdn(j));
	while(first.day !== 1){ j += 1; first = parseDateParts(civilDateStrOfJdn(j)); }
	while(j <= b && out.length < max){
		const head = parseDateParts(civilDateStrOfJdn(j));
		const cells = [];
		for(let k = 0; k < ((j % 7) + 7) % 7; k += 1){ cells.push(null); }   // JDN 模 7:0 = 周一
		let cur = head;
		while(cur.year === head.year && cur.month === head.month){
			cells.push({ day: cur.day, jdn: j, inRange: j >= a && j <= b });
			j += 1;
			cur = parseDateParts(civilDateStrOfJdn(j));
		}
		out.push({ year: head.year, month: head.month, cells });
	}
	return out;
}

// 时长(秒)= 起止两个时刻之差;没有起止的按引擎给的
export function rowSeconds(row){
	const at = (text)=>civilJdnOfDateStr(datePartOf(text)) * 86400 + secondsOfDay(text, NaN);
	const span = row.start && row.end ? at(row.end) - at(row.start) : NaN;
	if(Number.isFinite(span) && span > 0){ return span; }
	return Number.isFinite(Number(row.durationSec)) && Number(row.durationSec) > 0 ? Number(row.durationSec) : Math.round((Number(row.durationMin) || 0) * 60);
}
// 「2 天 7 小时 30 分 12 秒」:为零的那一节不写,英文按英语的缩写
export function secondsText(total){
	const n = Math.max(0, Math.round(total));
	const parts = [Math.floor(n / 86400), Math.floor(n / 3600) % 24, Math.floor(n / 60) % 60, n % 60];
	if(isUiEnglish()){ return parts.map((v, i)=>(v ? `${v}${['d', 'h', 'm', 's'][i]}` : '')).filter(Boolean).join(' ') || '0s'; }
	if(currentScriptMode() === UI_JA){ return parts.map((v, i)=>(v ? `${v}${['日', '時間', '分', '秒'][i]}` : '')).filter(Boolean).join(''); }
	const only = parts.filter(Boolean).length === 1;
	return parts.map((v, i)=>(v ? `${v} ${['天', '小时', only ? '分钟' : '分', '秒'][i]}` : '')).filter(Boolean).join(' ') || '0 秒';
}
export function durationText(row, dayGrain){
	return dayGrain ? `${row.days || 1} 天` : secondsText(rowSeconds(row));
}
// 头或尾被所找的时间范围切断:真正的那一段比写出来的长
export function rowOpen(row){
	return !!row && !!(row.openStart || row.openEnd);
}
// 排序用的时长
export function durationValue(row, dayGrain){
	return dayGrain ? Number(row.days) || 0 : rowSeconds(row);
}

// 行里的起止:同一天只写钟点;跨天的另一头写上日期
export function rowSpanText(row, dayGrain, secs = rowHasSeconds(row)){
	const a = datePartOf(row.start);
	const b = datePartOf(row.end || row.start);
	if(dayGrain){ return { from: monthDayOf(a), to: a === b ? '' : monthDayOf(b, a) }; }
	const ahead = civilJdnOfDateStr(b) - civilJdnOfDateStr(a);
	return { from: timePartOf(row.start, secs), to: `${!ahead ? '' : `${ahead === 1 ? '次日' : monthDayOf(b, a)} `}${timePartOf(row.end, secs)}` };
}
export function monthDayOf(date, ref){
	const p = parseDateParts(date);
	if(!p){ return `${date}`; }
	const r = ref ? parseDateParts(ref) : null;
	return `${r && r.year !== p.year ? `${p.year}年` : ''}${p.month}月${p.day}日`;
}
// 整句的起止(看盘那一条、复制用)
export function rowFullText(row, dayGrain, secs = rowHasSeconds(row)){
	const a = datePartOf(row.start);
	const b = datePartOf(row.end || row.start);
	if(dayGrain){ return a === b ? a : `${a} ~ ${b}`; }
	const [t1, t2] = [timePartOf(row.start, secs), timePartOf(row.end, secs)];
	return a === b ? `${a} ${t1}–${t2}` : `${a} ${t1} – ${b} ${t2}`;
}
