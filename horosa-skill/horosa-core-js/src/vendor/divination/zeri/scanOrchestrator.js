// 扫描编排器:把 [起,止] 按自然月切段顺序请求后端,段界区间无缝拼接。
// 顺序而非并发:后端逐段本就要满算,并发只会挤占本地 CPU;顺序还天然给出进度与可取消点。
import { fetchElectionScan } from '../../../shared/electionScanFetch.js';
import { splitByMonth, stitchIntervals, markWindow } from './intervalOps.js';
import { wallTextToMs, msToWallText, nonexistentWallDateMessage } from './hourlyScanEngine.js';
import { civilJdnOfDateStr, civilDateStrOfJdn } from '../../bazi/dateStrSafe.js';

const dashDate = (d)=>`${d}`.replace(/\//g, '-');
// 一段扫完「已扫到哪」:段终点是下一段的起点(自然月边界 = 下月 1 日 00:00,开区间),算到前一天;末段按终点日期时刻
function scannedThrough(seg){
	const t = `${seg.endTime || ''}`;
	if(/^00:00(:00)?$/.test(t)){
		const jdn = civilJdnOfDateStr(seg.endDate);
		return Number.isFinite(jdn) ? civilDateStrOfJdn(jdn - 1) : dashDate(seg.endDate);
	}
	return `${dashDate(seg.endDate)} ${t.slice(0, 5)}`.trim();
}

export const MAX_TOTAL_HITS = 1000;
export const MAX_SPAN_DAYS_TOTAL = 1830; // 前端总范围 ≤5 年(后端每段另有 93 天硬限)

// 起止先后连时刻一起比(此前只比日期:同一天 18:00 → 06:00 放行,后端回英文工程串)。文案与本地引擎同一句
export const RANGE_INVALID_MSG = '时间范围无效：结束须晚于起始';
function rangeEndAfterStart(b){
	const ms = (d, t)=>wallTextToMs(`${dashDate(d)} ${`${t || '00:00'}`.slice(0, 5)}`);
	const a = ms(b.startDate, b.startTime);
	const z = ms(b.endDate, b.endTime || '23:59');
	return !(Number.isFinite(a) && Number.isFinite(z)) || z > a;
}

// 「到 23:59:59」= 到这一天完:换成下一秒(半开区间的终点),最后一秒不丢、段界也接得上
export function exclusiveEnd(b){
	const time = `${b.endTime || '23:59:59'}`;
	const ms = time === '23:59:59' ? wallTextToMs(`${dashDate(b.endDate)} ${time}`) : NaN;
	if(!Number.isFinite(ms)){ return b; }
	const [d, t] = msToWallText(ms + 1000).split(' ');
	return { ...b, endDate: /\//.test(`${b.endDate}`) ? d.replace(/-(?=\d{2}(?:-|$))/g, '/') : d, endTime: t };
}
const windowText = (d, t)=>`${dashDate(d)} ${t || '00:00:00'}`;

function spanDays(startDate, endDate){
	const p = (d)=>wallTextToMs(String(d).replace(/\//g, '-'));   // 墙钟单一来源(0-99 年不走 Date.UTC)
	return (p(endDate) - p(startDate)) / 86400000;
}

/**
 * runScan({ base, tree, onProgress, signal })
 *  base = { startDate,startTime,endDate,endTime,zone,gpsLat,gpsLon,lat,lon,hsys,zodiacal,ad,precision,口径覆盖... }
 *  tree = compileTree 产物(后端条件树)
 * 返回 { intervals, truncated, stats:{segments, evalPoints} };取消抛 AbortError。
 */
export async function runScan({ base: given, tree, onProgress, signal }){
	const missing = nonexistentWallDateMessage(given.startDate, given.endDate);
	if(missing){
		throw new Error(missing);
	}
	const total = spanDays(given.startDate, given.endDate);
	const base = exclusiveEnd(given);
	if(!(total >= 0) || !rangeEndAfterStart(given)){
		throw new Error(RANGE_INVALID_MSG);
	}
	if(total > MAX_SPAN_DAYS_TOTAL){
		throw new Error(`时间段过长(${Math.round(total)} 天)：最长支持 ${MAX_SPAN_DAYS_TOTAL} 天(约 5 年)，请缩小范围`);
	}
	const segs = splitByMonth(base.startDate, base.startTime, base.endDate, base.endTime);
	const from = windowText(base.startDate, base.startTime);
	const to = windowText(base.endDate, base.endTime);
	const lists = [];
	let truncated = false;
	let evalPoints = 0;
	let hits = 0;
	for(let i = 0; i < segs.length; i++){
		if(signal && signal.aborted){
			const err = new Error('scan aborted');
			err.name = 'AbortError';
			throw err;
		}
		// _v=响应协议版本盐:区间行结构或口径变更时 bump,使旧版响应缓存键失配自然失效(3 = 起止精确到秒)。
		const body = { ...base, ...segs[i], conditions: tree, precision: 'second', _v: 3 };
		delete body.onProgress;
		const rsp = await fetchElectionScan(body, { signal });
		lists.push(rsp.intervals || []);
		hits += (rsp.intervals || []).length;
		evalPoints += (rsp.stats && rsp.stats.evalPoints) || 0;
		if(rsp.truncated){ truncated = true; }
		if(typeof onProgress === 'function'){
			// 流式:每段完成即回传已拼接的部分区间(真机实抓:重叶多段扫描时结果区恒空白,
			// 用户等不到全段完成就判定「搜不出来」——命中必须边扫边上屏)。
			onProgress({ done: i + 1, total: segs.length, hits, partial: markWindow(stitchIntervals(lists), from, to), at: scannedThrough(segs[i]) });
		}
		if(hits >= MAX_TOTAL_HITS){
			truncated = true;
			break;
		}
	}
	return {
		intervals: markWindow(stitchIntervals(lists), from, to),
		truncated,
		stats: { segments: segs.length, evalPoints },
	};
}

// ── 远端家通用分段编排(七政/印度;用户实报 395 天被 93 天单请求上限拒)──
// 与上面天星 runScan 同思想:前端按自然月切段顺序请求、拼接、流式进度、可取消;
// py 端 93 天硬限保留为单段防呆(段=自然月 ≤31 天,永不触)。总上限与本地家同 5 年。
// 起止精确到秒,段界收在月首 00:00:00,两侧同一秒 → 接着的合并。
const wallSecondMs = (t)=>wallTextToMs(`${t}`);   // 墙钟单一来源(0-99 年不走 Date.UTC)
function stitchTextIntervals(lists){
	const all = [];
	(lists || []).forEach((list)=>{ (list || []).forEach((iv)=>{ all.push(iv); }); });
	all.sort((a, b)=>wallSecondMs(a.start) - wallSecondMs(b.start));
	const out = [];
	all.forEach((iv)=>{
		const last = out[out.length - 1];
		if(last && Number.isFinite(wallSecondMs(iv.start)) && wallSecondMs(iv.start) <= wallSecondMs(last.end)){
			if(wallSecondMs(iv.end) > wallSecondMs(last.end)){
				last.end = iv.end;	// pick 保留首段(区间任一点等判,首段 pick 恒在合并区间内)
				last.pickEnd = iv.pickEnd;
			}
		}else{
			out.push({ ...iv });
		}
	});
	return out;
}

export async function runSegmentedRemoteScan({ payload: given, fetchFn, onProgress, signal, maxTotalHits = MAX_TOTAL_HITS, maxSpanDaysTotal = MAX_SPAN_DAYS_TOTAL }){
	const missing = nonexistentWallDateMessage(given.startDate, given.endDate);
	if(missing){
		throw new Error(missing);
	}
	const total = spanDays(given.startDate, given.endDate);
	const payload = exclusiveEnd(given);
	if(!(total >= 0) || !rangeEndAfterStart(given)){
		throw new Error(RANGE_INVALID_MSG);
	}
	if(total > maxSpanDaysTotal){
		throw new Error(`时间段过长(${Math.round(total)} 天)：最长支持 ${maxSpanDaysTotal} 天(约 5 年)，请缩小范围`);
	}
	const segs = splitByMonth(payload.startDate, payload.startTime, payload.endDate, payload.endTime);
	const from = windowText(payload.startDate, payload.startTime);
	const to = windowText(payload.endDate, payload.endTime);
	const lists = [];
	let truncated = false;
	let evalPoints = 0;
	let hits = 0;
	let lastStats = null;
	for(let i = 0; i < segs.length; i++){
		if(signal && signal.aborted){
			const err = new Error('scan aborted');
			err.name = 'AbortError';
			throw err;
		}
		const body = {
			...payload,
			startDate: dashDate(segs[i].startDate),
			startTime: segs[i].startTime,
			endDate: dashDate(segs[i].endDate),
			endTime: segs[i].endTime,
			precision: 'second',
			_v: 3,   // 响应协议版本盐(3 = 起止精确到秒)
		};
		const rsp = await fetchFn(body, { signal });
		lists.push(rsp.intervals || []);
		hits += (rsp.intervals || []).length;
		evalPoints += (rsp.stats && rsp.stats.evalPoints) || 0;
		lastStats = rsp.stats || lastStats;
		if(rsp.truncated){ truncated = true; }
		if(typeof onProgress === 'function'){
			onProgress({ done: i + 1, total: segs.length, hits, partial: markWindow(stitchTextIntervals(lists), from, to), at: scannedThrough(segs[i]) });
		}
		if(hits >= maxTotalHits){
			truncated = true;
			break;
		}
	}
	const intervals = markWindow(stitchTextIntervals(lists), from, to);
	if(intervals.length > maxTotalHits){
		intervals.length = maxTotalHits;
		truncated = true;
	}
	return {
		intervals,
		truncated,
		stats: { ...(lastStats || {}), segments: lists.length, evalPoints },
	};
}

// 远端家(七政 / 印度)的区间串 → 结果行(流式部分结果与完成时同一套):
// 时长按扫描 zone 的墙钟串差分(本机处夏令时时区且区间跨换令时刻,new Date 字符串解析会偏 ±60 分)
export function remoteIntervalRows(intervals){
	return (intervals || []).map((iv)=>{
		const sMs = wallSecondMs(iv.start);
		const eMs = wallSecondMs(iv.end);
		const ok = Number.isFinite(sMs) && Number.isFinite(eMs);
		const sec = ok ? Math.max(1, Math.round((eMs - sMs) / 1000)) : 60;
		return {
			start: iv.start,
			end: iv.end,
			pick: iv.pick || iv.start,
			pickEnd: iv.pickEnd || (ok ? msToWallText(Math.max(sMs, eMs - 1000)) : iv.pick),
			startMs: 0,
			endMs: 0,
			durationSec: sec,
			durationMin: Math.max(1, Math.round(sec / 60)),
			...(iv.openStart ? { openStart: true } : null),
			...(iv.openEnd ? { openEnd: true } : null),
		};
	});
}
