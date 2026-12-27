// 五行色:全站唯一的一份。木绿 / 火红 / 土棕 / 金橙 / 水蓝,亮暗同一色相;色值在主题令牌 --horosa-bazi-*(layouts/app/01-base.less)。
// 网页上的字、线、svg 一律用 WUXING_COLOR(随主题即时换色);画布与导出图片解析不了变量,用 wuxingHex() 取当前主题的实值。
// 实值与令牌逐字相同由 constants/__tests__/wuxingColors.test.js 核对;别处不许另起一套五行色。
export const WUXING_COLOR = {
	木: 'var(--horosa-bazi-wood)',
	火: 'var(--horosa-bazi-fire)',
	土: 'var(--horosa-bazi-earth)',
	金: 'var(--horosa-bazi-metal)',
	水: 'var(--horosa-bazi-water)',
};

const EN = { wood: '木', fire: '火', earth: '土', metal: '金', water: '水' };
// 五行写成英文(wood / Wood)的数据用这份
export const WUXING_COLOR_EN = Object.keys(EN).reduce((m, k)=>{ m[k] = WUXING_COLOR[EN[k]]; m[k[0].toUpperCase() + k.slice(1)] = WUXING_COLOR[EN[k]]; return m; }, {});

export const WUXING_HEX = {
	light: { 木: '#237a45', 火: '#c72d22', 土: '#6b4423', 金: '#c96200', 水: '#275fc7' },
	dark: { 木: '#66c486', 火: '#ff5f50', 土: '#b07a4b', 金: '#ff9a2b', 水: '#5f8fff' },
};

export function wuxingPalette(){
	try{
		if(typeof document !== 'undefined' && document.documentElement.getAttribute('data-horosa-appearance') === 'dark'){ return WUXING_HEX.dark; }
	}catch(e){ /* 没有页面的环境按亮色 */ }
	return WUXING_HEX.light;
}
export const wuxingHex = (element)=>wuxingPalette()[element];
