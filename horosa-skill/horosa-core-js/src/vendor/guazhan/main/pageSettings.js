// 六爻页 · 排盘设置跨会话保留(六爻、梅花两种盘共用的那几项;断卦流派在 gua/liuyaoSchools,梅花取法在 gua/meihua/settings)。
// 从 GuaZhanMain.js 按职责拆出(门面保留原导入路径与对外导出;读源码的检查读「子模块 + 门面」全集,见 scripts/source-sets.json)。
//
// 自定义起卦 / 数字起卦的「动爻取法」:这两个下拉把**取法**(先天卦数 / 随机数 / 时辰,负值)与**直接点某一爻**(0–5,是这一卦的输入)
// 混在一起 —— 只保留取法:候选只列负值,点了具体某一爻时落盘自动被拒、库里仍是上一次选的取法。
// 起法只记不用填东西的三种(此刻 / 摇一卦 / 蓍草);要填内容的不记,免得重开后停在一个空着的起法上。
import { definePageSettings } from '../../utils/pageSettingsStore.js';
import { YEAR_BOUNDARIES, LEAP_MODES, DAY_ROLLS } from '../../gua/meihua/castNumbers.js';
import { BOARD_MODES } from '../../gua/meihua/state.js';

export const REMEMBERED_CAST_FA = ['time', 'coins', 'yarrow'];

export const GUAZHAN_PAGE_SETTINGS = definePageSettings('horosa.guazhan.settings.v1', {
	custGuaDongYao: { label: '自定义起卦·动爻取法', def: -1, oneOf: [-3, -2, -1] },
	numGuaDongYao: { label: '数字起卦·动爻取法', def: -1, oneOf: [-3, -2, -1] },
	boardMode: { label: '看哪种盘', def: 'liuyao', oneOf: BOARD_MODES },
	castFa: { label: '起法', def: 'time', oneOf: REMEMBERED_CAST_FA },
	timeYear: { label: '时间起卦从哪天换年', def: 'lichun', oneOf: YEAR_BOUNDARIES },
	timeLeap: { label: '时间起卦闰月怎么算', def: 'same', oneOf: LEAP_MODES },
	timeDayRoll: { label: '时间起卦 23 点后算哪天', def: 'none', oneOf: DAY_ROLLS },
});
export const TIME_CAST_KEYS = ['timeYear', 'timeLeap', 'timeDayRoll'];

/** 时间起卦的三项 → castNumbers 的入参。缺省读本机记住的:页面与无头重算同一刻起出同一卦 */
export function timeCastOpts(vals){
	const v = vals || GUAZHAN_PAGE_SETTINGS.load();
	return { yearBoundary: v.timeYear, leapMonth: v.timeLeap, dayRoll: v.timeDayRoll };
}
