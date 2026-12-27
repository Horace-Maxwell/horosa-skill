// 左栏「起卦」里要填东西的几种六爻起法:自己摇的钱(字/背,吃 coinFace 口径)、逐爻四态、米卦、掷骰、两个字的画数、两次声音、只看方位。
// 一次只画 method 那一种;一直挂着,换起法、换盘式都不丢已经填的。统一出口 onCast({ lines:[6 个 0/1 初→上], moving:[1-6], cast })。
// 另附寻物方位小盘(先天八卦双向量)。



const Select = {};
import { Gua8 } from '../gua/GuaConst.js';



const { Option } = Select;
const YAO_WORD = ['初', '二', '三', '四', '五', '上'];
const YAO_FROM_TOP = [5, 4, 3, 2, 1, 0];   // 卦从下往上画,录入也按这个次序摆:上爻在最上
const C = { muted: 'var(--horosa-astro-muted, #928b82)', accent: 'var(--horosa-accent, #e7bd75)', line: 'var(--horosa-astro-line, rgba(215,173,105,0.18))' };

// 一掷是老少阴阳哪一种(兼容 coinFace 镜像);单、拆、重、交是它们摇卦时的叫法
function tossName(backs, face){
	const y = coinTossToYao(backs, face);
	if(y.change){ return y.value === 1 ? { rel: '重', yy: '老阳', mark: '○', dong: true } : { rel: '交', yy: '老阴', mark: '×', dong: true }; }
	return y.value === 1 ? { rel: '单', yy: '少阳', mark: '丶', dong: false } : { rel: '拆', yy: '少阴', mark: '--', dong: false };
}

// 三钱一掷:backs=背面数(0-3);face='standard' 背为阳 /'alt' 字为阳
export function coinTossToYao(backs, face){
	const b = face === 'alt' ? 3 - backs : backs; // alt=字为阳:等价镜像
	if(b === 3){ return { value: 1, change: true }; }  // 三背=重=老阳
	if(b === 0){ return { value: 0, change: true } ; } // 三字=交=老阴
	if(b === 1){ return { value: 1, change: false }; } // 一背两字=单=少阳
	return { value: 0, change: false };                // 两背一字=拆=少阴
}
// 米卦/报数通用:上卦数%8(0作8)、下卦数%8、动爻数%6(0作6)
export function numsToGua(nUp, nDown, nMove){
	const g = (n) => ((n - 1) % 8 + 8) % 8; // 1-8 → Gua8 下标(乾1..坤8 即 Gua8 顺序)
	const up = Gua8[g(nUp === 0 ? 8 : nUp)];
	const down = Gua8[g(nDown === 0 ? 8 : nDown)];
	const move = ((nMove - 1) % 6 + 6) % 6 + 1;
	return { lines: [...down.value, ...up.value], moving: [move] };
}
// 先天卦数:乾1兑2离3震4巽5坎6艮7坤8(=Gua8 顺序);方位外应:后天八方→取象成卦
export const FANGWEI = [{ k: '北', g: 5 }, { k: '东北', g: 6 }, { k: '东', g: 3 }, { k: '东南', g: 4 }, { k: '南', g: 2 }, { k: '西南', g: 7 }, { k: '西', g: 1 }, { k: '西北', g: 0 }];
// 方位外应成卦(页面「方位」按钮与 AI 起卦同一份):方位取先天卦为上卦,上卦数 + 时辰数取下卦,(卦数 + 时辰数) 取动爻
export function fangweiToGua(fangIdx, hourNum){
	const g = FANGWEI[fangIdx] ? FANGWEI[fangIdx].g : 0;
	const h = Number(hourNum) || 0;
	const up = Gua8[g], down = Gua8[(g + h) % 8];
	const move = ((g + 1 + h - 1) % 6) + 1;
	return { lines: [...down.value, ...up.value], moving: [move] };
}
// 单数字起卦(六爻页「数字起卦」与 AI 起卦同一份):数位对半,前半数位和取上卦、后半取下卦(余 0 作坤),
// 动爻 = (两半之和 + addend) 取 6 余(余 0 作上爻);addend:加时辰 = 时辰序数(子 1 … 亥 12),只取总和 = 0
export function singleNumberGua(numStr, addend){
	const nstr = `${numStr == null ? '' : numStr}`.replace(/\D/g, '');
	if(!nstr){ return null; }
	const pos = Math.floor(nstr.length / 2);
	let upcnt = 0; let downcnt = 0;
	for(let i = 0; i < pos; i++){ upcnt += Number(nstr.charAt(i)); }
	for(let i = pos; i < nstr.length; i++){ downcnt += Number(nstr.charAt(i)); }
	let up = upcnt % 8 - 1; up = up < 0 ? 7 : up;
	let down = downcnt % 8 - 1; down = down < 0 ? 7 : down;
	const dong = upcnt + downcnt;
	let idx = (dong + (Number(addend) || 0)) % 6 - 1; idx = idx < 0 ? 5 : idx;
	return { up, down, dongIdx: idx, upSum: upcnt, downSum: downcnt, lines: [...Gua8[down].value, ...Gua8[up].value], moving: [idx + 1] };
}
