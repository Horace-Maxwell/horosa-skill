// 梅花易数 · 看哪一爻。
//
// 原书诸起法一卦恰好动一爻。摇钱、蓍草、手录会得零到六个动爻,这种卦按梅花怎么看,原书没有说;
// 下面除「恰一爻动」以外都是本软件的取法,盘上要照实写明:
//   · 动爻都在同一半:那一半为用、另一半为体(「動者為用，靜者為體」,卷三 變卦式八則),动爻一起变 → 变卦与六爻的之卦相同;
//   · 上下都有动,或一爻不动:分不出体用 → 按本卦重取一爻(「凡起動爻，以重卦總數除六…取爻當以時加之」,卷一 爻以六除)。
import { XIANTIAN_NUM, ZHI } from './bagua.js';
import { trigramsOf, bianGua } from './bian.js';

export const MULTI_DONG_MODES = ['auto', 'shu', 'top', 'pick'];

const isPos = (n)=>Number.isInteger(n) && n >= 1 && n <= 6;

/** 按卦数加时辰取一爻;没有时辰数就不加,算式里照实写 */
export function yaoByGuaShu(lines, shi){
	const t = trigramsOf(lines);
	if(!t){ return null; }
	const u = XIANTIAN_NUM[t.up]; const l = XIANTIAN_NUM[t.lo];
	const h = Number.isInteger(shi) && shi >= 1 && shi <= 12 ? shi : 0;
	const total = u + l + h;
	const pos = total % 6 || 6;
	return { pos, total, calc: `${t.up}${u} + ${t.lo}${l}${h ? ` + ${ZHI[h - 1]}时${h}` : ''} = ${total}，÷6 余 ${pos}` };
}

/**
 * lines 六爻(1 阳 0 阴,自下而上)、moving 动爻位 1..6、mode 不止一爻动时的取法、pick 手选的爻、shi 起卦那一刻的时支数。
 * 返回:
 *   pos       梅花看哪一爻(1..6);mode = 'pick' 而还没选时为 null
 *   by        single 恰一爻动 / side 同一半一起动 / shu 按卦数取 / top 取最上面的动爻 / pick 手选 / unpicked 等着手选
 *   side      用卦在哪一半:'up' | 'lo'(pos 为 null 时 null)
 *   bianLines 变卦六爻;zhiLines 六爻盘的之卦(动爻全变);sameAsZhi 两者是否相同
 *   all       全部动爻位;calc 按卦数取时的算式
 */
export function pickDong({ lines, moving, mode = 'auto', pick, shi } = {}){
	if(!Array.isArray(lines) || lines.length !== 6 || lines.some((v)=>v !== 0 && v !== 1)){ return null; }
	const all = Array.from(new Set((Array.isArray(moving) ? moving : []).map(Number).filter(isPos))).sort((a, b)=>a - b);
	const zhiLines = lines.map((v, i)=>(all.indexOf(i + 1) >= 0 ? 1 - v : v));
	const done = (pos, by, extra = {})=>{
		const bianLines = extra.bianLines || bianGua(lines, pos);
		return {
			pos, by, all, side: pos <= 3 ? 'lo' : 'up', calc: extra.calc || '',
			bianLines, zhiLines, sameAsZhi: bianLines.join('') === zhiLines.join(''),
		};
	};
	if(isPos(pick)){ return all.length === 1 && all[0] === pick ? done(pick, 'single') : done(pick, 'pick'); }
	if(all.length === 1){ return done(all[0], 'single'); }
	if(mode === 'pick'){
		return { pos: null, by: 'unpicked', all, side: null, calc: '', bianLines: null, zhiLines, sameAsZhi: false };
	}
	if(mode === 'top' && all.length){ return done(all[all.length - 1], 'top'); }
	const low = all.filter((p)=>p <= 3).length;
	if(mode === 'auto' && all.length > 1 && (low === 0 || low === all.length)){
		return done(all[all.length - 1], 'side', { bianLines: zhiLines });
	}
	const r = yaoByGuaShu(lines, shi);
	return done(r.pos, 'shu', { calc: r.calc });
}

export default pickDong;
