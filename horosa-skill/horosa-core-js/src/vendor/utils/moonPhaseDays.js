// 一段日子里的上弦 / 望 / 下弦各落在哪天、几点几分(农历页月历与详情用)。
// 合朔不在这里算:历法服务随日子给到秒,两处各算一遍会差出一两秒。日月黄经差 90° / 180° / 270° 由星历求,准到分。
import { SearchMoonQuarter, NextMoonQuarter, MakeTime } from 'astronomy-engine';
import { zoneOffsetMinutesOf } from './zoneOffset.js';
import { civilWallMsOfStr, civilDateTimeStrOfWallMs } from '../bazi/dateStrSafe.js';

export const QUARTER_NAMES = ['朔', '上弦', '望', '下弦'];
const DAY = 86400000;

/** from / to:民用日期串(含头含尾);返回 { 'YYYY-MM-DD': { name, time:'HH:mm' } }。只认公历 1583~9999 年,域外给空表 */
export function moonQuartersOfDays(from, to, zone){
	const a = civilWallMsOfStr(from), b = civilWallMsOfStr(to);
	const year = Number(`${from}`.split('-')[0]);
	if(!Number.isFinite(a) || !Number.isFinite(b) || b < a || !(year >= 1583 && year <= 9999)){ return {}; }
	const off = (zoneOffsetMinutesOf(zone) || 0) * 60000;
	const out = {};
	let q = SearchMoonQuarter(MakeTime(new Date(a - off - DAY)));
	// 一个朔望月四相;42 天的月历最多六个
	for(let i = 0; i < 12 && q; i += 1){
		const wall = q.time.date.getTime() + off;
		if(wall >= b + DAY){ break; }
		if(wall >= a && q.quarter !== 0){
			const [day, hms] = civilDateTimeStrOfWallMs(Math.round(wall / 60000) * 60000).split(' ');
			out[day] = { name: QUARTER_NAMES[q.quarter], time: `${hms}`.slice(0, 5) };
		}
		q = NextMoonQuarter(q);
	}
	return out;
}
