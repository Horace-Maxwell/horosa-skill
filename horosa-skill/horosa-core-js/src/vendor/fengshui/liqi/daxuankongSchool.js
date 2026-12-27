// 大玄空（单盘挨星）· 派模块（registry 范式首派）。
// 契约见 ./registry.js：{ defaults, compute, Params, Chart, Panel, snapshotLines }（另有 board / octant / Palace,见同处）。
// 🔴 snapshotLines 只回正文行，段头【风水·派名】由 LiqiWorkspace.buildSnapshot 统一冠 —— 自带段头会产双段头、
//    被 AI 导出的段过滤器当独立段切坏。
import { daxuankong } from '../daxuankong.js';

import { DAXUANKONG_ENV_OPTS, DAXUANKONG_ENV_CN } from '../fengshuiLiqiDeepData.js';
import { flowYearNow } from '../zeri.js';

const HALF_OPTS = [{ value: 'first', label: '前十年，归上元' }, { value: 'second', label: '后十年，归下元' }];
const tone = (jx)=>(jx === 'good' || jx === 'bad' ? jx : '');

export const defaults = {
	zuoShan: '子', yun: 9, wuYunHalf: 'first', zhaiType: 'yang', envs: {},
	year: flowYearNow(),
};

export function compute(p) {
	return daxuankong({
		zuoShan: p.zuoShan, yun: p.yun, wuYunHalf: p.wuYunHalf,
		zhaiType: p.zhaiType, envs: p.envs, year: p.year,
	});
}

// 坐山、元运、阴阳宅归「房屋」一节;这里只剩五运时归上元还是下元

export const octant = ({ p, patch })=>({
	title: '八方形势', opts: DAXUANKONG_ENV_OPTS, select: true,
	get: (g)=>p.envs[g] || '', set: (g, v)=>patch({ envs: { ...p.envs, [g]: v } }),
});

export function board(result) {
	const cells = {};
	result.palaces.forEach((x)=>{
		cells[x.gong] = { main: x.star, sub: x.roleName.slice(0, 2), tone: tone(x.jx), lines: [x.env ? { t: DAXUANKONG_ENV_CN[x.env] || '', tone: tone(x.jx) } : ''] };
	});
	return { cells, center: { main: result.center, sub: `入中${result.forward ? '顺' : '逆'}飞` } };
}


const envText = (p)=>`${p.star} ${p.roleName.slice(0, 2)}${p.env ? `，${p.envCn}` : ''}${p.verdict ? `：${p.verdict}` : ''}`;
const extras = (r, p, row)=>[
	p.poLing ? row('水破令星', `当令星${p.star}见去水口，主损丁`, 'bad', `pl-${p.gong}`) : null,
	p.star === 5 && p.env ? row('五黄水法', p.wuHuangWarn, p.env === 'qu' ? 'bad' : '', `wh-${p.gong}`) : null,
	p.heShi ? row('合十主财', `挨星${p.star}与${r.yun}运合十`, 'good', `hs-${p.gong}`) : null,
	p.heSC ? row('合生成主贵', `挨星${p.star}与${r.yun}运合生成`, 'good', `sc-${p.gong}`) : null,
];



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

export default { defaults, compute, snapshotLines, board, octant };