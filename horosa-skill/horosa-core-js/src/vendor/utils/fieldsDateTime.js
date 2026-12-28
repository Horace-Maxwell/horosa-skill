// 起盘 fields(date / time 两个 DateTime 包装)→ 年月日时分秒的拆解,及「YYYY-MM-DD HH:mm[:ss]」文本拆解。
// 太乙 / 金口诀的取时、五兆 / 皇极等页的起盘参数原先各抄一份、逐字相同,收成单一来源。
// 年份走 parseDateParts(BC 安全:'-7040-07-19' 裸 split('-') 会撕成 [NaN,7040,7,19],年 NaN 静默传播)。
import { parseDateParts, formatSignedDate } from '../bazi/dateStrSafe.js';
import { defaultAfter23NewDay, defaultLateZiHourUseNextDay } from '../bazi/dayBoundary.js';

// fields → { year, month, day, hour, minute, second, date, time };缺 date / time 回 null。
export function parseFieldsDateTime(fields){
	if(!fields || !fields.date || !fields.time){
		return null;
	}
	const dateStr = fields.date.value.format('YYYY-MM-DD');
	const timeStr = fields.time.value.format('HH:mm:ss');
	const _dp = parseDateParts(dateStr);
	const d = _dp ? [_dp.year, _dp.month, _dp.day] : [];
	const t = timeStr.split(':').map((item)=>parseInt(item, 10));
	if(d.length < 3 || t.length < 2){
		return null;
	}
	return {
		year: d[0],
		month: d[1],
		day: d[2],
		hour: t[0],
		minute: t[1],
		second: t[2] || 0,
		date: dateStr,
		time: timeStr,
	};
}

// 起盘地与时区:快照题头用;没有的项不写
export function placeOfFields(fields){
	const v = (k)=>(fields && fields[k] && fields[k].value !== undefined && fields[k].value !== null ? `${fields[k].value}` : '');
	return { zone: v('zone'), lon: v('lon'), lat: v('lat') };
}
export function placeSnapshotLines(place){
	const p = place || {};
	return [p.zone ? `时区：${p.zone}` : '', p.lon && p.lat ? `经纬度：${p.lon} ${p.lat}` : ''].filter(Boolean);
}

// 一张盘自己的时刻与地点(后端回显在 params 里):判读快照只写所问与口径,没有这几行就不知道是哪一刻的盘。缺的不写
export function castSnapshotLines(chartObj){
	const p = (chartObj && chartObj.params) || {};
	return [p.birth ? `时间：${p.birth}` : ''].filter(Boolean).concat(placeSnapshotLines({ zone: p.zone, lon: p.lon, lat: p.lat }));
}

// 同上三行,从起盘 fields 取(没有整张盘回包、只有各点换算的页用)
export function fieldsSnapshotLines(fields){
	const at = parseFieldsDateTime(fields);
	return at ? [`时间：${at.date} ${at.time}`].concat(placeSnapshotLines(placeOfFields(fields))) : [];
}

// 同上,另带时区与全局日界 / 晚子时缺省(起盘请求参数用);date / time 的值缺也回 null。
export function parseFieldsDateTimeWithDayBoundary(fields){
	if(!fields || !fields.date || !fields.time || !fields.date.value || !fields.time.value){
		return null;
	}
	const dateStr = fields.date.value.format('YYYY-MM-DD');
	const timeStr = fields.time.value.format('HH:mm:ss');
	const _dp = parseDateParts(dateStr);
	const d = _dp ? [_dp.year, _dp.month, _dp.day] : [];
	const t = timeStr.split(':').map((item)=>parseInt(item, 10));
	if(d.length < 3 || t.length < 2){
		return null;
	}
	return {
		year: d[0],
		month: d[1],
		day: d[2],
		hour: t[0],
		minute: t[1],
		second: t[2] || 0,
		date: dateStr,
		time: timeStr,
		zone: fields.zone && fields.zone.value ? fields.zone.value : '',
		after23NewDay: defaultAfter23NewDay(),
		lateZiHourUseNextDay: defaultLateZiHourUseNextDay(),
	};
}

// 'YYYY-MM-DD HH:mm[:ss]'(年可带负号、1–6 位)→ 同形对象;对不上回 null。
export function parseDateTimeText(text){
	const raw = (text === undefined || text === null ? '' : `${text}`).trim();
	const match = raw.match(/^(-?\d{1,6})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?/);
	if(!match){
		return null;
	}
	const year = parseInt(match[1], 10);
	const month = parseInt(match[2], 10);
	const day = parseInt(match[3], 10);
	return {
		year,
		month,
		day,
		hour: parseInt(match[4], 10),
		minute: parseInt(match[5], 10),
		second: parseInt(match[6] || '0', 10),
		// 日期串走带符号年的单源格式(公元前保前导负号、数字部分补足 4 位):此前对带负号的年串直接补零,
		// '-50' 拼成 '0-50'(显示「0-50-07-19」)
		date: formatSignedDate(year, month, day),
		time: `${match[4].padStart(2, '0')}:${match[5].padStart(2, '0')}:${(match[6] || '0').padStart(2, '0')}`,
	};
}

// 起课时间派生的起筮种子(太玄 / 荆诀共用):挂载没给种子时按它起,AI 按起课时间建档时按它写进存档种子(页面载回同一卦)。
// yyyyMMddHHmm 拼合后取 1e9 的余数;公元前年位 +5 平移(同数的公元前 / 公元年必定不同,公元年逐位不变)。dt = 上面两个函数的返回形。
export function castTimeSeed(dt){
	if(!dt){
		return null;
	}
	return (((dt.year >= 0 ? dt.year : Math.abs(dt.year) + 5) * 10000 + dt.month * 100 + dt.day) * 10000 + dt.hour * 100 + dt.minute) % 1000000000;
}
