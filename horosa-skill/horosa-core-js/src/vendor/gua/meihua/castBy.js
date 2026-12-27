// 梅花易数 · 起一卦:起法 + 填的东西 + 那一刻的农历 → 六爻、动爻与「怎么起的」一份记录。页面与 AI 起卦共用。
import { castNumbers, castHourZhi } from './castNumbers.js';
import { zhiNum, FANG_WEI, XIANTIAN_NUM } from './bagua.js';
import { linesOf } from './bian.js';
import { qiGua, isXianTian, isDuanFa, CAST_FA, ziOf, ziZhanWay, PING_ZE } from './qigua.js';

/**
 * 起卦那一刻的记录,随卦存,之后改时间地点也不变:
 *   fa 起法 · shi 时支数(取动爻、算应期都用它)· xian 先得数的卦 · cheng 成卦之数(只有端法、动物)· steps 演算 · input 当时填的
 */
export function castInfo(fa, nongli, { shi, steps, input, cheng } = {}){
	const h = Number.isInteger(shi) ? shi : zhiNum(castHourZhi(nongli));
	return {
		fa: CAST_FA[fa] ? fa : 'pick', shi: h || null, xian: isXianTian(fa), cheng: Number(cheng) > 0 ? Number(cheng) : null,
		steps: Array.isArray(steps) ? steps : [], input: input && typeof input === 'object' ? input : {},
	};
}

const NEED = {
	jiashu: '先填要加的数', baoshu: '先填要报的数', wushu: '先填件数', shengyin: '先填听见几声', zizhan: '先写几个字',
	zhangchi: '丈和尺都要有数', chicun: '尺和寸都要有数', duanfa: '先选看见的东西和它在哪一方', dongwu: '先选看见的动物和它在哪一方',
	weiren: '先填取到的数', ziji: '先填取到的数',
};
const num = (v)=>{ const n = Math.trunc(Number(v)); return Number.isFinite(n) && n > 0 ? n : 0; };
const guaNumOf = (v)=>XIANTIAN_NUM[v] || (num(v) >= 1 && num(v) <= 8 ? num(v) : 0);
const fangNumOf = (v)=>{ const f = FANG_WEI.find((x)=>x.key === v || x.label === v); return f ? XIANTIAN_NUM[f.gua] : guaNumOf(v); };

// 写字起卦还差什么:照字数各说各的,不把取法的口径当提示甩出来
function ziNeed(i){
	const n = ziOf(i.text).length;
	const way = ziZhanWay(n);
	if(way === 'yizi' && i.shu !== 'cao' && !(i.strokes[0] && i.strokes[1])){ return '一个字要填左右两半的画数'; }
	if(way === 'bihua' && !(i.strokes.length === n && i.strokes.every(Boolean))){ return '每个字都要有画数'; }
	if(way === 'shengdiao' && !(i.tones.length === n && i.tones.every((t)=>PING_ZE[t]))){ return '每个字都要选声调：平、上、去、入'; }
	return '';
}

// 随卦存下的输入:只收这一法用到的
function cleanInput(fa, i){
	switch(fa){
		case 'jiashu': return { extra: num(i.extra), extraLabel: `${i.extraLabel || ''}`.slice(0, 12) };
		case 'baoshu': return { nums: (Array.isArray(i.nums) ? i.nums : [i.nums]).map(num).filter(Boolean).slice(0, 2) };
		case 'wushu': return { count: num(i.count) };
		case 'shengyin': return { count: num(i.count) };
		case 'weiren': case 'ziji': return { count: num(i.count), qu: i.qu || '' };
		case 'zizhan': return { text: ziOf(i.text).join(''), strokes: Array.isArray(i.strokes) ? i.strokes.map(num) : [], tones: Array.isArray(i.tones) ? i.tones.slice() : [], shu: i.shu === 'cao' ? 'cao' : 'kai' };
		case 'zhangchi': return { zhang: num(i.zhang), chi: num(i.chi) };
		case 'chicun': return { chi: num(i.chi), cun: num(i.cun) };
		case 'duanfa': case 'dongwu': return { wu: guaNumOf(i.wu), fang: fangNumOf(i.fang), thing: `${i.thing || ''}`.slice(0, 20) };
		case 'jingwu': return { kind: i.kind || '' };
		default: return {};
	}
}

/**
 * fa 起法(见 CAST_FA 里 jiashu 到 dongwu 与 time)、input 填的东西、nongli 那一刻的农历。
 * opts:{ yearBoundary, leapMonth, dayRoll }(时间起卦三项)、ziShi 字占动爻加时。
 * 成了返回 { lines, moving, cast, up, lo };不成返回 { error }(给人看的一句话)。
 *
 * input 各法要的:time 无 · jiashu { extra, extraLabel } · baoshu { nums:[一或两个数] } · wushu / shengyin { count }
 *   · zizhan { text, strokes:[每字笔画;一字时左右两数], tones:[平上去入], shu } · zhangchi { zhang, chi } · chicun { chi, cun }
 *   · duanfa / dongwu { wu:卦名或先天数, fang:方位名、键或先天数, thing } · jingwu { kind } · weiren / ziji { count, qu }
 */
export function castByMeihua(fa, input, nongli, opts = {}){
	if(!CAST_FA[fa]){ return { error: '没有这种起法' }; }
	const i = cleanInput(fa, input || {});
	const n = castNumbers(nongli, opts);
	const hourZhi = n ? n.hourZhi : castHourZhi(nongli);
	if((fa === 'time' || fa === 'jiashu' || fa === 'jingwu') && !n){ return { error: '这一时刻的农历没有取到，起不出卦' }; }
	const need = fa === 'zizhan' ? ziNeed(i) : '';
	if(need){ return { error: need }; }
	const at = n ? { yearZhi: n.yearZhi, lunarMonth: n.month, lunarDay: n.day, hourZhi } : { hourZhi };
	const args = {
		...at, ...i, wuShu: i.count, shengShu: i.count, shu2: i.count, wuGuaNum: i.wu, fangGuaNum: i.fang, addHour: !!opts.ziShi,
	};
	const r = qiGua(fa, args);
	if(r && r.error){ return { error: r.error }; }
	if(!r){ return { error: !hourZhi && fa !== 'zizhan' && fa !== 'zhangchi' ? '这一时刻的时辰没有取到，起不出卦' : (NEED[fa] || '填的东西不够，起不出卦') }; }
	const shi = zhiNum(hourZhi);
	return {
		up: r.up, lo: r.lo, lines: linesOf(r.up, r.lo), moving: [r.dongYao],
		cast: castInfo(fa, nongli, { shi, steps: r.steps, input: i, cheng: isDuanFa(fa) ? r.upNum + r.loNum + shi : null }),
	};
}

export default castByMeihua;
