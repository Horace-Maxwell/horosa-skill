// 紫微格局成格条件的人话写法(页面「格局」详情与 AI 快照 [命中格局] 同一份):后端条件原语(与 ZiWeiPattern.java 的 op 一一对应)→ 中文句子。
const HUA_NAMES = { '禄': '化禄', '权': '化权', '科': '化科', '忌': '化忌' };

function joinStars(arr) {
	return (arr || []).join('、');
}

// 把后端格局条件原语（与 ZiWeiPattern.java 的 op 一一对应）翻成人话。
// 覆盖全部 17 个 op；未知 op 返回空串（不展示，绝不抛错）。
export function opToText(cond) {
	if (!cond || !cond.op) {
		return '';
	}
	const op = cond.op;
	switch (op) {
		case 'and':
			return (cond.conditions || []).map(opToText).filter(Boolean).join('；且 ');
		case 'or':
			return (cond.conditions || []).map(opToText).filter(Boolean).join('；或 ');
		case 'inMing':
			return `${cond.star}坐命宫`;
		case 'inBody':
			return `${cond.star}坐身宫`;
		case 'inTrine':
			return `${cond.star}会照命宫三方四正`;
		case 'inTrineAny':
			return `${joinStars(cond.stars)} 至少 ${cond.atLeast || 1} 颗会命三方`;
		case 'same':
			return `${joinStars(cond.stars)}同宫`;
		case 'sameAnyOf':
			return `${cond.star}与 ${joinStars(cond.others)} 任一同宫`;
		case 'mingZhi':
			return `命宫坐 ${joinStars(cond.branches)} 宫`;
		case 'inZhi':
			return `${cond.star}落 ${joinStars(cond.branches)} 宫`;
		case 'sandwichMing':
			return `${joinStars(cond.stars)}夹命宫`;
		case 'sandwichStarMix':
			return `${cond.star}与生年${HUA_NAMES[cond.hua] || ('化' + cond.hua)}夹${cond.target}`;
		case 'bright':
			return `${cond.star}亮度为 ${joinStars(cond.levels)}`;   // 条件本身就是亮度档(日月藏辉为「陷」),不写成「入庙旺(陷)」
		case 'mingNoMainStar':
			return '命宫无正曜（借对宫安星）';
		case 'huaMing':
			return `生年${HUA_NAMES[cond.hua] || ('化' + cond.hua)}星坐命宫`;
		case 'huaTrineAll':
			return `生年 ${(cond.huas || []).map((h) => HUA_NAMES[h] || ('化' + h)).join('、')} 皆会命三方`;
		case 'huaWithStar':
			return `${cond.star}与生年${HUA_NAMES[cond.hua] || ('化' + cond.hua)}星同宫`;   // 判的是同宫(天马不会化禄,禄马交驰 = 天马与化禄星同宫)
		case 'breakBy':
			return `命宫或对宫逢 ${joinStars(cond.stars)}`;
		case 'inOpp':
			return `迁移宫（对宫）有 ${joinStars(cond.stars)}`;
		case 'sandwichHua':
			return `命宫被生年${HUA_NAMES[cond.hua] || ('化' + cond.hua)}相夹`;
		case 'noneInTrine':
			return `${joinStars(cond.stars)} 皆不会命三方`;
		case 'notInMing':
			return `${cond.star}不在命宫`;
		case 'yearGan':
			return `生年天干为 ${joinStars(cond.gans)}`;
		case 'female':
			return '女命';
		default:
			return '';
	}
}


// 一个格局的条件说明三行(成局条件 / 破格条件 / 出处);没有条件时只回出处
export function patternConditionLines(p, opts){
	const pat = p || {};
	const conds = (Array.isArray(pat.conditions) ? pat.conditions : []).map(opToText).filter(Boolean);
	const breakers = (Array.isArray(pat.breakers) ? pat.breakers : []).map(opToText).filter(Boolean);
	const out = [];
	if(conds.length){ out.push(`成局条件(${pat.logic === 'OR' ? '满足其一即可' : '需同时满足'}):${conds.join(';')}`); }
	if(breakers.length){ out.push(`破格条件(${pat.broken ? '已触发' : '未触发'}):${breakers.join(';')}`); }
	// 亮度类条件(某星庙旺 / 落陷)恒按默认亮度表判(前后端同判,见 ziweiPatterns);盘面与快照换了亮度来源时照实注明,
	// 免得盘上写「利」、格局却按「旺」判成立而看不出缘故
	const src = opts && opts.brightnessSource;
	if(src && src !== 'zi_jian' && usesBright(pat)){ out.push('亮度条件按默认亮度表判(盘面所显亮度来自所选亮度来源,两者可能不同)'); }
	if(pat.source_ref){ out.push(`出处:${pat.source_ref}`); }
	return out;
}

export function usesBright(pat){
	const walk = (c)=>!!c && (c.op === 'bright' || (Array.isArray(c.conditions) && c.conditions.some(walk)));
	return [...(Array.isArray(pat.conditions) ? pat.conditions : []), ...(Array.isArray(pat.breakers) ? pat.breakers : [])].some(walk);
}
