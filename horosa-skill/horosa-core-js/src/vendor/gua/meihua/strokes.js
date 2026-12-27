// 字占的笔画:按康熙笔画自动填,简体字先换成它的正字再数(韩 → 韓 17);部首按本字计(江从水,七画)。认不得的字返 null,由人填。
// 原书「西」作七画、「田」作六画,与康熙笔画差一两画,数法没有写明;所以每个字都留给人改。
import { charInfo } from '../../xingming/core/xingmingEngine.js';
import { ziOf } from './qigua.js';

// 姓名学里一至十按数值算,字占数的是笔画
const NUMERAL_STROKES = { 一: 1, 二: 2, 三: 3, 四: 5, 五: 4, 六: 4, 七: 2, 八: 2, 九: 2, 十: 2 };

/** 逐字的笔画数,次序同 ziOf(text) */
export function strokesOfText(text){
	return ziOf(text).map((c)=>{
		const v = NUMERAL_STROKES[c] || charInfo(c, 'given').strokes;
		return Number.isInteger(v) && v > 0 ? v : null;
	});
}
export default strokesOfText;
