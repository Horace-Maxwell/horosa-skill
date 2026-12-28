// 梅花易数 · 页面设置。只在亲手改的时候落盘;载入事盘用事盘里带的那一套(gua.meihua.settings),不写回本机。
// 这里只放「怎么看」的取法;每一卦的输入(手选动爻、看成哪一占、坐站走、当时看见听见什么、字占的字)随卦存,不在这里。
import { definePageSettings } from '../../utils/pageSettingsStore.js';
import { MULTI_DONG_MODES } from './dong.js';

export const TI_RULES = ['jing', 'dong'];

export const MEIHUA_PAGE_SETTINGS = definePageSettings('horosa.meihua.settings.v1', {
	multiDong: { label: '不止一爻动时', def: 'auto', oneOf: MULTI_DONG_MODES },
	tiRule: { label: '体用怎么分', def: 'jing', oneOf: TI_RULES },
	ziShi: { label: '字占动爻加时辰', def: false },
	showNum: { label: '显示先天数', def: true },
	showYaoci: { label: '显示爻辞', def: true },
});
// 挂载设置里能改的两项:会改断语、又不会换掉这一卦。字占加不加时是起卦时的事,不在其内;显示先天数、爻辞只管盘面
export const MEIHUA_GEAR_KEYS = ['multiDong', 'tiRule'];
export const MULTI_DONG_LABEL = { auto: '同在一半就一起变，否则按卦数取', shu: '一律按卦数取一爻', top: '取最上面的动爻', pick: '每次自己点' };
export const TI_RULE_LABEL = { jing: '动者为用（原书）', dong: '动者为体（另一家）' };

export const defaultMeihuaSettings = ()=>MEIHUA_PAGE_SETTINGS.defaults();
/** 规整:坏值回缺省;只留认得的键 */
export function normalizeMeihuaSettings(raw){
	const d = defaultMeihuaSettings();
	const r = raw && typeof raw === 'object' ? raw : {};
	return {
		multiDong: MULTI_DONG_MODES.indexOf(r.multiDong) >= 0 ? r.multiDong : d.multiDong,
		tiRule: TI_RULES.indexOf(r.tiRule) >= 0 ? r.tiRule : d.tiRule,
		ziShi: typeof r.ziShi === 'boolean' ? r.ziShi : d.ziShi,
		showNum: typeof r.showNum === 'boolean' ? r.showNum : d.showNum,
		showYaoci: typeof r.showYaoci === 'boolean' ? r.showYaoci : d.showYaoci,
	};
}

export default MEIHUA_PAGE_SETTINGS;
