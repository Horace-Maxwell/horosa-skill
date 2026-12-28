// 水龙 · 平洋水法（registry 第二派）。契约见 ./registry.js。
// 🔴 snapshotLines 只回正文行；段头由 LiqiWorkspace.buildSnapshot 统一冠。
import { shuilong } from '../shuilong.js';
import {
	DIXING_5, SHUILONG_4JI, SHUI_8JI_ZI, SHUI_8XIONG_ZI, SHUILONG_XUE_6, SHUILONG_3GE,
	XIDAO_LOUDAO, XIU_CHI_LONG, ZHAOSHEN, SHUILONG_JIGE, SHUILONG_XIONGGE, SHUILONG_WUXING,
} from '../fengshuiShuilongData.js';


const optsOf = (arr, get, blank = '没定')=>[{ value: '', label: blank }, ...arr.map(get)];
const DIXING_OPTS = DIXING_5.map((d)=>({ value: d, label: d }));
const flip = (list, v)=>{ const cur = new Set(list || []); if (cur.has(v)) { cur.delete(v); } else { cur.add(v); } return Array.from(cur); };
const tone = (jx)=>(jx === 'good' || jx === 'bad' ? jx : '');

export const defaults = {
	dixing: '平原', pingGangJianShui: true, ji: '', xuanwu: '', chanRao: 1,
	jiZi: [], xiongZi: [], xueXing: '', geKey: '', xidao: '', huanbao: 0, zhuanzhe: 0,
	xiuchi: '', houKong: null, zhaoshen: '', jiGe: '', xiongGe: '', wuxing: '',
};

export function compute(p) { return shuilong(p); }

// 水形八吉字、八凶字在中栏的卡片上点(每个字带一句说明)



export function snapshotLines(r) {
	const L = [];
	L.push(`分派：${r.pai.label}（${r.pai.by}）· ${r.gaocun}`);
	if (r.items.length) { L.push('逐项：' + r.items.map((it)=>`${it.name}${it.verdict}(${it.score > 0 ? '+' : ''}${it.score})`).join('；')); }
	L.push(`总分 ${r.total} · ${r.grade.text}（合${r.goodN}·违${r.badN}）`);
	if (r.ge) { L.push(`三大格：${r.ge.name} → 立向 ${r.lixiang.map((l)=>`${l.when}宜${l.how}`).join('；')}`); }
	if (r.jiZi.length || r.xiongZi.length) { L.push(`水形字：吉[${r.jiZi.join('')}] 凶[${r.xiongZi.join('')}]`); }
	L.push(r.priority.text);
	L.push(r.note);
	return L;
}

export default { defaults, compute, snapshotLines };