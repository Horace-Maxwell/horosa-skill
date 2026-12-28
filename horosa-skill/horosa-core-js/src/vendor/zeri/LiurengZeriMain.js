// 择日页子技法宿主:内嵌完整 <LiuRengMain>(techniqueScope='liurengzeri'
// 独立快照槽,与主六壬页 keep-alive 并存互不竞写)。宿主自管 fields(左栏入口板块经
// renderLeftExtra 插槽进 LiuRengMain 左栏最顶),pick 后 /chart+起课链重排(后端显示)。
// 快照冻结纪律同族:_scanCfg/_scanGeo/_scanOptions/_scanTree/_scanNatal;_scanUiJson
// 指纹驱动 resultsStale。显示盘=主页后端链;扫描判定=本地 lite 供数+主页同一排盘函数族
// (涉害核同源)——三个供数差异窗(月将换将时刻/昼夜界折射窗/四柱 golden 满防)帮助分册明示。








import { newLiurengGroup, compileLiurengTree } from '../divination/zeri/liurengZeriConditionTypes.js';



import { buildLrChartLite } from '../divination/zeri/liurengLocal.js';









import { leadingYearOf } from '../bazi/dateStrSafe.js';

// 一条条件都没有:「择日」左栏先给现成的问法
function initialTree(){
	return { ...newLiurengGroup('all'), children: [] };
}

// 解析本命(工作台「用事人本命」区):四柱 lite 取本命年支+行年支(男一岁起寅顺行,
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
		// 🔴 行年是**候选时刻**的函数,不在此预算——扫描窗最长 1830 天≈5 个行年,按「点击扫描时的系统年」冻结=跨年样本整支错位。
		// natal 只带生辰与性别,行年由求值 ctx.xingnian() 按候选时刻现算。
		return {
			mingZhi,
			bornYear,
			male,
			// 解析所用的生辰随本命一起冻结(存案 / 方案照存):点结果行时回写内嵌六壬页的卜卦人出生,盘面行年与扫描判的是同一个人
			birth: { date: `${date}`, time: time || '12:00:00', zone: zone || '+08:00', gender: male ? 1 : 0 },
			label: `本命${mingZhi} · 行年随候选年推（男寅顺女申逆）`,
		};
	}catch(e){
		return null;
	}
}
