// 择日页子技法宿主:内嵌完整 <SanShiUnitedMain>(techniqueScope='sanshizeri'
// 独立快照槽,与主三式合一页 keep-alive 并存互不竞写)。宿主自管 fields(左栏入口板块经
// renderLeftExtra 插槽进三式左栏最顶),pick 后 /chart+起盘链重排(后端显示)。
// 快照冻结纪律同族;显示盘=主页后端链(三家后端);扫描判定=三家本地引擎(六壬/奇门/太乙
// 各自判定单源全数继承,sanshiZeriEngine 金标+各家 parity 看守);跨家复合条件一棵树混排。






import { newSanshiGroup, compileSanshiTree } from '../divination/zeri/sanshiZeriConditionTypes.js';




import { buildLrChartLite } from '../divination/zeri/liurengLocal.js';


import { QM_SEED_KEYS, sanshiWorkbenchToPage } from '../divination/zeri/sanshiOptionSplit.js';
import { SANSHI_LR_PAGE_SCAN_KEYS, SANSHI_TY_PAGE_SCAN_KEYS, SANSHI_ZERI_LOCKED, pickKeys, splitPageKeys } from '../divination/zeri/zeriPageCalibre.js';





import { leadingYearOf } from '../bazi/dateStrSafe.js';

// 宿主从内嵌三式页取的全部页面键(奇门家播种 + 六壬家 + 太乙家)
const SANSHI_HOST_PAGE_KEYS = [...QM_SEED_KEYS, ...SANSHI_LR_PAGE_SCAN_KEYS, ...SANSHI_TY_PAGE_SCAN_KEYS];

// 一条条件都没有:「择日」左栏先给现成的问法
function initialTree(){
	return { ...newSanshiGroup('all'), children: [] };
}

// 解析本命(工作台「用事人本命」区;三式=六壬家 lr_bm_* 条件用):四柱 lite 取本命年支+行年支(男一岁起寅顺行,
// 女一岁起申逆行,按候选时刻的年支数、立春换年;与主六壬页同一数法)。
export function resolveNatal({ date, time, zone, gender }){
	try{
		const r = buildLrChartLite({ zone: zone || '+08:00' }, {}, date, time || '12:00:00');
		if(!r){ return null; }
		const yearGz = ((r.fourColumns || {}).year || {}).ganzi || ((r.fourColumns || {}).year || {}).ganZhi || '';
		const mingZhi = yearGz.charAt(1);
		if(!mingZhi){ return null; }
		const bornYear = leadingYearOf(date);
		const male = gender !== 0;
		// 🔴 行年是候选时刻的函数,不预算冻结(跨年扫描整支错位):natal 只带生辰与性别,ctx.xingnian() 逐时刻现算(与六壬择日同)。
		return {
			mingZhi,
			bornYear,
			male,
			birth: { date: `${date}`, time: time || '12:00:00', zone: zone || '+08:00', gender: male ? 1 : 0 },
			label: `本命${mingZhi} · 行年随候选年推(男寅顺女申逆)`,
		};
	}catch(e){
		return null;
	}
}
