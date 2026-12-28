// 逐时辰扫描引擎(纯前端零 HTTP)——hourlyScanEngine 外壳第三实例。
// 供数链:buildLocalNongliLite + liteToTaiyiNongli 适配(lite 的 nongli 键形与生产
// fetchPreciseNongli 不同构:year=中文年非干支、无 monthGanZi/dayGanZi——parity 首跑实抓
// 计神合神恒空+阴阳遁误判,适配后五锚判定面对齐) + calcTaiyi(太乙页同一本地引擎,
// TaiYiCore 706 行纯 JS;与后端 kentang 的 parity 由 taiyiLocalParity 五锚金标看守)。
// 🔴 style 恒 3(时计太乙):命法档(5)按生辰非候选时刻,不是择日扫描对象(定谳);
//   tn(古法公式)/晚子时档全参数可调(与太乙页同枚举;tenching/rotation 两死键已随 Q-101 剔除)。
// plateKey=白名单(Z0 裁定:applyNongliDisplay 挂 clockTime/realSunTime 逐分钟回显字段,
// hash 整 pan=逐分钟成行爆炸)——只取 16 宫布局+局+三算+诸神落宫。
import { defaultAfter23NewDay, defaultLateZiHourUseNextDay } from '../../bazi/dayBoundary.js';
import { buildLocalNongliLite, attachClockTimes } from '../../bazi/baziLunarLocal.js';
import { zeriLocalFastEnabled } from '../../utils/perfFlags.js';
import { calcTaiyi } from '../../taiyi/TaiYiCalc.js';
import { applyTaiyiSchool } from '../../taiyi/core/taiyiSchool.js';
import { TAIYI_CONDITION_TYPES, makeTaiyiZeriEvalCtx } from './taiyiZeriConditionTypes.js';
import { makeHourlyScanEngine } from './hourlyScanEngine.js';
import { TAIYI_ZERI_LOCKED } from './zeriPageCalibre.js';

export const TAIYI_MAX_TOTAL_HITS = 1000;
export const TAIYI_MAX_SPAN_DAYS_TOTAL = 1830;

// lite → 太乙引擎 nongli 形(生产 fetchPreciseNongli 同构面;键谱=TaiYiCore buildGanZhi/
// getAccNum/extractCurrentJieqi 的消费集)。
export function liteToTaiyiNongli(lite){
	if(!lite || !lite.bazi){
		return null;
	}
	const fc = lite.bazi.fourColumns || {};
	const nl = lite.bazi.nongli || {};
	const gz = (k)=>(fc[k] && (fc[k].ganzi || fc[k].ganZhi)) || '';
	return {
		year: gz('year'),
		yearJieqi: gz('year'),	// 四柱年柱=立春界干支(太岁/计神链)
		monthGanZi: gz('month'),
		dayGanZi: gz('day'),
		time: gz('time'),
		monthInt: nl.monthNum,
		dayInt: nl.dayNum,
		jieqi: nl.jieqi,
		jiedelta: nl.jiedelta,	// 阴阳遁按节气切(冬夏至界)——lunar-js 全 24 气在此
		birth: nl.birth || '',
	};
}

// 上面那份四柱与太乙引擎自己要起的那份,时刻、时区、日界、时基全同 —— 直接给它,一刻只起一次。
// 地点参数里带了南半球月令 / 交节比较 / 命宫起法的(太乙引擎起四柱不看这几项),照旧由引擎自己起
function sameMomentOf(lite, geoParams, dateStr, timeStr){
	const g = geoParams || {};
	if(!zeriLocalFastEnabled() || g.southMonth || g.jieqiFrame || g.minggongMethod){
		return null;
	}
	attachClockTimes(lite.bazi.nongli, { date: dateStr, time: timeStr, zone: g.zone });
	return lite;
}

// 单时刻起盘:pan=calcTaiyi 产物(applyTaiyiSchool 过流派五轴——与太乙页同链)。
export function computeTaiyiScanPan(geoParams, options, dateStr, timeStr){
	const o = options || {};
	const lite = buildLocalNongliLite({
		...geoParams,
		date: dateStr,
		time: timeStr,
		gender: 1,
		timeAlg: 1,	// 太乙时基:direct=钟表时(trueSolar 档见下 timeBasis 说明)。后端 kentang 太乙同为钟表口径——taiyiLocalParity 六锚「判定面逐键==后端」恒绿即制度证据(口径若分叉,任意锚时刻必红);两链无 EoT 面,无骑线窗。
		after23NewDay: o.after23NewDay !== undefined ? o.after23NewDay : defaultAfter23NewDay(),
		lateZiHourUseNextDay: o.lateZiHourUseNextDay !== undefined ? o.lateZiHourUseNextDay : defaultLateZiHourUseNextDay(),
	});
	const nongli = liteToTaiyiNongli(lite);
	if(!nongli){
		return null;
	}
	const fields = {
		date: { value: { format: ()=>dateStr } },
		time: { value: { format: ()=>timeStr } },
		zone: { value: (geoParams && geoParams.zone) || '+08:00' },
	};
	const pan = calcTaiyi(fields, nongli, {
		style: TAIYI_ZERI_LOCKED.style.value,	// 恒时计(定谳;择日内嵌页该控件锁定)
		tn: o.tn !== undefined ? o.tn : 0,
		sex: '男',
		timeBasis: TAIYI_ZERI_LOCKED.timeBasis.value,	// 扫描恒钟表时(真太阳时档=后端星历,本地无;择日内嵌页该控件锁定)
		after23NewDay: o.after23NewDay !== undefined ? o.after23NewDay : defaultAfter23NewDay(),
		lateZiHourUseNextDay: o.lateZiHourUseNextDay !== undefined ? o.lateZiHourUseNextDay : defaultLateZiHourUseNextDay(),
		gameTheory: TAIYI_ZERI_LOCKED.gameTheory.value,
		yearBound: o.yearBound,	// 年月计交界:时计盘的年神(五福 / 游神 / 阳九 / 百六 / 太岁禽星)随它取年,与页面同口径
	}, sameMomentOf(lite, geoParams, dateStr, timeStr));
	if(!pan){
		return null;
	}
	// applyTaiyiSchool 返回 {pan, overrides, geoSuan} 包(非裸 pan——首跑实抓 {} 空盘);
	// 默认流派原样透传。
	let out = pan;
	try{
		const applied = applyTaiyiSchool(pan, o.school || {});
		out = (applied && applied.pan) ? applied.pan : pan;
	}catch(e){
		out = pan;
	}
	// 太乙落宫:本地引擎与后端都由太乙数派生(阴阳遁同一映射),扫描判定与用户点开后所见同一盘,
	// 不再翻宫(旧「阴遁翻到对宫」补丁是为对齐当时沿旧表的后端;后端归正后它反而把阴遁落宫判成对宫)。
	return out;
}

export function evaluateTaiyiTree(node, pan, ctx, explain){
	const evalCtx = ctx || makeTaiyiZeriEvalCtx(pan);
	if(node && Array.isArray(node.conditions)){
		const children = node.conditions.map((child)=>evaluateTaiyiTree(child, pan, evalCtx, explain));
		const passes = children.map((c)=>c.pass);
		let pass;
		if(node.type === 'any'){
			pass = passes.some(Boolean);
		}else if(node.type === 'not'){
			pass = !passes.every(Boolean);
		}else if(node.type === 'xor'){
			pass = passes.filter(Boolean).length % 2 === 1;
		}else{
			pass = passes.every(Boolean);
		}
		return explain ? { kind: 'group', op: node.type || 'all', pass, children } : { pass };
	}
	const spec = node ? TAIYI_CONDITION_TYPES[node.type] : null;
	if(!spec){
		return explain ? { kind: 'leaf', type: node ? node.type : '?', pass: false, actual: '未知条件类型' } : { pass: false };
	}
	let verdict;
	try{
		verdict = spec.evaluate(pan, node.params || {}, evalCtx) || { pass: false, actual: '' };
	}catch(e){
		verdict = { pass: false, actual: `求值异常:${e && e.message ? e.message : e}` };
	}
	return explain ? { kind: 'leaf', type: node.type, pass: !!verdict.pass, actual: verdict.actual || '' } : { pass: !!verdict.pass };
}

// plateKey 白名单:局+太乙落宫+文昌始击+三算+大小将+计合神+16 宫序列(诸神布点)。
// 🔴 绝不 hash 整 pan(clockTime/realSunTime 逐分钟变=行爆炸,Z0 裁定)。
export function plateKeyOf(pan){
	const p16 = (pan.palace16 || pan.palaces || []).map((c)=>`${c.palace || ''}:${(c.items || []).map((it)=>it.name || it).join(',')}`).join('|');
	return [
		pan.kook && pan.kook.text,
		pan.taiyiPalace, pan.taiyiNum, pan.skyeyes, pan.sf,
		pan.homeCal, pan.awayCal, pan.setCal,
		pan.homeGeneral, pan.awayGeneral, pan.jigod, pan.hegod, pan.wufuNum,
		// W0 预审补键:youshen_gong 读 bigyoNum/smyoNum 而 key 原缺(仅靠 p16 布神串间接盖,
		// 36h 窗内恰不翻转即漏分行);W1 新类判定面(将/参将/诸算派生)同批显式入 key。
		pan.bigyoNum, pan.smyoNum, pan.setGeneral, pan.homeVGen, pan.awayVGen, pan.setVGen,
		p16,
	].join('#');
}
function rowExtras(pan){
	return { juText: (pan.kook && pan.kook.text) || '', taiyiText: `太乙${pan.taiyiPalace || '?'}宫` };
}

const engine = makeHourlyScanEngine({
	name: 'taiyi',
	makeScanCtx: ()=>null,
	computePanAt: (scanCtx, geoParams, options, dateStr, timeStr)=>computeTaiyiScanPan(geoParams, options, dateStr, timeStr),
	plateKeyOf,
	evaluateTree: (tree, pan, explain)=>evaluateTaiyiTree(tree, pan, null, explain),
	rowExtras,
	maxHits: TAIYI_MAX_TOTAL_HITS,
	maxSpanDays: TAIYI_MAX_SPAN_DAYS_TOTAL,
});

export function scanTaiyi(args){
	return engine.scan(args);
}
export function explainTaiyiAt({ geoParams, options, tree, t }){
	return engine.explainAt({ geoParams, options, tree, t });
}

// 三式合一拼接 plateKey 消费(同源别名;三家同名 plateKeyOf 避免 import 冲突)。
export { plateKeyOf as taiyiPlateKeyOf };
