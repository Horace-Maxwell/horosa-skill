// 灵签 · 签谱读取 + AI 快照(纯函数,零 UI 依赖)。
// 🔴 段头七段与 aiExport/presets.js AI_EXPORT_PRESET_SECTIONS.lingqian 逐字一致,且恒出全段头(开关只动段内文本)。
// 🔴 签文照原书字形录入快照(繁体 / 道藏本字),段名与说明用简体;不随页面「文字」显示档变。
// 🔴 签=冻结值:无头一律按 payload 里的签谱与签号回放,绝不重求。
import { LINGQIAN_SETS } from './data/lingqianSets.js';
import { JIAO_MODES, roundsSummary } from './core/lingqianCast.js';
import {
	LINGQIAN_SET_KEYS, DEFAULT_LINGQIAN_SET, LINGQIAN_SET_META, LINGQIAN_JIE_META, LINGQIAN_VISIBLE_LABELS,
	DEFAULT_LINGQIAN_VISIBLE, LINGQIAN_CATEGORY_OPTIONS, LINGQIAN_FENLEI_LABEL,
} from './lingqianMeta.js';

export {
	LINGQIAN_SET_KEYS, DEFAULT_LINGQIAN_SET, LINGQIAN_SET_META, LINGQIAN_JIE_META, LINGQIAN_VISIBLE_LABELS,
	DEFAULT_LINGQIAN_VISIBLE, LINGQIAN_CATEGORY_OPTIONS, LINGQIAN_FENLEI_LABEL,
};

export function findLingqianSet(key){
	return LINGQIAN_SETS.find((s)=>s.key === key) || null;
}
export function findLingqianSign(setKey, no){
	const set = findLingqianSet(setKey);
	if(!set){ return null; }
	const n = Math.floor(Number(no));
	return set.signs.find((g)=>g.no === n) || null;
}
export function lingqianSetLabel(key){
	return (LINGQIAN_SET_META[key] && LINGQIAN_SET_META[key].label) || '';
}

const CN = ['〇', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
// 签号 → 「第二十三签」(1–999)
export function lingqianOrdinal(no){
	const n = Math.floor(Number(no));
	if(!(n >= 1 && n <= 999)){ return ''; }
	const h = Math.floor(n / 100); const t = Math.floor((n % 100) / 10); const u = n % 10;
	let s = '';
	if(h){ s += `${CN[h]}百`; }
	if(t){ s += `${(t === 1 && !h) ? '' : CN[t]}十`; }
	else if(h && u){ s += '零'; }
	if(u){ s += CN[u]; }
	return `第${s}签`;
}

export function lingqianCategory(value){
	return LINGQIAN_CATEGORY_OPTIONS.find((o)=>o.value === value) || LINGQIAN_CATEGORY_OPTIONS[0];
}
// 原文里问类关键词的命中区间 [[start, end), …](按原文字位;简繁显示转换保持字数不变,区间同样适用)
export function lingqianHighlightRanges(text, category){
	const kws = lingqianCategory(category).kw;
	const s = `${text || ''}`;
	if(!s || !kws.length){ return []; }
	const sorted = kws.slice().sort((a, b)=>b.length - a.length);
	const out = [];
	let i = 0;
	while(i < s.length){
		const hit = sorted.find((k)=>s.startsWith(k, i));
		if(hit){ out.push([i, i + hit.length]); i += hit.length; }
		else{ i += 1; }
	}
	return out;
}

// 校记里录本的「甲■乙」照录,■ 换成斜线便于读
// 录本末尾没写完的半个括注去掉
export function lingqianNoteText(t){ return `${t || ''}`.replace(/\([^()]*$/, '').replace(/■/g, ' / ').replace(/\s+/g, ' ').trim(); }
// 底本名里的来源代号(HFL)不给读者看
export function lingqianEditionText(set){ return `${(set && set.source && set.source.edition) || ''}`.replace(/^[A-Z]+ · /, ''); }

const NOTE_AT = { verse: '签诗', ...LINGQIAN_VISIBLE_LABELS };
// 校记一行:「签诗 道 / 識；碧仙注 自宜 / 允相宜」(页面关掉的段不带)
function noteLine(sign, vis){
	const rows = (sign.notes || []).filter((n)=>n.at === 'verse' || vis[n.at] !== false).map((n)=>`${NOTE_AT[n.at] || n.at} ${lingqianNoteText(n.v)}`);
	return rows.length ? `校记:${rows.join('；')}` : '';
}

function jiaoLabel(mode){
	const hit = JIAO_MODES.find((m)=>m.value === mode);
	return hit ? hit.label : '';
}

/**
 * 七段快照。st:{ set, no, rounds, jiao, manualPick, question, category, visible, timeLines }。
 * 段头恒出;visible 只控段内行(所见即所得)。
 */
export function buildLingqianSnapshotText(st){
	const s = st || {};
	const set = findLingqianSet(s.set);
	const sign = findLingqianSign(s.set, s.no);
	if(!set || !sign){ return ''; }
	const vis = { ...DEFAULT_LINGQIAN_VISIBLE, ...(s.visible || {}) };
	const cat = lingqianCategory(s.category);
	const out = [];

	out.push('[起盘信息]');
	out.push(s.question ? `所问：${s.question}(问类：${cat.label})` : `(未录问事；问类：${cat.label})`);
	(s.timeLines || []).forEach((l)=>out.push(l));
	out.push('');

	out.push('[求签]');
	out.push(`签谱:${lingqianSetLabel(set.key)}(${set.book},共 ${set.count} 签)`);
	if(lingqianEditionText(set)){ out.push(`底本:${lingqianEditionText(set)}`); }
	if(s.manualPick){
		out.push('方式:手动查签(按已求得的签号查签文,本机未摇签)');
	}else{
		out.push(`确认:${jiaoLabel(s.jiao) || '一次圣筊'}`);
		const sum = roundsSummary(s.rounds, lingqianOrdinal);
		if(sum){ out.push(`经过:${sum}`); }
	}
	out.push('');

	out.push('[签题]');
	const head = [lingqianOrdinal(sign.no)];
	if(sign.grade){ head.push(sign.grade); }
	if(sign.stems){ head.push(`${sign.stems}`); }
	out.push(head.join(' · '));
	if(sign.story){ out.push(`典故题:${sign.story.replace(/[　]+/g, ' / ')}`); }
	out.push('');

	out.push('[签诗]');
	out.push(sign.verse.length ? sign.verse.join(' / ') : '(本签原书无签诗)');
	out.push('(签文照原书字形录入)');
	const notes = noteLine(sign, vis);
	if(notes){ out.push(notes); }
	out.push('');

	out.push('[解签]');
	let jieAny = false;
	LINGQIAN_JIE_META.forEach((m)=>{
		if(!sign[m.key] || !vis[m.key]){ return; }
		jieAny = true;
		out.push(`${m.label}:${sign[m.key].replace(/\n+/g, ' / ')}`);
	});
	if(!jieAny){ out.push(set.fields.length ? '(解签各段已在页面关闭,或本签原书缺)' : '(本签谱原书只有签诗,无解签文字)'); }
	out.push('');

	out.push('[分类断]');
	if(!vis.fenlei){ out.push('(分类断显示已关闭)'); }
	else if(!sign.fenlei){ out.push('(本签无分类断)'); }
	else{
		const asked = cat.fenlei.filter((k)=>sign.fenlei[k]);
		asked.forEach((k)=>out.push(`【所问】${LINGQIAN_FENLEI_LABEL[k] || k}:${sign.fenlei[k]}`));
		Object.keys(sign.fenlei).filter((k)=>asked.indexOf(k) < 0).forEach((k)=>out.push(`${LINGQIAN_FENLEI_LABEL[k] || k}:${sign.fenlei[k]}`));
	}
	out.push('');

	out.push('[典故]');
	if(!vis.gushi){ out.push('(典故显示已关闭)'); }
	else{ out.push(sign.gushi ? sign.gushi.replace(/\n+/g, ' ') : '(本签无典故记载)'); }
	return out.join('\n').trim();
}

/** 无头重算(AI 挂载「按设置重算」):签谱与签号取自 payload,绝不重求;齿轮 opts 可覆盖显示口径。 */
export function buildLingqianSnapshotForCase(payload, opts){
	try{
		const p = payload && typeof payload === 'object' ? payload : {};
		if(!p.set || !p.no){ return ''; }
		const o = p.options && typeof p.options === 'object' ? p.options : {};
		const g = opts && typeof opts === 'object' ? opts : {};
		// 齿轮三态:''/undefined = 随档;1/'1'/true = 显;0/'0'/false = 隐
		const vis = { ...DEFAULT_LINGQIAN_VISIBLE, ...(o.visible || {}) };
		Object.keys(DEFAULT_LINGQIAN_VISIBLE).forEach((k)=>{
			const v = g[`show_${k}`];
			if(v === undefined || v === null || v === ''){ return; }
			vis[k] = (v === 1 || v === '1' || v === true);
		});
		return buildLingqianSnapshotText({
			set: p.set,
			no: p.no,
			rounds: Array.isArray(p.rounds) ? p.rounds : [],
			jiao: o.jiao,
			manualPick: !!o.manualPick,
			question: (g.question !== undefined && g.question !== '') ? g.question : (o.question || ''),
			category: (g.category !== undefined && g.category !== null && g.category !== '') ? g.category : (o.category || 'general'),
			visible: vis,
			timeLines: Array.isArray(g.timeLines) && g.timeLines.length ? g.timeLines : (Array.isArray(o.timeLines) ? o.timeLines : []),
		});
	}catch(e){ return ''; }
}
