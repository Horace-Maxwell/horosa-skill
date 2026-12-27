// 梅花易数 · 随卦存的那一份(state.meihua = 事盘 payload.gua.meihua,同一个形状)。
//   { board 看的哪种盘, pick 手选动爻, topic 看成哪一占, posture 坐站走, ying 当时看见听见什么(至多三条), settings 当时的梅花取法 }
import { MEIHUA_PAGE_SETTINGS, normalizeMeihuaSettings } from './settings.js';
import { normalizeYing, DEFAULT_POSTURE } from './facade.js';
import { POSTURES } from './yingqi.js';
import { SHIBAZHAN_KEYS } from './data/shibazhan.js';
import { CAST_FA } from './qigua.js';

export const BOARD_MODES = ['liuyao', 'meihua'];

/** 规整。没有这一份(旧事盘)→ 六爻盘 + 出厂取法,不沿用本机后来改过的设置 */
export function normalizeMeihuaState(raw){
	const r = raw && typeof raw === 'object' ? raw : {};
	const p = Number(r.pick);
	return {
		board: BOARD_MODES.indexOf(r.board) >= 0 ? r.board : 'liuyao',
		pick: Number.isInteger(p) && p >= 1 && p <= 6 ? p : null,
		topic: SHIBAZHAN_KEYS.indexOf(r.topic) >= 0 ? r.topic : null,
		posture: POSTURES.indexOf(r.posture) >= 0 ? r.posture : DEFAULT_POSTURE,
		ying: normalizeYing(r.ying),
		settings: normalizeMeihuaSettings(r.settings),
	};
}
/** 新开一页:盘式与取法用本机记住的 */
export function freshMeihuaState(board){
	return normalizeMeihuaState({ board, settings: MEIHUA_PAGE_SETTINGS.load() });
}
/** 换了一卦:手选的动爻、当时看见听见的是上一卦的,清掉;盘式、看成哪一占、坐站走、取法留着 */
export function meihuaForNewGua(cur){
	return { ...normalizeMeihuaState(cur), pick: null, ying: [] };
}

/** 事盘里的 cast 规整;没有或认不得返 null */
export function normalizeCast(raw){
	if(!raw || typeof raw !== 'object' || !CAST_FA[raw.fa]){ return null; }
	const s = Number(raw.shi);
	return {
		fa: raw.fa, shi: Number.isInteger(s) && s >= 1 && s <= 12 ? s : null, xian: CAST_FA[raw.fa].xian,
		cheng: Number(raw.cheng) > 0 ? Number(raw.cheng) : null,
		steps: (Array.isArray(raw.steps) ? raw.steps : []).filter((x)=>x && x.label).map((x)=>({ label: `${x.label}`, detail: `${x.detail || ''}`, value: `${x.value === undefined || x.value === null ? '' : x.value}` })),
		input: raw.input && typeof raw.input === 'object' ? raw.input : {},
	};
}
