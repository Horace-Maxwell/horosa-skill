import { leapPrefix } from '../utils/lunarText.js';
import { jieqiDeltaText } from '../utils/jieqiDelta.js';
import {
	TAIYI_STYLE_OPTIONS,
	TAIYI_ACCUM_OPTIONS,
	TAIYI_YEAR_BOUND_OPTIONS,
	TAIYI_DAY_CONST_OPTIONS,
	resolveTaiyiYearBound,
	resolveTaiyiDayConst,
	calcTaiyiPanFromKintaiyi,
	buildTaiyiSnapshotLines,
	getTaiyiStyleLabel,
	getTaiyiAccumLabel,
} from './core/TaiYiCore.js';

import buildLocalBaziResult, { buildLocalNongliLite, attachClockTimes } from '../bazi/baziLunarLocal.js';
import { zeriLocalFastEnabled } from '../utils/perfFlags.js';

import { parseFieldsDateTime, parseDateTimeText, placeOfFields, placeSnapshotLines } from '../utils/fieldsDateTime.js';

export const STYLE_OPTIONS = [
	...TAIYI_STYLE_OPTIONS.slice(),
	{ value: 5, label: '太乙命法' },
];

export const ACCUM_OPTIONS = TAIYI_ACCUM_OPTIONS.slice();
export const METHOD_OPTIONS = ACCUM_OPTIONS;
export const METHOD_SOURCE_OPTIONS = [
	{ value: 0, source: '《太乙統宗寶鑑》' },
	{ value: 1, source: '《太乙金鏡式經》' },
	{ value: 2, source: '《太乙淘金歌》' },
	{ value: 3, source: '《太乙局》' },
];

// 年月计交界 / 日计积日(单源在 core/TaiYiCore;页面、三式合一、挂载齿轮同表)
export const YEAR_BOUND_OPTIONS = TAIYI_YEAR_BOUND_OPTIONS.slice();
export const DAY_CONST_OPTIONS = TAIYI_DAY_CONST_OPTIONS.slice();
const optionLabel = (list, v)=>{ const hit = list.find((o)=>o.value === v); return hit ? hit.label : ''; };

export const SEX_OPTIONS = [
	{ value: '男', label: '男' },
	{ value: '女', label: '女' },
];

export const TIME_BASIS_OPTIONS = [
	{ value: 'direct', label: '直接时间' },
	{ value: 'trueSolar', label: '真太阳时' },
];

// 用户语义(拍板,字面直觉版): after23NewDay=1「23点算第二天」=日柱进位次日(壬寅)；=0「24点算第二天」=日柱守今(辛丑)。
export const DAY_SWITCH_OPTIONS = [
	{ value: 1, label: '23点算第二天' },
	{ value: 0, label: '24点算第二天' },
];


export const GAME_THEORY_OPTIONS = [
	{ value: 0, label: '关闭' },
	{ value: 1, label: '开启' },
];

const PALACE_ORDER = ['巽', '巳', '午', '未', '坤', '申', '酉', '戌', '乾', '亥', '子', '丑', '艮', '寅', '卯', '辰'];

function normalizePalaces(palace16){
	const map = {};
	PALACE_ORDER.forEach((palace)=>{
		map[palace] = [];
	});
	(palace16 || []).forEach((item)=>{
		if(!item || !item.palace || !map[item.palace]){
			return;
		}
		map[item.palace] = Array.isArray(item.items) ? item.items.slice(0) : [];
	});
	return PALACE_ORDER.map((palace)=>({
		palace,
		items: map[palace],
	}));
}

function buildOptions(opt, pan, nongli){
	const options = opt || {};
	const style = options.style !== undefined ? options.style : (pan ? pan.style : 3);
	const isLifeStyle = style === 5;
	const tn = pan && pan.tnForPan !== undefined ? pan.tnForPan : (options.tn !== undefined ? options.tn : 0);
	const methodLabel = isLifeStyle ? '命法不适用' : getMethodLabel(tn);
	const methodSource = isLifeStyle ? '命法不适用' : getMethodSource(tn);
	return {
		styleLabel: getStyleLabel(style),
		methodLabel,
		methodSource,
		accumLabel: methodLabel,
		// tenching / rotation 两键已剔除:后端全仓零读取、前端零消费者的纯标签死键
		// (硬造默认值随请求发出;标签 tenchingLabel / rotationLabel 亦无人读)。
		sexLabel: options.sex || (pan && pan.sex) || '男',
		// 真太阳时档在历法服务超时(nongli 为空)时 resolveCalculationDateTime 已按直接时间立局,
		//   标签曾恒写「真太阳时」→ 概览/快照如实标注本次按直接时间(计算路径不变,只改文案)。
		timeBasisLabel: options.timeBasis === 'trueSolar'
			? (nongli && nongli.birth ? '真太阳时' : '真太阳时（历法服务未回，本次按直接时间立局）')
			: '直接时间',
		daySwitchLabel: options.after23NewDay === 1 ? '23点算第二天' : '24点算第二天',
		// 年月计交界 / 日计积日(命法走时计,两项不涉;日计积日只管日计)
		jiStyle: style,
		yearBound: resolveTaiyiYearBound(options.yearBound),
		dayConst: resolveTaiyiDayConst(options.dayConst),
		yearBoundLabel: optionLabel(YEAR_BOUND_OPTIONS, resolveTaiyiYearBound(options.yearBound)),
		dayConstLabel: optionLabel(DAY_CONST_OPTIONS, resolveTaiyiDayConst(options.dayConst)),
		// 后端因随包运行时缺 scipy 未算博弈时回传 gameTheoryUnavailable → 如实标注「本次未算」(不撒谎);
		// 依赖齐全或关闭时逐字不变。
		gameTheoryLabel: options.gameTheory === 1
			? (pan && pan.gameTheoryUnavailable ? `开启（本机计算组件不全，本次未算博弈）` : '开启')
			: '关闭',
	};
}

function safeText(value){
	return value === undefined || value === null ? '' : `${value}`;
}

function formatNongliText(nongli){
	if(!nongli){
		return '';
	}
	const year = safeText(nongli.year);
	const leap = leapPrefix(nongli);
	const month = safeText(nongli.month);
	const day = safeText(nongli.day);
	return `${year ? `${year}年` : ''}${leap}${month}${day}`.trim();
}

function pickPillar(nongli, key, flatKey){
	if(!nongli){
		return '';
	}
	const flat = safeText(nongli[flatKey]);
	if(flat){
		return flat;
	}
	const four = nongli.bazi && nongli.bazi.fourColumns ? nongli.bazi.fourColumns : null;
	const item = four && four[key] ? four[key] : null;
	return safeText((item && (item.ganzi || item.ganZhi || item.text)) || '');
}

function pillarFromFourColumns(four, key){
	const item = four && four[key] ? four[key] : null;
	return safeText((item && (item.ganzi || item.ganZhi || item.text)) || '');
}

export function buildTaiyiBaziLocal(fields, options){
	if(!fields || !fields.date || !fields.time){
		return null;
	}
	try{
		const params = {
			date: fields.date.value.format('YYYY-MM-DD'),
			time: fields.time.value.format('HH:mm:ss'),
			zone: fields.zone ? fields.zone.value : undefined,
			lon: fields.lon ? fields.lon.value : undefined,
			lat: fields.lat ? fields.lat.value : undefined,
			gpsLat: fields.gpsLat ? fields.gpsLat.value : undefined,
			gpsLon: fields.gpsLon ? fields.gpsLon.value : undefined,
			gender: fields.gender ? fields.gender.value : 1,
			timeAlg: options && options.timeBasis === 'trueSolar' ? 0 : 1,
			after23NewDay: options ? options.after23NewDay : undefined,
			// v2.2.1: 太乙也要把时柱开关透传给 buildLocalBaziResult,否则 hour==23 + lateZi=0 时太乙的时柱会算错。
			lateZiHourUseNextDay: options ? options.lateZiHourUseNextDay : undefined,
			// 太乙只读四柱与农历(显示行),不读大运 / 流年 / 小运:不算运限(择日扫描每刻一盘,此前 97% 耗时在这)
			withoutLuck: true,
		};
		// 四柱、农历与钟面 / 真太阳时两行与整份八字同源同值;五行力量、格局用神、起运这些太乙不读,不算
		if(zeriLocalFastEnabled()){
			const lite = buildLocalNongliLite(params);
			attachClockTimes(lite.bazi.nongli, params);
			return lite;
		}
		return buildLocalBaziResult(params);
	}catch(e){
		return null;
	}
}

// 盘上显示的四柱(单一取法):本地八字(按出生地时区与所选时间基准排,交节按绝对时刻)→ 历法服务 → 计算服务自己排的。
// 起盘时同一份四柱交给计算服务 / 本地引擎,局数、计神、年月日时计与盘上四柱同源(此前计算服务按东八区自己取柱,
// 出生地不在东八区、或真太阳时跨交节时,显示的四柱与算局用的四柱可能差一柱)。
// 历法服务那份(/nongli/time)恒按真太阳时排日柱、时柱(年柱、月柱按绝对时刻比交节,不随时间基准):本地八字缺席
// (公元 1~9999 以外)且选直接时间时,日柱、时柱不取它,由计算服务按直接时间自己排。
export function displayPillars(nongli, baziLocal, pan, options){
	const four = baziLocal && baziLocal.bazi && baziLocal.bazi.fourColumns ? baziLocal.bazi.fourColumns : null;
	const own = (pan && pan.ganzhi) || {};
	const dayTimeNongli = (!four && !(options && options.timeBasis === 'trueSolar')) ? null : nongli;
	return {
		year: pillarFromFourColumns(four, 'year') || pickPillar(nongli, 'year', 'yearGanZi') || safeText(nongli && nongli.yearJieqi) || own.year || '',
		month: pillarFromFourColumns(four, 'month') || pickPillar(nongli, 'month', 'monthGanZi') || own.month || '',
		day: pillarFromFourColumns(four, 'day') || pickPillar(dayTimeNongli, 'day', 'dayGanZi') || own.day || '',
		time: pillarFromFourColumns(four, 'time') || pickPillar(dayTimeNongli, 'time', 'timeGanZi') || (dayTimeNongli && safeText(dayTimeNongli.time)) || own.time || '',
	};
}

function applyNongliDisplay(pan, nongli, baziLocal, options){
	if(!pan || (!nongli && !baziLocal)){
		return pan;
	}
	const baziNongli = baziLocal && baziLocal.bazi ? baziLocal.bazi.nongli : null;
	// 农历行与节后天数随时间基准(与四柱同一本地结果;本地按所选基准换算):此前取 /nongli/time 那份(恒按真太阳时),
	// 选直接时间(缺省)时日界附近农历写成前一天、日柱却是当天。本地给不出(域外年份)才用历法服务那份。
	const localLunar = baziNongli && safeText(baziNongli.month) && safeText(baziNongli.day)
		? `${safeText(baziNongli.yearGZByLunar) ? `${safeText(baziNongli.yearGZByLunar)}年` : ''}${leapPrefix(baziNongli)}${safeText(baziNongli.month)}${safeText(baziNongli.day)}`.trim()
		: '';
	return {
		...pan,
		lunarText: localLunar || (nongli && formatNongliText(nongli)) || pan.lunarText,
		// 真太阳时 与 直接时间 都稳定显示(与所选时间基准无关);随基准变的只是四柱/计算基准 —— 和八字一致
		realSunTime: (baziNongli && safeText(baziNongli.solarTime)) || (nongli && safeText(nongli.birth)) || pan.realSunTime,
		clockTime: (baziNongli && safeText(baziNongli.clockTime)) || pan.clockTime,
		jiedelta: (baziNongli && safeText(baziNongli.jiedelta)) || jieqiDeltaText(nongli) || pan.jiedelta,
		ganzhi: {
			...displayPillars(nongli, baziLocal, pan, options),
			minute: (pan.ganzhi && pan.ganzhi.minute) || '',
		},
	};
}

// 本地引擎读历法服务的四柱(yearJieqi / monthGanZi / dayGanZi / time):换成盘上显示的那份,与计算服务同源。
// 本地引擎自己不排四柱,显示那份缺某柱时仍读传入那份;它只在择日扫描里用,传入的是按直接时间排的公元 1~9999 年农历,与显示同口径
function withDisplayPillars(nongli, baziLocal, options){
	const p = displayPillars(nongli, baziLocal, null, options);
	const patch = {};
	if(p.year){ patch.yearJieqi = p.year; }
	if(p.month){ patch.monthGanZi = p.month; }
	if(p.day){ patch.dayGanZi = p.day; }
	if(p.time){ patch.time = p.time; }
	return Object.keys(patch).length ? { ...(nongli || {}), ...patch } : nongli;
}

// sameMoment(可不传):调用方已按同一时刻、同一口径起好的四柱与农历(择日逐刻扫描),传了就不再起一次
export function calcTaiyi(fields, nongli, options, sameMoment){
	const opt = options || {};
	const baziLocal = sameMoment || buildTaiyiBaziLocal(fields, opt);
	const pan = calcTaiyiPanFromKintaiyi(fields, withDisplayPillars(nongli, baziLocal, opt), opt);
	if(!pan){
		return null;
	}
	// 直接时间=用户输入的钟表时,恒可自 fields 直出;极端年(lunar-js 域外 baziLocal 缺席、
	// 后端 pan 无 clockTime)也不许显示「—」。
	const clockFallback = (fields && fields.date && fields.date.value && fields.time && fields.time.value)
		? `${fields.date.value.format('YYYY-MM-DD')} ${fields.time.value.format('HH:mm:ss')}`
		: '';
	return applyNongliDisplay({
		...pan,
		clockTime: pan.clockTime || clockFallback,
		place: placeOfFields(fields),
		options: buildOptions(opt, pan, nongli),
		palaces: normalizePalaces(pan.palace16),
	}, nongli, baziLocal, opt);
}

function resolveCalculationDateTime(fields, nongli, options){
	const direct = parseFieldsDateTime(fields);
	if(options && options.timeBasis === 'trueSolar'){
		return parseDateTimeText(nongli && nongli.birth) || direct;
	}
	return direct;
}

export function normalizeBackendPan(pan, options, nongli, baziLocal){
	if(!pan){
		return null;
	}
	const opt = options || {};
	return applyNongliDisplay({
		...pan,
		options: buildOptions(opt, pan, nongli),
		palaces: normalizePalaces(pan.palace16),
	}, nongli, baziLocal, opt);
}

// 计算服务给了看得懂的中文原因(如所选流派在这一天之前没有积数)就照说;参数错 / 网络错才说服务不可用
export function taiyiFailReason(e){
	const msg = e && e.message ? `${e.message}` : '';
	return /[\u4e00-\u9fff]/.test(msg) && !/param error|fetch\.failed/.test(msg) ? msg : '本地太乙服务不可用';
}

// 年月计交界 / 日计积日:选了非缺省档才写(缺省档快照逐字不变)。独立太乙页与三式合一页共用这一处
export function taiyiCalibreLines(pan){
	const o = (pan && pan.options) || {};
	const out = [];
	if(o.yearBound === 'lunar' && o.jiStyle !== 5){
		out.push(`年月计交界：${o.yearBoundLabel}（年计积年、月计积月与五福、游神、阳九、百六、太岁禽星同用农历年）`);
	}
	if(o.dayConst === 'literal' && o.jiStyle === 2){
		out.push(`日计积日：${o.dayConstLabel}（统宗、金镜、淘金歌照原常数推，不对日辰；太乙局仍以书中实例为锚）`);
	}
	return out;
}

export function buildTaiyiSnapshotText(pan){
	if(!pan){
		return '';
	}
	const lines = [];
	lines.push('[起盘信息]');
	lines.push(`日期：${pan.dateStr} ${pan.timeStr}`);
	lines.push(...placeSnapshotLines(pan.place));
	if(pan.realSunTime){
		lines.push(`真太阳时：${pan.realSunTime}`);
	}
	if(pan.lunarText){
		lines.push(`农历：${pan.lunarText}`);
	}
	if(pan.jiedelta){
		lines.push(`${pan.jiedelta}`);
	}
	lines.push(`干支：年${pan.ganzhi.year || ''} 月${pan.ganzhi.month || ''} 日${pan.ganzhi.day || ''} 时${pan.ganzhi.time || ''}`);
	lines.push(`命式：${pan.zhao}`);
	lines.push(`起盘方式：${pan.options ? pan.options.styleLabel : ''}`);
	lines.push(`古法公式：${pan.options ? (pan.options.methodLabel || pan.options.accumLabel) : ''}`);
	if(pan.options && pan.options.methodSource && pan.options.methodSource !== '命法不适用'){
		lines.push(`古法出处：${pan.options.methodSource}`);
	}
	lines.push(`时间基准：${pan.options ? pan.options.timeBasisLabel : ''}`);
	lines.push(`换日：${pan.options ? pan.options.daySwitchLabel : ''}`);
	lines.push(...taiyiCalibreLines(pan));
	if(pan.reignYear){
		lines.push(`历史年号：${pan.reignYear}`);
	}
	if(pan.calendarEra || pan.jiyuan){
		lines.push(`太乙纪元：${pan.calendarEra || pan.jiyuan}`);
	}
	lines.push(`命法：${pan.options ? pan.options.sexLabel : ''}`);
	lines.push(`博弈分析：${pan.options ? pan.options.gameTheoryLabel : ''}`);
	lines.push('');
	lines.push('[太乙盘]');
	buildTaiyiSnapshotLines(pan).forEach((line)=>lines.push(line));
	if(pan.sections && pan.sections.length){
		pan.sections.forEach((section)=>{
			lines.push('');
			lines.push(`[${section.title}]`);
			(section.rows || []).forEach((row)=>{
				lines.push(`${row.label}：${formatSnapshotValue(row.value)}`);
			});
		});
	}
	lines.push('');
	lines.push('[十六宫标记]');
	(pan.palace16 || []).forEach((item)=>{
		const txt = item.items && item.items.length > 0 ? item.items.join('、') : '—';
		lines.push(`${item.palace}：${txt}`);
	});
	return lines.join('\n');
}

function formatSnapshotValue(value){
	if(value === undefined || value === null || value === ''){
		return '—';
	}
	if(Array.isArray(value)){
		return value.map((item)=>formatSnapshotValue(item)).filter((item)=>item && item !== '—').join('、') || '—';
	}
	if(typeof value === 'object'){
		return Object.keys(value).map((key)=>{
			const item = formatSnapshotValue(value[key]);
			if(!item || item === '—'){
				return '';
			}
			return `${key}：${item}`;
		}).filter(Boolean).join('；') || '—';
	}
	return `${value}`.replace(/得None/g, '未得').replace(/None/g, '未得');
}

export function getStyleLabel(value){
	if(value === 5){
		return '太乙命法';
	}
	return getTaiyiStyleLabel(value);
}

export function getMethodLabel(value){
	return getTaiyiAccumLabel(value);
}

export function getMethodSource(value){
	const one = METHOD_SOURCE_OPTIONS.find((item)=>item.value === value);
	return one ? one.source : '';
}
