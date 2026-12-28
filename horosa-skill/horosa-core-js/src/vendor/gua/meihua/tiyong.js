// 梅花易数 · 把资料表对到「这一卦」上:哪几条体用诀用得着、所问那一占的五种关系、见到哪几卦并在一起、类象按字搜。
// 全部是查表,不生成断语;类象大表与体用各诀由调用方传进来(动态加载),这里不引。
import { matchesUserQuery } from '../../utils/scriptMode.js';
import { GUA_NAMES } from './bagua.js';
import { BIAN_YAO } from './data/hexiang.js';
import { ZHAN_BU } from './data/zhanBu.js';
import { REL_KEYS } from './shengke.js';
import { wordsOf } from './words.js';

/** 这一卦里出现了哪些情形。与 data/tiyongLun 每条的 tags 对 */
export function tagsOf(a){
	const out = new Set();
	if(!a || a.pending){ return out; }
	out.add(`topic:${a.topic.key}`);
	out.add(a.xian ? 'xiantian' : 'houtian');
	a.ying.forEach((y)=>{ out.add('ying'); out.add(`ying:${y.kind}`); if(y.kind === '方卦'){ out.add(`dir:${y.gua}`); } });
	if(!a.ying.length){ out.add('noying'); }
	if(a.dong.pos >= 5){ out.add('pos:high'); }
	if(a.verdict.tianshi){ return out; }                     // 问天时不分体用:生克、旺衰那些都不对应
	const [yong, ...later] = a.rows;
	const bian = a.rows[a.rows.length - 1];
	const hus = a.rows.slice(1, -1);
	const good = (r)=>r.rel === '用生体' || r.rel === '比和';
	const sheng = a.rows.filter((r)=>r.rel === '用生体');
	const ke = a.rows.filter((r)=>r.rel === '用克体');
	out.add(`rel:${yong.rel}`); out.add(`bian:${bian.rel}`); out.add(`ti:${a.ti.elem}`);
	if(good(yong) && bian.rel === '用克体'){ out.add('turn:ji-xiong'); }
	if(yong.rel === '用克体' && good(bian)){ out.add('turn:xiong-ji'); }
	const huHas = (rel)=>hus.some((r)=>r.rel === rel);
	// 「互变皆克」「互变又来生之」:变卦如此,互卦也有一个如此、没有一个相反(两互同变三卦全克的卦并不存在)
	if(yong.rel === '用生体' && bian.rel === '用克体' && huHas('用克体') && !huHas('用生体')){ out.add('turn:sheng-ke'); }
	if(yong.rel === '用克体' && bian.rel === '用生体' && huHas('用生体') && !huHas('用克体')){ out.add('turn:ke-sheng'); }
	const laterSheng = later.some((r)=>r.rel === '用生体'); const laterKe = later.some((r)=>r.rel === '用克体');
	if(yong.rel !== '用生体' && laterSheng && !laterKe){ out.add('turn:hu-sheng'); }
	if(yong.rel !== '用克体' && laterKe && !laterSheng){ out.add('turn:hu-ke'); }
	if(yong.rel === '用生体'){ out.add('sheng:yong'); }
	if(huHas('用生体')){ out.add('sheng:hu'); }
	if(bian.rel === '用生体'){ out.add('sheng:bian'); }
	if(huHas('用生体') || huHas('用克体')){ out.add('tihu'); }
	if(sheng.length){ out.add('hassheng'); }
	if(sheng.length && ke.length){ out.add('both'); }
	if(ke.length && !sheng.length){ out.add('onlyke'); }
	if(!ke.length){ out.add('noke'); }
	if(sheng.length > 1){ out.add('duosheng'); }
	if(ke.length > 1){ out.add('duoke'); }
	a.zhushi.items.forEach((it)=>{ if(it.beiKe.length){ out.add(`${it.kind}:beike`); } });
	if(a.dang.ti > a.dang.yong){ out.add('dang:ti'); }
	if(a.dang.yong > a.dang.ti){ out.add('dang:yong'); }
	if(a.ti.qi === '旺'){ out.add('wang'); }
	if(a.ti.qi === '衰'){ out.add('shuai'); if(a.dang.ti){ out.add('dang:ti&shuai'); } }
	if(ke.some((r)=>r.qi === '旺')){ out.add('ke:wang'); if(a.ti.qi === '衰'){ out.add('ke:wang&shuai'); } }
	if(sheng.some((r)=>r.qi === '旺')){ out.add('sheng:wang'); }
	if(a.rows.every((r)=>r.rel === '比和')){ out.add('allbi'); }
	if((a.topic.key === 'shiwu' || a.topic.key === 'jiaoyi') && a.rows.some((r)=>r.gua === '兑')){ out.add('see:兑&wu'); }
	return out;
}

// 先看事情怎么走(始终、转折、有没有生克),再看体卦本身,最后才是占物、宅气
const NEAR_ORDER = ['turn:', 'both', 'rel:', 'bian:', 'sheng:', 'ke:', 'duo', 'dang:', 'onlyke', 'noke', 'shuai', 'wang', 'allbi', 'topic:', 'ying', 'dir:', 'ti:', 'tihu'];
const rankOf = (tag)=>{ const i = NEAR_ORDER.findIndex((p)=>tag.indexOf(p) === 0); return i < 0 ? NEAR_ORDER.length : i; };
/** 用得着的几条(按轻重排),没有对上的不列 */
export function nearLun(lun, a){
	const has = tagsOf(a);
	return (lun || []).map((x, i)=>{
		const hit = x.tags.filter((t)=>has.has(t));
		return { x, i, rank: hit.length ? Math.min(...hit.map(rankOf)) : -1 };
	}).filter((r)=>r.rank >= 0).sort((m, n)=>m.rank - n.rank || m.i - n.i).map((r)=>r.x);
}

/** 一占的五种关系:本书那一句 + 别书同一占的那一句(没有就是 null) */
export function relTable(key, zhan){
	const { rel } = ZHAN_BU[key].fawei;
	return REL_KEYS.map((k)=>({ rel: k, own: (zhan.lines && zhan.lines[k]) || null, other: (rel && rel[k]) || null }));
}

/** 所问那一占,别书对眼下这种关系怎么说;不分体用或书里没写就是 null */
export function otherLine(a){
	if(!a || a.pending || a.verdict.tianshi){ return null; }
	const { rel } = ZHAN_BU[a.topic.key].fawei;
	return (rel && rel[a.rows[0].rel]) || null;
}

/** 动的那一半原来是哪一卦、动第几爻、变成哪一卦。不止一爻动时没有对应的说法,返 null */
export function movedOf(a){
	if(!a || a.pending || (a.dong.all && a.dong.by === 'side' && a.dong.all.length > 1)){ return null; }
	const gua = a.ben[a.bian.side];
	return { gua, yao: ((a.dong.pos - 1) % 3) + 1, to: a.bian.chu };
}

/** 这一爻动的变象:[[书的键, 原句]],没有就是空 */
export function movedXiang(a){
	const m = movedOf(a);
	const hit = m ? BIAN_YAO[m.gua][m.yao - 1] : null;
	return hit && hit.to === m.to ? hit.list : [];
}

/** 本卦、变卦的六十四卦名(互卦「只用八卦，不必取六十四卦名」,卷一 互卦起例) */
export function twoGua(a){
	return !a || a.pending ? [] : [{ label: '本卦', name: a.ben.name }, { label: '变卦', name: a.bian.name }];
}

/**
 * 按字搜:八卦、原书大表与别书一起找,返回 [{ gua, list: [{ men, src, words }] }]。
 * 门类名对上时整格都给;否则只给含这个字的几个词。
 */
export function searchXiang(query, main, bu, men){
	const q = `${query || ''}`.trim();
	if(!q || !main){ return []; }
	const take = (cell, k)=>(matchesUserQuery(k, q) ? wordsOf(cell) : wordsOf(cell).filter((w)=>matchesUserQuery(w, q)));
	return GUA_NAMES.map((gua)=>{
		const list = [];
		const push = (cell, k, src)=>{ if(cell && (!men || men === k)){ const words = take(cell, k); if(words.length){ list.push({ men: k, src, words }); } } };
		main.LEIXIANG_ORDER.forEach((k)=>push(main.LEIXIANG[gua][k], k, null));
		if(bu){ bu.BU_BOOKS.forEach((b)=>{ const t = bu.BU[b.key][gua]; if(t){ bu.BU_ORDER.forEach((k)=>push(t[k], k, b)); } }); }
		return { gua, list };
	}).filter((x)=>x.list.length);
}

/** 一卦的别书所载,按门类排:[{ men, list: [{ book, text }] }] */
export function buByMen(bu, gua, only){
	if(!bu){ return []; }
	return bu.BU_ORDER.filter((k)=>!only || only.indexOf(k) >= 0).map((k)=>({
		men: k, list: bu.BU_BOOKS.filter((b)=>bu.BU[b.key][gua] && bu.BU[b.key][gua][k]).map((b)=>({ book: b, text: bu.BU[b.key][gua][k] })),
	})).filter((x)=>x.list.length);
}
/** 同一份,按书排:[{ book, list: [{ men, text }] }] */
export function buByBook(bu, gua, only){
	if(!bu){ return []; }
	return bu.BU_BOOKS.filter((b)=>bu.BU[b.key][gua]).map((b)=>({
		book: b, list: bu.BU_ORDER.filter((k)=>bu.BU[b.key][gua][k] && (!only || only.indexOf(k) >= 0)).map((k)=>({ men: k, text: bu.BU[b.key][gua][k] })),
	})).filter((x)=>x.list.length);
}
