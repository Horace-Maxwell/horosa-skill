// 七政「天星择日」双轮 · 双列表行与快照正文(单源):页面右下双列表(GuoLaoElectionTable)与 AI 快照 [天星择日双轮] 同一份取数。
// 静盘列 = 黄道宫内度(取流年盘同源);动盘列 = 山分度 + 地平上下;态 = 殿旺喜庙(规则层)/ 逆 / 平。
import { MOIRA_PLANET_DEFS } from './moiraWheelDefs.js';
import { mountainPosition, applyDeclination, quickWheelAz, shanNameAt } from './electionCore.js';

const SIGN_CN = ['戌', '酉', '申', '未', '午', '巳', '辰', '卯', '寅', '丑', '子', '亥'];
// 黄道星座序 0=白羊 → 地支镜像(白羊=戌…与盘面 DIGNITY 同源)
export function eclToBranchText(lon){
	const v = ((Number(lon) % 360) + 360) % 360;
	const sign = Math.floor(v / 30);
	const inDeg = v - sign * 30;
	const deg = Math.floor(inDeg);
	const minute = Math.floor((inDeg - deg) * 60);
	return `${String(deg).padStart(2, '0')}${SIGN_CN[sign]}${String(minute).padStart(2, '0')}`;
}

// 庙旺殿喜=good(得地) / 失垣落陷=weak(失力) / 平·顺=plain(平和)。先判失力再判得力(「失垣」含「垣」防误命中)。
export function dignityTone(text){
	const t = `${text || ''}`;
	if(/失垣|落陷|陷|落|弱|难/.test(t)){ return 'weak'; }
	if(/入垣|升殿|庙|旺|得地|喜/.test(t)){ return 'good'; }
	return 'plain';
}

// 双列表行:{ id, label, staticText, dynText, above, dignity, retrograde }
export function guolaoElectionRows({ electionData, transitChartObj, moiraRules, election, declination }){
	const data = electionData || {};
	const planets = Array.isArray(data.planets) ? data.planets : [];
	const ele = election || {};
	const quick = ele.dynMode === 'quick';
	const cusps = quick && data.housesBySystem ? (data.housesBySystem[ele.hsys] || data.housesBySystem.A) : null;
	const dignityById = {};
	((moiraRules && moiraRules.planets) || []).forEach((row)=>{ if(row && row.id != null){ dignityById[row.id] = row.dignity; } });
	const chartObjects = (transitChartObj && transitChartObj.chart && transitChartObj.chart.objects) || [];
	const labelToAstroId = {};
	MOIRA_PLANET_DEFS.forEach((def)=>{ labelToAstroId[def.label] = def.id; });
	return planets.map((pl)=>{
		const dynAzRaw = quick ? quickWheelAz(pl.lonTropical, cusps || []) : pl.azimuth;
		const dynAz = applyDeclination(dynAzRaw, ele.ziZheng === 'magnetic' ? 'magnetic' : 'true', Number(declination) || 0);
		const mp = mountainPosition(dynAz, ele.plate || 'di');
		const astroId = labelToAstroId[pl.label];
		const chartObj = chartObjects.find((o)=>o && o.id === astroId);
		const staticLon = chartObj && Number.isFinite(Number(chartObj.lon)) ? Number(chartObj.lon) : pl.lonTropical;
		return {
			id: pl.id, label: pl.label,
			staticText: eclToBranchText(staticLon),
			dynText: mp.text,
			above: Number(pl.altitudeTrue) >= 0,
			dignity: astroId !== undefined ? (dignityById[astroId] || null) : null,
			retrograde: !!pl.retrograde,
		};
	});
}

const PLATE_CN = { tian: '天盘', di: '地盘', ren: '人盘' };
const LIFE_CN = { sunrise: '日出立命', noon: '正午立命', sunset: '日落立命' };
// 快照正文 [天星择日双轮](与页面双列表同一行数据);没有行(端点不可达)= ''
export function buildGuolaoElectionSnapshotText({ rows, election, declination, at, lifeMode }){
	const list = Array.isArray(rows) ? rows : [];
	if(!list.length){ return ''; }
	const ele = election || {};
	const zs = ((Number(ele.zuoShanDeg) || 0) % 360 + 360) % 360;
	const plate = PLATE_CN[ele.plate] ? ele.plate : 'di';
	const north = ele.ziZheng === 'magnetic' ? `磁北(磁偏 ${(Number(declination) || 0).toFixed(2)}°)` : '正北';
	const out = ['[天星择日双轮]'];
	if(at){ out.push(`择时时刻:${at}`); }
	out.push(`动盘:${ele.dynMode === 'quick' ? `黄道动盘(分宫 ${ele.hsys || 'P'})` : '地平动盘'} · 子正:${north} · 二十四山:${PLATE_CN[plate]} · ${LIFE_CN[lifeMode] || LIFE_CN.sunrise}`);
	out.push(`座山:${zs.toFixed(1)}° ${shanNameAt(zs, plate)}山`);
	out.push('| 星 | 黄道静盘 | 动盘 | 态 |');
	out.push('| --- | --- | --- | --- |');
	list.forEach((r)=>{
		const state = [r.dignity, r.retrograde ? '逆' : ''].filter(Boolean).join('·') || '平';
		out.push(`| ${r.label} | ${r.staticText} | ${r.dynText}${r.above ? '(地平上)' : '(地平下)'} | ${state} |`);
	});
	return out.join('\n');
}
