// 抽牌池(洗牌与实体牌局共用的单一来源)+ 实体牌局报出牌面的结构归一。纯函数、零依赖本目录其它判读模块(reading / manualDraw 都从这里取)。
import { getDeckCards } from './deckRegistry.js';
import { makeBlankCard } from '../decks/core78.js';
import { SPREADS } from './spreads.js';
import { isTrumpArcana } from './cardSchema.js';

// 这一局的牌池:大牌子集阵(因果七杯)= 纯大牌廿二张(id 恰为 0..21 连续);空白牌开着且牌组支持 → 池尾加第 79 张(id = deck.size)。
// eff = resolveSettings 之后的有效设置(只读 includeBlank)。
export function readingPool(deck, spreadType, eff){
	let cards = getDeckCards(deck.id);
	const spread = SPREADS[spreadType];
	if(spread && spread.subset === 'majors'){
		// 认 *_trump(各牌组王牌 id 皆自 0 起连续,shuffle 的 id 排列前提仍成立)
		cards = cards.filter((c) => isTrumpArcana(c.arcana));
	}else if(eff && eff.includeBlank && deck.caps && deck.caps.blank){
		cards = cards.concat([makeBlankCard(deck.size)]);
	}
	return cards;
}

// 实体牌局:settings.drawn = [{ id, reversed }](按牌阵位序;单张逆位占卜 = 按翻牌顺序)。
// 结构不对(不是数组 / 空 / 某项 id 不是非负整数)→ null = 不是实体牌局(照种子洗牌)。牌在不在池里、张数对不对由 manualDraw.drawnFits 判。
export function normalizeDrawn(v){
	if(!Array.isArray(v) || !v.length){ return null; }
	const out = [];
	for(let i = 0; i < v.length; i++){
		const d = v[i];
		const id = d && typeof d === 'object' ? Number(d.id) : NaN;
		if(!Number.isInteger(id) || id < 0){ return null; }
		out.push({ id, reversed: !!(d && d.reversed) });
	}
	return out;
}
