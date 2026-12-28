// 后端逐条看时,有几类条件(半日、时段、会照、值日星……)只说合不合,不说「这一刻到底是什么」。
// 把这一条换成每个可选的值各问一次 —— 同一个引擎、同一刻、同一套口径 —— 合的那个就是答案。只供界面显示,
// 合不合仍以原来那一次判读为准;补问失败不影响原来的结果,那一格照旧空着。
import { SU28 } from '../guolao/guolaoData.js';
import { QIZHENG_CONDITION_TYPES, QZ_GONG12 } from '../divination/zeri/qizhengZeriConditionTypes.js';
import { INDIA_CONDITION_TYPES } from '../divination/zeri/indiaZeriConditionTypes.js';
import { CONDITION_TYPES } from '../divination/zeri/conditionTypes.js';

const TYPES = { qizheng: QIZHENG_CONDITION_TYPES, india: INDIA_CONDITION_TYPES, tianxing: CONDITION_TYPES };
const valuesOf = (spec, key)=>((spec.fields || []).find((f)=>f.key === key).options || []).map((o)=>o.value);
// 逐值换:单选键直接换,多选键换成只含这一个
const each = (key, extra)=>(p, spec)=>valuesOf(spec, key).map((v)=>({ params: { ...p, ...(extra || {}), [key]: Array.isArray(spec.defaults[key]) ? [v] : v } }));

const ASK = {
	qizheng: {
		asc_gong: each('values'),
		day_night: each('value'),
		body_rel: each('rel'),
		combust: (p)=>['fu', 'combust', 'free'].map((mode)=>({ params: { ...p, mode } })),   // 伏在焦的范围里头,先问近的
		hua_lu: (p)=>(p.where === 'xiu' ? SU28 : QZ_GONG12).map((v)=>({ params: { ...p, values: [v] } })),
	},
	india: {
		nakshatra: (p, spec)=>((p.body || 'Moon') === 'Moon' ? [] : each('values')(p, spec)),
		karana: each('values'),
		planet_sign: each('values'),
		retro: each('state'),
		day_kalam: (p)=>[{ params: { ...p, mode: 'in' } }],
		muhurta_seg: (p, spec)=>[...(p.pick === 'abhijit' ? [{ params: { ...p, pick: 'abhijit' } }] : []), ...each('grades', { pick: 'grade' })(p, spec)],
		choghadia: each('values', { natures: [] }),
		hora_vedic: each('values'),
		day_night_in: each('value'),
	},
	tianxing: { planetary_hour: each('planet') },
};
// 一个都不合时怎么说
const KALAM = { rahu: '不在 Rahu Kalam 里', yama: '不在 Yama Ganda 里', gulika: '不在 Gulika Kalam 里' };
const NONE_TEXT = { body_rel: ()=>'不同宫，也不对照、不三合', day_kalam: (p)=>KALAM[p.kind] || '' };

const leavesOf = (node, out)=>{
	if(!node){ return out; }
	const kids = node.conditions || node.children;
	if(kids){ kids.forEach((c)=>leavesOf(c, out)); }else{ out.push(node); }
	return out;
};

// 发出去的条件树 → 要补问的:[{ at 第几条叶子, type, asks: [{ params }] }]
export function probePlan(schoolKey, sent){
	const ask = ASK[schoolKey];
	if(!ask){ return []; }
	return leavesOf(sent, []).map((l, at)=>{
		const make = ask[l.type];
		return make ? { at, type: l.type, params: l.params || {}, asks: make(l.params || {}, TYPES[schoolKey][l.type]) } : null;
	}).filter((x)=>x && x.asks.length);
}

// sent 发出去的条件树;explain(条件树) → Promise<{ tree }>。返回的判读树里,补问到的叶子带 seen:{ type, params } 或 { text }
export function explainWithProbes(schoolKey, sent, explain){
	const plan = probePlan(schoolKey, sent);
	const main = explain(sent);
	if(!plan.length){ return main; }
	const conditions = plan.flatMap((x)=>x.asks.map((a)=>({ type: x.type, params: a.params })));
	return Promise.all([main, Promise.resolve().then(()=>explain({ type: 'any', conditions })).catch(()=>null)]).then(([rsp, extra])=>{
		const got = extra && extra.tree ? leavesOf(extra.tree, []) : [];
		if(!rsp || !rsp.tree || got.length !== conditions.length){ return rsp; }
		const tree = JSON.parse(JSON.stringify(rsp.tree));
		const leaves = leavesOf(tree, []);
		let i = 0;
		plan.forEach((x)=>{
			const hit = x.asks.find((a, k)=>got[i + k].pass);
			i += x.asks.length;
			const none = !hit && NONE_TEXT[x.type] ? NONE_TEXT[x.type](x.params) : '';
			if(leaves[x.at] && (hit || none)){ leaves[x.at].seen = hit ? { type: x.type, params: hit.params } : { text: none }; }
		});
		return { ...rsp, tree };
	});
}
