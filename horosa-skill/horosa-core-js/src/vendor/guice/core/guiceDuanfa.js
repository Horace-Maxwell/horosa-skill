// 皇极轨策 · 断法 —— 纯函数、零副作用。
//
// 断之诸端：体用生克 / 体用四诀（轻重次序·真生真克·衰旺·动静）/ 卦气旺衰 /
//           四位五行生克 / 数全空缺 / 主算客算 / 诸卦反对性情。
import { Gua8 } from '../../gua/GuaConst.js';
import { XIANTIAN_NUM, SIWEI_XIANG } from './guiceConst.js';
import { tiHuYongHu, guaBianAll } from './guiceGuaBian.js';
import { tiYongShengKe, guaQi, qingZhongCiXu, relOf } from '../../gua/meihua/shengke.js';
import { GUA_ELEM } from '../../gua/meihua/bagua.js';

// 体用生克 / 卦气旺衰 / 用互变次序与六爻页的梅花盘共用一份，实现在 gua/meihua/shengke.js
export { tiYongShengKe, guaQi, qingZhongCiXu };

/** 真生真克（须分真火/形色）—— 古籍所举之例，列以备参，不作自动判 */
export const ZHEN_SHENG_ZHEN_KE = [
	{ ju: '炉灶之真火克金；红紫之色不克', yi: '色属火而非真火' },
	{ ju: '土 vs 瓦器', yi: '瓦器已成，非土之生' },
	{ ju: '柴薪 vs 未伐之树木', yi: '柴薪可生火，未伐之木不可' },
];
export const ZHEN_SHENG_ZHEN_KE_ZE = '能克则不吉；不能克则不顺而已';

/** 动静：体互为静、用变为动；外应中方应/天时/地理为静，人事/器物为动 */
export const DONG_JING_ZE = {
	jing: ['体卦', '互卦', '中方应', '天时', '地理'],
	dong: ['用卦', '变卦', '人事', '器物'],
	yingQi: { 坐: '应迟', 行: '应速', 立: '半迟半速' },
	chengGua: '起卦须一动一静方成卦',
};

const SIWEI_REL = {
	比和: () => '比和',
	体生用: (a, b) => `${a}生${b}`,
	用生体: (a, b) => `${b}生${a}`,
	体克用: (a, b) => `${a}克${b}`,
	用克体: (a, b) => `${b}克${a}`,
};
/** 四位五行生克：千百十零之卦，两两相较 */
export function siweiShengKe(siwei) {
	if (!Array.isArray(siwei) || siwei.length !== 4) return null;
	const rows = [];
	for (let i = 0; i < 4; i += 1) {
		for (let j = i + 1; j < 4; j += 1) {
			const a = siwei[i]; const b = siwei[j];
			if (!a.gua || !b.gua) continue;
			const ea = GUA_ELEM[a.gua]; const eb = GUA_ELEM[b.gua];
			const rel = SIWEI_REL[relOf(a.gua, b.gua)](a.wei, b.wei);
			rows.push({ a: a.wei, b: b.wei, aGua: a.gua, bGua: b.gua, aElem: ea, bElem: eb, rel });
		}
	}
	return rows;
}

/** 数全空缺：四位有空者，取其象而言其缺 */
export function shuQuanKongQue(siwei) {
	if (!Array.isArray(siwei)) return null;
	const empties = siwei.filter((x) => x.empty);
	return {
		count: empties.length,
		items: empties.map((x) => {
			const xiang = SIWEI_XIANG.find((s) => s.wei === x.wei);
			return { wei: x.wei, borrowed: x.borrowed, xiang: xiang ? xiang.xiang : '', ren: xiang ? xiang.ren : '' };
		}),
		quan: empties.length === 0 ? '四位皆实，数全' : (empties.length === 4 ? '四位皆空' : `${empties.length} 位空缺`),
	};
}

/**
 * 主算客算：主算 = 体卦数之和（本、互、变之体）；客算 = 用卦数之和。
 * 多算胜、少算负。宏观用先天数。
 */
export function zhuKeSuan(up, lo, dongYao) {
	const lines = [...Gua8.find((g) => g.name === lo).value, ...Gua8.find((g) => g.name === up).value];
	const hu = tiHuYongHu(lines, dongYao);
	const all = guaBianAll(up, lo, dongYao);
	if (!hu || !all) return null;
	const bianTi = hu.tiZai === 'up' ? all.bian.up : all.bian.lo;
	const bianYong = hu.tiZai === 'up' ? all.bian.lo : all.bian.up;
	const zhu = [{ label: '本之体', gua: hu.tiGua }, { label: '体互', gua: hu.tiHu }, { label: '变之体', gua: bianTi }];
	const ke2 = [{ label: '本之用', gua: hu.yongGua }, { label: '用互', gua: hu.yongHu }, { label: '变之用', gua: bianYong }];
	const sum = (arr) => arr.reduce((s, x) => s + (XIANTIAN_NUM[x.gua] || 0), 0);
	const zs = sum(zhu); const ks = sum(ke2);
	return {
		zhu: zhu.map((x) => ({ ...x, num: XIANTIAN_NUM[x.gua] })), zhuSuan: zs,
		ke: ke2.map((x) => ({ ...x, num: XIANTIAN_NUM[x.gua] })), keSuan: ks,
		sheng: zs > ks ? '主算胜' : (ks > zs ? '客算胜' : '主客相当'),
		ze: '多算胜、少算负',
	};
}

/** 断一盘之全 */
export function duanfa({ up, lo, dongYao, monthZhi, siwei }) {
	const lines = Gua8.find((g) => g.name === lo) && Gua8.find((g) => g.name === up)
		? [...Gua8.find((g) => g.name === lo).value, ...Gua8.find((g) => g.name === up).value] : null;
	if (!lines) return null;
	const hu = tiHuYongHu(lines, dongYao);
	if (!hu) return null;
	return {
		tiYong: tiYongShengKe(hu.tiGua, hu.yongGua),
		qingZhong: qingZhongCiXu(up, lo, dongYao),
		guaQi: { ti: guaQi(hu.tiGua, monthZhi), yong: guaQi(hu.yongGua, monthZhi) },
		zhuKe: zhuKeSuan(up, lo, dongYao),
		siweiShengKe: siwei ? siweiShengKe(siwei) : null,
		kongQue: siwei ? shuQuanKongQue(siwei) : null,
		zhenShengZhenKe: ZHEN_SHENG_ZHEN_KE, zhenZe: ZHEN_SHENG_ZHEN_KE_ZE,
		dongJing: DONG_JING_ZE,
	};
}

export default { duanfa, tiYongShengKe, guaQi, qingZhongCiXu, zhuKeSuan, siweiShengKe, shuQuanKongQue };
