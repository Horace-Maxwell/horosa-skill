// 笔画表一百多 KB,用到字占才加载。载好之前自动笔画是空的(界面照样能手填),载好后自己补上。
import { ziOf } from './qigua.js';

let mod = null;
let pending = null;
export function warmStrokes(){
	if(mod){ return Promise.resolve(mod); }
	if(!pending){
		pending = import('./strokes.js').then((m)=>{ mod = m; return m; }).catch(()=>{ pending = null; return null; });
	}
	return pending;
}
/** 逐字的自动笔画;表还没载好时一律空着 */
export function autoStrokes(text){
	return mod ? mod.strokesOfText(text) : ziOf(text).map(()=>null);
}
/** 填过的用填的(own 按「第几个字 + 字」记,换了字就不再沿用),没填的用自动笔画 */
export function strokesFor(text, own){
	const auto = autoStrokes(text);
	const mine = own || {};
	return ziOf(text).map((c, i)=>(mine[`${i}${c}`] > 0 ? mine[`${i}${c}`] : auto[i]));
}
