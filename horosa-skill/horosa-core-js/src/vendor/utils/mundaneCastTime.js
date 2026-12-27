// 世俗盘事盘的「问事时刻」:AI 按页面形状建世俗盘事盘时,起课时间换成事件时刻(入宫 / 新满月 / 日月食 / 入境 / 建置),
// 原来问事的那一刻另存在 extra.castTime,并记下它替换掉的那个事件时刻 extra.castTimeFor(成对)。
// 只有记录里的起课时间仍是那个事件时刻(比到分钟)时这份问事时刻才作数 —— 之后改过起课时间、或页面载过 AI 案再存成别的时刻,
// 就以记录里的起课时间为准(否则挂载按一个看不见的旧时刻算,页面与 AI 不是同一张盘)。只有 castTime 没有 castTimeFor 的不作数。
// 挂载重算(regenMundane)、建档整形(casePageShape)与事盘详情的「问事时刻」显示同用这一个判定。

// 时刻串 → 'YYYY-MM-DD HH:mm'(斜杠日期、缺秒、缺时分都认;认不出 = '')
export function castMinuteOf(s){
	const t = `${s === undefined || s === null ? '' : s}`.replace(/\//g, '-').trim();
	const m = t.match(/^(-?\d{1,5})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?/);
	if(!m){ return ''; }
	const pad = (x)=>`${x}`.padStart(2, '0');
	const hh = m[4] === undefined ? '12' : pad(m[4]);
	const mm = m[5] === undefined ? '00' : m[5];
	return `${m[1]}-${pad(m[2])}-${pad(m[3])} ${hh}:${mm}`;
}

// 成对有效的问事时刻;不作数 = ''
export function mundaneCastTimeOf(extra, recDivTime){
	const ex = extra && typeof extra === 'object' ? extra : {};
	const blank = (v)=>v === undefined || v === null || `${v}`.trim() === '';
	if(blank(ex.castTime) || blank(ex.castTimeFor)){ return ''; }
	const forMin = castMinuteOf(ex.castTimeFor);
	if(!forMin || forMin !== castMinuteOf(recDivTime)){ return ''; }
	return `${ex.castTime}`.trim();
}

// 世俗盘页「存为事盘」不随 extra 存下去的键:页面存的事盘按定义问事时刻就是起课时间(载入 AI 案后改了盘种 / 不改时间再存,
// 带着这一对就会仍作数 —— 挂载按问事时刻起盘、页面按起课时间起盘,又成两张盘)
export const MUNDANE_CASE_SAVE_OMIT_EXTRA_KEYS = Object.freeze(['castTime', 'castTimeFor']);
