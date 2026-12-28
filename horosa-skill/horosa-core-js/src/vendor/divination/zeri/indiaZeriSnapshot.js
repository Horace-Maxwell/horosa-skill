// AI 快照附加段 builder。三段头🔒与 AI_EXPORT_PRESET_SECTIONS.indiazeri
// 追加段逐字成对(preflight 对偶锁);挂载 = 内嵌印占页的印占全文 + 这里拼的择时态三段。
import { indiaLeafSummary, IN_VARA, IN_NAK27, IN_SIGNS } from './indiaZeriConditionTypes.js';
import { JOINER_CN } from './conditionTypes.js';
import { appendZeriHitRows, zeriRowLength, zeriCancelledEmptyText } from './zeriExplainText.js';

function treeLines(node, depth, index, out){
	if(!node){
		return out;
	}
	const indent = '  '.repeat(depth);
	const joiner = index > 0 ? `${JOINER_CN[node.joiner || 'all']} ` : '';
	if(node.kind === 'group' || Array.isArray(node.children)){
		out.push(`${indent}${joiner}${node.negate ? '非·' : ''}分组:`);
		(node.children || []).forEach((c, i)=>treeLines(c, depth + 1, i, out));
	}else{
		out.push(`${indent}${joiner}${indiaLeafSummary(node)}`);
	}
	return out;
}

// 引擎给每条条件的读数都是同一串「tithi16·vara4·月宿6·yoga25·lagna6」,后面才是这一条自己的:
// 那一刻的五要素写在这一段的行上(只写一遍),条件底下只写跟它有关的一项
function readMoment(text){
	const m = /^tithi(\d+)·vara([^·]+)·月宿(\d+)·yoga(\d+)·lagna(\d+)(?:·(.+))?$/.exec(`${text || ''}`);
	if(!m){ return null; }
	const t = Number(m[1]);
	return {
		tithi: `Tithi ${t}（${t > 15 ? `下弦第${t - 15}` : `上弦第${t}`}日）`,
		vara: IN_VARA[m[2]] || '', nakshatra: `月宿 ${IN_NAK27[m[3] - 1] || m[3]}`, yoga: `Yoga ${m[4]}`, lagna: `上升 ${IN_SIGNS[m[5] - 1] || m[5]}`,
		own: m[6] || '',
	};
}
const STAR = { Sun: '太阳', Moon: '月亮', Mars: '火星', Mercury: '水星', Jupiter: '木星', Venus: '金星', Saturn: '土星', Rahu: '罗睺', Ketu: '计都' };
const ownText = (s)=>s.replace(/^([A-Z][a-z]+)宿足(\d)$/, (x, b, n)=>`${STAR[b] || b}在第 ${n} 足`).replace(/^([A-Z][a-z]+)落第(\d+)宫$/, (x, b, n)=>`${STAR[b] || b}落第 ${n} 宫`).replace(/^panchaka余(\d+)\((.+)\)$/, 'Panchaka 余 $1（$2）');
export function indiaMomentText(text){
	const x = readMoment(text);
	return x ? [x.tithi, x.vara, x.nakshatra, x.yoga, x.lagna].filter(Boolean).join('·') : '';
}
export function indiaActualText(text, ui){
	const x = readMoment(text);
	if(!x){ return text; }
	if(x.own){ return ownText(x.own); }
	const type = (ui && ui.type) || '';
	if(type === 'nakshatra' && ((ui.params || {}).body || 'Moon') !== 'Moon'){ return ''; }   // 问的是别的曜,引擎只给了月亮的宿
	return (['tithi', 'vara', 'nakshatra', 'yoga', 'lagna'].indexOf(type) >= 0 && x[type]) || '';
}
function firstActual(node){
	if(!node){ return ''; }
	return node.kind === 'group' ? (node.children || []).reduce((a, c)=>a || firstActual(c), '') : indiaMomentText(node.actual);
}

export function buildIndiaZeriSnapshotExtra({ cfg, geo, tree, results, truncated, cancelled, explainAt, maxRows, explainRows }){
	const lines = [];
	lines.push('[择时搜索配置]');
	lines.push(`时间范围:${(cfg && cfg.startDate) || '?'} ${(cfg && cfg.startTime) || ''} ~ ${(cfg && cfg.endDate) || '?'} ${(cfg && cfg.endTime) || ''}`);
	lines.push(`地点:${(geo && geo.pos) || '(未名)'} 时区 ${(geo && geo.zone) || '?'}`);
	lines.push('');
	lines.push('[择时条件]');
	const hasTree = tree && Array.isArray(tree.children) && tree.children.length;
	if(hasTree){
		tree.children.forEach((c, i)=>treeLines(c, 0, i, lines));
	}else{
		lines.push('(未设条件)');
	}
	lines.push('');
	lines.push('[命中时段]');
	const rows = Array.isArray(results) ? results : [];
	if(rows.length){
		// 清单上限全局可配(设置弹窗,缺省 60)+ 前 N 行附判读树(设定 vs 实际)——共用 appendZeriHitRows,
		// 行格式 / 尾句 / 截断句字节不变;explainAt 由宿主传入(同步引擎直算 / 异步预取缓存),缺则只列清单。
		appendZeriHitRows(lines, rows, {
			cancelled,
			formatRow: (r, i)=>`${i + 1}. ${r.start} ~ ${r.end}(${zeriRowLength(r)})`,
			tail: (total, cap)=>`…共 ${total} 段(仅列前 ${cap})`,
			truncated, truncatedText: '(扫描达上限截断,清单不完整)',
			maxRows, explainRows, explainAt, uiTree: tree, leafSummary: indiaLeafSummary, readActual: indiaActualText,
			rowInfo: (res)=>{ const at = firstActual(res.tree); return at ? `起时：${at}` : ''; },
		});
	}else{
		lines.push(cancelled ? zeriCancelledEmptyText(cancelled) : '(尚未择时或无命中)');
	}
	return lines.join('\n');
}
