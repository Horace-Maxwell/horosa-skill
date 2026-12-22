// 改造化煞（registry 第三派）。契约见 ./registry.js。
// 🔴 snapshotLines 只回正文行；段头由 LiqiWorkspace.buildSnapshot 统一冠。

import { huasha } from '../huasha.js';
import { XINGSHA_20, QISHA_TRIGGER, BUPIAN_5 } from '../fengshuiHuashaData.js';
import { POS_NAME, SHAN_ORDER, GONG_GUA } from '../fengshuiData.js';

const GONG8 = [1, 2, 3, 4, 6, 7, 8, 9];
const GONG_OPTS = [{ value: '0', label: '（未登记）' }, ...GONG8.map((g)=>({ value: String(g), label: POS_NAME[g] }))];
const XIANG_OPTS = SHAN_ORDER.map((s)=>({ value: s, label: `向${s}` }));
const YUN_OPTS = [1, 2, 3, 4, 5, 6, 7, 8, 9].map((n)=>({ value: String(n), label: `${n}运` }));
const TRIG_OPTS = [{ value: '', label: '（未录）' }, ...QISHA_TRIGGER.map((t)=>({ value: t.key, label: t.label }))];
const JX = (jx)=>(jx === 'good' ? 'good' : (jx === 'bad' ? 'bad' : ''));

export const defaults = {
	zhaiType: 'yang', xiangShan: '午', yun: 9,
	xingSha: [], env: {}, year: new Date().getFullYear(),
	lishiGong: 0, duTianGong: 0, anJianGong: 0,
	zuoShanForRike: '', lingXingUse: '', lingXingShangShan: false,
};

export function compute(p) { return huasha(p); }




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

export default { defaults, compute, snapshotLines };