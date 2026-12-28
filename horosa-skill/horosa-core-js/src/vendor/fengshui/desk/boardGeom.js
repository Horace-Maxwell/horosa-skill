// 九宫盘的摆法(纯函数):九格各放哪一宫、外圈二十四山各在哪、图上哪一方是哪一宫。
import { SHAN_ORDER, SHAN_24, SHAN_CENTER_DEG } from '../fengshuiData.js';

// 外圈八格,从左上角起顺时针:左上 上 右上 右 右下 下 左下 左
export const RING_SLOTS = Object.freeze([[0, 0], [0, 1], [0, 2], [1, 2], [2, 2], [2, 1], [2, 0], [1, 0]]);
// 上南下北时,外圈八格依次是:巽 离 坤 兑 乾 坎 艮 震
export const RING_SOUTH_UP = Object.freeze([4, 9, 2, 7, 6, 1, 8, 3]);
export const GONG_DIR = Object.freeze({ 1: '北', 2: '西南', 3: '东', 4: '东南', 6: '西北', 7: '西', 8: '东北', 9: '南' });
export const GONG_ORDER_CW = Object.freeze([1, 8, 3, 4, 9, 2, 7, 6]);   // 自正北顺时针
export const GONG_DEG = Object.freeze({ 1: 0, 8: 45, 3: 90, 4: 135, 9: 180, 2: 225, 7: 270, 6: 315 });

const SHANS_OF = SHAN_ORDER.reduce((o, s)=>{ const g = SHAN_24[s][0]; (o[g] = o[g] || []).push(s); return o; }, {});
export const shansOfGong = (g)=>SHANS_OF[g] || [];

// orient:south = 上南下北(术数盘的老规矩) / north = 上北下南(与地图同向) / xiang = 向首在上
export function ringOf(orient, gXiang){
	const at = orient === 'north' ? 1 : (orient === 'xiang' && gXiang ? gXiang : 9);
	const from = RING_SOUTH_UP.indexOf(at);
	return RING_SOUTH_UP.map((_, i)=>RING_SOUTH_UP[(i + from - 1 + 8) % 8]);
}

// 每一格:{ gong, r, c };中宫在正中
export function cellsOf(orient, gXiang){
	const ring = ringOf(orient, gXiang);
	const out = ring.map((gong, i)=>({ gong, slot: i, r: RING_SLOTS[i][0], c: RING_SLOTS[i][1] }));
	out.push({ gong: 5, slot: -1, r: 1, c: 1 });
	return out.sort((a, b)=>(a.r * 3 + a.c) - (b.r * 3 + b.c));
}

// 外圈二十四山的位置(占整盘的 %):每宫三山贴着自己那一格;角上的宫,头一山在前一边、中间一山在角、末一山在后一边
export function shanSpots(orient, gXiang, band){
	const cell = (100 - 2 * band) / 3, half = band / 2;
	const at = (k)=>band + cell * k;
	const lo = half, hi = 100 - half;
	const edge = {   // 上 右 下 左四边:顺时针走
		1: [[at(1 + 1 / 6), lo], [at(1.5), lo], [at(1 + 5 / 6), lo]],
		3: [[hi, at(1 + 1 / 6)], [hi, at(1.5)], [hi, at(1 + 5 / 6)]],
		5: [[at(1 + 5 / 6), hi], [at(1.5), hi], [at(1 + 1 / 6), hi]],
		7: [[lo, at(1 + 5 / 6)], [lo, at(1.5)], [lo, at(1 + 1 / 6)]],
		0: [[lo, at(0.5)], [lo, lo], [at(0.5), lo]],
		2: [[at(2.5), lo], [hi, lo], [hi, at(0.5)]],
		4: [[hi, at(2.5)], [hi, hi], [at(2.5), hi]],
		6: [[at(0.5), hi], [lo, hi], [lo, at(2.5)]],
	};
	return ringOf(orient, gXiang).reduce((a, gong, slot)=>a.concat(shansOfGong(gong).map((s, i)=>({ shan: s, gong, x: edge[slot][i][0], y: edge[slot][i][1] }))), []);
}

const norm360 = (d)=>((d % 360) + 360) % 360;
export const FACE_ANGLE = Object.freeze({ top: 0, right: 90, bottom: 180, left: 270 });
// 图上正北朝哪(顺时针,上为 0):知道向首在图上朝哪一边、向首是多少度,就能推出来
export const northOf = (faceSide, xiangDeg)=>norm360((FACE_ANGLE[faceSide] === undefined ? 180 : FACE_ANGLE[faceSide]) - xiangDeg);

// 房屋框(图像坐标,可转角)切成井字九格;外八格按格心的方向认宫(按方格算,长方形的框也恰好一宫一格)
export function planGrid(rect, north){
	const cx = rect.x + rect.w / 2, cy = rect.y + rect.h / 2;
	const rot = (Number(rect.rotation) || 0) * Math.PI / 180;
	const cos = Math.cos(rot), sin = Math.sin(rot);
	const at = (u, v)=>[cx + (u * rect.w) * cos - (v * rect.h) * sin, cy + (u * rect.w) * sin + (v * rect.h) * cos];
	const turn = Math.round(norm360((Number(rect.rotation) || 0) - north) / 45);
	const cells = RING_SLOTS.map(([r, c], i)=>{
		const face = (i + 7) % 8;   // 左上角在正上方往左 45°
		const deg = norm360((face + turn) * 45);
		const gong = GONG_ORDER_CW[Math.round(deg / 45) % 8];
		return { gong, center: at((c - 1) / 3, (r - 1) / 3), poly: [at(c / 3 - 0.5, r / 3 - 0.5), at((c + 1) / 3 - 0.5, r / 3 - 0.5), at((c + 1) / 3 - 0.5, (r + 1) / 3 - 0.5), at(c / 3 - 0.5, (r + 1) / 3 - 0.5)] };
	});
	cells.push({ gong: 5, center: at(0, 0), poly: [at(-1 / 6, -1 / 6), at(1 / 6, -1 / 6), at(1 / 6, 1 / 6), at(-1 / 6, 1 / 6)] });
	return cells;
}

// 从房屋正中放出八条线分成八方扇形(各 45°),扇形裁到房屋框里
export function planFan(rect, north){
	const cx = rect.x + rect.w / 2, cy = rect.y + rect.h / 2;
	const rotDeg = Number(rect.rotation) || 0;
	const rot = rotDeg * Math.PI / 180;
	const cos = Math.cos(rot), sin = Math.sin(rot);
	const hw = rect.w / 2, hh = rect.h / 2;
	const out = (p)=>[cx + p[0] * cos - p[1] * sin, cy + p[0] * sin + p[1] * cos];
	// 框内坐标里,从正中沿某方向走到框边
	const hit = (deg)=>{
		const a = norm360(deg - rotDeg) * Math.PI / 180, dx = Math.sin(a), dy = -Math.cos(a);
		const t = Math.min(Math.abs(dx) > 1e-9 ? hw / Math.abs(dx) : Infinity, Math.abs(dy) > 1e-9 ? hh / Math.abs(dy) : Infinity);
		return [dx * t, dy * t];
	};
	const corners = [[hw, -hh], [hw, hh], [-hw, hh], [-hw, -hh]].map((p)=>({ p, deg: norm360(Math.atan2(p[0], -p[1]) * 180 / Math.PI + rotDeg) }));
	return GONG_ORDER_CW.map((gong)=>{
		const mid = norm360(GONG_DEG[gong] + north), from = norm360(mid - 22.5);
		const inside = corners.map((k)=>({ p: k.p, off: norm360(k.deg - from) })).filter((k)=>k.off > 0 && k.off < 45).sort((a, b)=>a.off - b.off);
		const m = hit(mid);
		return { gong, center: out([m[0] * 0.64, m[1] * 0.64]), poly: [[0, 0], hit(from), ...inside.map((k)=>k.p), hit(from + 45)].map(out) };
	});
}
export const shanDeg = (s)=>SHAN_CENTER_DEG[s];

// 图上一点在房屋的哪一方(从房屋正中看,八方各四十五度;落在正中 = 0)
export function gongAt(rect, north, pt){
	const cx = rect.x + rect.w / 2, cy = rect.y + rect.h / 2;
	const dx = pt.x - cx, dy = pt.y - cy;
	if(Math.hypot(dx, dy) < Math.min(rect.w, rect.h) * 0.01){ return 0; }
	const deg = norm360(Math.atan2(dx, -dy) * 180 / Math.PI - north);
	return GONG_ORDER_CW[Math.round(deg / 45) % 8];
}

// 叠图时每一方的字牌挂在外墙的哪一点、往哪边让开(图像坐标 + 单位方向);split = grid(井字)/ fan(扇形)
export function tagAnchors(rect, north, split){
	const cx = rect.x + rect.w / 2, cy = rect.y + rect.h / 2;
	const rotDeg = Number(rect.rotation) || 0, a = rotDeg * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a);
	const out = (x, y)=>[cx + x * cos - y * sin, cy + x * sin + y * cos];
	const turn = (x, y)=>[x * cos - y * sin, x * sin + y * cos];
	const hw = rect.w / 2, hh = rect.h / 2;
	if(split === 'fan'){
		return GONG_ORDER_CW.map((gong)=>{
			const d = norm360(GONG_DEG[gong] + north - rotDeg) * Math.PI / 180, dx = Math.sin(d), dy = -Math.cos(d);
			const tx = Math.abs(dx) > 1e-9 ? hw / Math.abs(dx) : Infinity, ty = Math.abs(dy) > 1e-9 ? hh / Math.abs(dy) : Infinity;
			const t = Math.min(tx, ty);
			const n = tx < ty ? [Math.sign(dx), 0] : [0, Math.sign(dy)];
			return { gong, at: out(dx * t, dy * t), dir: turn(n[0], n[1]) };
		});
	}
	const spin = Math.round(norm360(rotDeg - north) / 45);
	return RING_SLOTS.map(([r, c], i)=>{
		const deg = norm360(((i + 7) % 8 + spin) * 45), gong = GONG_ORDER_CW[Math.round(deg / 45) % 8];
		const n = r === 1 ? [c - 1, 0] : [0, r - 1];   // 四角的字牌挂在上下两边,左右两边只各挂一块
		return { gong, at: out((c - 1) * (n[0] ? hw : rect.w / 3), (r - 1) * (n[1] ? hh : rect.h / 3)), dir: turn(n[0], n[1]) };
	});
}
