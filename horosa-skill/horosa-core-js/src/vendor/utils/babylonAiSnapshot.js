// utils/babylonAiSnapshot.js —— 巴比伦占星 AI 快照 headless builder(轻依赖:纯逻辑 + request,
// 不 import 任何巴比伦组件,避免把组件链拖进 aiAnalysisContext 饿链)。
// 快照 = 恒星黄道(毕宿锚)盘 + 算术历日 + 七曜清单 + 分至天狼星 + 「位」三法 + 行星神性。

import * as AstroConst from '../constants/AstroConst.js';
import { buildHoroscope } from '../babylon/horoscope.js';
import { babylonSign, BABYLON_PLANETS } from '../divination/data/babylonianData.js';
import { julianDayIndex } from './julianDayIndex.js';

import { kalendertextD, kalendertextK, lonToSchematicDate } from '../babylon/microzodiac.js';
import { lonToSignDeg, sexFormat } from '../babylon/units.js';
// 数理星历 / 吉日历 / 年历预测 三段(默认关候选段)所需纯函数与资料表(与三页签同源)。
import { jupiterSeriesA, saturnSeriesA, marsSeriesA, mercurySeriesA, venusSeriesA, jupiterSeriesB, lunarPhiSeq, lunarBSeq, dayLengthC, cPrime, lunarFSeqA } from '../babylon/mathAstro.js';
import { GOAL_YEAR, LUNAR_SIX, NOTES, SAROS, HEMEROLOGY, EAE, PERIOD_RELATIONS, DATE_CONSTANTS, BABYLON_SIGNS } from '../divination/data/babylonianData.js';
import { MONTHS } from '../babylon/calendar.js';
import { classicalBackendOverridesFromFields, chartOrbOverridesFromFields } from './classicalChartGlobals.js';

import { babylonPunct } from '../babylon/punct.js';

// 出生 ±183 日窗口的实算历象(朔望/邻近食;/astroextra/ephemeris)。
// 公元 1 年前(远古纪元)不请求 —— 历日串口径不一,图式方案照常显示。
export const EPHEM_MIN_JDN = 1721426;
// 指定历日的日/月升落(供 NA/KUR 实算;单日窗口)
// 满月日 NA = 日出→月落;残月晨 KUR = 月出→日出(单位 UŠ = 4 分钟;仅当次序成立时给值)
export function usBetween(fromJd, toJd){
	if(!Number.isFinite(fromJd) || !Number.isFinite(toJd)){ return null; }
	const us = (toJd - fromJd) * 24 * 60 / 4;
	return (us > 0 && us < 90) ? Math.round(us * 10) / 10 : null;   // 时距合理域(<6h)
}
// 食的类型(后端给英文键);认不得的原样给
const ECLIPSE_TYPE_CN = { total: '全食', annular: '环食', hybrid: '全环食', partial: '偏食', penumbral: '半影食' };
// 由 ephemeris 结果整理「Lunar Three 与邻近食」(纯函数,jest 可测)
export function digestBabylonEphemeris(ephem, birthJdn2){
	if(!ephem){ return null; }
	const phases = (ephem.lunarPhases || []).filter((p) => p.phase === 'Full Moon' || p.phase === 'New Moon');
	const byNear = (arr) => arr.slice().sort((a, b) => Math.abs(a.jd - birthJdn2) - Math.abs(b.jd - birthJdn2));
	const fullBefore = byNear(phases.filter((p) => p.phase === 'Full Moon' && p.jd <= birthJdn2))[0] || null;
	const newNear = byNear(phases.filter((p) => p.phase === 'New Moon'))[0] || null;
	const ecl = byNear(ephem.eclipses || []).slice(0, 2).map((e) => ({
		date: e.date,
		kind: e.type === 'solar_eclipse' ? '日食' : '月食',
		sub: ECLIPSE_TYPE_CN[e.eclipseType] || e.eclipseType || '',
		digit: e.digit,          // 食分(finger,月/日径 1/12)—— 与楔文口径同构
		sign: e.sign,
		before: e.jd < birthJdn2,
	}));
	return { fullBefore, newNear, eclipses: ecl };
}

// 恒星黄道(毕宿锚)排盘参数:仅覆盖 zodiacal/siderealAyanamsa,余随生辰。
export function babylonChartParams(fields){
	if(!fields || !fields.date || !fields.date.value){ return null; }
	const v = (k, d) => (fields[k] && fields[k].value !== undefined ? fields[k].value : d);
	return {
		date: fields.date.value.format('YYYY/MM/DD'),
		time: fields.time && fields.time.value ? fields.time.value.format('HH:mm:ss') : '12:00:00',
		ad: v('ad', 1),
		zone: v('zone', '+08:00'),
		lat: v('lat', ''),
		lon: v('lon', ''),
		gpsLat: v('gpsLat', ''),
		gpsLon: v('gpsLon', ''),
		hsys: v('hsys', 0),
		zodiacal: 1,
		siderealAyanamsa: 'aldebaran_15tau',
		tradition: 1,
		strongRecption: v('strongRecption', 0),
		simpleAsp: v('simpleAsp', 0),
		virtualPointReceiveAsp: v('virtualPointReceiveAsp', 0),
		predictive: 0,
		name: v('name', ''),
		pos: v('pos', ''),
		// 古典设置单源接入(/chart 全吃;条件发送=默认态字节不变)。
		...classicalBackendOverridesFromFields(fields),
		...chartOrbOverridesFromFields(fields),
	};
}

const OBJ_KEYS = {
	[AstroConst.MOON]: 'moon', [AstroConst.SUN]: 'sun', [AstroConst.JUPITER]: 'jupiter',
	[AstroConst.VENUS]: 'venus', [AstroConst.MERCURY]: 'mercury', [AstroConst.SATURN]: 'saturn', [AstroConst.MARS]: 'mars',
};
export function chartToLons(chartObj){
	const inner = chartObj && chartObj.chart ? chartObj.chart : (chartObj || {});
	const out = {};
	(inner.objects || []).forEach((o) => {
		const k = OBJ_KEYS[o.id];
		if(k && Number.isFinite(Number(o.lon))){ out[k] = Number(o.lon); }
	});
	return out;
}

// 出生 JDN:DateTime 实例走权威 getOnlyDateNum;moment 形态回退 julianDayIndex 同轴。
export function babylonBirthJdn(fields){
	if(!fields || !fields.date || !fields.date.value){ return null; }
	const d = fields.date.value;
	if(typeof d.getOnlyDateNum === 'function'){ return d.getOnlyDateNum(); }
	if(typeof d.year === 'function'){
		const adv = Number(fields.ad && fields.ad.value);
		const signedYear = adv < 0 ? -Math.abs(d.year()) : Math.abs(d.year());
		return julianDayIndex(signedYear, d.month() + 1, d.date());
	}
	return null;
}

function degMin(deg){
	const d = Math.floor(deg);
	const m = Math.round((deg - d) * 60);
	return m >= 60 ? `${d + 1}°0′` : `${d}°${m}′`;
}
const EN_SIGN_CN = { Aries: '白羊', Taurus: '金牛', Gemini: '双子', Cancer: '巨蟹', Leo: '狮子', Virgo: '处女', Libra: '天秤', Scorpio: '天蝎', Sagittarius: '射手', Capricorn: '摩羯', Aquarius: '水瓶', Pisces: '双鱼' };
function zhSign(en){ return EN_SIGN_CN[en] || en || ''; }

// ── 三页签候选段(默认关):数理星历 / 吉日历 / 年历预测 ─────────────────────────
// 与 BabylonEphemeris / BabylonHemerology / BabylonAlmanac 三页签同一纯函数与资料表;bab 缺则整段不产。
function babSignDeg(lon){
	const { sign, deg } = lonToSignDeg(lon);
	const sg = BABYLON_SIGNS[sign - 1];
	return `${sg ? sg.cn : sign} ${sexFormat(deg, { frac: 1 })}°`;
}
export function buildBabylonEphemerisSection(bab, lons, opts){
	if(!bab){ return []; }
	const o = opts || {};
	const L = lons || {};
	const useB = (o.ephemerisSource || 'swiss') === 'systemB';
	const STEPS = 8;
	const out = ['[数理星历]', `（五星会合现象序列自本盘恒星黄经推演 ${STEPS} 步:System A 阶梯函数;木星${useB ? '按 System B 锯齿函数' : '按 System A'};真实古星历以观测现象为锚。月亮多列取前 6 行）`];
	const PL = [
		['jupiter', '木星', (a)=>(useB ? jupiterSeriesB(a, STEPS) : jupiterSeriesA(a, STEPS)), useB ? 'System B' : 'System A'],
		['saturn', '土星', (a)=>saturnSeriesA(a, STEPS), 'System A'],
		['mars', '火星', (a)=>marsSeriesA(a, STEPS), 'System A'],
		['venus', '金星', (a)=>venusSeriesA(a, 'el', STEPS), 'System A·昏末见 Ω'],
		['mercury', '水星', (a)=>mercurySeriesA(a, 'mf', STEPS), 'System A·晨初见 Γ'],
	];
	PL.forEach(([key, cn, fn, sys])=>{
		const anchor = L[key] !== undefined && L[key] !== null ? Number(L[key]) : null;
		if(anchor === null || !Number.isFinite(anchor)){ return; }
		let ser = null;
		try{ ser = fn(anchor); }catch(e){ ser = null; }
		if(!ser || !ser.length){ return; }
		const period = PERIOD_RELATIONS.find((p)=>p.planet === key);
		const dc = DATE_CONSTANTS.find((p)=>p.planet === key);
		const head = [`◆ ${cn}（${sys}）`];
		if(period){ head.push(`周期 Π=${period.Pi} 现象·Z=${period.Z} 黄道回·Y=${period.Y} 年;均会合弧 ${period.arc}(=${period.arcDec}°)`); }
		if(dc){ head.push(`日期常数 c=${dc.c} tithi·整月基数 ${dc.baseMonths} 月`); }
		out.push(head.join('；'));
		out.push('| # | 黄经 | 宫位 | 会合弧 Δλ | 间隔 Δt |');
		out.push('| --- | --- | --- | --- | --- |');
		ser.forEach((r, i)=>{
			out.push(`| ${i + 1} | ${r.lon.toFixed(2)}° | ${babSignDeg(r.lon)} | ${r.w !== undefined ? sexFormat(r.w, { frac: 2 }) + '°' : '—'} | ${r.months !== undefined ? `${r.months} 月 + ${sexFormat(r.tithi, { frac: 2 })} t` : '—'} |`);
		});
	});
	// 月亮多列(逐朔望):Φ / B 太阳黄经 / C 昼长 / C′ / F 月速
	try{
		const n = 6;
		const phi = lunarPhiSeq(n);
		const lonsSun = lunarBSeq(L.sun || 0, n);
		const f = lunarFSeqA(n);
		out.push('◆ 月亮多列星历（逐朔望，前 6 行）');
		out.push('| 行 | Φ(UŠ) | B 太阳黄经 | 太阳月速 | C 昼长(UŠ) | C′ | F 月速(°/日) |');
		out.push('| --- | --- | --- | --- | --- | --- | --- |');
		let prevC = null;
		for(let i = 0; i < n; i++){
			const c = dayLengthC(lonsSun[i].lon, o.solstice === 'B8' ? 8 : 10);
			const cp = prevC === null ? null : cPrime(prevC, c);
			out.push(`| ${i + 1} | ${sexFormat(phi[i], { frac: 2, intGroups: true })} | ${babSignDeg(lonsSun[i].lon)} | ${sexFormat(lonsSun[i].w, { frac: 2 })} | ${c.toFixed(1)} | ${cp === null ? '—' : cp.toFixed(2)} | ${sexFormat(f[i], { frac: 2 })} |`);
			prevC = c;
		}
	}catch(e){ /* 月列失败不影响五星 */ }
	return out.length > 2 ? out : [];
}

export function buildBabylonHemerologySection(bab){
	if(!bab || !bab.babylonianDate){ return []; }
	const bd = bab.babylonianDate;
	const day = Number(bd.day);
	const monthLen = bab.monthLen === 29 ? 29 : 30;
	const mon = bd.month || {};
	const out = ['[吉日历]'];
	out.push(`出生月:${mon.akk || ''}(${mon.cn || ''})· ${monthLen} 日;出生日:第 ${day} 日${day === 14 ? '（理想满月日）' : ((day === 13 || day === 15 || day === 16) ? '（满月落此为凶之日）' : '')}。月始于日落后新月牙首见;日始于日落;昼夜各三更。`);
	out.push(`十二月序:${MONTHS.map((m)=>`${m.n}·${m.akk}`).join(' ')};19 年 7 闰:周期第 3,6,8,11,14,17,19 年;第 17 年闰六月,其余闰十二月。`);
	if(HEMEROLOGY.iqqurIpus){ out.push(`月宜忌汇编（「他拆毁、他建造」）:${HEMEROLOGY.iqqurIpus}`); }
	if(HEMEROLOGY.babylonianAlmanac){ out.push(`逐日吉凶历:${HEMEROLOGY.babylonianAlmanac.replace(/^逐日吉凶历：/, '')}`); }
	const fullMoon = EAE.examples.filter((e)=>`${e.type || ''}`.indexOf('满月') >= 0);
	if(fullMoon.length){
		out.push(`诞生月吉凶（诞生预兆链）:${fullMoon.map((e)=>`${e.text}`.replace(/。$/, '')).join('；')}；「生于某月」之吉凶底料出自月宜忌传统。`);
	}
	if(HEMEROLOGY.links){ out.push(`医疗吉日链:${HEMEROLOGY.links}`); }
	return out;
}

export function buildBabylonAlmanacSection(bab){
	if(!bab || !bab.babylonianDate){ return []; }
	const seYear = Number(bab.babylonianDate.seYear);
	const out = ['[年历预测]', '（目标年周期法:自 Y−周期 年的观测档案取各天体现象与位置 → 施小修正 → 汇为来年逐月预测摘要）'];
	out.push('| 天体 | 周期(年) | ±1 日精度 | 备注 |');
	out.push('| --- | --- | --- | --- |');
	GOAL_YEAR.forEach((g)=>{
		out.push(`| ${g.cn} | ${(g.periods || []).join(' / ')} | ${g.accuracy || '—'} | ${g.note || ''} |`);
	});
	if(Number.isFinite(seYear)){
		out.push(`本盘目标年取数（S.E.${seYear}）:${GOAL_YEAR.map((g)=>`${g.cn} ← S.E.${(g.periods || []).map((p)=>seYear - p).join(' 与 S.E.')} 年之档案`).join('；')}`);
	}
	out.push(`Lunar Six（朔望六时距,单位 UŠ）:${LUNAR_SIX.map((l)=>`${l.cune}(${l.phase}):${l.def}`).join('；')}${NOTES.lunarSix ? `（${NOTES.lunarSix}）` : ''}`);
	out.push(`月与食（Saros）:月之目标年周期 = 18 年 = 223 朔望月 = 1 Saros;${SAROS.days || ''}${SAROS.exeligmos ? `；${SAROS.exeligmos}` : ''}。`);
	return out;
}

// bab(buildHoroscope 结果)→ 快照文本(段名与 AI 导出 preset 对齐)
export function buildBabylonSnapshotText(bab, opts){
	if(!bab){ return ''; }
	const o = opts || {};
	const lines = [];
	lines.push('[起盘信息]');
	// 兜底串锚:'现代实位·A 规范' 必须与 babylonSchools swissA10(默认档).cn 逐字一致
	// (挂载有齿轮时上游已传 schemeCn=真实档名;无齿轮=默认档,此兜底即默认档名的事实标注)。
	lines.push(`技法:巴比伦占星(美索不达米亚天象体系);坐标:恒星黄道 · 毕宿锚(Aldebaran=金牛15°);派系:${o.schemeCn || '现代实位·A 规范'};分至规范:${o.solstice === 'B8' ? '春分白羊 8°' : '春分白羊 10°'}。`);
	// 纪元显示(seleucid/arsacid)与页面读数区 eraText 同构;此前齿轮 babylonEra 透传到此却无一处消费。
	const seYear = bab.babylonianDate && Number.isFinite(Number(bab.babylonianDate.seYear)) ? Number(bab.babylonianDate.seYear) : null;
	if(seYear !== null){ lines.push(`纪元:${o.era === 'arsacid' ? `安息纪元 ${seYear - 64} 年` : `塞琉古纪元 S.E.${seYear} 年`}`); }
	lines.push(`出生历日(算术历):${bab.babylonianDateText};19 年周期第 ${bab.babylonianDate.cycleYear} 年;该月${bab.monthLen === 30 ? '满(30 日)' : '缺(29 日)'}。算术历与逐月观测实历可差 ±1–2 日。`);
	lines.push('本体系无十二宫位、无相位、无上升点——星盘为数据清单,解读装置为「位」(三分+日段)与行星神性吉凶。');
	lines.push('');
	lines.push('[七曜按宫]');
	lines.push('固定序 月-日-木-金-水-土-火(吉→中→凶编排序,非空间序):');
	bab.rows.forEach((r) => {
		if(r.missing){ return; }
		const si = r.signInfo || {};
		const marks = [];
		if(r.combust){ marks.push('已没 ŠÚ(与日同,不可见)'); }
		if(r.inExalt){ marks.push('在其秘密之屋(旺宫)'); }
		if(r.inOwnTrip){ marks.push('在其本三分之宫'); }
		lines.push(`${r.cn}:${si.cn || ''} ${degMin(r.deg)}(${si.cune || ''});${r.nature}${marks.length ? ';' + marks.join(';') : ''}`);
	});
	lines.push('');
	lines.push('[分至天狼星]');
	const u = bab.uruk && bab.uruk.text ? bab.uruk.text : {};
	lines.push(`该年图式方案(19 年周期):春分 ${u.ve || '—'};夏至 ${u.ss || '—'};秋分 ${u.ae || '—'};冬至 ${u.ws || '—'}。`);
	lines.push(`天狼星:偕日升 ${u.siriusRise || '—'};偕日没 ${u.siriusSet || '—'}(图式推得,非实测)。`);
	// 实算历象(可得时并入本段:手册模板 (c)(e) 项——Lunar Three 与邻近食;不新增段名,零段表迁移)
	const dg = o.ephemDigest;
	if(dg){
		if(dg.fullBefore){ lines.push(`出生前最近满月:${dg.fullBefore.date}(月在${zhSign(dg.fullBefore.sign)})${dg.na ? `,该日 NA(日出→月落)≈ ${dg.na} UŠ` : ''};最近新月:${dg.newNear ? dg.newNear.date : '—'}${dg.kur ? `,残月晨 KUR(月出→日出)≈ ${dg.kur} UŠ` : ''}。`); }
		if(dg.eclipses && dg.eclipses.length){
			lines.push(`出生邻近之食:${dg.eclipses.map((e) => `${e.date} ${e.kind}${e.sub ? '·' + e.sub : ''}${e.digit ? `(食分 ${e.digit} 指)` : ''}${e.before ? '(生前)' : '(生后)'}`).join(';')}。`);
		}
	}
	lines.push('');
	lines.push('[位三法]');
	const bn = bab.bitNisirti || {};
	lines.push(`① 近生分至月三分主:${bn.bySolsticeMonth ? `${bn.bySolsticeMonth.lordCn}(组 ${bn.bySolsticeMonth.cn})` : '—'}。`);
	const ownTrip = bab.rows.filter((r) => !r.missing && r.inOwnTrip).map((r) => r.cn);
	lines.push(`② 行星实宫三分:${ownTrip.length ? ownTrip.join('、') + '——兴旺、平安之位' : '本盘无行星落其本三分'}。`);
	lines.push(`③ 生日日段主:第 ${bab.babylonianDate.day} 日 → ${bn.byDaySegment ? bn.byDaySegment.cn + '星段' : '—'}。`);
	lines.push('「位」为三分+日段方案,非希腊宫位;楔文旺位只给宫,度数属希腊叠加。');
	lines.push('');
	lines.push('[行星神性]');
	bab.rows.forEach((r) => {
		if(r.missing){ return; }
		const p = BABYLON_PLANETS.find((x) => x.key === r.key) || {};
		lines.push(`${r.cn}:${r.god}${r.number ? `(圣数 ${r.number})` : ''} · ${r.nature} · ${p.note || ''}`);
	});
	if(bab.land){
		const side = `${bab.land.dir}方`;
		lines.push(`出生月所主之国(月食地理):${bab.land.land}${`${bab.land.land}`.indexOf(side) >= 0 ? '' : `(${side})`}。`);   // 国名里已带方位的(如 Amurru)不再重写
	}
	// [微黄道] 月/日两点的 144 微段定位(×12/×13/×277 三联),与微黄道页同一套纯函数;
	// 无点位(缺盘)则整段不产,零空段。
	const mzRows = ['moon', 'sun']
		.map((k) => bab.rows.find((r) => r.key === k))
		.filter((r) => r && !r.missing && r.lon !== undefined && r.lon !== null);
	if(mzRows.length){
		lines.push('');
		lines.push('[微黄道]');
		lines.push(`十二分变体:${o.dodecaVariant === 'A' ? 'A(加于宫起点)' : 'B(加于点本身/楔文)'};微段 = 2;30°,全周 144 段。`);
		mzRows.forEach((r) => {
			const dd = r.dodeca || {};
			const micro = babylonSign(dd.microSign) || {};
			const d13 = lonToSignDeg(kalendertextD(r.lon));
			const s13 = babylonSign(d13.sign) || {};
			const dt = lonToSchematicDate(kalendertextK(r.lon));
			lines.push(`${r.cn}:${(r.signInfo || {}).cn || ''} ${degMin(r.deg)} → ×12 微宫 ${micro.cn || dd.microSign || '—'};×13 图式月位 ${s13.cn || ''} ${degMin(d13.deg)};×277 历日 第${dt.M}月第${Math.round(dt.d)}日。`);
		});
	}
	// 三页签候选段(默认关,导出/挂载段表按需勾选):数理星历(需 o.lons 五星恒星黄经锚)/吉日历/年历预测。
	[buildBabylonEphemerisSection(bab, o.lons, o), buildBabylonHemerologySection(bab), buildBabylonAlmanacSection(bab), buildBabylonSkySection(o.skyTables)].forEach((sec)=>{
		if(sec && sec.length){ lines.push(''); lines.push(...sec); }
	});
	return babylonPunct(lines.join('\n'));
}

// ── 天象实算:七曜所行三道、ziqpu 星钟、目标年取数(后端 /astroextra/babylontables 实算;页面与挂载同一入口) ──
const SKY_PLANET_CN = { Sun: '日', Moon: '月', Mercury: '水', Venus: '金', Mars: '火', Jupiter: '木', Saturn: '土' };
const PATH_CN = { Anu: 'Anu 道(中)', Enlil: 'Enlil 道(北)', Ea: 'Ea 道(南)' };
export const babylonDegText = (v)=>{
	const n = Number(v);
	if(!Number.isFinite(n)){ return '—'; }
	const t = Math.round(Math.abs(n) * 60);   // 先取整到分再拆,免得出 60′
	return `${n < 0 ? '−' : '+'}${Math.floor(t / 60)}°${String(t % 60).padStart(2, '0')}′`;
};
export const beruText = (b)=>{ if(!b){ return '—'; } const t = Math.round(b.minutes); return `${b.beru} bēru ${b.us} UŠ(${Math.floor(t / 60)}h${String(t % 60).padStart(2, '0')}m)`; };
const PHENOMENON_CN = {
	inferiorConjunction: '下合(不可见)', superiorConjunction: '上合(不可见)', conjunction: '合日(不可见)', opposition: '冲日',
	morningStation: '晨留', eveningStation: '夕留', firstStation: '初留', secondStation: '次留',
	morningFirst: '晨始见', morningLast: '晨末见', eveningFirst: '夕始见', eveningLast: '夕末见',
};
export const BABYLON_PHENOMENON_CN = PHENOMENON_CN;

// 后端时刻串 'YYYY-MM-DD HH:MM:SS',公元前带负号('-0501-12-27 14:25:34')。按位置切片会把负号年切坏
// ('-04-02 00:0' / '-0501-12-27 14:2'),这里按正则拆,年份照原样保留负号。认不出时原样返回。
const STAMP_RE = /^\s*(-?\d{1,6})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})/;
const pad2 = (v)=>String(v).padStart(2, '0');
/** 'YYYY-MM-DD HH:MM'(到分钟;公元前保留负号)。 */
export function babylonStampMinute(text){
	const m = STAMP_RE.exec(`${text === undefined || text === null ? '' : text}`);
	return m ? `${m[1]}-${pad2(m[2])}-${pad2(m[3])} ${pad2(m[4])}:${m[5]}` : `${text || '—'}`;
}
/** 'MM-DD HH:MM'(星钟下次过中天离出生不到一天,年份不写)。 */
export function babylonMonthDayMinute(text){
	const m = STAMP_RE.exec(`${text === undefined || text === null ? '' : text}`);
	return m ? `${pad2(m[2])}-${pad2(m[3])} ${pad2(m[4])}:${m[5]}` : `${text || '—'}`;
}

// 周期现象一颗星的「出生时可见」说明(页面与快照同一句)。
// 每个会合周期各只有一次始见、一次末见;高纬夏夜天不够黑时会推迟到离日 40° 以外才发生(delayed),仍是那一次。
// visibleByTwilight:出生前最后一次始见 / 末见就是这样推迟的;twilight:本窗口内推迟的次数。
export function babylonVisibilityNote(p){
	if(!p){ return ''; }
	if(p.polar){ return '纬度超过 65°,只列合、冲、留'; }
	if(p.visible === null || p.visible === undefined){ return '出生时可见度未算出'; }
	let text = `出生时${p.visible ? '可见' : '不可见'}(自 ${babylonStampMinute(p.since)}${p.visibleByTwilight ? ';这一次因高纬夏夜天光推迟到离日 40° 以外' : ''})`;
	const n = Number(p.twilight);
	if(Number.isFinite(n) && n > 0){ text += `;本窗口有 ${n} 次始见 / 末见因高纬夏夜天光推迟(离日 40° 以外)`; }
	return text;
}
export const BABYLON_SKY_PATH_CN = PATH_CN;
export const BABYLON_SKY_PLANET_CN = SKY_PLANET_CN;

export function buildBabylonSkySection(sky){
	if(!sky || !Array.isArray(sky.paths)){ return []; }
	const out = ['[天象实算]'];
	out.push(`七曜所行之道(赤纬 ±17° 内为 Anu 道):${sky.paths.map((r)=>`${SKY_PLANET_CN[r.id] || r.id} ${babylonDegText(r.decl)} ${PATH_CN[r.path] || r.path} 距道界 ${Math.abs(Number(r.margin)).toFixed(2)}°`).join(';')}`);
	const zq = sky.ziqpu && sky.ziqpu.rows;
	if(Array.isArray(zq) && zq.length){
		const now = zq.find((r)=>r.state === 'now');
		const next = zq.find((r)=>r.state === 'next');
		out.push(`ziqpu 星钟:最近过中天 ${now ? `${now.name}(${now.star})已过 ${beruText(now.ago)}` : '—'};下一颗 ${next ? `${next.name}(${next.star})还有 ${beruText(next.in)},约 ${next.next}` : '—'}`);
	}
	const goal = sky.goalYear;
	if(Array.isArray(goal) && goal.length){
		out.push(`目标年取数:${goal.map((r)=>`${SKY_PLANET_CN[r.id] || r.id}${r.years ? ` −${r.years} 年` : ' −223 月'}(${`${r.date}`.split(' ')[0]})黄经差 ${Number(r.dl).toFixed(2)}° 距日差 ${Number(r.de).toFixed(2)}°`).join(';')}`);
	}
	const ph = sky.phenomena;
	if(Array.isArray(ph) && ph.length){
		out.push(`周期现象(出生前后各一个会合周期;高纬夏夜推迟到离日 40° 以外的始见末见照列,标「高纬推迟」):${ph.map((p)=>{
			const last = (p.events || []).find((e)=>e.state === 'last');
			const next = (p.events || []).find((e)=>e.state === 'next');
			const vis = p.polar ? '高纬不算可见度' : babylonVisibilityNote(p);
			const at = (e)=>(e ? `${PHENOMENON_CN[e.kind] || e.kind}${e.delayed ? '(高纬推迟)' : ''} ${`${e.date}`.split(' ')[0]}` : '—');
			return `${SKY_PLANET_CN[p.id] || p.id} ${vis},前 ${at(last)},后 ${at(next)}`;
		}).join(';')}`);
	}
	return out;
}

// 命盘挂载 headless 复算入口(record→fields 已由调用侧 buildFieldObject 完成)
