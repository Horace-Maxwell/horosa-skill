// 择日快照「命中清单」共用尾巴:上限可配 + 前 N 行附判读树。
// 判读树 = 工作台「详情▼」同一棵编译形 explain 树(group{op,pass,children} / leaf{type,actual,pass}),
// 「设定」文本按 UI 树叶 DFS 序配对(compile 不增删叶,先序一致——与各工作台 renderExplainNode 同律)。
// 九宿主 builder + 天星 builder 都走 appendZeriHitRows:行格式 / 尾句 / 截断句各自保留(字节不变),只把
// 硬编码 60 换成可配上限,并在前 N 行下缩进附判读行。
import { wallTextToMs } from './hourlyScanEngine.js';
import { readGlobalZeriSnapshotMaxRows, readGlobalZeriSnapshotExplainRows, normalizeZeriSnapshotMaxRows, normalizeZeriSnapshotExplainRows } from '../../utils/zeriSnapshotPrefs.js';

export const ZERI_GATE_CN = { all: '且(全部满足)', any: '或(任一满足)', xor: '异或(奇数满足)', not: '非(取反)' };

export function collectZeriUiLeaves(node, out){
	const acc = out || [];
	if(!node){ return acc; }
	if(node.kind === 'leaf'){ acc.push(node); return acc; }
	(node.children || []).forEach((c)=>collectZeriUiLeaves(c, acc));
	return acc;
}

function passMark(ok){
	return ok ? '✓' : '✗';
}

// 「不要」的条件引擎判成「取反」套着原条件:并成一行,前面写「非」,✓ / ✗ 取反过来之后的(与页面判读同一写法)
function explainNodeLines(node, uiLeaves, counter, depth, out, leafSummary, indent, not, readActual){
	if(!node){ return out; }
	if(node.kind === 'group' && node.op === 'not' && (node.children || []).length === 1){
		return explainNodeLines({ ...node.children[0], pass: node.pass }, uiLeaves, counter, depth, out, leafSummary, indent, true, readActual);
	}
	const pad = `${indent}${'  '.repeat(depth)}`;
	if(node.kind === 'group'){
		out.push(`${pad}${not ? '非·' : ''}${ZERI_GATE_CN[node.op] || node.op || '分组'} ${passMark(node.pass)}`);
		(node.children || []).forEach((c)=>explainNodeLines(c, uiLeaves, counter, depth + 1, out, leafSummary, indent, false, readActual));
		return out;
	}
	const ui = uiLeaves[counter.i];
	counter.i += 1;
	let setting = '';
	try{ setting = ui && typeof leafSummary === 'function' ? `${leafSummary(ui) || ''}` : ''; }catch(e){ setting = ''; }
	if(!setting){ setting = `${node.type || '(条件)'}`; }
	const negate = (not || (ui && ui.negate)) && !/^非/.test(setting) ? '非·' : '';
	const actual = node.actual === undefined || node.actual === null || `${node.actual}` === '' ? '—' : ((readActual ? readActual(`${node.actual}`, ui) : `${node.actual}`) || '—');
	out.push(`${pad}· 设定 ${negate}${setting} → 实际 ${actual} ${passMark(node.pass)}`);
	return out;
}

// 单行判读文本:explainResult = { tree, err? }(同步引擎直返 / 异步预取缓存);uiTree = 冻结 UI 树。
export function buildZeriRowExplainLines(explainResult, uiTree, leafSummary, indent, readActual){
	const pad = indent || '   ';
	if(!explainResult){ return []; }
	if(!explainResult.tree){
		return explainResult.err ? [`${pad}判读：(不可得 ${explainResult.err})`] : [];
	}
	const uiLeaves = collectZeriUiLeaves(uiTree, []);
	const out = [`${pad}判读：`];
	explainNodeLines(explainResult.tree, uiLeaves, { i: 0 }, 1, out, leafSummary, pad, false, readActual);
	return out;
}

// 行时长(秒)= 起止两个墙钟时刻('YYYY-MM-DD HH:mm[:ss]')之差;没有起止的按引擎给的;都没有 = null
export function zeriRowSeconds(row){
	const at = (t)=>{ const x = `${t || ''}`.trim(); return /\d{2}:\d{2}(:\d{2})?$/.test(x) ? wallTextToMs(x) : NaN; };
	const span = row ? at(row.end) - at(row.start) : NaN;
	if(Number.isFinite(span) && span >= 0){ return Math.round(span / 1000); }
	if(row && Number(row.durationSec) > 0){ return Number(row.durationSec); }
	return row && Number(row.durationMin) > 0 ? Math.round(Number(row.durationMin) * 60) : null;
}
// 清单行里的时长「2天7小时30分12秒」(给 AI 与导出看的,恒中文);算不出 = 空串
export function zeriRowLength(row){
	const n = zeriRowSeconds(row);
	if(n === null){ return ''; }
	const parts = [Math.floor(n / 86400), Math.floor(n / 3600) % 24, Math.floor(n / 60) % 60, n % 60];
	const only = parts.filter(Boolean).length === 1;
	return parts.map((v, i)=>(v ? `${v}${['天', '小时', only ? '分钟' : '分', '秒'][i]}` : '')).join('') || '0秒';
}

// lines 追加命中清单:
//   opts.formatRow(row, i) → 行文本(各 builder 自有格式,字节不变)
//   opts.tail(total, cap) → 超上限尾句(null=不加);opts.truncated + opts.truncatedText → 扫描截断句
//   opts.cancelled({ at }) + opts.action(动作词)→ 中途取消句(清单只是部分结果,不让读的人 / AI 当成完整结果)
//   opts.maxRows / opts.explainRows:显式覆盖;缺省读全局设置(60 / 3)
//   opts.readActual(text, 界面那条条件) → 读数的写法;opts.rowInfo(判读结果) → 接在这一行后面的话(整段共有的读数只写一遍)
//   opts.explainAt(row, i) → { tree, err? } | null(同步引擎直算 / 异步预取缓存);opts.uiTree + opts.leafSummary 给「设定」文本
export function appendZeriHitRows(lines, rows, opts){
	const o = opts || {};
	const list = Array.isArray(rows) ? rows : [];
	const cap = o.maxRows === undefined ? readGlobalZeriSnapshotMaxRows() : normalizeZeriSnapshotMaxRows(o.maxRows);
	const n = o.explainRows === undefined ? readGlobalZeriSnapshotExplainRows() : normalizeZeriSnapshotExplainRows(o.explainRows);
	list.slice(0, cap).forEach((r, i)=>{
		lines.push(o.formatRow ? o.formatRow(r, i) : `${i + 1}. ${r && r.start} ~ ${r && r.end}`);
		if(i < n && typeof o.explainAt === 'function'){
			let res = null;
			try{ res = o.explainAt(r, i); }catch(e){ res = null; }
			if(res && typeof res.then === 'function'){ res = null; }   // 异步结果不等(宿主应预取后再传缓存)
			const info = res && typeof o.rowInfo === 'function' ? o.rowInfo(res) : '';
			if(info){ lines[lines.length - 1] += ` ${info}`; }
			buildZeriRowExplainLines(res, o.uiTree, o.leafSummary, '   ', o.readActual).forEach((l)=>lines.push(l));
		}
	});
	if(list.length > cap && typeof o.tail === 'function'){
		const t = o.tail(list.length, cap);
		if(t){ lines.push(t); }
	}
	if(o.truncated && o.truncatedText){
		lines.push(o.truncatedText);
	}
	if(o.cancelled){
		lines.push(zeriCancelledText(o.cancelled, o.action));
	}
	return lines;
}

// 中途取消的说明(结果表头 / 快照共用一句意思);action = 各家的动作词(择时 / 择吉 / 找局 / 搜索)
// broke = 不是人取消的,是计算服务中途没了响应
const stopWord = (c)=>(c && c.broke ? '中途断了' : (c && c.running ? '还没搜完' : '中途取消'));
export function zeriCancelledText(cancelled, action){
	const at = cancelled && cancelled.at ? `${cancelled.at}`.slice(0, 19) : '';
	return `(${action || '择时'}${stopWord(cancelled)}${at ? `，只扫到 ${at}` : ''}：以上只是部分结果)`;
}
export function zeriCancelledEmptyText(cancelled, action){
	const at = cancelled && cancelled.at ? `${cancelled.at}`.slice(0, 19) : '';
	return `(${action || '择时'}${stopWord(cancelled)}${at ? `，只扫到 ${at}` : ''}：${cancelled && cancelled.broke ? '断开之前' : (cancelled && cancelled.running ? '到这里' : '取消之前')}没有命中)`;
}
