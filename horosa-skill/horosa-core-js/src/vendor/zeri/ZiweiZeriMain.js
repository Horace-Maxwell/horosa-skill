// 择日页子技法宿主:内嵌完整 <ZiWeiMain>(techniqueScope='ziweizeri' 独立
// 快照槽,与主紫微页 keep-alive 并存互不竞写)。宿主自管 fields(左栏入口板块经
// renderLeftExtra 插槽进 ZiWeiMain 左栏最顶),pick 命中时刻 hook.fun(fields) 重排。
// 快照冻结纪律(天星/奇门/黄历/八字/太乙同款):_scanCfg/_scanGeo/_scanOptions/_scanTree/
// _scanNatal;_scanUiJson 指纹驱动 resultsStale。显示盘=主页链(默认档走 Java 盘),扫描
// 判定=本地 lite 引擎 Java 兼容口径——两侧一致性由 ziweiZeriEngine 24 例网格金标看守。








import { newZiweiGroup, compileZiweiTree } from '../divination/zeri/ziweiZeriConditionTypes.js';
import { scanZiwei, explainZiweiAt, computeZiweiScanPan, ziweiPageScanOptions } from '../divination/zeri/ziweiZeriScanEngine.js';








const ZERI_SCOPE = 'ziweizeri';
const ZERI_LABEL = '紫微择日';

// 一条条件都没有:「择日」左栏先给现成的问法
function initialTree(){
	return { ...newZiweiGroup('all'), children: [] };
}

// 解析本命(工作台「用事人本命」区):lite 排一次本命紫微盘取命宫地支(+命主随注)。
// 判定与扫描同引擎同口径(排盘口径取内嵌紫微页,缺省 = Java 兼容三键)——本命命宫与紫微页所见一致。
const ZHI12_N = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
export function resolveNatal({ date, time, zone, gender }, pageOptions){
	try{
		const p = computeZiweiScanPan({ zone: zone || '+08:00' }, { ...(pageOptions || {}), gender: gender === 0 ? 0 : 1 }, date, time || '12:00:00');
		if(!p){ return null; }
		const mingZhi = ZHI12_N[p.lifeHouseIndex];
		return {
			mingZhi,
			label: `命宫${mingZhi} · 命主${p.lifeMaster || '?'}`,
		};
	}catch(e){
		return null;
	}
}
