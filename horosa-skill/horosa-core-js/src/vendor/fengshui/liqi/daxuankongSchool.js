// 大玄空（单盘挨星）· 派模块（registry 范式首派）。
// 契约见 ./registry.js：{ defaults, compute, Params, Chart, Panel, snapshotLines }。
// 🔴 snapshotLines 只回正文行，段头【风水·派名】由 LiqiWorkspace.buildSnapshot 统一冠 —— 自带段头会产双段头、
//    被 AI 导出的段过滤器当独立段切坏。

import { daxuankong } from '../daxuankong.js';
import { SHAN_ORDER, YUN_YEARS } from '../fengshuiData.js';


const SHAN_OPTS = SHAN_ORDER.map((s)=>({ value: s, label: s }));
const YUN_OPTS = Object.keys(YUN_YEARS).map((y)=>({ value: +y, label: `${y}运 ${YUN_YEARS[y][0]}–${YUN_YEARS[y][1]}` }));
const ZHAI_OPTS = [{ value: 'yang', label: '阳宅' }, { value: 'yin', label: '阴宅(父母星)' }];
const HALF_OPTS = [{ value: 'first', label: '前十年(归上元)' }, { value: 'second', label: '后十年(归下元)' }];
const ENV_GONGS = [
	{ gong: 1, label: '坎(北)' }, { gong: 2, label: '坤(西南)' }, { gong: 3, label: '震(东)' }, { gong: 4, label: '巽(东南)' },
	{ gong: 6, label: '乾(西北)' }, { gong: 7, label: '兑(西)' }, { gong: 8, label: '艮(东北)' }, { gong: 9, label: '离(南)' },
];
const JX_CLASS = (jx)=>(jx === 'good' ? 'is-good' : (jx === 'bad' ? 'is-warn' : ''));

export const defaults = {
	zuoShan: '子', yun: 9, wuYunHalf: 'first', zhaiType: 'yang', envs: {},
	year: new Date().getFullYear(),
};

export function compute(p) {
	return daxuankong({
		zuoShan: p.zuoShan, yun: p.yun, wuYunHalf: p.wuYunHalf,
		zhaiType: p.zhaiType, envs: p.envs, year: p.year,
	});
}




// 只回正文行；段头由宿主统一冠。
export function snapshotLines(r) {
	const L = [];
	L.push(`坐${r.zuoShan}（${r.zuoGua || '—'}宫）${r.yun}运 · ${r.yuanLabel} · ${r.zhaiType === 'yin' ? '阴宅(父母星)' : '阳宅(挨星)'}`);
	L.push(`${r.center}入中${r.centerNature.yinYang ? `（${r.centerNature.roleName}·${r.centerNature.yinYang}星）` : `（${r.centerNature.roleName}）`} · ${r.forward ? '顺飞' : '逆飞'}`);
	L.push('八宫挨星：' + r.palaces.map((p)=>`${p.gua}${p.star}${p.env ? `(${p.envCn})` : ''}`).join(' '));
	L.push(`正神 ${r.zhengStars.join('')} / 零神 ${r.lingStars.join('')} · ${r.ju.text}（合${r.goodN}·反${r.badN}）`);
	const warn = r.palaces.filter((p)=>p.jx === 'bad');
	if (warn.length) { L.push('警示：' + warn.map((p)=>`${p.gua}方${p.verdict || p.wuHuangWarn}`).join('；')); }
	const good = r.palaces.filter((p)=>p.heShi || p.heSC);
	if (good.length) { L.push('合十合生成：' + good.map((p)=>`${p.gua}方${p.star}${p.heShi ? '合十主财' : '合生成主贵'}`).join('；')); }
	if (r.wuHuangNote) { L.push(r.wuHuangNote); }
	return L;
}

export default { defaults, compute, snapshotLines };