// 梅花易数 · 应期。原书给了几路,都列出来,由看的人按事情远近取用。
//   ① 卦气:「乾、兌則應如庚、辛及申金之日，或乾為戌、亥之日時，兌為酉日時。如震、巽當應於甲、乙及支木之日，或震取卯，巽取辰之類」(卷二 先天後天論);
//      生体之卦的日子转好,克体之卦的日子有阻(卷二 求財占、卷三 占卦訣)。
//   ② 成卦之数:两卦先天数加时数。「行則應速，以逐成卦之數，中分而取其半也。坐則事應遲，當倍其成卦之數而定之也。立則半遲半速，止以成卦之數定之可也」(卷一 老人有憂色占)。
//   ③ 全卦之数:本、互、变六个单卦的先天数相加。久远的事用,「遠者，以全卦之數為年期；近者，以全卦之數為月期」(卷三 剋應之訣)。
//      加法原书没写明,由卷二屋宅占诀的三家起造得出:井之升 29、丰之震 22、益之中孚 31,三家都合。
//   ④ 阻几日:「若乾剋體，阻一日，兌剋體，阻二日之類推之」(卷三 占卦訣)。
import { XIANTIAN_NUM } from './bagua.js';

// 每卦的日子:天干两个、地支几个。乾兑同属庚辛申酉,各有专取
export const GUA_RI = {
	乾: { gan: ['庚', '辛'], zhi: ['申', '酉', '戌', '亥'] },
	兑: { gan: ['庚', '辛'], zhi: ['申', '酉'] },
	离: { gan: ['丙', '丁'], zhi: ['巳', '午'] },
	震: { gan: ['甲', '乙'], zhi: ['寅', '卯'] },
	巽: { gan: ['甲', '乙'], zhi: ['寅', '卯', '辰'] },
	坎: { gan: ['壬', '癸'], zhi: ['亥', '子'] },
	艮: { gan: ['戊', '己'], zhi: ['辰', '戌', '丑', '未'] },
	坤: { gan: ['戊', '己'], zhi: ['辰', '戌', '丑', '未'] },
};
export const guaRiText = (gua)=>{
	const r = GUA_RI[gua];
	return r ? `${r.gan.join('')}、${r.zhi.join('')}日` : '';
};

export const POSTURES = ['zuo', 'li', 'xing'];
export const POSTURE_LABEL = { zuo: '坐', li: '站', xing: '走' };

/** 成卦之数按坐站走折算:坐加倍、站照数、走取半(单数取半进一:十七作九) */
export function chengShu(cheng, posture){
	const base = Number(cheng);
	if(!(base > 0)){ return null; }
	const p = POSTURES.indexOf(posture) >= 0 ? posture : 'zuo';
	const n = p === 'zuo' ? base * 2 : (p === 'xing' ? Math.ceil(base / 2) : base);
	return { base, posture: p, n };
}

/** 全卦之数。trigs = 本互变六个单卦 */
export function quanGuaShu(trigs){
	const ns = (trigs || []).map((g)=>XIANTIAN_NUM[g]);
	if(ns.length !== 6 || ns.some((n)=>!n)){ return null; }
	return { n: ns.reduce((a, b)=>a + b, 0), parts: trigs.map((g, i)=>({ gua: g, n: ns[i] })) };
}

const uniqBy = (rows)=>{ const seen = []; return rows.filter((r)=>{ if(seen.indexOf(r.gua) >= 0){ return false; } seen.push(r.gua); return true; }); };

/**
 * rows = 用 / 体互 / 用互 / 变四行(各带 gua、rel、key)。cheng 只有后天起的卦(端法、动物)才传。
 */
export function yingQi({ rows, trigs, cheng, posture }){
	const sheng = uniqBy(rows.filter((r)=>r.rel === '用生体'));
	const ke = uniqBy(rows.filter((r)=>r.rel === '用克体'));
	const quan = quanGuaShu(trigs);
	const fast = { yong: '即成', tiHu: '渐成', yongHu: '渐成', bian: '稍迟' };   // 「生體是用卦，則事即成。生體是互卦，則漸成。生體是變卦，則稍遲耳」
	return {
		ji: sheng.map((r)=>({ gua: r.gua, key: r.key, speed: fast[r.key], gan: GUA_RI[r.gua].gan, zhi: GUA_RI[r.gua].zhi, text: guaRiText(r.gua) })),
		xiong: ke.map((r)=>({ gua: r.gua, key: r.key, gan: GUA_RI[r.gua].gan, zhi: GUA_RI[r.gua].zhi, text: guaRiText(r.gua) })),
		zu: sheng.length ? ke.map((r)=>({ gua: r.gua, n: XIANTIAN_NUM[r.gua] })) : [],   // 有生又有克才说「阻几日」
		cheng: chengShu(cheng, posture),
		quan,
	};
}

export default yingQi;
