// 姓名学引擎(熊崎式五格剖象法):逐字康熙笔画 → 天 / 人 / 地 / 外 / 总五格 → 八十一数理 + 三才配置。
// 纯函数、无界面依赖:页面、AI 挂载快照与无头重算共用这一份(同类计算单一源头)。
// 五格算法照熊崎健翁《最新姓名学》(1939)第 42–43 页:
//   天格 = 姓的全部笔画;人格 = 姓的最末字 + 名的第一字(主运);地格 = 名的全部笔画;
//   总格 = 姓名全部笔画;外格 = 总格 − 人格(副运)。
//   单姓 / 单名时在姓上 / 名下各加「假定之一」:天格 = 姓 + 1、地格 = 名 + 1;外格把假数一并算进,总格不加假数。
//   合起来即:外格 = 天格 + 地格 − 人格(天、地格含假数)—— 单姓单名得 2,与原书所说一致。
// 吉凶:天格不论吉凶(第 43 页「凶数でも運命には差支へありません」),其余四格都要吉数(第 44 页)。
import {
	STROKE_GROUPS, TRAD_OF, SURNAME_PICK, BJX_COMPOUND, BJX_SINGLE, GB_LEVEL1, RADICAL_CHARS, RADICAL_STROKES, RADICAL_GROUPS,
} from '../data/kangxiStrokes.js';
import { shuliOf, reduceNumber, wuxingOfNumber, LEADER_FEMALE_XIONG, SHORT_LIFE, DESTRUCTION } from '../data/shuli81.js';
import { judgeSancai } from '../data/sancai.js';

let strokeMap = null;
function strokesTable(){
	if(strokeMap){ return strokeMap; }
	strokeMap = new Map();
	Object.keys(STROKE_GROUPS).forEach((n)=>{
		const v = Number(n);
		for(const ch of STROKE_GROUPS[n]){ strokeMap.set(ch, v); }
	});
	return strokeMap;
}

export function kangxiStrokes(ch){
	const v = strokesTable().get(ch);
	return v === undefined ? null : v;
}

let radicalMap = null;
const RADICAL_LIST = Array.from(RADICAL_CHARS);
const NUMERAL_VALUE = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };
// 一字笔画的来历:数字按数值;其余 = 部首本字笔画 + 部首外笔画(江 → 水部 4 + 3)
export function strokeBreakdown(ch){
	if(NUMERAL_VALUE[ch]){ return { kind: 'numeral', total: NUMERAL_VALUE[ch] }; }
	if(!radicalMap){
		radicalMap = new Map();
		Object.keys(RADICAL_GROUPS).forEach((r)=>{
			const no = Number(r);
			for(const c of RADICAL_GROUPS[r]){ radicalMap.set(c, no); }
		});
	}
	const no = radicalMap.get(ch);
	const total = kangxiStrokes(ch);
	if(!no || total === null){ return null; }
	const radicalStrokes = RADICAL_STROKES[no - 1];
	return { kind: 'radical', radicalNo: no, radical: RADICAL_LIST[no - 1], radicalStrokes, rest: total - radicalStrokes, total };
}

const HAN_RE = /^[㐀-鿿豈-﫿\u{20000}-\u{3134f}]$/u;
export function isHanChar(ch){ return !!ch && HAN_RE.test(ch); }

// 繁体候选:第一位是名字位置的缺省;姓氏位置另按《百家姓》(SURNAME_PICK)
export function tradCandidates(ch){
	const opts = TRAD_OF[ch];
	return opts ? [...opts] : [ch];
}

export function defaultTrad(ch, position){
	if(position === 'surname' && SURNAME_PICK[ch]){ return SURNAME_PICK[ch]; }
	return tradCandidates(ch)[0];
}

// 一个字的笔画来历。opts.trad = 手选的繁体;opts.override = 手填笔画(优先);opts.def = 缺省字形(复姓按《百家姓》原文)
export function charInfo(ch, position, opts = {}){
	const candidates = tradCandidates(ch).map((t)=>({ ch: t, strokes: kangxiStrokes(t) }));
	const valid = (t)=>!!t && candidates.some((c)=>c.ch === t);
	const chosen = valid(opts.trad) ? opts.trad : (valid(opts.def) ? opts.def : defaultTrad(ch, position));
	const base = kangxiStrokes(chosen);
	const override = Number(opts.override);
	const hasOverride = Number.isFinite(override) && override >= 1 && override <= 99;
	const distinct = new Set(candidates.map((c)=>c.strokes));
	return {
		ch, position, trad: chosen, candidates,
		ambiguous: candidates.length > 1 && distinct.size > 1,
		kangxi: base,
		breakdown: strokeBreakdown(chosen),
		strokes: hasOverride ? Math.round(override) : base,
		source: hasOverride ? 'manual' : (base === null ? 'unknown' : 'kangxi'),
	};
}

// 复姓:《百家姓》复姓(繁体原文与简体写法都认);数笔画时缺省取原文字形(澹台 → 澹臺、谷梁 → 穀梁、万俟仍是万)
const COMPOUND_SET = new Set();
const COMPOUND_ORIGINAL = new Map();
BJX_COMPOUND.forEach(([t, h])=>{ COMPOUND_SET.add(t); COMPOUND_SET.add(h); COMPOUND_ORIGINAL.set(t, t); COMPOUND_ORIGINAL.set(h, t); });
export function isCompoundSurname(s){ return COMPOUND_SET.has(s); }
export function compoundOriginal(s){ return COMPOUND_ORIGINAL.get(s) || ''; }
export function isBaijiaxingSurname(s){
	if(!s){ return false; }
	if(Array.from(s).length === 2){ return COMPOUND_SET.has(s); }
	return BJX_SINGLE.includes(s) || BJX_SINGLE.includes(defaultTrad(s, 'surname'));
}

// 只留汉字(空格、间隔号、字母等都去掉)
export function hanOnly(text){
	return Array.from(String(text || '')).filter(isHanChar).join('');
}

// 汉字以外、又不是拉丁字母的「字」(日文假名、々、谚文等):这类名字不在熊崎原书的算法里,整名不算,免得剔掉后拿剩下的字乱拆。
// 拉丁字母、数字、标点、空格按注记忽略(「李小龙 Bruce Lee」「张三2」)
export function foreignLetters(text){
	return Array.from(String(text || '')).filter((c)=>/\p{L}/u.test(c) && !isHanChar(c) && !/[A-Za-z]/.test(c));
}

// 整串姓名拆姓与名:前两字是《百家姓》复姓且后面还有字 → 复姓;否则第一字为姓(按字切,扩展区的字也是一个字)
export function splitFullName(full){
	const chars = Array.from(hanOnly(full));
	if(chars.length < 2){ return { surname: chars.join(''), given: '' }; }
	const two = chars.slice(0, 2).join('');
	if(chars.length >= 3 && COMPOUND_SET.has(two)){ return { surname: two, given: chars.slice(2).join('') }; }
	return { surname: chars[0], given: chars.slice(1).join('') };
}

const sum = (arr)=>arr.reduce((a, b)=>a + b, 0);

// 五格:姓 / 名各一组笔画
export function computeWuge(surnameStrokes, givenStrokes){
	const s = (surnameStrokes || []).map(Number);
	const g = (givenStrokes || []).map(Number);
	if(!s.length || !g.length || s.some((x)=>!Number.isFinite(x) || x < 1) || g.some((x)=>!Number.isFinite(x) || x < 1)){ return null; }
	const tianJia = s.length === 1;
	const diJia = g.length === 1;
	const tian = sum(s) + (tianJia ? 1 : 0);
	const di = sum(g) + (diJia ? 1 : 0);
	const ren = s[s.length - 1] + g[0];
	const zong = sum(s) + sum(g);
	const wai = tian + di - ren;
	return { tian, ren, di, wai, zong, tianJia, diJia };
}

export const GE_KEYS = ['tian', 'ren', 'di', 'wai', 'zong'];
export const GE_LABEL = { tian: '天格', ren: '人格', di: '地格', wai: '外格', zong: '总格' };
export const GRADE_LABEL = { ji: '吉', ban: '吉凶参半', xiong: '凶', daxiong: '大凶', ping: '平' };
// 一格之数的五行连阴阳(奇数为阳、偶数为阴),照通行写法「阳木」「阴木」;整词写成字面,界面按整词翻译
const WX_YINYANG = { 木: ['阳木', '阴木'], 火: ['阳火', '阴火'], 土: ['阳土', '阴土'], 金: ['阳金', '阴金'], 水: ['阳水', '阴水'] };
export function wxYinYangLabel(g){
	const pair = g && WX_YINYANG[g.wx];
	return pair ? pair[g.yin ? 1 : 0] : '';
}

// 一格之数的断语。gender:'female' 时 21 / 23 / 33 / 39 改为大凶(第 45 页)
export function judgeNumber(n, gender){
	const r = reduceNumber(n);
	const sl = shuliOf(n);
	if(!sl){ return null; }
	const wx = wuxingOfNumber(n);
	let grade = sl.g;
	const flags = [];
	if(SHORT_LIFE.includes(r)){ flags.push('shortLife'); }
	if(DESTRUCTION.includes(r)){ flags.push('destruction'); }
	if(LEADER_FEMALE_XIONG.includes(r)){
		flags.push('leader');
		if(gender === 'female'){ grade = 'daxiong'; flags.push('femaleXiong'); }
	}
	return { n, reduced: r, grade, baseGrade: sl.g, listed: sl.listed, summary: sl.s, note: sl.note || '', flags, wx: wx.wx, yin: wx.yin, shenhao: wx.shenhao };
}

// 整个姓名的剖象。input = { surname, given, gender, trad: {字: 繁体}, overrides: {字: 笔画} }
export function analyzeName(input = {}){
	const surname = hanOnly(input.surname);
	const given = hanOnly(input.given);
	const gender = input.gender === 'female' ? 'female' : (input.gender === 'male' ? 'male' : '');
	const trad = input.trad || {};
	const overrides = input.overrides || {};
	// 手选繁体 / 手填笔画按「位置:字」记(s:叶 = 姓里的叶,g:叶 = 名里的叶),只给字的也认
	const pick = (map, ch, position)=>{
		const k = `${position === 'surname' ? 's' : 'g'}:${ch}`;
		return Object.prototype.hasOwnProperty.call(map, k) ? map[k] : map[ch];
	};
	const compound = Array.from(surname).length === 2 && COMPOUND_SET.has(surname);
	const original = compound ? Array.from(COMPOUND_ORIGINAL.get(surname)) : [];
	const mk = (ch, position, i)=>charInfo(ch, position, {
		trad: pick(trad, ch, position), override: pick(overrides, ch, position), def: position === 'surname' ? original[i] : undefined,
	});
	const surnameChars = Array.from(surname).map((c, i)=>mk(c, 'surname', i));
	const givenChars = Array.from(given).map((c, i)=>mk(c, 'given', i));
	const base = { surname, given, gender, surnameChars, givenChars, compound };
	const foreign = [...new Set([...foreignLetters(input.surname), ...foreignLetters(input.given), ...(input.foreign || [])])];
	if(foreign.length){ return { ...base, ok: false, reason: 'foreign', foreign }; }
	if(!surname || !given){ return { ...base, ok: false, reason: !surname ? 'noSurname' : 'noGiven' }; }
	const unknown = [...surnameChars, ...givenChars].filter((c)=>c.strokes === null).map((c)=>c.ch);
	if(unknown.length){ return { ...base, ok: false, reason: 'unknownChar', unknown }; }
	const wuge = computeWuge(surnameChars.map((c)=>c.strokes), givenChars.map((c)=>c.strokes));
	const ge = {};
	GE_KEYS.forEach((k)=>{ ge[k] = { key: k, value: wuge[k], ...judgeNumber(wuge[k], gender), judged: k !== 'tian' }; });
	const sancai = judgeSancai(ge.tian.wx, ge.ren.wx, ge.di.wx);
	const judgedKeys = ['ren', 'di', 'wai', 'zong'];
	const bad = judgedKeys.filter((k)=>ge[k].grade === 'xiong' || ge[k].grade === 'daxiong');
	const mixed = judgedKeys.filter((k)=>ge[k].grade === 'ban');
	return {
		...base, ok: true, wuge, ge, sancai,
		summary: { allFourJi: bad.length === 0 && mixed.length === 0, bad, mixed, singleSingle: wuge.tianJia && wuge.diJia },
	};
}

// 「选名」:姓已定,找名字各字笔画的组合,使人 / 地 / 外 / 总四格都是吉数。
// opts.givenLen 1 或 2;opts.maxStroke 每字笔画上限;opts.sancai 'any' | 'noXiong'(上下两配置都不落凶 / 大凶)
export function searchStrokeCombos(surnameStrokes, opts = {}){
	const givenLen = opts.givenLen === 1 ? 1 : 2;
	const maxStroke = Math.max(1, Math.min(40, Number(opts.maxStroke) || 30));
	const gender = opts.gender === 'female' ? 'female' : '';
	const out = [];
	const consider = (g)=>{
		const w = computeWuge(surnameStrokes, g);
		if(!w){ return; }
		const keys = ['ren', 'di', 'wai', 'zong'];
		const judged = keys.map((k)=>judgeNumber(w[k], gender));
		if(judged.some((j)=>!j || j.grade !== 'ji')){ return; }
		const sc = judgeSancai(wuxingOfNumber(w.tian).wx, wuxingOfNumber(w.ren).wx, wuxingOfNumber(w.di).wx);
		const scBad = [sc.upper, sc.lower].some((r)=>r.grade === 'xiong' || r.grade === 'daxiong') || sc.whole.length > 0
			|| (sc.triple && (sc.triple.grade === 'xiong' || sc.triple.grade === 'daxiong'));
		if(opts.sancai === 'noXiong' && scBad){ return; }
		out.push({ given: g, wuge: w, sancaiOk: !scBad, sancai: sc });
	};
	for(let a = 1; a <= maxStroke; a += 1){
		if(givenLen === 1){ consider([a]); continue; }
		for(let b = 1; b <= maxStroke; b += 1){ consider([a, b]); }
	}
	return out;
}

// 国标一级常用字里康熙笔画(按名字位置缺省繁体)等于 n 的字;pool 给定时只在其中找
let gbByStroke = null;
export function charsWithStrokes(n, pool){
	if(pool){
		return Array.from(hanOnly(pool)).filter((c, i, a)=>a.indexOf(c) === i && charInfo(c, 'given').strokes === n);
	}
	if(!gbByStroke){
		gbByStroke = new Map();
		for(const c of GB_LEVEL1){
			const v = charInfo(c, 'given').strokes;
			if(v === null){ continue; }
			if(!gbByStroke.has(v)){ gbByStroke.set(v, []); }
			gbByStroke.get(v).push(c);
		}
	}
	return gbByStroke.get(n) || [];
}
