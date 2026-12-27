// AI 快照附加段 builder。三段头🔒与 aiExport `AI_EXPORT_PRESET_SECTIONS.huanglizeri`
// 的追加段逐字成对(preflight 对偶锁);基底=选中日黄历日课快照(HuangLiMain 同链),此处只拼择日态。
import { huangliLeafSummary } from './huangliZeriConditionTypes.js';
import { weekdayOfJdn } from '../../zeri/zeriResultModel.js';
import { civilJdnOfDateStr } from '../../bazi/dateStrSafe.js';
import { JOINER_CN } from './conditionTypes.js';
import { appendZeriHitRows, zeriCancelledEmptyText } from './zeriExplainText.js';

// 挑日子要看星期几:「2027-01-01 周五」
function dayWithWeek(ymd){
	const jdn = civilJdnOfDateStr(`${ymd || ''}`);
	return Number.isFinite(jdn) ? `${ymd} ${weekdayOfJdn(jdn)}` : `${ymd}`;
}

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
		out.push(`${indent}${joiner}${huangliLeafSummary(node)}`);
	}
	return out;
}

export function buildHuangliZeriSnapshotExtra({ cfg, tree, results, truncated, cancelled, explainAt, maxRows, explainRows }){
	const lines = [];
	lines.push('[择吉搜索配置]');
	lines.push(`时间范围:${(cfg && cfg.startDate) || '?'} ~ ${(cfg && cfg.endDate) || '?'}(日粒度;黄历日课与地点/时刻无关)`);
	lines.push('');
	lines.push('[择吉条件]');
	const hasTree = tree && Array.isArray(tree.children) && tree.children.length;
	if(hasTree){
		tree.children.forEach((c, i)=>treeLines(c, 0, i, lines));
	}else{
		lines.push('(未设条件)');
	}
	lines.push('');
	lines.push('[命中日段]');
	const rows = Array.isArray(results) ? results : [];
	if(rows.length){
		// 清单上限全局可配(设置弹窗,缺省 60)+ 前 N 行附判读树(设定 vs 实际)——共用 appendZeriHitRows,
		// 行格式 / 尾句 / 截断句字节不变;explainAt 由宿主传入(同步引擎直算 / 异步预取缓存),缺则只列清单。
		appendZeriHitRows(lines, rows, {
			cancelled, action: '择吉',
			formatRow: (r, i)=>`${i + 1}. ${dayWithWeek(r.start)}${r.days > 1 ? ` ~ ${dayWithWeek(r.end)}` : ''}(${r.days}天)${r.badge ? ` ${r.badge}` : ''}`,
			tail: (total, cap)=>`…共 ${total} 段(仅列前 ${cap})`,
			truncated, truncatedText: '(扫描达上限截断,清单不完整)',
			maxRows, explainRows, explainAt, uiTree: tree, leafSummary: huangliLeafSummary,
		});
	}else{
		lines.push(cancelled ? zeriCancelledEmptyText(cancelled, '择吉') : '(尚未择吉或无命中)');
	}
	return lines.join('\n');
}
