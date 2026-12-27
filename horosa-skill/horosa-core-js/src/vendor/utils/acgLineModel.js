// 占星地图 · 线表(纯函数):后端算好的线 + 图层开关 + 颜色 → 「该画哪些线、什么颜色、什么虚实」的一张清单。
// 平面地图与地球仪都照这一张画,两种看法永远是同一批线;离线距离也按这里的线量。
//
// 一项 = {
//   id, layer(哪个图层开关管它), group(平面图的叠放组 geo / paran / ls / line), body(哪颗星;没有 = null), angle(mc / ic / asc / desc 或 null),
//   kind: 'meridian' 经线(lon;span = 平面图画到南北多少度,地球上一律画到两极)
//       | 'curve'    曲线(pts:[{ lat, lon }…],两点之间按大圆)
//       | 'parallel' 纬线(lat;整圈)
//       | 'point'    一处地点(at;mark: zenith 星下点 / crossing 交叉点 / eclipse 食甚点)
//   color, width, dash(SVG 虚线写法,null = 实线), opacity, casing(线下是否垫一道底色), glyph / text(悬停说明), label({ glyph, at } | null),
//   shape(四条角线才有:球面上的圆弧,见 acgGeometry.lineShape)
// }
import * as AstroConst from '../../constants/AstroConst.js';
import * as AstroText from '../../constants/AstroText.js';
import { climesLines, ECLIPSE_TYPE_CN } from './acgLayers.js';
import { angleToShape, kmOf, lineShape, unitOf } from './acgGeometry.js';

export const ACG_BODY_CN = {
	[AstroConst.SUN]: '太阳', [AstroConst.MOON]: '月亮', [AstroConst.MERCURY]: '水星',
	[AstroConst.VENUS]: '金星', [AstroConst.MARS]: '火星', [AstroConst.JUPITER]: '木星',
	[AstroConst.SATURN]: '土星', [AstroConst.URANUS]: '天王星', [AstroConst.NEPTUNE]: '海王星',
	[AstroConst.PLUTO]: '冥王星', [AstroConst.NORTH_NODE]: '北交点', [AstroConst.SOUTH_NODE]: '南交点',
	[AstroConst.CHIRON]: '凯龙星', [AstroConst.DARKMOON]: '莉莉丝', [AstroConst.PURPLE_CLOUDS]: '紫炁',
	[AstroConst.CERES]: '谷神星', [AstroConst.PALLAS]: '智神星', [AstroConst.JUNO]: '婚神星',
	[AstroConst.VESTA]: '灶神星', [AstroConst.ERIS]: '阋神星',
};
export const ACG_ANGLES = ['mc', 'ic', 'asc', 'desc'];
export const ACG_ANGLE_CN = { asc: '上升', desc: '下降', mc: '中天', ic: '天底' };
export const ACG_ANGLE_CONST = { asc: AstroConst.ASC, desc: AstroConst.DESC, mc: AstroConst.MC, ic: AstroConst.IC };
export const ANGLE_WIDTH = { mc: 1.7, ic: 1.4, asc: 1.6, desc: 1.4 };
const ASPECT_SYM = { 60: '⚹', 90: '□', 120: '△', 45: '∠', 135: '⚼' };
const GEO_META = {
	equator: { gkey: 'equator', dash: null, width: 1, label: '赤道', parallel: true },
	ecliptic: { gkey: 'ecliptic', dash: '5,5', width: 1, label: '黄道' },
	tropicN: { gkey: 'tropic', dash: '2,5', width: 0.8, label: '北回归线', parallel: true },
	tropicS: { gkey: 'tropic', dash: '2,5', width: 0.8, label: '南回归线', parallel: true },
};
const LOT_CN = { eros: '爱欲点', necessity: '必然点', courage: '勇气点', victory: '胜利点', nemesis: '报应点' };
export const starColor = (dark)=>(dark ? '#d9c07a' : '#9a7b25');                // 固定星的线与星名
const LOT_COLOR = '#d4a017', REL_COLOR = '#2fb6c0', CROSS_COLOR = '#e8523a';
const VIBRATION_COLOR = { 5: '#c77dbb', 7: '#7d9dc7', 9: '#7dc79d' };
const KIND_CN = { transit: '行运', progressed: '二推' };

export const bodyGlyph = (key)=>(AstroText.AstroMsg && AstroText.AstroMsg[key]) || '';
export const bodyName = (key)=>ACG_BODY_CN[key] || key;
const num = (v)=>typeof v === 'number' && Number.isFinite(v);
const lonOf = (o)=>(o && num(o.lon) ? o.lon : null);
const isLuminary = (k)=>k === AstroConst.SUN || k === AstroConst.MOON;

// 这条角线选没选(没有选集 = 全选);选集里的键 = 「行星:角点常量」
export const lineChosen = (lines, body, angle)=>!lines || lines.has(`${body}:${ACG_ANGLE_CONST[angle]}`);
export const bodyChosen = (lines, body)=>ACG_ANGLES.some((a)=>lineChosen(lines, body, a));

// 只要选中的四角线(离线距离、近线表用;不碰其余图层)
export function acgMainShapes(data, lines){
	const out = [], refraction = !!(data && data.meta && data.meta.horizon === 'apparent');
	Object.keys((data && data.planets) || {}).forEach((body)=>{
		const p = data.planets[body];
		ACG_ANGLES.forEach((angle)=>{
			const L = p.lines && p.lines[angle];
			if(!lineChosen(lines, body, angle) || !L || (Array.isArray(L) && !L.length)){ return; }
			const shape = lineShape(angle, p.zenith, refraction);
			if(shape){ out.push({ body, angle, shape }); }
		});
	});
	return out;
}

/**
 * 离某地最近的几条角线(地面大圆距离,量的就是图上画出来的那几条):[{ body, angle, km }],由近到远。
 * 与落点「命中」不同:命中按黄经差算,这里按地面公里数算。
 */
export function nearestLines(data, lines, lat, lon, limit = 5){
	if(!num(lat) || !num(lon)){ return []; }
	const u = unitOf(lat, lon);
	return acgMainShapes(data, lines).map(({ body, angle, shape })=>({ body, angle, km: kmOf(angleToShape(u, shape)) }))
		.sort((a, b)=>a.km - b.km).slice(0, limit);
}

/**
 * 按画的顺序列出全部线与点。o = 地图组件的属性(value / lines / showXxx …),th = 配色(与平面图同一份),dark = 暗色。
 */
export function buildAcgLines(o, th, dark){
	const data = o.value, out = [], ids = new Map();
	const push = (item)=>{
		const n = (ids.get(item.id) || 0) + 1;
		ids.set(item.id, n);
		out.push({ group: 'line', body: null, angle: null, dash: null, opacity: 1, casing: false, glyph: '', text: '', label: null, ...item, id: n > 1 ? `${item.id}#${n}` : item.id });
	};
	const meridian = (id, layer, lon, span, rest)=>{ if(num(lon)){ push({ id, layer, kind: 'meridian', lon, span, ...rest }); } };
	const curve = (id, layer, pts, rest)=>{ if(Array.isArray(pts) && pts.length > 1){ push({ id, layer, kind: 'curve', pts, ...rest }); } };
	if(!data){ return out; }
	const labels = o.showLabels !== false, chosen = (body, angle)=>lineChosen(o.lines, body, angle), any = (body)=>bodyChosen(o.lines, body);

	// ---------- 参考圈、气候带、日食路径 ----------
	if(o.showGeo && data.geo){
		Object.keys(GEO_META).forEach((key)=>{
			const pts = data.geo[key], m = GEO_META[key];
			if(!pts || !pts.length){ return; }
			const rest = { group: 'geo', color: th.geo[m.gkey], width: m.width, dash: m.dash, casing: true, text: m.label };
			if(m.parallel){ push({ id: `geo:${key}`, layer: 'showGeo', kind: 'parallel', lat: pts[0].lat, ...rest }); } else { curve(`geo:${key}`, 'showGeo', pts, rest); }
		});
	}
	if(o.climes === 'klimata' || o.climes === 'parallels'){
		climesLines(o.climes, o.climesObliquity, data.meta ? data.meta.obliquity : null).forEach((row, i)=>{
			const center = row.kind === 'center';
			push({
				id: `climes:${i}`, layer: 'climes', group: 'geo', kind: 'parallel', lat: row.lat, color: th.geo.climes, width: center ? 1 : 0.7, dash: center ? null : (row.kind === 'edge' ? '2,4' : '6,4'),
				opacity: center ? 0.85 : 0.6, text: `${row.label} · ${Math.abs(row.lat).toFixed(2)}°${row.lat >= 0 ? 'N' : 'S'}`,
				label: center && labels ? { kind: 'clime', text: row.label, at: { lat: row.lat, lon: (row.band || 0) % 2 ? -172 : -112 } } : null,
			});
		});
	}
	const ec = data.eclipse;
	if(ec && ec.greatest){
		const tip = `${ECLIPSE_TYPE_CN[ec.type] || ec.type} · 食甚 ${ec.local ? `${ec.local}(出生地时区)` : `${ec.utc || ''}(UT)`}`;
		const track = (k, pts, width, dash, label)=>curve(`eclipse:${k}`, 'eclipse', pts, { group: 'geo', color: th.geo.eclipse, width, dash, casing: !dash, text: `${tip} · ${label}` });
		if(ec.central){ track('track', ec.track, 1.8, null, '中心线'); track('north', ec.north, 1, '4,3', '食带北界'); track('south', ec.south, 1, '4,3', '食带南界'); }
		else { track('track', ec.track, 1.2, '6,4', '最大食分点轨迹'); }
		push({ id: 'eclipse:greatest', layer: 'eclipse', group: 'geo', kind: 'point', mark: 'eclipse', at: { lat: ec.greatest.lat, lon: ec.greatest.lon }, color: th.geo.eclipse, width: 0, text: `${tip} · 食甚点` });
	}

	// ---------- 行星交映:一整圈纬线;同一度上重叠的只留第一条 ----------
	const once = (list, fn)=>{ const seen = new Set(); list.forEach((p, i)=>{ const k = Math.round(p.lat); if(!seen.has(k)){ seen.add(k); fn(p, i); } }); };
	if(o.showParans && Array.isArray(data.parans)){
		once(o.paranAll ? data.parans : data.parans.filter((p)=>isLuminary(p.a) || isLuminary(p.b)), (p, i)=>push({
			id: `paran:${i}`, layer: 'paranMode', group: 'paran', kind: 'parallel', lat: p.lat, color: th.geo.paran, width: 0.8, dash: '4,8', opacity: 0.55, glyph: bodyGlyph(p.a) + bodyGlyph(p.b), text: `${bodyName(p.a)}/${bodyName(p.b)} 交映`,
		}));
	}
	if(!data.planets){ return out; }
	const planets = Object.keys(data.planets), refraction = !!(data.meta && data.meta.horizon === 'apparent');

	// ---------- 本地空间线:从出生地朝每颗星的方位走出去,各自穿过它的星下点 ----------
	if(o.showLS){
		planets.forEach((body)=>curve(`ls:${body}`, 'showLS', data.planets[body].lines && data.planets[body].lines.ls, {
			group: 'ls', body, color: th.colors[body] || '#888', width: 1.1, dash: '2,4', casing: true, glyph: bodyGlyph(body), text: `${bodyName(body)} 本地空间`,
		}));
	}

	// ---------- 每颗星 ----------
	planets.forEach((body)=>{
		const p = data.planets[body], L = p.lines || {}, color = th.colors[body] || '#888', name = bodyName(body), g = bodyGlyph(body);
		const sid = num(p.sidLon) ? ` · 恒${p.sidLon.toFixed(1)}°` : '';   // 恒星黄道读数只进说明,线本身不变
		ACG_ANGLES.forEach((angle)=>{
			if(!chosen(body, angle)){ return; }
			const glyph = g + bodyGlyph(ACG_ANGLE_CONST[angle]), shape = lineShape(angle, p.zenith, refraction);
			const rest = { body, angle, shape, color, width: ANGLE_WIDTH[angle], casing: true, glyph, text: `${name} ${ACG_ANGLE_CN[angle]}${sid}` };
			if(angle === 'mc' || angle === 'ic'){
				const lon = lonOf(L[angle]);
				meridian(`${body}:${angle}`, 'main', lon, 85, { ...rest, label: labels ? { glyph, at: { lon, lat: angle === 'mc' ? 83 : -83 } } : null });
				return;
			}
			const pts = L[angle];
			if(!pts || !pts.length){ return; }
			let anchor = pts[0];
			pts.forEach((q)=>{ if(Math.abs(q.lat) < Math.abs(anchor.lat)){ anchor = q; } });
			curve(`${body}:${angle}`, 'main', pts, { ...rest, label: labels ? { glyph, at: { lon: anchor.lon, lat: anchor.lat } } : null });
		});
		if(!any(body)){ return; }                                              // 以下衍生线只给选了主线的星画
		const thin = { body, color };
		if(o.showAspects && Array.isArray(L.aspects)){
			L.aspects.forEach((a, i)=>meridian(`aspect:${body}:${i}`, 'showAspects', a.lon, 80, { ...thin, width: 0.7, dash: '3,4', opacity: 0.6, glyph: g + (ASPECT_SYM[a.aspect] || ''), text: `${name} ${a.aspect}°相位` }));
		}
		if(o.showPoints){
			[['ep', '东点'], ['wp', '西点']].forEach(([f, cn])=>meridian(`${f}:${body}`, 'showPoints', lonOf(L[f]), 80, { ...thin, width: 0.8, dash: '1,4', opacity: 0.5, glyph: g, text: `${name} ${cn}` }));
			if(p.zenith){ push({ id: `zenith:${body}`, layer: 'showPoints', kind: 'point', mark: 'zenith', at: { lat: p.zenith.lat, lon: p.zenith.lon }, oob: !!p.oob, ...thin, width: 0, text: `${name} 星下点${p.oob ? '(超界 OOB)' : ''}` }); }
			const anti = L.antiscia;
			if(anti){ [['antiscion', '映点', '6,3'], ['contra', '反映点', '2,2,6,2']].forEach(([k, cn, dash])=>meridian(`${k}:${body}`, 'showPoints', lonOf(anti[k]), 78, { ...thin, width: 0.7, dash, opacity: 0.45, glyph: g, text: `${name} ${cn}` })); }
			[['vertex', '电轴Vertex', '5,3'], ['antivertex', '反电轴', '2,3']].forEach(([k, cn, dash])=>curve(`${k}:${body}`, 'showPoints', L[k], { ...thin, width: 0.9, dash, opacity: 0.5, glyph: g, text: `${name} ${cn}` }));
		}
		if(o.showGeodetic && L.geodetic){
			[['mc', '地理MC'], ['ic', '地理IC']].forEach(([f, cn])=>meridian(`geodetic:${body}:${f}`, 'showGeodetic', lonOf(L.geodetic[f]), 82, { ...thin, width: 1.0, dash: '8,3,2,3', opacity: 0.55, glyph: g, text: `${name} ${cn}` }));
		}
		if(o.showCuspLines && L.cusps){
			Object.keys(L.cusps).forEach((h)=>curve(`cusp:${body}:${h}`, 'showCuspLines', L.cusps[h], { ...thin, width: 0.6, dash: '2,3', opacity: 0.4, glyph: g, text: `${name} ${h}宫始` }));
		}
	});

	// ---------- 另一时刻、另一个人的四角线 ----------
	const others = (src, layer, tagOf, prefixOf, look)=>Object.keys(src).forEach((body)=>{
		if(!any(body)){ return; }
		const p = src[body], L = p.lines || {}, color = th.colors[body] || '#888', glyph = prefixOf(p) + bodyGlyph(body), tag = tagOf(p, body);
		['mc', 'ic'].forEach((f)=>meridian(`${layer}:${body}:${f}`, layer, lonOf(L[f]), 84, { body, color, width: look.line[0], opacity: look.line[1], dash: look.dash, glyph, text: tag(f), label: labels && f === 'mc' ? { glyph, at: { lon: lonOf(L[f]), lat: look.labelLat } } : null }));
		['asc', 'desc'].forEach((f)=>curve(`${layer}:${body}:${f}`, layer, L[f], { body, color, width: look.curve[0], opacity: look.curve[1], dash: look.dash, glyph, text: tag(f) }));
	});
	if(data.ccg && data.ccg.planets){
		others(data.ccg.planets, 'ccg', (p, body)=>(f)=>`${KIND_CN[p.kind] || p.kind}${bodyName(body)} ${ACG_ANGLE_CN[f]}(CCG)`, (p)=>(p.kind === 'transit' ? 't' : 'p'), { line: [1.1, 0.75], curve: [1.0, 0.65], dash: '7,4', labelLat: -83 });
	}
	if(data.second && data.second.planets){
		others(data.second.planets, 'second', (p, body)=>(f)=>`B盘${bodyName(body)} ${ACG_ANGLE_CN[f]}`, ()=>'B', { line: [1.0, 0.7], curve: [0.9, 0.6], dash: '2,5', labelLat: 78 });
	}

	// ---------- 中点、阿拉伯点、振动线 ----------
	if(o.showMidpoints && Array.isArray(data.midpoints)){
		data.midpoints.forEach((m)=>{
			if(!num(m.lon) || !any(m.a) || !any(m.b)){ return; }
			const id = `midpoint:${m.a}:${m.b}`, glyph = `${bodyGlyph(m.a)}/${bodyGlyph(m.b)}`, text = `${bodyName(m.a)}/${bodyName(m.b)} 中点`, look = { color: th.geo.paran, glyph };
			meridian(`${id}:mc`, 'showMidpoints', m.lon, 76, { ...look, width: 0.7, dash: '1,3', opacity: 0.5, text });
			meridian(`${id}:ic`, 'showMidpoints', lonOf(m.ic), 76, { ...look, width: 0.7, dash: '1,4', opacity: 0.5, text: `${text}(IC)` });
			['asc', 'desc'].forEach((f)=>curve(`${id}:${f}`, 'showMidpoints', m[f], { ...look, width: 0.6, dash: '1,3', opacity: 0.4, text: `${text} ${ACG_ANGLE_CN[f]}` }));
		});
	}
	if(o.showLots && data.lots){
		const lotLines = (key, lot, cn, curves)=>{
			if(!lot){ return; }
			['mc', 'ic'].forEach((f)=>meridian(`lot:${key}:${f}`, 'showLots', lonOf(lot[f]), 80, { color: LOT_COLOR, width: 1.0, dash: f === 'ic' ? '3,3' : '7,3', opacity: 0.6, text: `${cn}${f === 'ic' ? '(IC)' : ''}` }));
			if(curves){ ['asc', 'desc'].forEach((f)=>curve(`lot:${key}:${f}`, 'showLots', lot[f], { color: LOT_COLOR, width: 0.8, dash: '5,4', opacity: 0.5, text: `${cn} ${ACG_ANGLE_CN[f]}` })); }
		};
		lotLines('fortune', data.lots.fortune, '福点', true);
		lotLines('spirit', data.lots.spirit, '精神点', true);
		Object.keys(data.lots.classical || {}).forEach((k)=>lotLines(k, data.lots.classical[k], LOT_CN[k] || k, false));
		if(data.lots.custom){ lotLines('custom', data.lots.custom, `自定义(${data.lots.custom.formula || ''})`, true); }
	}
	if(o.showVibration){
		planets.forEach((body)=>{
			const vib = data.planets[body].lines && data.planets[body].lines.vibration;
			if(!vib || !chosen(body, 'mc')){ return; }
			['5', '7', '9'].forEach((H)=>(vib[H] || []).forEach((T, i)=>{
				meridian(`vibration:${body}:${H}:${i}:mc`, 'showVibration', lonOf(T.mc), 74, { body, color: VIBRATION_COLOR[H], width: 0.55, dash: '1,4', opacity: 0.42, text: `${bodyName(body)} H${H}振动线` });
				curve(`vibration:${body}:${H}:${i}:asc`, 'showVibration', T.asc, { body, color: VIBRATION_COLOR[H], width: 0.5, dash: '1,5', opacity: 0.32, text: `${bodyName(body)} H${H}振动·升` });
			}));
		});
	}

	// ---------- 关系盘的交叉与派状、线交叉点 ----------
	const crossText = (x, a, b, tail)=>`${a}${bodyName(x.a)}${ACG_ANGLE_CN[x.aAngle] || x.aAngle} × ${b}${bodyName(x.b)}${ACG_ANGLE_CN[x.bAngle] || x.bAngle} ${tail}`;
	if(o.showRelCross && data.second){
		(data.second.relCrossings || []).forEach((x, i)=>push({ id: `relcross:${i}`, layer: 'showRelCross', kind: 'point', mark: 'crossing', size: 2.8, at: { lat: x.lat, lon: x.lon }, color: REL_COLOR, width: 0.5, opacity: 0.8, text: crossText(x, `${x.aWho}·`, `${x.bWho}·`, '关系交叉') }));
		(data.second.relParans || []).forEach((p, i)=>push({ id: `relparan:${i}`, layer: 'showRelCross', kind: 'parallel', lat: p.lat, color: REL_COLOR, width: 0.5, dash: '2,6', opacity: 0.3, text: `关系派状 ${bodyName(p.a)}/${bodyName(p.b)} @${p.lat}°` }));
	}
	if(o.showCrossings && Array.isArray(data.crossings)){
		data.crossings.forEach((x, i)=>{ if(any(x.a) && any(x.b)){ push({ id: `cross:${i}`, layer: 'showCrossings', kind: 'point', mark: 'crossing', size: 3.2, at: { lat: x.lat, lon: x.lon }, color: CROSS_COLOR, width: 0.6, opacity: 0.85, text: crossText(x, '', '', '交叉') }); } });
	}

	// ---------- 固定星 ----------
	if(o.showStars && Array.isArray(data.stars)){
		const color = starColor(dark);
		data.stars.forEach((st)=>{
			const L = st.lines || {}, id = `star:${st.key || st.name}`;
			['mc', 'ic'].forEach((f)=>meridian(`${id}:${f}`, 'showStars', lonOf(L[f]), 82, { color, width: 0.6, dash: '1,3', opacity: 0.5, text: `${st.name} ${ACG_ANGLE_CN[f]}` }));
			['asc', 'desc'].forEach((f)=>curve(`${id}:${f}`, 'showStars', L[f], { color, width: 0.6, dash: '1,3', opacity: 0.45, text: `${st.name} ${ACG_ANGLE_CN[f]}` }));
			if(labels && num(lonOf(L.mc))){ out[out.length - 1].label = { kind: 'star', text: st.name, at: { lon: L.mc.lon, lat: 80 } }; }
		});
		if(o.showStarParans && Array.isArray(data.starParans)){
			const names = {};
			data.stars.forEach((s)=>{ names[s.key] = s.name; });
			once(data.starParans, (p, i)=>push({ id: `starparan:${i}`, layer: 'showStarParans', group: 'paran', kind: 'parallel', lat: p.lat, color: dark ? '#c9a9d6' : '#6b4e86', width: 0.6, dash: '2,6', opacity: 0.4, text: `${names[p.star] || p.star}/${bodyName(p.planet)} 交映 ${p.lat.toFixed(1)}°` }));
		}
	}
	return out;
}
