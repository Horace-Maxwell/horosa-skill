// 天星择日·AI 快照 builder(纯函数,零 React)。
// 🔒 段头与 aiExport.js AI_EXPORT_PRESET_SECTIONS.tianxing 逐字成对(改一处必同步另一处,
//    否则该段在「AI导出设置」永远选不到——四同步铁律)。
import { conditionSummaryText } from './conditionGlyph.js';
import { appendZeriHitRows, zeriRowLength, zeriCancelledEmptyText } from './zeriExplainText.js';
import { JOINER_CN } from './conditionTypes.js';
import { HOUSE_SYSTEM_OPTIONS, zodiacalDisplayText } from '../../../constants/AstroConst.js';
import { tianxingReading } from '../../zeri/zeriSkyReading.js';
// 选中时刻整张星盘的判读正文(右栏=占星主页同款七页签,快照曾只有搜索条件与命中区间——
// 被选时刻那张盘 AI 完全看不见)。headerless 收进单一父段,避免 13 个 astro 子段头泄入 tianxing 键。
// headless stub：上游 v3.9.2 用 buildAstroSnapshotContent 产 [选中时刻星盘]（chart 传入才出段，
// try 包裹零回归）。skill 侧该段由 Python 在命中时刻补铸 /chart 后 append（请求型 builder 归
// Python 的既有法则）——JS 层恒回空串，段自然不产，与上游「无盘不产段」同形。
const buildAstroSnapshotContent = () => '';

// 经纬度显示格式:度分制+大写方向字母(用户规格,如 119°19′E, 26°05′N;拒绝裸十进制)。
export function formatGpsDms(lon, lat){
	const part = (v, pos, neg) => {
		const n = Number(v);
		if(!isFinite(n)){ return ''; }
		const av = Math.abs(n);
		let d = Math.floor(av);
		let m = Math.round((av - d) * 60);
		if(m === 60){ d += 1; m = 0; }
		return `${d}°${String(m).padStart(2, '0')}′${n >= 0 ? pos : neg}`;
	};
	const lo = part(lon, 'E', 'W');
	const la = part(lat, 'N', 'S');
	return [lo, la].filter(Boolean).join(', ');
}

// 读数写成话(与页面判读同一张表);认不出的照引擎原文
export function tianxingActualText(text, ui){
	if(/^实测不可得/.test(text)){ return '实测不可得'; }
	const said = ui ? tianxingReading(ui.type, ui.params, text, false) : null;
	return said ? said.join('；') : text;
}

function fv(fields, key){
	return fields && fields[key] ? fields[key].value : undefined;
}

// UI 树=链式模型:组节点无 op,兄弟第 2 个起各带 joiner(all/any/xor)——
// 文本渲染与工作台行首徽标/详情判读树同构(且/或/异或前缀),勿按 op 键读(恒 undefined)。
function describeTreeLines(node, depth, out, idx){
	if(!node){ return out; }
	const indent = '  '.repeat(depth);
	const prefix = idx > 0 ? `${JOINER_CN[node.joiner] || JOINER_CN.all} ` : '';
	if(node.children){
		out.push(`${indent}${prefix}${node.negate ? '非 ' : ''}【分组】`);
		node.children.forEach((c, i) => describeTreeLines(c, depth + 1, out, i));
		return out;
	}
	out.push(`${indent}${prefix}${node.negate ? '非 ' : ''}${conditionSummaryText(node)}`);
	return out;
}

/**
 * buildTianxingSnapshot(chart, fields, extra, ctx)
 *  ctx = { cfg, tree, results, truncated, cancelled }(TianxingElectionMain 扫描冻结的口径 + 结果)。
 * 返回格式化快照文本;完全无内容时返回 ''(挂载契约:空=missing,勿硬凑表头)。
 */
export function buildTianxingSnapshot(chart, fields, extra, ctx){
	const cfg = (ctx && ctx.cfg) || {};
	const tree = (ctx && ctx.tree) || null;
	const results = (ctx && ctx.results) || null;
	if(!chart && !tree){
		return '';
	}
	const lines = [];
	lines.push('[起盘信息]');
	const date = fv(fields, 'date');
	const time = fv(fields, 'time');
	const dateText = date && date.format ? date.format('YYYY-MM-DD') : `${date || ''}`;
	const timeText = time && time.format ? time.format('HH:mm:ss') : `${time || ''}`;
	lines.push(`时间：${dateText} ${timeText}`.trim());
	lines.push(`地点：${fv(fields, 'pos') || ''} ${fv(fields, 'lon') || ''} ${fv(fields, 'lat') || ''}`.trim());
	lines.push(`时区：${fv(fields, 'zone') || ''}`);
	lines.push(`黄道：${zodiacalDisplayText(fv(fields, 'zodiacal'), fv(fields, 'siderealAyanamsa') || 'lahiri')}`);
	lines.push('');
	lines.push('[征象搜索配置]');
	if(cfg.startDate){
		lines.push(`时间段：${cfg.startDate} ${cfg.startTime || ''} → ${cfg.endDate} ${cfg.endTime || ''}`.trim());
		lines.push(`搜索地点：${cfg.pos || formatGpsDms(cfg.gpsLon, cfg.gpsLat)}`);
		const hsysOpt = HOUSE_SYSTEM_OPTIONS.find((o) => Number(o.value) === Number(cfg.hsys || 0));
		lines.push(`搜索盘面：${zodiacalDisplayText(cfg.zodiacal, cfg.siderealAyanamsa || 'lahiri')} · 宫制：${hsysOpt ? hsysOpt.label : Number(cfg.hsys || 0)}`);
	}else{
		lines.push('(未配置搜索)');
	}
	lines.push('');
	lines.push('[征象条件]');
	if(tree && tree.children && tree.children.length){
		// 根组=隐式容器不出头行,children 平铺(与工作台已选征象列表同构)。
		tree.children.forEach((c, i) => describeTreeLines(c, 0, lines, i));
	}else{
		lines.push('(未设置条件)');
	}
	lines.push('');
	lines.push('[命中区间]');
	if(results && results.length){
		lines.push(`共 ${results.length} 个区间${ctx && ctx.truncated ? '(已达上限截断)' : ''}：`);
		// 上限全局可配(缺省 60)+ 前 N 行附判读树(服务端判读由宿主预取进 ctx.explainAt)。
		appendZeriHitRows(lines, results, {
			formatRow: (row, i)=>`${i + 1}. ${row.start} ~ ${row.end}（${zeriRowLength(row)}）`,
			tail: (total, cap)=>`……(其余 ${total - cap} 条略)`,
			maxRows: ctx && ctx.maxRows, explainRows: ctx && ctx.explainRows, explainAt: ctx && ctx.explainAt, uiTree: ctx && ctx.tree, leafSummary: conditionSummaryText, readActual: tianxingActualText,
			cancelled: ctx && ctx.cancelled, action: '搜索',
		});
	}else{
		lines.push(results ? (ctx && ctx.cancelled ? zeriCancelledEmptyText(ctx.cancelled, '搜索') : '时间段内无满足全部条件的时刻。') : '(尚未执行搜索)');
	}
	// [选中时刻星盘] 右栏七页签的判读底盘(整张盘 headerless 并入本段;无盘不产段,零回归)。
	if(chart){
		try{
			// 右栏「衍化」页签(世界范式盘/衍生宫/显赫/气候带)页面有、快照无 → 与本命盘同款 opt-in。
			const body = `${buildAstroSnapshotContent(chart, fields, { headerless: true, classicalDerived: true }) || ''}`.trim();
			if(body){
				lines.push('');
				lines.push('[选中时刻星盘]');
				lines.push(body);
			}
		}catch(e){ /* 星盘正文失败不阻断搜索段 */ }
	}
	return lines.join('\n');
}
