// 梅花易数 · 卦变:互、变、错、综与体用。纯函数,爻一律自下而上(1 阳 0 阴)。
//
// 三条规矩:
//   ① 互卦只作两个八卦,不论六十四卦名 ——「互卦只用八卦，不必取六十四卦名。互卦以重卦去了初爻及第六爻，以中間四爻分作兩卦」(卷一 互卦起例)。
//      下互 = 二三四爻,上互 = 三四五爻。
//   ② 「乾坤無互，互其變卦」(同上):互出来仍是本卦的只有乾为天、坤为地,这时取变卦的互。
//   ③ 动的一半是用、不动的一半是体 ——「動者為用，靜者為體」(卷三 變卦式八則);
//      体在上则上互是体互、下互是用互,体在下相反(卷三 體用互變之訣)。
import { GUA_LINES, triOf } from './bagua.js';

export { triOf };

/** 六爻 → { up, lo } */
export function trigramsOf(lines){
	return (Array.isArray(lines) && lines.length === 6)
		? { lo: triOf(lines.slice(0, 3)), up: triOf(lines.slice(3, 6)) } : null;
}
/** 上下两卦 → 六爻 */
export function linesOf(up, lo){
	const gu = GUA_LINES[up]; const gl = GUA_LINES[lo];
	return (gu && gl) ? [...gl, ...gu] : null;
}

const isLines = (lines)=>Array.isArray(lines) && lines.length === 6;
const isPos = (n)=>Number.isInteger(n) && n >= 1 && n <= 6;

/** 变卦:动爻阳变阴、阴变阳 */
export function bianGua(lines, dongYao){
	if(!isLines(lines) || !isPos(dongYao)){ return null; }
	const l = lines.slice();
	l[dongYao - 1] = l[dongYao - 1] ? 0 : 1;
	return l;
}
/** 错卦:六爻阴阳全变 */
export function cuoGua(lines){ return isLines(lines) ? lines.map((b)=>(b ? 0 : 1)) : null; }
/** 综卦:上下颠倒 */
export function zongGua(lines){ return isLines(lines) ? lines.slice().reverse() : null; }

/**
 * 互卦:只出两个八卦。乾坤无互时取变卦的互。
 * bianLines 可省:省则按 dongYao 变一爻;多爻一起变时把变好的六爻传进来。
 */
export function huGua(lines, dongYao, bianLines){
	if(!isLines(lines)){ return null; }
	const mutual = (l)=>({ xiaHu: triOf(l.slice(1, 4)), shangHu: triOf(l.slice(2, 5)) });
	const t = trigramsOf(lines);
	const r = mutual(lines);
	const same = r.xiaHu === t.lo && r.shangHu === t.up;   // 只有乾为天、坤为地如此
	if(!same){ return { ...r, fromBian: false }; }
	const bl = isLines(bianLines) ? bianLines : bianGua(lines, dongYao);
	if(!bl){ return { ...r, fromBian: false, note: '互与本卦同（乾坤无互），然无动爻可变，仍出本互' }; }
	return { ...mutual(bl), fromBian: true, note: '乾坤无互，互其变卦' };
}

/** 体用:动爻所在的一半为用、另一半为体 */
export function tiYong(lines, dongYao){
	const t = trigramsOf(lines);
	if(!t || !isPos(dongYao)){ return null; }
	const yongZai = dongYao <= 3 ? 'lo' : 'up';
	return {
		yongGua: yongZai === 'lo' ? t.lo : t.up,
		tiGua: yongZai === 'lo' ? t.up : t.lo,
		yongZai, tiZai: yongZai === 'lo' ? 'up' : 'lo',
	};
}

/** 体互 / 用互 */
export function tiHuYongHu(lines, dongYao, bianLines){
	const hu = huGua(lines, dongYao, bianLines);
	const ty = tiYong(lines, dongYao);
	if(!hu || !ty){ return null; }
	const tiShang = ty.tiZai === 'up';
	return {
		...hu, ...ty,
		tiHu: tiShang ? hu.shangHu : hu.xiaHu,
		yongHu: tiShang ? hu.xiaHu : hu.shangHu,
	};
}

/** 一盘的全部变化:本 / 互(两个八卦)/ 变 / 错 / 综 + 体用 */
export function guaBianAll(up, lo, dongYao){
	const lines = linesOf(up, lo);
	if(!lines){ return null; }
	const bl = bianGua(lines, dongYao);
	return {
		ben: { up, lo, lines },
		hu: tiHuYongHu(lines, dongYao),
		bian: bl ? { ...trigramsOf(bl), lines: bl } : null,
		cuo: { ...trigramsOf(cuoGua(lines)), lines: cuoGua(lines) },
		zong: { ...trigramsOf(zongGua(lines)), lines: zongGua(lines) },
		dongYao,
	};
}

export default { huGua, tiYong, tiHuYongHu, bianGua, cuoGua, zongGua, guaBianAll, trigramsOf, linesOf };
