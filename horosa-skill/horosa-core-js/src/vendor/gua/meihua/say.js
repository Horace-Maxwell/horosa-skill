// 梅花易数 · 盘面副题、快照、右栏共用的几句说明。整句给出,不在各处另拼。
import { yaoName } from './facade.js';
import { castFaLabel } from './qigua.js';
import { POSTURE_LABEL } from './yingqi.js';

const YAO = ['初爻', '二爻', '三爻', '四爻', '五爻', '上爻'];
export const yaoPosText = (p)=>(p === 1 ? '初爻' : (p === 6 ? '上爻' : `第${YAO[p - 1]}`));

/** 梅花看哪一爻、为什么。恰一爻动时只有爻名 */
export function dongText(a){
	if(!a){ return ''; }
	const d = a.dong;
	const all = d.all.map((p)=>yaoName(p, a.ben.lines[p - 1])).join('、');
	switch(d.by){
		case 'single': return `${yaoName(d.pos, a.ben.lines[d.pos - 1])}动`;
		case 'side': return `${all}同在${d.side === 'up' ? '上卦' : '下卦'}，一起变`;
		case 'top': return `${all}动，取最上面的${yaoPosText(d.pos)}`;
		case 'pick': return `手选${yaoPosText(d.pos)}`;
		case 'unpicked': return d.all.length ? `${all}动，还没选梅花看哪一爻` : '一爻不动，还没选梅花看哪一爻';
		default:
			if(!d.all.length){ return `一爻不动，按卦数取${yaoPosText(d.pos)}`; }
			return `${all}动${d.all.some((p)=>p <= 3) && d.all.some((p)=>p > 3) ? '，分在上下两半' : ''}，按卦数取${yaoPosText(d.pos)}`;
	}
}
/** 起法一句;旧事盘没记起法时为空 */
export function faText(a){ return a && a.cast.fa ? castFaLabel(a.cast.fa) : ''; }
/** 爻辞怎么看:先得数的卦「止以卦論」,爻辞只作参看 */
export const YAOCI_CAN = '数起的卦以体用为主，爻辞参看';
export function yaociNote(a){ return a && a.yaoci && a.yaoci.weigh === 'can' ? YAOCI_CAN : ''; }
/** 变卦与六爻盘的之卦不同时的一句 */
export function zhiNote(a){ return a && a.bian && a.zhi && !a.bian.sameAsZhi ? `六爻盘的之卦是${a.zhi.name}` : ''; }
export const HU_FROM_BIAN = '乾坤无互，取变卦的互';
export const posturesText = (c)=>(c ? `坐着加倍 ${c.base * 2}，站着照数 ${c.base}，走着取半 ${Math.ceil(c.base / 2)}；现在按${POSTURE_LABEL[c.posture]}算 ${c.n}` : '');
