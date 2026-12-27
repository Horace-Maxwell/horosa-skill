// 梅花易数 · 体用生克、卦气旺衰、用互变次序。纯函数。
import { WUXING_SHENG, WUXING_KE } from '../LiuYaoConst.js';
import { GUA_ELEM } from './bagua.js';
import { guaBianAll } from './bian.js';

// 五种关系一律站在体这一边说(卷二 體用總訣)。duan / ji 是皇极轨策页的短评与轻重,梅花的断语在 duan.js
export const TIYONG_SHENGKE = {
	用生体: { label: '用生体', duan: '助力', ji: 2 },
	体克用: { label: '体克用', duan: '阻力，费力可成', ji: 1 },
	比和: { label: '比和', duan: '吉', ji: 2 },
	体生用: { label: '体生用', duan: '耗损无成', ji: -1 },
	用克体: { label: '用克体', duan: '破败大凶', ji: -2 },
};
export const REL_KEYS = Object.keys(TIYONG_SHENGKE);

// 卦气旺衰(卷一 卦氣旺 / 卦氣衰,卷二 衰旺論同)。「四季」= 辰戌丑未四个月
export const GUA_QI_WANG = {
	春: ['震', '巽'], 夏: ['离'], 秋: ['乾', '兑'], 冬: ['坎'], 四季: ['坤', '艮'],
};
export const GUA_QI_SHUAI = {
	春: ['坤', '艮'], 夏: ['乾', '兑'], 秋: ['震', '巽'], 冬: ['离'], 四季: ['坎'],
};
export const SIJI_ZHI = ['辰', '戌', '丑', '未'];
const JIE_OF_ZHI = { 寅: '春', 卯: '春', 巳: '夏', 午: '夏', 申: '秋', 酉: '秋', 亥: '冬', 子: '冬', 辰: '四季', 戌: '四季', 丑: '四季', 未: '四季' };

/** 两个五行之间,站在前一个这边说:生我 / 我克 / 比和 / 我生 / 克我 → 五词之一 */
export function relOfElem(tiElem, yongElem){
	if(!tiElem || !yongElem){ return null; }
	if(tiElem === yongElem){ return '比和'; }
	if(WUXING_SHENG[yongElem] === tiElem){ return '用生体'; }
	if(WUXING_KE[tiElem] === yongElem){ return '体克用'; }
	if(WUXING_SHENG[tiElem] === yongElem){ return '体生用'; }
	return '用克体';
}
/** 体卦对某一卦的关系(用、互、变都用这五个词) */
export function relOf(tiGua, gua){ return relOfElem(GUA_ELEM[tiGua], GUA_ELEM[gua]); }

export function tiYongShengKe(tiGua, yongGua){
	const key = relOf(tiGua, yongGua);
	if(!key){ return null; }
	return { tiGua, yongGua, tiElem: GUA_ELEM[tiGua], yongElem: GUA_ELEM[yongGua], key, ...TIYONG_SHENGKE[key] };
}

/** 卦气:震巽木旺于春、离火旺于夏、乾兑金旺于秋、坎水旺于冬、坤艮旺于辰戌丑未月。不旺不衰的原书没有名目,记「平」 */
export function guaQi(gua, monthZhi){
	if(!GUA_ELEM[gua] || !monthZhi){ return null; }
	const jie = JIE_OF_ZHI[monthZhi];
	if(!jie){ return { gua, monthZhi, qi: '平', jie: null }; }
	const qi = GUA_QI_WANG[jie].indexOf(gua) >= 0 ? '旺' : (GUA_QI_SHUAI[jie].indexOf(gua) >= 0 ? '衰' : '平');
	return { gua, monthZhi, jie, qi };
}

// 「用卦最緊，互次之，變卦又次之。故曰用為占之即應，互為中間之應，變為事占之終應」(卷三 體用互變之訣)
export const TIYONG_QINGZHONG = [
	{ key: 'yong', label: '用卦', ying: '即应', zhong: 3 },
	{ key: 'hu', label: '互卦', ying: '中间之应', zhong: 2 },
	{ key: 'bian', label: '变卦', ying: '终应', zhong: 1 },
];

/**
 * 用、互、变依次看。变取的是变出来的那一卦(用那一半变成的卦):观梅「幸變為艮土，兌金得生」,
 * 艮就是离动后变出的一半;没动的那一半与体恒同,看它就永远是比和。
 */
export function qingZhongCiXu(up, lo, dongYao){
	const all = guaBianAll(up, lo, dongYao);
	const hu = all && all.hu;
	if(!hu || !all.bian){ return null; }
	const ti = hu.tiGua;
	const bianChu = hu.tiZai === 'up' ? all.bian.lo : all.bian.up;
	const rows = [
		{ ...TIYONG_QINGZHONG[0], gua: hu.yongGua, ...tiYongShengKe(ti, hu.yongGua) },
		{ ...TIYONG_QINGZHONG[1], gua: hu.yongHu, ...tiYongShengKe(ti, hu.yongHu) },
		{ ...TIYONG_QINGZHONG[2], gua: bianChu, ...tiYongShengKe(ti, bianChu) },
	];
	const bian = rows[2];
	return {
		tiGua: ti, rows,
		zhongYing: bian.key === '用克体' ? '变卦克体 —— 末后不吉'
			: ((bian.key === '用生体' || bian.key === '比和') ? '变生体或比和 —— 临终吉利' : '变卦无克无生 —— 终无大碍'),
	};
}

export default { relOf, relOfElem, tiYongShengKe, guaQi, qingZhongCiXu };
