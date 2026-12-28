// 择日页子技法宿主:内嵌完整 <BaZi>(techniqueScope='bazizeri' 独立快照槽,
// 与主八字页 keep-alive 并存互不竞写)。八字页无自有左栏(用全局命盘链)——宿主自管 fields
// (左栏入口板块经 renderLeftExtra 插槽进 BaZi 左栏最顶),pick 命中时刻改 fields 重排(标准链)。
// 快照冻结纪律(天星/奇门/黄历同款):_scanCfg/_scanGeo/_scanOptions/_scanTree/_scanNatal;
// _scanUiJson 指纹驱动 resultsStale。






import { newBaziGroup, compileBaziTree } from '../divination/zeri/baziZeriConditionTypes.js';



import { buildLocalBaziResult } from '../bazi/baziLunarLocal.js';





import { BAZI_PAGE_SCAN_KEYS, BAZI_PAGE_FACTORY, pickKeys, splitPageKeys, withPageFactory, baziZeriDefaultOptions, baziWorkbenchToRecord } from '../divination/zeri/zeriPageCalibre.js';

const ZERI_SCOPE = 'bazizeri';
const ZERI_LABEL = '八字择日';

// 一条条件都没有:「择日」左栏先给现成的问法
function initialTree(){
	return { ...newBaziGroup('all'), children: [] };
}

// 解析本命(工作台「用事人本命」区):全量核一次取年支/日干/日支/喜用(gejuYongShen)。
export function resolveNatal({ date, time, zone, gender }){
	try{
		const r = buildLocalBaziResult({ date, time: time || '12:00:00', zone: zone || '+08:00', ad: 1, gender: gender === 0 ? 0 : 1 });
		const four = r && r.bazi && r.bazi.fourColumns;
		if(!four){ return null; }
		const gz = (k)=>(four[k] && (four[k].ganzi || four[k].ganZhi)) || '';
		const gy = r.bazi.gejuYongShen;
		const CN_WX = { Metal: '金', Wood: '木', Water: '水', Fire: '火', Earth: '土' };
		const xiyong = (gy && gy.yongshen && Array.isArray(gy.yongshen.xi))
			? gy.yongshen.xi.map((w)=>CN_WX[w] || w).filter(Boolean)
			: [];
		return {
			yearZhi: gz('year').charAt(1),
			dayGan: gz('day').charAt(0),
			dayZhi: gz('day').charAt(1),
			xiyong,
			label: `${gz('year')}年 ${gz('day')}日${xiyong.length ? ` 喜${xiyong.join('')}` : ''}`,
		};
	}catch(e){
		return null;
	}
}

export {
	baziZeriDefaultOptions,
};
