// 阳宅判断与选择（registry 第四派）。契约见 ./registry.js。
// 🔴 snapshotLines 只回正文行；段头由 LiqiWorkspace.buildSnapshot 统一冠。
import { zhaiduan } from '../zhaiduan.js';
import { XIONGGE_10, NEI_JU_5, NEIJU_XINGXING_10, NEIJU_LIQI_2, WAI_LIUSHI_YAO, ZHAI_XING_8 } from '../fengshuiZhaiduanData.js';
import { SHAN_24, OPP_GONG, GONG_GUA } from '../fengshuiData.js';


import { GONG_DIR, GONG_ORDER_CW } from '../desk/boardGeom.js';
import { flowYearNow } from '../zeri.js';

const GONG_OPTS = [{ value: '0', label: '没填' }, ...GONG_ORDER_CW.map((g)=>({ value: String(g), label: `${GONG_DIR[g]} ${GONG_GUA[g]}` }))];
const WAI_OPTS = [{ value: '', label: '没填' }, { value: 'shan', label: '高（山、楼）' }, { value: 'shui', label: '低（水、路）' }];
const JX = (jx)=>(jx === 'good' ? 'good' : (jx === 'bad' ? 'bad' : ''));
const okTone = (ok)=>(ok === null ? '' : (ok ? 'good' : 'bad'));
const ALL_NEI = NEIJU_XINGXING_10.concat(NEIJU_LIQI_2);
const CONF_CN = { high: '高', medium: '中', low: '低' };

export const defaults = {
	xiangShan: '午', yun: 9, isCity: true,
	waiJu: {}, qiaoGong: 0, neiJu: {}, xiongGe: [], neiXiong: {}, year: flowYearNow(),
};

// env.geo 由宿主自画布现取（含 gongAt 函数），不入存档；无画布时 geo 为 null → 几何检测整块不判。
export function compute(p, env) { return zhaiduan({ ...p, geo: (env && env.geo) || null }); }

// 向首、元运、流年归「房屋」一节;八方见山见水由宿主按 octant 画

export const octant = ({ p, patch })=>({
	title: '外面八方', opts: WAI_OPTS, select: true,
	get: (g)=>(p.waiJu || {})[g] || '', set: (g, v)=>patch({ waiJu: { ...(p.waiJu || {}), [g]: v } }),
});

export function board(result) {
	const r = result, cells = {};
	const starsAt = (g)=>{ const s = (r.stars || []).find((x)=>x.gong === g); return s ? `山星 ${s.shan}　向星 ${s.xiang}` : ''; };
	GONG_ORDER_CW.forEach((g)=>{
		const w = r.waiRows.find((x)=>x.gong === g);
		const ns = r.neiRows.filter((x)=>x.gong === g);
		const qiao = !!(r.qiao && r.qiao.gong === g);
		const oks = [w ? w.ok : null, ...ns.map((n)=>n.ok)];
		cells[g] = {
			main: ns.length ? ns[0].name : (w ? (w.kind === 'shan' ? '高' : '低') : ''), mainSize: 'small',
			tone: oks.indexOf(false) >= 0 ? 'bad' : (oks.indexOf(true) >= 0 ? 'good' : ''),
			sub: [...ns.slice(1).map((n)=>n.name), qiao ? '峤星' : ''].filter(Boolean).join('、') || starsAt(g),
			lines: [w ? { t: w.kind === 'shan' ? `外面高，山星 ${w.star || '—'}` : `外面低，向星 ${w.star || '—'}`, tone: okTone(w.ok) } : ''],
		};
	});
	return { cells, center: r.xiangShou ? { main: r.xiangShou.star || '—', sub: '向首的向星' } : {} };
}




export function snapshotLines(r) {
	const L = [];
	L.push(`${r.isCity ? '城市' : '农村'}阳宅 ${r.xiangShan ? `向${r.xiangShan} ` : ''}${r.yun}运 · ${r.verdict.text}`);
	if (r.xiangShou) { L.push(`首重向首：向首在${r.xiangShou.dir}，向星${r.xiangShou.star}${r.xiangShou.deLing ? '乘元得令' : '未得令'}；格局${r.xiangShou.ge}`); }
	if (r.ge.length) { L.push('峦头凶格：' + r.ge.map((x)=>`${x.name}(${x.harm})`).join('；')); }
	if (r.waiRows.length) { L.push('外局：' + r.waiRows.map((x)=>`${x.dir}${x.kind === 'shan' ? '山' : '水'}${x.star}${x.ok ? '合' : '违'}`).join(' ')); }
	if (r.qiao) { L.push(`峤星：${r.qiao.dir}（强化对宫${r.qiao.oppDir}）——${r.qiao.verdict.text}`); }
	L.push('内局：' + r.neiRows.map((n)=>`${n.name}${n.dir ? `(${n.dir})` : ''}${n.ok === null ? '未录' : (n.ok ? '合' : '违')}`).join(' '));
	if (r.neiXiongRows.length) { L.push('室内凶局：' + r.neiXiongRows.map((x)=>`${x.name}[${x.hits.join('、')}]`).join('；')); }
	// 🔴 未采纳的机器建议须**明标其为未经人工确认**，且与已确认者分行——
	//    否则模型会把机器所疑当作已定之事写死。
	if (r.geoScan) {
		const pend = r.geoScan.rows.filter((x)=>!x.taken);
		if (pend.length) {
			L.push('【待核·机器建议，未经人工确认，不可作已定之事】户型图几何检出：'
				+ pend.map((x)=>`${x.name}·${x.label}`).join('；'));
		}
		if (r.geoScan.skipped.length) {
			// 不用整行【…】:那会被 AI 导出/挂载的段头正则当成一段,自定义过段的用户后续「客星/大门/主辞/内外合参」全被静默删。
			L.push(`（几何检测未判 ${r.geoScan.skipped.length} 项——缺相应标记；「未检出」不等于「无此凶局」）`);
		}
	}
	if (r.keXing) {
		L.push(`客星（${r.keXing.ganZhi}）：太岁${r.keXing.taisui.dir}/岁破${r.keXing.suipo.dir}/年五黄${r.keXing.wuHuang.dir || '中'}`
			+ (r.keXing.feiTaiSui ? `/飞太岁${r.keXing.feiTaiSui.dir}` : ''));
		L.push(`大门：${r.keXing.menWarn.text}`);
		L.push(`🔴 ${r.keXing.zhuCi}`);
	}
	L.push(`内外合参：${r.neiWaiNote}`);
	return L;
}

export default { defaults, compute, snapshotLines, board, octant };