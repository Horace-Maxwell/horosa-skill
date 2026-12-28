// 七政择日·择时工作台(派描述;交互与版式在共用壳 ZeriWorkbenchShell,九家同一套;远端按段扫描)。
// 参数四项(宿度制两档 / 罗计取法 / 罗计南北 / 月孛取法 —— 扫描判别力有金标;主页其余宿制为显示制,不入面);
// 结果为分钟级区间(远端扫描,单请求 93 天限)。




// 工作台参数表。渲染与宿主完整缺省(zeriOptionDefaults)同读这一份。
export function qizhengWorkbenchParamFields(){
	return [
		{ key: 'su28Mode', label: '宿度制', dv: 2, options: [{ value: 2, label: '回归今宿' }, { value: 3, label: '回归古制开禧' }] },
		{ key: 'nodeType', label: '罗计取法', dv: 'mean', options: [{ value: 'mean', label: '平交点' }, { value: 'true', label: '真交点' }] },
		{ key: 'nodeMode', label: '罗计南北', dv: 'northKetuSouthRahu', options: [{ value: 'northKetuSouthRahu', label: '北计南罗' }, { value: 'northRahuSouthKetu', label: '北罗南计' }] },
		{ key: 'lilithType', label: '月孛取法', dv: 'mean', options: [{ value: 'mean', label: '平远地点' }, { value: 'true', label: '真远地点' }] },
	];
}
