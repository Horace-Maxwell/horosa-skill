// 姓名学 · 界面与 AI 快照共用的说明句(逐格的吉凶依据、特别数提醒)。
// 单放一个文件:界面上显示的拼接句要能被英文抽句工具收到(快照文件按约定不收),中文原文两边一字不差。
import { GE_LABEL } from './xingmingEngine.js';
import { SHULI_SOURCE } from '../data/shuli81.js';

// 「释义:详细」多给的两项:这个数的吉凶依据(原书吉凶数表明列,还是按简表与逐数详解的措辞归纳)与特别数标记
const FLAG_TEXT = { shortLife: '短命数(第 44 页)', destruction: '破坏数(第 44 页)', leader: '头领数(第 45 页)', femaleXiong: '女命大凶(第 45 页)' };
export function shuliDetailParts(g){
	if(!g){ return []; }
	const out = [g.listed ? `吉凶依据:第 ${SHULI_SOURCE.listPages.split('–')[0]} 页吉凶数表明列` : `吉凶依据:吉凶数表未列,按第 ${SHULI_SOURCE.shortPages} 页简表与第 ${SHULI_SOURCE.detailPages} 页详解的措辞归纳`];
	const flags = (g.flags || []).map((f)=>FLAG_TEXT[f]).filter(Boolean);
	if(flags.length){ out.push(`特别数:${flags.join('、')}`); }
	if(g.note){ out.push(`另:${g.note}`); }
	return out;
}

export function reminderLines(result){
	const out = [];
	if(!result || !result.ok){ return out; }
	const ge = result.ge;
	['ren', 'di', 'wai', 'zong'].forEach((k)=>{
		const g = ge[k];
		if(g.flags.includes('shortLife')){ out.push(`${GE_LABEL[k]} ${g.value} 是短命数(第 44 页)`); }
		if(g.flags.includes('destruction')){ out.push(`${GE_LABEL[k]} ${g.value} 是破坏数(第 44 页)`); }
		if(g.flags.includes('femaleXiong')){ out.push(`${GE_LABEL[k]} ${g.value} 是头领数:男命吉,女命大凶(第 45 页)`); }
		else if(g.flags.includes('leader') && !result.gender){ out.push(`${GE_LABEL[k]} ${g.value} 是头领数:男命吉,女命大凶(第 45 页);未定性别,按男命判`); }
	});
	if(result.summary.singleSingle){ out.push('单姓单名:外格两头都是假数,恒为 2(第 43 页)'); }
	const manual = [...result.surnameChars, ...result.givenChars].filter((c)=>c.source === 'manual');
	if(manual.length){ out.push(`手填笔画:${manual.map((c)=>`${c.ch} ${c.strokes}`).join('、')}`); }
	const amb = [...result.surnameChars, ...result.givenChars].filter((c)=>c.ambiguous);
	if(amb.length){ out.push(`一简对多繁、笔画不同:${amb.map((c)=>`${c.ch}(取 ${c.trad};可选 ${c.candidates.map((x)=>`${x.ch} ${x.strokes}`).join(' / ')})`).join('、')}`); }
	return out;
}
