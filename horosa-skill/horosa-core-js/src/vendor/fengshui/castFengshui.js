// AI 助手·风水理气起局:与风水页理气工作台同一份计算(computeLiqi)与快照正文(buildSnapshot)。只读、不写记录。
// params 与页面左栏状态同形(缺的取页面初值);嵌套对象(xkDeep / sanheDeep / zr …)按键合并,只给要改的键即可。
// 户型图几何自动检测要页面上画好的户型图,工具不带(阳宅判断其余各项照算)。


export const FENGSHUI_SCHOOLS = ['bazhai', 'xuankong', 'sanhe', 'jinsuo', 'qiankun', 'zibai', 'fuxing', 'jingyin', 'dagua', 'xingshi', 'zeri',
	'liufa', 'mingli', 'luopan', 'daxuankong', 'shuilong', 'huasha', 'zhaiduan'];

// 各派实际读的页面状态键(与 computeLiqi 各分支逐项对应;登记在册的新派直接用自己的 defaults)
export const LIQI_SCHOOL_KEYS = {
	xuankong: ['yun', 'xiangShan', 'year', 'month', 'jian', 'tiVariant', 'xkDeep'],
	sanhe: ['shuiKou', 'waterFlow', 'sanheDeep', 'sands'],
	zibai: ['year', 'month', 'zbDate'],
	qiankun: ['zuoGua', 'waters'],
	bazhai: ['zuoGua', 'ming', 'zhaiMode', 'bazhaiDeep', 'yun'],
	jinsuo: ['sectors', 'jsDeep', 'jsShans', 'jsXings'],
	fuxing: ['fx', 'fxWaters'],
	jingyin: ['jy'],
	dagua: ['dg', 'yun', 'year'],
	xingshi: ['xs'],
	zeri: ['zr'],
	liufa: ['lf'],
	mingli: ['ml'],
	luopan: ['lp'],
};

const isPlain = (v)=>!!v && typeof v === 'object' && !Array.isArray(v);

// 页面初值 + 调用方参数:顶层逐键覆盖,两边都是对象的再按键合并一层。返回未知键供提示。
export function mergeLiqiState(defaults, params){
	const S = { ...defaults };
	const unknown = [];
	Object.keys(params || {}).forEach((k)=>{
		if(!(k in defaults)){ unknown.push(k); return; }
		const v = params[k];
		S[k] = isPlain(defaults[k]) && isPlain(v) && Object.keys(defaults[k]).length ? { ...defaults[k], ...v } : v;
	});
	return { state: S, unknown };
}
