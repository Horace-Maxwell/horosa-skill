// 改造化煞（registry 第三派）。契约见 ./registry.js。
// 🔴 snapshotLines 只回正文行；段头由 LiqiWorkspace.buildSnapshot 统一冠。
import { huasha } from '../huasha.js';

import { GONG_DIR, GONG_ORDER_CW } from '../desk/boardGeom.js';
import { GONG_GUA, SHAN_24, OPP_GONG } from '../fengshuiData.js';

import { flowYearNow } from '../zeri.js';

const GONG_OPTS = [{ value: '0', label: '没填' }, ...GONG_ORDER_CW.map((g)=>({ value: String(g), label: `${GONG_DIR[g]} ${GONG_GUA[g]}` }))];
const TRIG_OPTS = [{ value: '', label: '没填' }, { value: 'jing', label: '安静' }, { value: 'dong', label: '有门路、灶、楼梯或在动土' }, { value: 'eshan', label: '有恶山恶水' }];
const TRIG_CN = { jing: '安静', dong: '有动象', eshan: '恶山恶水' };
const JX = (jx)=>(jx === 'good' ? 'good' : (jx === 'bad' ? 'bad' : ''));
const FIRES = (x)=>(x.fires ? '这一方有动象，要赶快化解' : '这一方安静，一般不出事');

export const defaults = {
	zhaiType: 'yang', xiangShan: '午', yun: 9,
	xingSha: [], env: {}, year: flowYearNow(),
	lishiGong: 0, duTianGong: 0, anJianGong: 0,
	zuoShanForRike: '', lingXingUse: '', lingXingShangShan: false,
};

export function compute(p) { return huasha(p); }

// 阴阳宅、向首、元运、流年归「房屋」一节;八方实况由宿主按 octant 画(左栏一张表,右栏「这一宫」一行)

export const octant = ({ p, patch })=>({
	title: '八方动静', opts: TRIG_OPTS, select: true,
	get: (g)=>p.env[g] || '', set: (g, v)=>patch({ env: { ...p.env, [g]: v } }),
});

// 落在各宫的煞:形煞、日课、理气、令星合在一起
function atGong(r, g) {
	const list = [];
	const put = (x, kind, bad)=>{ if (x.gong === g) { list.push({ name: x.name, kind, bad, x }); } };
	r.xingSha.forEach((x)=>put(x, 'xing', true));
	r.qiShaRike.filter((x)=>x.hit !== false).forEach((x)=>put(x, 'rike', x.fires));
	r.qiShaLiqi.forEach((x)=>put(x, 'liqi', x.fires));
	if (r.lingXing && r.lingXing.hit) { put({ ...r.lingXing, name: '令星煞' }, 'ling', true); }
	return list;
}

export function board(result, p) {
	const env = (p && p.env) || {};
	const cells = {};
	GONG_ORDER_CW.forEach((g)=>{
		const list = atGong(result, g);
		cells[g] = {
			main: list.length ? list[0].name : '', mainSize: 'small', tone: list.some((x)=>x.bad) ? 'bad' : '',
			sub: list.length ? '' : '没有煞',
			lines: [...list.slice(1).map((x)=>({ t: x.name, tone: x.bad ? 'bad' : '' })), TRIG_CN[env[g]] || ''],
		};
	});
	return { cells, center: { main: result.total, sub: '项煞' } };
}


const fixText = (list)=>(list.length > 1 ? list.map((f, i)=>`${i + 1}. ${f}`).join('　') : list.join(''));
// 接连几项用同一套化解的,第二项起只说同上
const fixOf = (list, i)=>{
	const t = fixText(list[i].fixList);
	for (let k = i - 1; k >= 0; k -= 1) { if (list[k].hit !== false) { return fixText(list[k].fixList) === t && t.length > 12 ? '同上' : t; } }
	return t;
};



export function snapshotLines(r) {
	const L = [];
	L.push(`${r.isYin ? '阴宅' : '阳宅'} ${r.xiangShan ? `向${r.xiangShan} ` : ''}${r.yun}运 · ${r.verdict.text}`);
	if (r.xingSha.length) {
		L.push('形煞：' + r.xingSha.map((x)=>`${x.name}${x.dir ? `(${x.dir})` : ''}—${x.harm}`).join('；'));
		L.push('形煞化解：' + r.xingSha.map((x)=>`${x.name}→${x.fixList.join('／')}`).join('；'));
	}
	const rk = r.qiShaRike.filter((x)=>x.hit !== false);
	if (rk.length) {
		L.push('气煞·日课：' + rk.map((x)=>`${x.name}${x.dir ? `(${x.dir})` : ''}${x.fires ? '·有动象须化' : '·静无灾'}`).join('；'));
	}
	// 坐山正犯岁破单列一句(登记坐山且犯才出)。
	if (r.zuoSuiPo && r.zuoSuiPoText) { L.push(`坐山岁破：${r.zuoSuiPoText}`); }
	if (r.qiShaLiqi.length) {
		L.push('气煞·理气：' + r.qiShaLiqi.map((x)=>`${x.dir}${x.name}(山${x.stars.shan}向${x.stars.xiang}运${x.stars.yun})${x.fires ? '·有动象须化' : '·静无灾'}`).join('；'));
	}
	if (r.lingXing && r.lingXing.hit) { L.push(`令星煞：${r.lingXing.verdict.text}（当令向星 ${r.lingXing.wangXiangStar} 居 ${r.lingXing.dir}）`); }
	if (r.wupin.length) { L.push('化解用品：' + r.wupin.map((w)=>w.name).join('、')); }
	L.push(`口径：${r.qiShaNote}`);
	return L;
}

export default { defaults, compute, snapshotLines, board, octant };