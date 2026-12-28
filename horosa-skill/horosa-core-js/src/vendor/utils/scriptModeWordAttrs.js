// 逐字出图的整词定字属性(显示层 scriptMode.js 按它取整词、再取该位;纯属性写法,不碰转换状态)。
export const SCRIPT_WORD_ATTR = 'data-hant-word';
export const SCRIPT_IDX_ATTR = 'data-hant-idx';

// 逐字出图时给每个字的节点带上整词与位次(React:展开到元素属性上;d3:attr 逐个设)
export function scriptWordAttrs(word, idx){
	if(!word || idx === undefined || idx === null || idx < 0){ return {}; }
	return { [SCRIPT_WORD_ATTR]: `${word}`, [SCRIPT_IDX_ATTR]: `${idx}` };
}

// 逐字出图时第 idx 位的整词定字属性(界面简繁按整词转换再取该位:「天后」逐字画仍是「天后」,不成「天後」)。
// word:整词;ch:这一位实际画的字(给了就要与整词该位相同才挂);整词不足两字 / 越位 / 对不上 → 空对象。
// d3 路径经 GraphHelper.appendPerCharText,JSX 路径 <text {...perCharTextProps(词, i, 字)}>,两者同一判据;
// 单字缩写(只画全称里的一个字)仍用上面的 scriptWordAttrs(全称, 位次)。
export function perCharTextProps(word, idx, ch){
	const chars = word === undefined || word === null ? [] : Array.from(`${word}`);
	const i = Number(idx);
	if(chars.length < 2 || !Number.isInteger(i) || i < 0 || i >= chars.length){ return {}; }
	if(ch !== undefined && ch !== null && `${ch}` !== chars[i]){ return {}; }
	return scriptWordAttrs(chars.join(''), i);   // 与单字缩写标全称同一份属性写法
}
