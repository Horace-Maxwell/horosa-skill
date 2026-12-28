// 六壬页 · 出生资料与行年:签名比较、时间克隆、页面档 / 开关读取、出生字段、取值格式化与映射段、干支提取、行年推算、元信息行。
// 只被 components/lrzhan/LiuRengMain.js 与同目录 main/ 下的兄弟模块引用。

import * as LRConst from '../../liureng/LRConst.js';
// headless stub：DateTime 只在 UI 草稿恢复链（deserializeBirthDraft → buildBirthFields → cloneDateTimeSafe）里用，
// 该链不被任何 headless 导出调用；真被调到时构造即抛明确错误，而不是被 try/catch 吞掉的 ReferenceError。
class DateTime { constructor(){ throw new Error('headless stub: components/comp/DateTime is not vendored'); } }
import { defaultAfter23NewDay, defaultLateZiHourUseNextDay } from '../../bazi/dayBoundary.js';
import { extractGanZi } from '../../utils/runYear.js';

export { extractGanZi, JiaZiList, calcRunYearLocal, getSolarYearFromField, birthAfterCast, runYearOfAge, runYearByDates, resolveDisplayRunYear } from '../../utils/runYear.js';

// 签名数组逐元素严格相等(引用/值);用于 render 内派生缓存命中判定(只多算、绝不少算)。
export function sameLRSigArr(a, b){
	if(!a || !b || a.length !== b.length){
		return false;
	}
	for(let i = 0; i < a.length; i++){
		if(a[i] !== b[i]){
			return false;
		}
	}
	return true;
}

function cloneDateTimeSafe(val, fallback){
	if(val && val instanceof DateTime){
		return val.clone();
	}
	if(fallback && fallback instanceof DateTime){
		return fallback.clone();
	}
	return new DateTime();
}

export function readLiurengChartType(){
	if(typeof window === 'undefined' || typeof localStorage === 'undefined'){
		return LRConst.LRChart_Square;
	}
	const stored = parseInt(localStorage.getItem('liurengPanView'), 10);
	if(stored === LRConst.LRChart_Circle || stored === LRConst.LRChart_Square){
		return stored;
	}
	return LRConst.LRChart_Square;
}

export function readLiurengFlag(key, def){
	if(typeof window === 'undefined' || typeof localStorage === 'undefined'){
		return def;
	}
	try{
		const v = localStorage.getItem(key);
		if(v === '1' || v === 'true'){ return true; }
		if(v === '0' || v === 'false'){ return false; }
	}catch(e){ /* localStorage 不可用则用默认 */ }
	return def;
}

export function buildBirthFields(source, fallbackNow){
	const now = fallbackNow && fallbackNow instanceof DateTime ? fallbackNow : new DateTime();
	const src = source || {};
	const dateVal = src.date && src.date.value ? cloneDateTimeSafe(src.date.value, now.startOf('date')) : now.startOf('date');
	const timeVal = src.time && src.time.value ? cloneDateTimeSafe(src.time.value, now) : now.clone();
	return {
		date: { value: dateVal },
		time: { value: timeVal },
		ad: { value: src.ad && src.ad.value !== undefined ? src.ad.value : now.ad },
		zone: { value: src.zone && src.zone.value ? src.zone.value : now.zone },
		lat: { value: src.lat && src.lat.value ? src.lat.value : Constants.DefLat },
		lon: { value: src.lon && src.lon.value ? src.lon.value : Constants.DefLon },
		gpsLat: { value: src.gpsLat && src.gpsLat.value !== undefined ? src.gpsLat.value : Constants.DefGpsLat },
		gpsLon: { value: src.gpsLon && src.gpsLon.value !== undefined ? src.gpsLon.value : Constants.DefGpsLon },
		gender: { value: src.gender && src.gender.value !== undefined ? src.gender.value : 1 },
		after23NewDay: { value: src.after23NewDay && src.after23NewDay.value !== undefined ? src.after23NewDay.value : defaultAfter23NewDay() },
		lateZiHourUseNextDay: { value: src.lateZiHourUseNextDay && src.lateZiHourUseNextDay.value !== undefined ? src.lateZiHourUseNextDay.value : defaultLateZiHourUseNextDay() },
	};
}

export function fmtValue(value){
	if(value === undefined || value === null || value === ''){
		return '无';
	}
	if(value instanceof Array){
		return value.join('、') || '无';
	}
	return `${value}`;
}

export function cleanKey(key){
	const txt = `${key || ''}`;
	const idx = txt.indexOf('(');
	if(idx >= 0){
		return txt.substring(0, idx);
	}
	return txt;
}

// 神煞 6 段(旬日/旺衰/基础神煞/干煞/月煞/支煞)共用:段头=preset 键,段内 GFM 2 列表化(值零变化,
// 键仍过 cleanKey、值仍过 fmtValue——事实 token 与旧「键：值」行逐字同,证明测试 liurengSnapshotTables.test.js)。
export function appendMapSection(lines, title, obj){
	lines.push(`[${title}]`);
	if(!obj || typeof obj !== 'object'){
		lines.push('无');
		lines.push('');
		return;
	}
	const keys = Object.keys(obj);
	if(keys.length === 0){
		lines.push('无');
		lines.push('');
		return;
	}
	lines.push('| 神煞 | 值 |');
	lines.push('| --- | --- |');
	keys.forEach((key)=>{
		lines.push(`| ${cleanKey(key)} | ${fmtValue(obj[key])} |`);
	});
	lines.push('');
}

export function extractBranch(text){
	const raw = `${text || ''}`;
	const match = raw.match(/[子丑寅卯辰巳午未申酉戌亥]/);
	return match ? match[0] : '';
}

export function resolveGuaYearGanZi(liureng){
	if(!liureng){
		return '';
	}
	const fourYear = liureng.fourColumns ? liureng.fourColumns.year : null;
	if(fourYear){
		if(typeof fourYear === 'string'){
			const got = extractGanZi(fourYear);
			if(got){
				return got;
			}
		}else if(fourYear.ganzi){
			const got = extractGanZi(fourYear.ganzi);
			if(got){
				return got;
			}
		}
	}
	const nongli = liureng.nongli ? liureng.nongli : {};
	const fallback = [
		nongli.yearGanZi,
		nongli.yearJieqi,
		nongli.year,
	];
	for(let i=0; i<fallback.length; i++){
		const got = extractGanZi(fallback[i]);
		if(got){
			return got;
		}
	}
	return '';
}

export function buildMetaRows(obj){
	let res = [];
	if(!obj || typeof obj !== 'object'){
		return res;
	}
	for(let k in obj){
		let data = {
			key: k,
			value: obj[k],
		};
		let pidx = k.indexOf('(');
		if(pidx >= 0){
			data.key = k.substr(0, pidx);
		}
		if(data.value instanceof Array){
			data.value = data.value.join('');
		}
		res.push(data);
	}
	return res;
}
