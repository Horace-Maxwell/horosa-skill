// 「某节气后第 N 天」的唯一写法:按最近的节气数,节与中气都算,交节当天是第 1 天(按民用日数)。
// 历法服务的 jiedelta 只从「节」起数(人元司令按它分段),过了中气仍写「大雪后第 19 天」;本地历算写「冬至后第 4 天」——
// 同一天两种说法并排,读着像算错。凡是写给人看的一律走这里;取月将、人元司令的计算照旧读原字段。
import { civilDayDiffOfStr, civilWallMsOfStr } from '../bazi/dateStrSafe.js';

const DATE_RE = /^-?\d+-\d{1,2}-\d{1,2}/;

export function jieqiDeltaText(nongli, clock){
	const n = nongli || {};
	const plain = `${n.jiedelta || ''}`.trim();
	const now = `${clock || n.birth || n.clockTime || ''}`.trim().replace(/\//g, '-');
	if(!DATE_RE.test(now)){ return plain; }
	// 当日交气:过了交气时刻才算;没过就取当日 0 点当令的那个
	let name = '';
	let from = '';
	if(n.jieqi && n.jieqiTime){
		const at = `${n.jieqiTime}`.trim();
		const t = civilWallMsOfStr(at);
		if(Number.isFinite(t) && t <= civilWallMsOfStr(now)){ name = `${n.jieqi}`; from = at; }
	}
	if(!name && n.jieqiAtDayStart && n.jieqiAtDayStartTime){ name = `${n.jieqiAtDayStart}`; from = `${n.jieqiAtDayStartTime}`.trim(); }
	if(!name || !DATE_RE.test(from)){ return plain; }
	const days = civilDayDiffOfStr(from, now);
	return Number.isFinite(days) && days >= 0 && days < 20 ? `${name}后第${days + 1}天` : plain;
}
