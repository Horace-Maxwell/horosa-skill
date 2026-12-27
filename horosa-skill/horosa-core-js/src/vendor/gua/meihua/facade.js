// 梅花易数 · 一次算全。页面、快照、事盘重算、报告、AI 工具都只调 analyzeMeihua,不在别处另算。
//
// 卦只有一份:六爻页的 state.yao。梅花的一切由它算出来,换盘式不重新起卦。
import { WUXING_KE } from '../LiuYaoConst.js';
import { GUA_ELEM, XIANTIAN_NUM, zhiNum, gua64Name } from './bagua.js';
import { trigramsOf, huGua } from './bian.js';
import { relOf, guaQi } from './shengke.js';
import { castHourZhi, castMonthZhi } from './castNumbers.js';
import { pickDong } from './dong.js';
import { topicOf, topicLines, verdictOf, zhuShi, dangOf, yingOf, innerGood, YING_TIANSHI, REL_SHORT } from './duan.js';
import { yingQi, POSTURES } from './yingqi.js';
import { normalizeMeihuaSettings } from './settings.js';

const POS_HEAD = ['初', '二', '三', '四', '五', '上'];
/** 爻名:初九、九二 … 上六 */
export function yaoName(pos, v){
	const nine = v === 1 ? '九' : '六';
	return pos === 1 || pos === 6 ? `${POS_HEAD[pos - 1]}${nine}` : `${nine}${POS_HEAD[pos - 1]}`;
}

export const ROW_LABEL = { yong: '用卦', tiHu: '体互', yongHu: '用互', bian: '变卦' };
export const STAGE = { yong: '眼前', tiHu: '中间', yongHu: '中间', bian: '末后' };
// 十应名目(卷二 十應目:天时、地理、人事、时令、方卦、动物、静物、言语、声音、五色)
export const YING_KINDS = ['天时', '地理', '人事', '时令', '方卦', '动物', '静物', '言语', '声音', '五色'];
export const MAX_YING = 3;
export const DEFAULT_POSTURE = 'li';   // 照成卦之数,不加倍也不取半

/** 事盘 / 页面里那三条「当时看见听见」规整:名目认得、卦认得才留 */
export function normalizeYing(list){
	return (Array.isArray(list) ? list : []).filter((y)=>y && YING_KINDS.indexOf(y.kind) >= 0 && GUA_ELEM[y.gua])
		.slice(0, MAX_YING).map((y)=>({ kind: y.kind, gua: y.gua, note: `${y.note || ''}`.slice(0, 60) }));
}

/** 起卦那一刻的时支数:起卦时记下的优先,旧事盘从干支取 */
export function castShiOf(cast, nongli){
	const s = cast && Number(cast.shi);
	if(Number.isInteger(s) && s >= 1 && s <= 12){ return s; }
	return zhiNum(castHourZhi(nongli));
}

/** 卦辞库里有两条爻辞(噬嗑九四、既济六二)只有前半个引号:引号不成对就去掉,字不动 */
const evenQuotes = (t)=>((t.split('“').length === t.split('”').length) ? t : t.replace(/[“”]/g, ''));

function yaociOf(guaDesc, lines, positions, xian){
	const org = guaDesc && guaDesc.guaOrg;
	const texts = (org && org['爻辞']) || [];
	const xiang = (org && org['爻象']) || [];
	const list = positions.map((p)=>({ pos: p, ti: yaoName(p, lines[p - 1]), text: evenQuotes(`${texts[p - 1] || ''}`), xiang: `${xiang[p - 1] || ''}` }));
	const main = list[0] || null;
	// 先得数后得卦的「止以卦論，不甚用《易》之爻辭」,先得卦的「則用爻辭，兼用卦辭」(卷二 先天後天論)
	return { list, ti: main ? main.ti : '', text: main ? main.text : '', weigh: xian ? 'can' : 'zhu' };
}

/**
 * yao       [{ value: 0|1, change }×6],初爻在前;不全返 null
 * nongli    页面那份农历(取月支看旺衰、旧事盘取时支)
 * cast      起卦那一刻记下的 { fa, shi, xian, cheng, steps, input }
 * settings  { multiDong, tiRule }(梅花设置;坏值回缺省)
 * askType   占测事项(六爻设置里那一个,两种盘共用);topic 手选的「看成」
 * pick      手选动爻 1..6;posture zuo | li | xing;ying 外应三条;guaDesc 卦辞(有才给爻辞原文)
 */
export function analyzeMeihua({ yao, nongli, cast, settings, askType, topic, pick, posture, ying, guaDesc } = {}){
	if(!Array.isArray(yao) || yao.length !== 6 || yao.some((y)=>!y || (y.value !== 0 && y.value !== 1))){ return null; }
	const lines = yao.map((y)=>y.value);
	const moving = yao.map((y, i)=>(y.change ? i + 1 : 0)).filter(Boolean);
	const st = normalizeMeihuaSettings(settings);
	const c = cast && typeof cast === 'object' ? cast : {};
	const xian = c.xian === true;
	const shi = castShiOf(c, nongli);
	const dong = pickDong({ lines, moving, mode: st.multiDong, pick, shi });
	const t = trigramsOf(lines);
	const ben = { name: gua64Name(lines), up: t.up, lo: t.lo, lines };
	const zhi = moving.length ? { name: gua64Name(dong.zhiLines), lines: dong.zhiLines } : null;
	const base = { dong, ben, zhi, xian, cast: { fa: c.fa || null, shi, cheng: c.cheng || null }, settings: st, steps: Array.isArray(c.steps) ? c.steps : [] };
	if(!dong.pos){   // 「每次自己点」而还没点:只有本卦,别的都等选了再算
		const tp = topicOf(askType, topic);
		return { ...base, pending: true, hu: null, bian: null, ti: null, rows: [], dang: null, zhushi: null, verdict: null,
			topic: { key: tp.key, auto: tp.auto, alts: tp.alts }, yaoci: null, yingqi: null, ying: [], leixiang: [] };
	}
	const bt = trigramsOf(dong.bianLines);
	const hu = huGua(lines, dong.pos, dong.bianLines);
	const movedSide = dong.side;                                  // 动的一半
	const tiSide = st.tiRule === 'dong' ? movedSide : (movedSide === 'lo' ? 'up' : 'lo');
	const yongSide = tiSide === 'up' ? 'lo' : 'up';
	const tiGua = t[tiSide];
	const bianChu = bt[movedSide];                                // 变出来的那一卦(动的一半变成的)
	const monthZhi = castMonthZhi(nongli);
	const qiOf = (g)=>{ const q = guaQi(g, monthZhi); return q ? q.qi : ''; };
	const ti = { gua: tiGua, elem: GUA_ELEM[tiGua], num: XIANTIAN_NUM[tiGua], side: tiSide, qi: qiOf(tiGua), yueZhi: monthZhi };
	const row = (key, gua)=>{ const rel = relOf(tiGua, gua); return { key, label: ROW_LABEL[key], gua, elem: GUA_ELEM[gua], num: XIANTIAN_NUM[gua], rel, relShort: REL_SHORT[rel], qi: qiOf(gua), stage: STAGE[key] }; };
	const rows = [
		row('yong', t[yongSide]),
		row('tiHu', tiSide === 'up' ? hu.shangHu : hu.xiaHu),
		row('yongHu', tiSide === 'up' ? hu.xiaHu : hu.shangHu),
		row('bian', bianChu),
	];
	const tp = topicOf(askType, topic);
	const trigs = [t.up, t.lo, hu.shangHu, hu.xiaHu, bt.up, bt.lo];
	const verdict = verdictOf({ ti, rows, topicKey: tp.key, trigs });
	const zhushi = zhuShi(rows, (a, b)=>WUXING_KE[a] === b);
	const positions = dong.by === 'side' ? dong.all.slice().reverse() : [dong.pos];
	const roles = [['ti', '体', tiGua], ['yong', '用', rows[0].gua], ['tiHu', '体互', rows[1].gua], ['yongHu', '用互', rows[2].gua], ['bian', '变', bianChu]];
	const leixiang = [];
	roles.forEach(([key, label, gua])=>{
		const hit = leixiang.find((x)=>x.gua === gua);
		if(hit){ hit.roles.push(label); hit.keys.push(key); }else{ leixiang.push({ gua, elem: GUA_ELEM[gua], roles: [label], keys: [key] }); }
	});
	return {
		...base,
		pending: false,
		hu: { up: hu.shangHu, lo: hu.xiaHu, fromBian: !!hu.fromBian },
		bian: { name: gua64Name(dong.bianLines), up: bt.up, lo: bt.lo, lines: dong.bianLines, sameAsZhi: dong.sameAsZhi, chu: bianChu, side: movedSide },
		ti, rows,
		dang: dangOf(tiGua, rows),
		zhushi, verdict,
		topic: { ...topicLines(tp.key, rows), auto: tp.auto, alts: tp.alts },
		yaoci: yaociOf(guaDesc, lines, positions, xian),
		yingqi: yingQi({ rows, trigs, cheng: c.cheng, posture: POSTURES.indexOf(posture) >= 0 ? posture : DEFAULT_POSTURE }),
		ying: normalizeYing(ying).map((y)=>{ const rel = relOf(tiGua, y.gua); return { ...y, elem: GUA_ELEM[y.gua], rel, relShort: REL_SHORT[rel], ...(verdict.tianshi ? YING_TIANSHI : yingOf(rel, innerGood(verdict))) }; }),
		leixiang,
	};
}

/** 记忆用的签名:凡会改变结果的都在里面 */
export function meihuaSignature({ yao, nongli, cast, settings, askType, topic, pick, posture, ying, guaDesc } = {}){
	const c = cast || {};
	const s = normalizeMeihuaSettings(settings);
	const org = guaDesc && guaDesc.guaOrg;
	return [
		(yao || []).map((y)=>(y ? `${y.value}${y.change ? '*' : ''}` : '-')).join(''),
		castMonthZhi(nongli) || '', castShiOf(c, nongli) || '', c.fa || '', c.xian === true ? 1 : 0, c.cheng || '', JSON.stringify(c.steps || []),
		s.multiDong, s.tiRule, askType || '', topic || '', pick || '', posture || '', JSON.stringify(normalizeYing(ying)), org ? `${org.name || ''}${(org['爻辞'] || []).length}` : '',
	].join('|');
}

/** 八卦类象大表(原书):不小,用到才加载 */
export function loadLeixiang(){ return import('./data/leixiang.js'); }
/** 别书所载的类象、体用各诀:同样用到才加载 */
export function loadLeixiangBu(){ return import('./data/leixiangBu.js'); }
export function loadTiyongLun(){ return import('./data/tiyongLun.js'); }
