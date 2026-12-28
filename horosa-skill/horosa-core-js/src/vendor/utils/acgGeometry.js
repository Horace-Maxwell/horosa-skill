// 占星地图 · 球面几何(纯函数)。方向一律单位向量:x 指 0°N 0°E,y 指 0°N 90°E,z 指北极;角度入参用度、内部用弧度。
//
// 四条角线都是地面上的圆弧,记住这几句就够:
//   P = 星下点(那颗星正在头顶的地方)= 纬度等于赤纬、经度等于 赤经 − 格林尼治恒星时;
//   升 / 落线 = 离 P 正好 90° 的整圈(地平取折射 −34′ 时是 90°34′),以过 P 的经圈为界,西半圈在升、东半圈在落;
//   中天 / 天底线 = 过 P 与两极的整圈,P 所在的半圈是中天、对面半圈是天底。
export const EARTH_RADIUS_KM = 6371.0088;
export const KM_PER_MILE = 1.609344;
export const REFRACTION_DEG = 34 / 60;
export const D2R = Math.PI / 180;
export const R2D = 180 / Math.PI;

const HALF = Math.PI / 2;
const clampUnit = (v)=>(v < -1 ? -1 : (v > 1 ? 1 : v));
export const dot3 = (a, b)=>a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross3 = (a, b)=>[a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const norm3 = (v)=>{ const n = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / n, v[1] / n, v[2] / n]; };
const mix = (a, ka, b, kb)=>[a[0] * ka + b[0] * kb, a[1] * ka + b[1] * kb, a[2] * ka + b[2] * kb];
export const wrapLon = (d)=>{ const x = ((d + 180) % 360 + 360) % 360 - 180; return x === -180 ? 180 : x; };

export function unitOf(lat, lon){
	const p = lat * D2R, l = lon * D2R, c = Math.cos(p);
	return [c * Math.cos(l), c * Math.sin(l), Math.sin(p)];
}
export function latLonOf(v){
	return { lat: Math.atan2(v[2], Math.hypot(v[0], v[1])) * R2D, lon: Math.atan2(v[1], v[0]) * R2D };
}
// 两个方向的夹角(弧度);atan2 式,极小角也不丢精度
export function angleOf(a, b){ const c = cross3(a, b); return Math.atan2(Math.hypot(c[0], c[1], c[2]), dot3(a, b)); }
export const kmOf = (rad)=>rad * EARTH_RADIUS_KM;
export const distanceKm = (lat1, lon1, lat2, lon2)=>kmOf(angleOf(unitOf(lat1, lon1), unitOf(lat2, lon2)));

export function slerp(a, b, t){
	const w = angleOf(a, b), s = Math.sin(w);
	return s < 1e-12 ? (t < 1 ? a : b) : mix(a, Math.sin((1 - t) * w) / s, b, Math.sin(t * w) / s);
}

// 星下点:赤经、赤纬、格林尼治恒星时(度)→ { lat, lon }
export const zenithOf = (ra, decl, gmst)=>({ lat: decl, lon: wrapLon(ra - gmst) });

// 一条角线的形状:离 pole 为 radius(弧度)的圆上、在 side 那一侧的半圈,两头是 ends。
// angle:mc / ic / asc / desc;zenith:星下点;refraction:升落线按折射地平(−34′)
export function lineShape(angle, zenith, refraction = false){
	if(!zenith || !Number.isFinite(zenith.lat) || !Number.isFinite(zenith.lon)){ return null; }
	const { lat, lon } = zenith;
	if(angle === 'mc' || angle === 'ic'){
		return { pole: unitOf(0, lon + 90), radius: HALF, side: unitOf(0, angle === 'mc' ? lon : lon + 180), ends: [[0, 0, 1], [0, 0, -1]] };
	}
	if(angle !== 'asc' && angle !== 'desc'){ return null; }
	const pole = unitOf(lat, lon), radius = HALF + (refraction ? REFRACTION_DEG * D2R : 0), l = lon * D2R, p = lat * D2R;
	const east = [-Math.sin(l), Math.cos(l), 0], north = [-Math.sin(p) * Math.cos(l), -Math.sin(p) * Math.sin(l), Math.cos(p)];
	const c = Math.cos(radius), s = Math.sin(radius);
	return { pole, radius, side: angle === 'asc' ? [-east[0], -east[1], 0] : east, ends: [mix(pole, c, north, s), mix(pole, c, north, -s)] };
}
// 某地到一条角线的角距(弧度)。最近点落在另外半圈上时,最近的是这半圈的端点
export function angleToShape(u, shape){
	if(dot3(u, shape.side) >= 0){ return Math.abs(angleOf(u, shape.pole) - shape.radius); }
	return Math.min(angleOf(u, shape.ends[0]), angleOf(u, shape.ends[1]));
}

// 某地到一段大圆弧 / 一条多段线的角距(弧度);相邻两点之间按大圆
export function angleToArc(u, a, b){
	const n = cross3(a, b), l = Math.hypot(n[0], n[1], n[2]);
	if(l < 1e-9){ return angleOf(u, a); }
	const m = [n[0] / l, n[1] / l, n[2] / l], h = dot3(u, m), foot = mix(u, 1, m, -h);
	if(dot3(cross3(a, foot), m) >= 0 && dot3(cross3(foot, b), m) >= 0){ return Math.abs(Math.asin(clampUnit(h))); }
	return Math.min(angleOf(u, a), angleOf(u, b));
}
export function angleToPath(u, vectors){
	let best = Infinity;
	for(let i = 1; i < vectors.length; i += 1){ const d = angleToArc(u, vectors[i - 1], vectors[i]); if(d < best){ best = d; } }
	return best;
}

// 太阳正在头顶的地方(昼夜分界由它定):由儒略日(世界时)与格林尼治恒星时算,不取盘里的太阳 ——
// 日心、龙黄道、谐波、黄道度各档里的「太阳」都不是天上真正的位置。低精度公式,几千年内误差在几角分以内。
export function subsolarPoint(jd, gmst){
	if(!Number.isFinite(jd) || !Number.isFinite(gmst)){ return null; }
	const t = (jd - 2451545) / 36525;
	const mean = 280.46646 + (36000.76983 + 0.0003032 * t) * t, m = (357.52911 + (35999.05029 - 0.0001537 * t) * t) * D2R;
	const centre = (1.914602 - (0.004817 + 0.000014 * t) * t) * Math.sin(m) + (0.019993 - 0.000101 * t) * Math.sin(2 * m) + 0.000289 * Math.sin(3 * m);
	const node = (125.04 - 1934.136 * t) * D2R, lon = (mean + centre - 0.00569 - 0.00478 * Math.sin(node)) * D2R;
	const eps = (23.43929111 - (0.013004167 + (1.64e-7 - 5.04e-7 * t) * t) * t + 0.00256 * Math.cos(node)) * D2R;
	const ra = Math.atan2(Math.cos(eps) * Math.sin(lon), Math.cos(lon)) * R2D;
	return zenithOf(ra, Math.asin(Math.sin(eps) * Math.sin(lon)) * R2D, gmst);
}

// 国家多边形的边 → 海岸线与国界:两国共用的边出现两次是国界,只出现一次的就是海岸。经纬相同、跨日界线重合的零长边不要。
export function splitCoastBorders(features){
	const s = coastSplitter();
	(features || []).forEach(s.add);
	return s.done();
}
// 同上,一国一国地加(可以拆开分几次做)
export function coastSplitter(){
	const seen = new Map(), key = (p)=>`${p[0]},${p[1]}`;
	const add = (f)=>{
		const g = f.geometry || {}, polys = g.type === 'Polygon' ? [g.coordinates] : (g.type === 'MultiPolygon' ? g.coordinates : []);
		polys.forEach((poly)=>poly.forEach((ring)=>{
			for(let i = 1; i < ring.length; i += 1){
				const a = ring[i - 1], b = ring[i], ka = key(a), kb = key(b), k = ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`, hit = seen.get(k);
				if(hit){ hit.n += 1; } else { seen.set(k, { a, b, n: 1 }); }
			}
		}));
	};
	const done = ()=>{
		const coast = [], borders = [];
		seen.forEach(({ a, b, n })=>{
			if(Math.abs(a[1] - b[1]) < 1e-9 && Math.abs(wrapLon(a[0] - b[0])) < 1e-9){ return; }
			(n === 1 ? coast : borders).push([a, b]);
		});
		return { coast, borders };
	};
	return { add, done };
}
