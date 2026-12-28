// 日文档的检索比对(scriptMode.js 用;转换器由调用方传入,本文件不留显示状态)。
import { buildMatchForms, queryVariantsAcrossScripts } from './scriptMatch.js';

// 日文档的比对转换器:显示空间 = 屏幕上看到的日本字形(汉字回落 toJaKanji,逐码点等长),其余(繁体写法字的简体写法、折回)
// 同繁体档。照屏幕输入「黄暦」「択日」「奇門」命中简体数据「黄历」「择日」「奇门」。比对形态另起一份缓存(不与繁体档混用)
let jaMatchConv = null;
let jaMatchBase = null;
let jaMatchKanji = null;
const JA_FORM_CACHE_LIMIT = 20000;
export function jaMatchConvOf(matchConv, jaKanji){
	if(!matchConv || !jaKanji){ return null; }
	if(jaMatchConv && jaMatchBase === matchConv && jaMatchKanji === jaKanji){ return jaMatchConv; }
	const base = { ...matchConv, toHant: jaKanji, matchFormsOf: undefined };
	let cache = new Map();
	const conv = { ...base };
	conv.matchFormsOf = (text)=>{
		const t = `${text === undefined || text === null ? '' : text}`;
		const hit = cache.get(t);
		if(hit !== undefined){ return hit; }
		const out = buildMatchForms(t, base);
		if(cache.size >= JA_FORM_CACHE_LIMIT){ cache = new Map(); }
		cache.set(t, out);
		return out;
	};
	jaMatchConv = conv;
	jaMatchBase = matchConv;
	jaMatchKanji = jaKanji;
	return conv;
}

// 日文对照已加载时,检索词里的日本字形(暦 / 択 / 弁)另折回繁体再给写法(一个字形几个来处的逐位展开):
// 照日文屏幕输入的词也能查到简繁混存的远端库。原词与原有写法在前,至多 8 条
export function addJaFormVariants(out, raw, { matchConv, matchKeyFn, jaFormsOf }){
	const chars = Array.from(raw);
	if(chars.some((ch)=>jaFormsOf(ch).length)){
		const opts = chars.map((ch)=>{ const f = jaFormsOf(ch); return f.length ? f : [ch]; });
		const folded = [];
		const walk = (i, acc)=>{
			if(folded.length >= 8){ return; }
			if(i === opts.length){ folded.push(acc); return; }
			opts[i].forEach((c)=>walk(i + 1, acc + c));
		};
		walk(0, '');
		const add = (v)=>{ const t = `${v || ''}`.trim(); if(t && t !== raw && out.indexOf(t) < 0 && out.length < 8){ out.push(t); } };
		folded.forEach((f)=>{ add(matchKeyFn(f)); add(f); });
		folded.forEach((f)=>queryVariantsAcrossScripts(f, matchConv).forEach(add));
	}
}
