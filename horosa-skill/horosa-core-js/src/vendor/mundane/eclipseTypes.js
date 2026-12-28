// 食的类型:引擎回的是英文代号(并见时用 / 连),页面、快照与建档说明都写中文;存档里早先存下的代号照样认
const ECLIPSE_TYPE_CN = { total: '全食', annular: '环食', hybrid: '全环食', partial: '偏食', penumbral: '半影食', eclipse: '食' };
export function eclipseTypeCn(v){
	return `${v || ''}`.split('/').map((x)=>ECLIPSE_TYPE_CN[x.trim()] || x.trim()).filter(Boolean).join('/');
}
