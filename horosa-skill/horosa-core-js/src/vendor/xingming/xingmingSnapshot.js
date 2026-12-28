// 姓名学:页面设置 / 随命盘记录存的逐字选择 / 姓名事盘的内容 / AI 快照正文 —— 页面、AI 挂载无头重算、AI 导出同一份。
// 随命盘记录存的是 record.xingming = { split, trad, overrides, candidates }(只存用户亲手选的;命盘的姓名与性别本身只读)。
// 存成事盘(类型「姓名」)的是 payload = { name, split, gender, trad, overrides, candidates, options, snapshot }(见 xingmingCasePayload)。
import { definePageSettings } from '../utils/pageSettingsStore.js';
import { analyzeName, splitFullName, hanOnly, foreignLetters, GE_KEYS, GE_LABEL, GRADE_LABEL, isCompoundSurname, wxYinYangLabel } from './core/xingmingEngine.js';
import { SHULI_SOURCE } from './data/shuli81.js';
import { SANCAI_SOURCE } from './data/sancai.js';
import { shuliDetailParts, reminderLines } from './core/xingmingText.js';

// 右栏按要做的事分页:解读(五格数理与三才)/ 比名(候选并排)/ 起名(按笔画找四格全吉的名)/ 依据
export const XINGMING_TABS = [
	{ key: 'jiedu', label: '解读' },
	{ key: 'biming', label: '比名' },
	{ key: 'qiming', label: '起名' },
	{ key: 'yiju', label: '依据' },
];

// 排盘设置跨会话保留(口径与显示);姓名、逐字的选择是每个人的输入,不在这里
export const XINGMING_PAGE_SETTINGS = definePageSettings('horosa.xingming.settings.v1', {
	tab: { label: '页签', def: 'jiedu', oneOf: XINGMING_TABS.map((t)=>t.key) },
	surnameMode: { label: '复姓识别', def: 'auto', oneOf: ['auto', 'single'] },
	detail: { label: '释义', def: 'brief', oneOf: ['brief', 'full'] },
	pickLen: { label: '起名字数', def: 2, oneOf: [1, 2] },
	pickSancai: { label: '起名三才', def: 'any', oneOf: ['any', 'noXiong'] },
});

export const XINGMING_SECTIONS = ['姓名与笔画', '五格', '八十一数理', '三才', '提醒', '候选比较'];
export const CANDIDATE_MAX = 20;

// 命盘名里括号中的注记(「张伟(测试)」)不算姓名
// 不是人名的占位标题(AI 工具按临时出生资料起的命盘没给姓名时用它):当作没有姓名
const PLACEHOLDER_NAMES = ['命盘时间'];
const stripNotes = (text)=>String(text || '').replace(/[（(【\[〔][^）)】\]〕]*[）)】\]〕]/g, '');
export function nameFromText(text){
	const s = hanOnly(stripNotes(text));
	return PLACEHOLDER_NAMES.indexOf(s) >= 0 ? '' : s;
}

export function genderOf(raw){
	const s = `${raw === undefined || raw === null ? '' : raw}`.trim();
	if(s === '0' || s === '女' || /^f(emale)?$/i.test(s)){ return 'female'; }
	if(s === '1' || s === '男' || /^m(ale)?$/i.test(s)){ return 'male'; }
	return '';
}

// 随记录存的那一份:形状不对的一律丢掉(导入的旧档、手改的 JSON)
export function normalizeXingmingRecord(x){
	const src = x && typeof x === 'object' && !Array.isArray(x) ? x : {};
	const out = {};
	if(src.split === 1 || src.split === 2){ out.split = src.split; }
	// 一个字 = 一个码位(扩展区的字在 JS 字符串里占两个长度单位,按码位数)
	const oneHan = (t)=>Array.from(t).length === 1 && hanOnly(t) === t;
	const keyOk = (k)=>/^[sg]:/.test(k) && oneHan(k.slice(2));
	const trad = {};
	Object.keys(src.trad || {}).forEach((k)=>{
		const v = src.trad[k];
		if(keyOk(k) && typeof v === 'string' && oneHan(v)){ trad[k] = v; }
	});
	if(Object.keys(trad).length){ out.trad = trad; }
	const overrides = {};
	Object.keys(src.overrides || {}).forEach((k)=>{
		const v = Number(src.overrides[k]);
		if(keyOk(k) && Number.isInteger(v) && v >= 1 && v <= 99){ overrides[k] = v; }
	});
	if(Object.keys(overrides).length){ out.overrides = overrides; }
	if(Array.isArray(src.candidates)){
		const seen = new Set();
		const list = src.candidates.map((c)=>hanOnly(c)).filter((c)=>c && Array.from(c).length <= 4 && !seen.has(c) && seen.add(c));
		if(list.length){ out.candidates = list.slice(0, CANDIDATE_MAX); }
	}
	return out;
}

// 拆姓与名:手动指定的姓长(1 / 2)优先;否则按设置(自动认《百家姓》复姓 / 一律单姓)
// 名字里夹着假名等非汉字(foreign)时照拆,由 analyzeName 整名拒算
export function splitName(full, opts = {}){
	const s = nameFromText(full);
	const foreign = foreignLetters(stripNotes(full));
	const n = Array.from(s).length;
	// 只写了一个复姓(「欧阳」)又指明按复姓:整串是姓,名还没有(起名时先只写姓)
	if(n === 2 && opts.split === 2 && isCompoundSurname(s)){ return { surname: s, given: '', how: 'manual', foreign }; }
	if(n < 2){ return { surname: s, given: '', how: 'tooShort', foreign }; }
	const chars = Array.from(s);
	if((opts.split === 1 || opts.split === 2) && n > opts.split){
		return { surname: chars.slice(0, opts.split).join(''), given: chars.slice(opts.split).join(''), how: 'manual', foreign };
	}
	if(opts.surnameMode === 'single'){ return { surname: chars[0], given: chars.slice(1).join(''), how: 'single', foreign }; }
	const r = splitFullName(s);
	return { ...r, how: isCompoundSurname(r.surname) ? 'compound' : 'auto', foreign };
}

// 命盘记录 → 引擎输入
export function xingmingInputFromRecord(rec, settings = {}){
	const r = rec || {};
	const saved = normalizeXingmingRecord(r.xingming);
	const parts = splitName(r.name, { split: saved.split, surnameMode: settings.surnameMode });
	return {
		...parts, gender: genderOf(r.gender), fullName: nameFromText(r.name),
		trad: saved.trad || {}, overrides: saved.overrides || {}, candidates: saved.candidates || [], split: saved.split,
	};
}

// ── 姓名事盘 ──
// 存的是输入原样(整名照打的写法,夹着假名也照存 —— 载回来页面如实说「本页不算」)与亲手做的选择;
// 选择只留名里还有的字(改过名的旧选择不带进去)。性别:male / female / ''(未定)
export const XINGMING_NAME_MAX = 16;
const GENDERS = ['male', 'female', ''];
export function pruneChoices(x, surname, given){
	const have = { s: new Set(Array.from(hanOnly(surname))), g: new Set(Array.from(hanOnly(given))) };
	const keep = (m)=>{
		const out = {};
		Object.keys(m || {}).forEach((k)=>{ if(have[k.slice(0, 1)] && have[k.slice(0, 1)].has(k.slice(2))){ out[k] = m[k]; } });
		return out;
	};
	return { trad: keep(x.trad), overrides: keep(x.overrides) };
}
export function normalizeXingmingCasePayload(p){
	const src = p && typeof p === 'object' && !Array.isArray(p) ? p : {};
	const x = normalizeXingmingRecord(src);
	const opts = src.options && typeof src.options === 'object' ? src.options : {};
	return {
		name: typeof src.name === 'string' ? Array.from(src.name).slice(0, XINGMING_NAME_MAX).join('') : '',
		split: x.split,
		gender: GENDERS.indexOf(src.gender) >= 0 ? src.gender : '',
		trad: x.trad || {}, overrides: x.overrides || {}, candidates: x.candidates || [],
		options: {
			surnameMode: opts.surnameMode === 'single' ? 'single' : 'auto',
			detail: opts.detail === 'full' ? 'full' : 'brief',
		},
	};
}
// 事盘内容 → 引擎输入(复姓识别、释义详略按存下那一刻的口径;挂载时可由记录上的挂载设置盖过)
export function xingmingInputFromCase(payload, settings){
	const p = normalizeXingmingCasePayload(payload);
	const surnameMode = settings && settings.surnameMode ? settings.surnameMode : p.options.surnameMode;
	const parts = splitName(p.name, { split: p.split, surnameMode });
	return { ...parts, gender: p.gender, fullName: nameFromText(p.name), trad: p.trad, overrides: p.overrides, candidates: p.candidates, split: p.split };
}
// 页面现在的输入 → 存进事盘的内容(含 AI 读的快照正文)
export function xingmingCasePayload({ name, split, gender, trad, overrides, candidates }, settings = {}){
	const parts = splitName(name, { split, surnameMode: settings.surnameMode });
	const kept = pruneChoices({ trad, overrides }, parts.surname, parts.given);
	const body = normalizeXingmingCasePayload({ name, split, gender, trad: kept.trad, overrides: kept.overrides, candidates, options: settings });
	const out = { ...body };
	if(out.split === undefined){ delete out.split; }
	out.snapshot = buildXingmingSnapshotText(xingmingInputFromCase(body), body.options);
	return out;
}
// 两份内容是否一样(不比快照正文与存的时间;复姓识别 / 释义详略要比 —— 快照正文按它写):随改随存时没变就不写
export function sameXingmingCase(a, b){
	const pick = (p)=>{ const n = normalizeXingmingCasePayload(p); return JSON.stringify([n.name, n.split || 0, n.gender, n.trad, n.overrides, n.candidates, n.options.surnameMode, n.options.detail]); };
	return pick(a) === pick(b);
}
export function buildXingmingSnapshotForCase(payload, settings){
	const p = normalizeXingmingCasePayload(payload);
	const opts = { ...p.options, ...(settings || {}) };
	return buildXingmingSnapshotText(xingmingInputFromCase(p, opts), opts);
}

export const gradeLabel = (g)=>GRADE_LABEL[g] || g;
export const GENDER_LABEL = { male: '男', female: '女', '': '未定' };

function charLine(c){
	if(c.strokes === null){ return `${c.ch} 查不到笔画`; }
	const tradPart = c.trad !== c.ch ? ` → ${c.trad}` : '';
	const b = c.breakdown;
	let how = '';
	if(c.source === 'manual'){ how = `(手填;康熙 ${c.kangxi === null ? '—' : c.kangxi})`; }
	else if(b && b.kind === 'numeral'){ how = '(数字按数值)'; }
	else if(b){ how = `(${b.radical} ${b.radicalStrokes} ${b.rest < 0 ? '−' : '+'} ${Math.abs(b.rest)})`; }
	return `${c.ch}${tradPart} ${c.strokes} 画${how}`;
}

function geLine(g, key, wuge){
	const jia = (key === 'tian' && wuge.tianJia) || (key === 'di' && wuge.diJia) ? '(含假数 1)' : '';
	const wx = wxYinYangLabel(g);
	const judged = key === 'tian' ? '不论吉凶' : gradeLabel(g.grade);
	return `${GE_LABEL[key]} ${g.value}${jia} · ${wx} · ${judged}`;
}

// 比名:同一个姓下几个名字并排(每个名字重算一遍)。input = 当前名字的引擎输入:
// 姓沿用它对姓的逐字选择(繁体、手填,「s:」开头的键),所以同一个姓天格处处一样;候选名里的字按缺省繁体数(与「选名」列字同一口径)
export function compareCandidates(input, candidates){
	const src = input || {};
	const surnameOnly = (m)=>{
		const out = {};
		Object.keys(m || {}).forEach((k)=>{ if(/^s:/.test(k)){ out[k] = m[k]; } });
		return out;
	};
	return (candidates || []).map((given)=>{
		const r = analyzeName({ surname: hanOnly(src.surname), given, gender: src.gender, trad: surnameOnly(src.trad), overrides: surnameOnly(src.overrides) });
		return { given, result: r };
	});
}

// AI 快照正文(各段 [段名] 起头;段名表 = XINGMING_SECTIONS)
export function buildXingmingSnapshotLines(input, settings = {}){
	const src = input || {};
	const result = analyzeName(src);
	// 没有可用的中文姓名(空 / 只有一个字):不出快照,挂载如实报「没有内容」,不拿半截姓名给 AI
	if(!result.ok && result.reason !== 'unknownChar'){ return []; }
	const lines = [];
	lines.push('[姓名与笔画]');
	const fullName = `${src.surname || ''}${src.given || ''}`;
	if(!result.ok){
		lines.push(`姓名:${fullName};查不到笔画的字:${(result.unknown || []).join('、')}(请在姓名页逐字笔画里手填)`);
		return lines;
	}
	const how = { manual: '手动指定姓', single: '按单姓', compound: '《百家姓》复姓', auto: '单姓' }[src.how] || (result.compound ? '复姓' : '单姓');
	lines.push(`姓名:${result.surname}${result.given}(姓「${result.surname}」${how} · 名 ${Array.from(result.given).length} 字);性别:${GENDER_LABEL[result.gender]}`);
	lines.push(`笔画口径:康熙字典笔画,部首按本字,一至十按数值;简体先换繁体再数(熊崎健翁《${SHULI_SOURCE.book}》${SHULI_SOURCE.year},第 46 页)`);
	result.surnameChars.forEach((c)=>lines.push(`姓 ${charLine(c)}`));
	result.givenChars.forEach((c)=>lines.push(`名 ${charLine(c)}`));
	lines.push('[五格]');
	GE_KEYS.forEach((k)=>lines.push(geLine(result.ge[k], k, result.wuge)));
	lines.push('算法:天格 = 姓的笔画和;人格 = 姓末字 + 名首字;地格 = 名的笔画和;总格 = 姓名笔画和;外格 = 总格 − 人格;单姓 / 单名各加假数 1(第 42–43 页)');
	lines.push('[八十一数理]');
	const full = settings.detail === 'full';
	// 详细:天格也列出它那个数的释义(原书不论天格吉凶,只作参考),各格附吉凶依据与特别数
	(full ? GE_KEYS : ['ren', 'di', 'wai', 'zong']).forEach((k)=>{
		const g = result.ge[k];
		const reduced = g.reduced !== g.value ? `(过 81 折为 ${g.reduced})` : '';
		const isTian = k === 'tian';
		const grade = isTian ? '不论吉凶(第 43 页)' : gradeLabel(g.grade);
		const more = full && !isTian ? `;${shuliDetailParts(g).join(';')}` : '';
		lines.push(`${GE_LABEL[k]} ${g.value}${reduced}:${grade} —— ${g.summary}${more}`);
	});
	lines.push(`出处:《${SHULI_SOURCE.book}》第 ${SHULI_SOURCE.listPages} 页吉凶数表、第 ${SHULI_SOURCE.shortPages} 页简表、第 ${SHULI_SOURCE.detailPages} 页逐数详解;释义为本软件概括`);
	lines.push('[三才]');
	const sc = result.sancai;
	lines.push(`天 · 人 · 地五行:${result.ge.tian.wx} · ${result.ge.ren.wx} · ${result.ge.di.wx}`);
	const rel = (title, e)=>`${title}:${e.name}(${gradeLabel(e.grade)};原书「${e.mark}」第 ${e.page} 页)—— ${e.text}${e.note ? `;${e.note}` : ''}`;
	lines.push(rel('人格对天格', sc.upper));
	lines.push(rel('人格对地格', sc.lower));
	sc.whole.forEach((w)=>lines.push(`整体:${w.name}(第 ${w.page} 页)—— ${w.text}${w.note ? `;${w.note}` : ''}${w.byRen ? `;${w.byRen}` : ''}${w.byTianDi ? `;${w.byTianDi}` : ''}`));
	sc.caveats.forEach((c)=>lines.push(`附:${c.text}(第 ${c.page} 页)`));
	if(sc.triple){ lines.push(`三字配置:${sc.triple.key} —— ${sc.triple.text}`); }
	lines.push(`出处:熊崎健翁《${SANCAI_SOURCE.book}》${SANCAI_SOURCE.volume}第 ${SANCAI_SOURCE.pages} 页;原书以数理为主、三才为辅`);
	lines.push('[提醒]');
	const rem = reminderLines(result);
	if(rem.length){ rem.forEach((r)=>lines.push(r)); }
	else{ lines.push('无'); }
	lines.push(result.summary.allFourJi ? '人 / 地 / 外 / 总四格都是吉数' : `四格中不吉:${[...result.summary.bad, ...result.summary.mixed].map((k)=>GE_LABEL[k]).join('、')}`);
	const cands = compareCandidates(src, src.candidates);
	if(cands.length){
		lines.push('[候选比较]');
		cands.forEach(({ given, result: r })=>{
			if(!r.ok){ lines.push(`${result.surname}${given}:无法剖象`); return; }
			const four = ['ren', 'di', 'wai', 'zong'].map((k)=>`${GE_LABEL[k].slice(0, 1)} ${r.ge[k].value} ${gradeLabel(r.ge[k].grade)}`).join(' · ');
			lines.push(`${r.surname}${r.given}:${four};三才 ${r.sancai.upper.name} / ${r.sancai.lower.name}${r.summary.allFourJi ? ';四格全吉' : ''}`);
		});
	}
	return lines;
}

export function buildXingmingSnapshotText(input, settings){
	return buildXingmingSnapshotLines(input, settings).join('\n');
}
