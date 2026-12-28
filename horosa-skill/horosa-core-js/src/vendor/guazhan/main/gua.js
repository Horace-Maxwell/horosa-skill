// 六爻起卦:卦名与爻文字、由爻值成卦、按时间 / 按手录爻起卦
// 从 GuaZhanMain.js 按职责拆出(门面保留原导入路径与对外导出;读源码的检查读「子模块 + 门面」全集,见 scripts/source-sets.json)。
import { getGua64, Gua64 } from '../../gua/GuaConst.js';
import { littleEndian } from '../../gua/littleEndian.js';
import * as AstroConst from '../../../constants/AstroConst.js';
import { castByMeihua } from '../../gua/meihua/castBy.js';
import { timeCastOpts } from './pageSettings.js';

export function guaText(gua){
	if(!gua){
		return '';
	}
	const ord = gua.ord !== undefined ? `第${gua.ord}卦` : '';
	const house = gua.house ? `${gua.house.name || ''}宫${gua.house.elem || ''}` : '';
	return `${ord} ${gua.name || ''} ${gua.desc || ''} ${house}`.trim();
}

export function lineText(line){
	if(line === undefined || line === null){
		return '';
	}
	return `${line}`.trim();
}

// 从六爻线值(0阴/1阳,初爻→上爻)算任一卦对象。自给自足:AI挂载经 regenerateSixyaoSnapshot→buildTimeGua 时
// gua 无 guaDesc(故旧版只剩本卦),但 yao 六爻线值始终在 → 据此稳定算出 之/互/错/综卦,挂载与导出都全面。
export function guaFromYaoValues(values){
	if(!values || values.length !== 6 || values.some((v)=>v !== 0 && v !== 1)){
		return null;
	}
	const g = getGua64(littleEndian(values));
	const idx = g ? g.index : null;
	return (idx !== null && idx !== undefined && Gua64[idx]) ? Gua64[idx] : null;
}

// 时间起卦(年月日时)——纯函数;页面的「时间卦」与 AI 挂载「起课时间」无头复用同一份。
// opts = 从哪天换年 / 闰月 / 23 点后的日数;不给就读本机记住的那一套(页面与无头路径才会起出同一卦)。
export function buildTimeGua(nongli, opts){
	const r = castByMeihua('time', {}, nongli, opts || timeCastOpts());
	if(r.error){ return null; }
	const base = buildLinesGua(r.lines, r.moving, nongli);
	return base ? { ...base, cast: r.cast } : null;
}

// 按爻起卦(用户亲手摇出 / 报出的六爻)——纯函数,与 buildTimeGua 同形产物;装配与 onManualCast 逐步相同
// (emptyYao → 填爻值与动爻 → getCurrentGua → setupYao),仅爻源不同。lines = 0 阴 / 1 阳 ×6(初爻在前);moving = 动爻位 1-6。
export function buildLinesGua(lines, moving, nongli){
	if(!Array.isArray(lines) || lines.length !== 6 || lines.some((v) => v !== 0 && v !== 1)){ return null; }
	const mv = Array.isArray(moving) ? moving : [];
	const yao = lines.map((v, i) => ({ value: v, change: mv.indexOf(i + 1) >= 0, color: AstroConst.AstroColor.Stroke, name: null }));
	const gua = getGua64(littleEndian(lines));
	const guaidx = gua ? gua.index : null;
	if(guaidx === null || guaidx === undefined || !Gua64[guaidx]){ return null; }
	for(let i = 0; i < yao.length; i++){ yao[i].name = Gua64[guaidx].yaoname[i]; }
	return { yao, currentGua: guaidx, nongli: nongli || null };
}
