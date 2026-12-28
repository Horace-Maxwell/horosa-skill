// 寻宝图(Treasure Map)评分 —— 纯函数单源:地图上的热力层与文字版的落点评分用同一套权重与公式。
// 评分 = Σ 行星权重 × 角点系数 × exp(−½(d/σ)²);d = 该点到线的角距(经差 × cos φ 近似),σ = 2.5°、超过 8° 不计。
// 权重(古典吉凶):木 / 金 +2,日 / 月 +1,水 +0.5;土 −2,火 −1.5,冥 −1,天 / 海 −0.5;中天 / 上升 ×1,天底 / 下降 ×0.75。
// 只计当前选中的行星线(由调用方给「这条线选没选」的判定)。不改任何后端数据。
import * as AstroConst from '../constants/AstroConst.js';

export const TREASURE_PLANET_WEIGHT = {
	[AstroConst.SUN]: 1, [AstroConst.MOON]: 1, [AstroConst.MERCURY]: 0.5,
	[AstroConst.VENUS]: 2, [AstroConst.MARS]: -1.5, [AstroConst.JUPITER]: 2,
	[AstroConst.SATURN]: -2, [AstroConst.URANUS]: -0.5, [AstroConst.NEPTUNE]: -0.5,
	[AstroConst.PLUTO]: -1,
};
export const TREASURE_ANGLE_WEIGHT = { mc: 1, asc: 1, ic: 0.75, desc: 0.75 };
export const TREASURE_SIGMA = 2.5;
export const TREASURE_CUT = 8;
export const TREASURE_ANGLES = ['mc', 'ic', 'asc', 'desc'];
// 线选集里的键:「行星:角点常量」(与线选择器、地图同一写法)
export const TREASURE_ANGLE_CONST = { asc: AstroConst.ASC, desc: AstroConst.DESC, mc: AstroConst.MC, ic: AstroConst.IC };

// 上升 / 下降是曲线:按纬度整度建一张「该纬度上曲线在哪条经线」的表(线性内插,跨日界线取短弧)
export function buildCurveLUT(pts, w){
	const lut = new Array(181).fill(NaN);
	for(let i = 0; i < pts.length - 1; i++){
		const a = pts[i]; const b = pts[i + 1];
		let lonA = a.lon; let lonB = b.lon;
		if(lonB - lonA > 180){ lonB -= 360; }
		else if(lonB - lonA < -180){ lonB += 360; }
		let la = Math.round(a.lat) + 90; let lb = Math.round(b.lat) + 90;
		if(la > lb){ const t = la; la = lb; lb = t; const u = lonA; lonA = lonB; lonB = u; }
		for(let s = Math.max(0, la); s <= Math.min(180, lb); s++){
			const t = (lb === la) ? 0 : (s - la) / (lb - la);
			let v = lonA + t * (lonB - lonA);
			v = ((v + 180) % 360 + 360) % 360 - 180;
			lut[s] = v;
		}
	}
	return { w, lut };
}

// 由一次占星地图结果建评分场。visible(planetKey, angle) → 这条线选没选(不给 = 全选)。
// 每条线带上是谁的哪条线(planet / angle),文字版要逐条说明贡献。
export function buildTreasureField(data, visible){
	const meridians = [];
	const curves = [];
	if(!data || !data.planets){ return { meridians, curves }; }
	Object.keys(TREASURE_PLANET_WEIGHT).forEach((pk)=>{
		const pd = data.planets[pk];
		if(!pd || !pd.lines){ return; }
		TREASURE_ANGLES.forEach((f)=>{
			if(typeof visible === 'function' && !visible(pk, f)){ return; }
			const wgt = TREASURE_PLANET_WEIGHT[pk] * TREASURE_ANGLE_WEIGHT[f];
			if(f === 'mc' || f === 'ic'){
				const L = pd.lines[f];
				if(L && typeof L.lon === 'number'){ meridians.push({ w: wgt, lon: L.lon, planet: pk, angle: f }); }
			}else{
				const pts = pd.lines[f];
				if(pts && pts.length > 2){ curves.push({ ...buildCurveLUT(pts, wgt), planet: pk, angle: f }); }
			}
		});
	});
	return { meridians, curves };
}

function lineDistance(lon, lineLon, cosl){
	let dl = Math.abs(lon - lineLon) % 360;
	if(dl > 180){ dl = 360 - dl; }
	return dl * cosl;
}
const gauss = (d)=>Math.exp(-0.5 * (d / TREASURE_SIGMA) * (d / TREASURE_SIGMA));
const D2R = Math.PI / 180;

// 某一点的评分(正 = 有利的线集中,负 = 压力的线集中;0 = 八度内没有选中的线)
export function treasureScoreAt(field, lat, lon){
	const cosl = Math.cos(lat * D2R);
	let s = 0;
	const { meridians, curves } = field;
	for(let i = 0; i < meridians.length; i++){
		const d = lineDistance(lon, meridians[i].lon, cosl);
		if(d < TREASURE_CUT){ s += meridians[i].w * gauss(d); }
	}
	const li = Math.round(lat) + 90;
	for(let i = 0; i < curves.length; i++){
		const clon = curves[i].lut[li];
		if(clon !== clon || clon === undefined){ continue; }
		const d = lineDistance(lon, clon, cosl);
		if(d < TREASURE_CUT){ s += curves[i].w * gauss(d); }
	}
	return s;
}

// 逐条贡献(文字版用):哪颗星的哪条线、离多远(度)、贡献多少;按贡献的绝对值从大到小
export function treasureBreakdownAt(field, lat, lon){
	const cosl = Math.cos(lat * D2R);
	const li = Math.round(lat) + 90;
	const parts = [];
	(field.meridians || []).forEach((m)=>{
		const d = lineDistance(lon, m.lon, cosl);
		if(d < TREASURE_CUT){ parts.push({ planet: m.planet, angle: m.angle, distance: d, value: m.w * gauss(d) }); }
	});
	(field.curves || []).forEach((c)=>{
		const clon = c.lut[li];
		if(clon !== clon || clon === undefined){ return; }
		const d = lineDistance(lon, clon, cosl);
		if(d < TREASURE_CUT){ parts.push({ planet: c.planet, angle: c.angle, distance: d, value: c.w * gauss(d) }); }
	});
	parts.sort((a, b)=>Math.abs(b.value) - Math.abs(a.value));
	return { score: parts.reduce((n, p)=>n + p.value, 0), parts };
}

// 评分 → 热力的颜色与浓淡(金 = 有利,蓝 = 压力),平面图与地球仪同一份;0 = 不上色(null)
export function treasureTint(score, dark){
	if(!score){ return null; }
	const c = score > 0 ? (dark ? [246, 196, 84] : [212, 148, 18]) : (dark ? [96, 132, 208] : [58, 92, 168]);
	return [c[0], c[1], c[2], Math.round(Math.min(0.6, Math.abs(score) / 4 * 0.6) * 255)];
}
