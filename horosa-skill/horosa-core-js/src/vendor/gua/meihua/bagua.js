// 梅花易数 · 八卦的公用对照:先天数、五行、三爻、后天方位。
// 先天数 = Gua8 的次序 + 1(「乾，一；兌，二；離，三；震，四；巽，五；坎，六；艮，七；坤，八」,卷一);
// 先天、后天起卦都用这一套(「故占卜起卦，合以此數為用」,卷二 先天後天論)。
import { Gua8, Gua64 } from '../GuaConst.js';

export const GUA_NAMES = Gua8.map((g)=>g.name);
export const XIANTIAN_NUM = Gua8.reduce((m, g, i)=>{ m[g.name] = i + 1; return m; }, {});
export const GUA_ELEM = Gua8.reduce((m, g)=>{ m[g.name] = g.elem; return m; }, {});
// 三爻,自下而上(1 阳 0 阴)
export const GUA_LINES = Gua8.reduce((m, g)=>{ m[g.name] = g.value; return m; }, {});
const LINES_GUA = Gua8.reduce((m, g)=>{ m[g.value.join('')] = g.name; return m; }, {});

export const ZHI = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
/** 地支序数:子 1 … 亥 12;认不得返 null */
export function zhiNum(zhi){ const i = ZHI.indexOf(zhi); return i < 0 ? null : i + 1; }

// 后天八方(「離南坎北，震東兌西」,卷一 八卦方位圖)
export const FANG_WEI = [
	{ key: 'S', label: '南', gua: '离' },
	{ key: 'N', label: '北', gua: '坎' },
	{ key: 'E', label: '东', gua: '震' },
	{ key: 'W', label: '西', gua: '兑' },
	{ key: 'SE', label: '东南', gua: '巽' },
	{ key: 'SW', label: '西南', gua: '坤' },
	{ key: 'NW', label: '西北', gua: '乾' },
	{ key: 'NE', label: '东北', gua: '艮' },
];

/** 三爻(自下而上)→ 八卦名 */
export function triOf(bits){ return LINES_GUA[bits.join('')] || null; }

/** 六爻(自下而上)→ 六十四卦名;不全返 null */
const NAME_OF_LINES = Gua64.reduce((m, g)=>{ m[g.value.join('')] = g.name; return m; }, {});
export function gua64Name(lines){
	return Array.isArray(lines) && lines.length === 6 ? (NAME_OF_LINES[lines.join('')] || null) : null;
}
