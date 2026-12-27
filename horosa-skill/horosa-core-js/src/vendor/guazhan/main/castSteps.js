// 六爻页 · 报数一类起法的演算过程(数字、上下卦自定、米卦、掷骰、测字、两次声音、方位外应),与梅花各法同一种写法:[{ label, detail, value }]。
// 从 GuaZhanMain.js 按职责拆出(读源码的检查读「子模块 + 门面」全集,见 scripts/source-sets.json)。
import { Gua8 } from '../../gua/GuaConst.js';

const guaOf = (n)=>Gua8[((n - 1) % 8 + 8) % 8].name;

/**
 * up / down 两卦用的数,upWhat / downWhat 这个数怎么来的;dong 动爻 1..6。
 * addend / addWhat 动爻另加的数(时辰、随机数);moveN 动爻另有自己的数时给(米卦第三撮);fixed 动爻是自己点的。
 */
export function numCastSteps({ up, upWhat, down, downWhat, dong, addend = 0, addWhat = '', moveN, moveWhat = '', fixed = false }){
	const total = moveN !== undefined ? moveN : up + down + addend;
	const move = moveN !== undefined ? `${moveWhat} ${moveN}` : `${up} + ${down}${addend ? ` + ${addWhat}${addend}` : ''} = ${total}`;
	return [
		{ label: '上卦', detail: `${upWhat} ${up}，÷8 余`, value: guaOf(up) },
		{ label: '下卦', detail: `${downWhat} ${down}，÷8 余`, value: guaOf(down) },
		{ label: '动爻', detail: fixed ? '自己点的' : `${move}，÷6 余`, value: `${dong} 爻动` },
	];
}

// 「其他起卦法」各起法的演算写法:页面与 AI 起卦记同一份
export const PAD_STEPS = {
	mi: (a, b, c, dong)=>numCastSteps({ up: a, upWhat: '第一撮', down: b, downWhat: '第二撮', moveN: c, moveWhat: '第三撮', dong }),
	dice: (a, b, c, dong)=>numCastSteps({ up: a, upWhat: '第一次', down: b, downWhat: '第二次', addend: c, addWhat: '第三次', dong }),
	cezi: (a, b, dong)=>numCastSteps({ up: a, upWhat: '前字笔画', down: b, downWhat: '后字笔画', dong }),
	sound: (a, b, dong)=>numCastSteps({ up: a, upWhat: '先听见', down: b, downWhat: '后听见', dong }),
	// n 那一方的先天卦数,h 时辰数
	fangwei: (name, n, h, dong)=>numCastSteps({ up: n, upWhat: `${name}方之卦`, down: n + h, downWhat: `卦数 ${n} + 时辰数 ${h} =`, moveN: n + h, moveWhat: '卦数加时辰数', dong }),
	// addend 动爻另加的数,addWhat 它是什么(时 / 随机数);fixed 动爻是自己点的
	number: ({ up, down, addend, addWhat, dong, fixed })=>numCastSteps({ up, upWhat: '前半各位相加', down, downWhat: '后半各位相加', dong, addend, addWhat, fixed }),
};
