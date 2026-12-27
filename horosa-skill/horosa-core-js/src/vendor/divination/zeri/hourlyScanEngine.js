// 逐小时扫描通用外壳 —— 抽自 qimenScanEngine(奇门先例,42731 点 parity
// +qimenZeriStress 46 例背书),供 八字/紫微/太乙/六壬/三式合一(以及奇门自身回改为第一实例)复用。
//
// 技法无关面(全在本文件):墙钟↔UTC 换算(民用历轴,civilCalendar 单源)/ 一步最多一小时地往前走、
// 变盘的那一秒先按昨天同一个分界预计、再上下验证(见 scan 里 nextTarget 一段)/「递归转变分解」到秒 /
// plateKey 行折叠 / 按时间让出主线程 / AbortSignal / maxHits·maxSpan 防呆 / 进度契约 {done,total,hits,partial}。
// 行的起止精确到秒:start = 这张盘成立的头一秒,end = 不再成立的头一秒;pick = start、pickEnd = end 前一秒
// (正好在交节那一刻起头 / 收尾的,往里让 10 秒:节气时刻本地历表与后端星历差 1~3 秒)。
// 技法注入面(makeHourlyScanEngine 五参+可选掩码):
//   makeScanCtx({cfg,geoParams,options,w0,w1,tree}) → 一次性昂贵准备(节气种子/三家 ctx…;tree 只在扫描时给,逐刻解释不给)
//   computePanAt(scanCtx, geoParams, options, dateStr, timeStr) → pan|null
//   plateKeyOf(pan, mask?) → string   🔴 必须覆盖全部条件可见判定面,且**排除时间戳类回显字段**
//     (太乙 applyNongliDisplay 的 clockTime/realSunTime 类字段入 key = 逐分钟成行爆炸)
//   keyMaskOf({tree, options}) → mask|null(可选)——依赖感知 key 掩码协议:
//     pass 边界永远由不带掩码的整键逐秒求出;plateKey 只决定「都 pass 的相邻段是否
//     分行」。掩码=按条件树实际依赖收窄 key(六壬首实装:树不涉贵人 → key 略 diurnal 位 →
//     日出日落不再假劈行;涉 → 保留 → 按昼夜盘分行=语义正确)。null/不提供=全位(现状)。
//     🔴 合同:类的 keyDeps 声明、plateKeyOf 掩码分支、keyMaskOf 收集 三处必须同步;
//     未知叶类型(已删类兜底)一律回退全位。判别网:类级判别测试+deps 完备闸(六壬先例)。
//   evaluateTree(tree, pan, explain) → {pass}|判读树(内部自建各技法惰性 evalCtx)
//   rowExtras(pan, keyMask?) → 行附加列对象(奇门 {juText}、六壬 {keTi}…;并入结果行顶层,勿用保留键)
//     徽章面 ⊆ 掩码后 key 面:徽章只可展示「行内恒定」的值——掩码掉的面
//     (三式未涉家/八字未涉柱)在合并行内会变化,钉行首值=显示误导,必须随 keyMask 过滤。
//     奇门/太乙达标论证:时家盘时辰内全要素恒定=行内零变(徽章任取);跨时辰=全盘真变
//     不合并,无「行内变值」窗;黄历日粒度同理;py 三家按条件区间求交无盘 key 概念。
//
// 🔴 递归转变分解的安全前提(奇门论证的迁移条件,新技法接入前必须逐一自证):
//   该技法的全部翻盘输入在 1 小时窗内单调前进、绝不回退(四柱/农历日月/时辰/积年皆单调)。
//   唯一物理盲区 = 两端状态相同的中间毛刺(A→B→A):高纬一昼或一夜可以短于一步,
//   故 |lat|≥60° 时日正中、夜正中两刻必看(昼夜各在那时最深,再短也跨不过去)。
// 🔴 不做「按四柱/时辰 memo 求值」:同四柱不保证同盘(至界分钟级翻局实抓),每样本直算。
// 🔴 通书等日粒度技法不要硬套本壳(分钟 pick 语义不适用),用独立日粒度小引擎。

import { civilWallMs, civilPartsFromWallMs, civilYmdExists } from '../../utils/civilCalendar.js';
import { zoneOffsetMinutesOf } from '../../utils/zoneOffset.js';
import { equationOfTime, nextSunTransit, parseGeoDegrees, secondsFromSolarTerm } from '../../bazi/baziLunarLocal/timeFrame.js';

const MINUTE_MS = 60e3;
const SECOND_MS = 1e3;
const DAY_MS = 86400e3;
const TERM_INSET_MS = 10 * SECOND_MS;

function pad2(n){
	return n < 10 ? `0${n}` : `${n}`;
}
// zone 兼容 fields.zone 的历史形态:数值小时(8/8.5/-3)与字符串('+08:00' / '8' / '5.5')。
// 解析走单源 utils/zoneOffset(与大运段界、民用历出生时刻同一口径);这里只补择日的缺省:认不出 → 东八区 480。
export function zoneOffsetMinutes(zone){
	const z = typeof zone === 'number' ? zone : `${zone === undefined || zone === null ? '' : zone}`.trim();
	const m = zoneOffsetMinutesOf(z);
	return m === null ? 480 : m;
}
// ── 墙钟时间串单一来源(择日全族:本地逐小时引擎 / 黄历日引擎 / 远端分段编排 / 七政印度宿主 / 快照时长)──
// ① 年份一律补足 4 位(公元 1–999 年此前拼成「500-07-19」一类,与项目日期串口径不一;带符号年原样保号)
// ② 墙钟 ⇄ 毫秒一律经 civilCalendar 民用历轴(1582 以前儒略历;0–99 年不当 19xx)
export function formatWallDate(y, mo, dd){
	const yy = Number(y);
	const ys = (yy < 0 ? '-' : '') + String(Math.abs(yy)).padStart(4, '0');
	return `${ys}-${pad2(Number(mo))}-${pad2(Number(dd))}`;
}
const WALL_TEXT_RE = /^(-?\d+)-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?/;
// 'YYYY-MM-DD[ HH:mm[:ss]]'(年可带符号、可不足 4 位)按 UTC 当墙钟 → 毫秒;解析不了 / 这一天不存在 → NaN。
// 不存在的日期(改历缺口 1582-10-05..14、2 月 30 日、公元 0 年)按公式代入会落到别的日子(缺口日 +10 天、
// 2-30 → 3-02),所以一律 NaN,不静默挪日。
export function wallTextToMs(text){
	const m = WALL_TEXT_RE.exec(`${text === undefined || text === null ? '' : text}`.trim());
	if(!m || !civilYmdExists(Number(m[1]), Number(m[2]), Number(m[3]))){
		return NaN;
	}
	return wallYmdToMs(Number(m[1]), Number(m[2]), Number(m[3]), Number(m[4] || 0), Number(m[5] || 0), Number(m[6] || 0));
}
// 择日起止日期的存在性(全族入口单一判据:本地逐时 / 黄历日粒度 / 远端分段 / AI 工具):
// 返回第一个不存在的日期的说明文案,全都存在 → ''。日期串可用 '/' 或 '-' 分隔,可带时刻尾巴。
export function nonexistentWallDateMessage(...dateTexts){
	for(let i = 0; i < dateTexts.length; i++){
		const raw = `${dateTexts[i] === undefined || dateTexts[i] === null ? '' : dateTexts[i]}`.trim().replace(/\//g, '-');
		const m = WALL_TEXT_RE.exec(raw);
		if(m && !civilYmdExists(Number(m[1]), Number(m[2]), Number(m[3]))){
			const y = Number(m[1]);
			const mo = Number(m[2]);
			const d = Number(m[3]);
			const why = y === 0 ? '历史纪年没有公元 0 年' : ((y === 1582 && mo === 10 && d >= 5 && d <= 14) ? '1582-10-05 至 10-14 为改历缺口' : '当月没有这一天');
			return `日期不存在：${formatWallDate(y, mo, d)}(${why})`;
		}
	}
	return '';
}
// 年月日(时分秒)→ 墙钟毫秒(数值入参,热路径用)。民用历轴(civilCalendar 单源):1582-10-15 以前按儒略历
// (世纪年 2 月 29 日是真日子,1582-10-04 的次日是 10-15),年份按历史纪年、0–99 年不当 19xx;
// 1582-10-15 以后与 Date.UTC 逐位相同。逐时辰 / 逐日步进都在这条轴上走,改历缺口里的 10 天不会被当成真日期扫。
export function wallYmdToMs(y, mo, dd, hh, mi, ss){
	return civilWallMs(y, mo, dd, hh || 0, mi || 0, ss || 0);
}
// 墙钟毫秒 → 'YYYY-MM-DD HH:mm:ss'
export function msToWallText(ms){
	const p = civilPartsFromWallMs(ms);
	if(!p){ return ''; }
	return `${formatWallDate(p.year, p.month, p.day)} ${pad2(p.hour)}:${pad2(p.minute)}:${pad2(p.second || 0)}`;
}
// 搜索范围的结束时刻:「23:59」就是到这一天完(23:59:59,扫描时换成下一秒 = 次日 0 点,最后一分钟不丢);别的钟点到那一刻为止
export function scanEndTime(time){
	const t = `${time || '23:59'}`;
	return t === '23:59' ? '23:59:59' : (/^\d{1,2}:\d{2}$/.test(t) ? `${t}:00` : t);
}
export function wallToMs(dateStr, timeStr, offsetMin){
	const t = wallTextToMs(`${dateStr || ''} ${timeStr || '00:00'}`);
	return Number.isFinite(t) ? t - offsetMin * MINUTE_MS : NaN;
}
export function msToWall(ms, offsetMin){
	const p = civilPartsFromWallMs(ms + offsetMin * MINUTE_MS) || { year: NaN, month: NaN, day: NaN, hour: NaN, minute: NaN, second: NaN };
	return {
		y: p.year, mo: p.month, dd: p.day,
		hh: p.hour, mm: p.minute, ss: p.second,
	};
}
export function wallDateStr(w){
	return formatWallDate(w.y, w.mo, w.dd);
}
export function wallTimeStr(w){
	return `${pad2(w.hh)}:${pad2(w.mm)}:${pad2(w.ss || 0)}`;
}
export function wallText(w){
	return `${wallDateStr(w)} ${wallTimeStr(w)}`;
}

// 让出主线程:有消息通道就用它(定时器嵌套几层以后每次至少拖 4 毫秒)
const yieldChannel = typeof MessageChannel === 'function' && typeof window !== 'undefined' ? new MessageChannel() : null;
const yieldQueue = [];
if(yieldChannel){ yieldChannel.port1.onmessage = ()=>{ const go = yieldQueue.shift(); if(go){ go(); } }; }
const giveWay = ()=>new Promise((resolve)=>{
	if(!yieldChannel){ setTimeout(resolve, 0); return; }
	yieldQueue.push(resolve);
	yieldChannel.port2.postMessage(0);
});
// 这一刻(或它换算成真太阳时的那一刻)是不是正在交节:起头 / 收尾压在交节上的行,起盘时刻往里让
function onSolarTerm(ms, geoParams){
	if(secondsFromSolarTerm(ms) < 8){ return true; }
	const g = geoParams || {};
	let lon = parseGeoDegrees(g.lon, 180);
	if(!Number.isFinite(lon)){ lon = parseGeoDegrees(g.gpsLon, 180); }
	if(!Number.isFinite(lon)){ return false; }
	const shift = lon * 240e3 - zoneOffsetMinutes(g.zone) * MINUTE_MS;
	return secondsFromSolarTerm(ms + shift) < 8 || secondsFromSolarTerm(ms + shift + equationOfTime(ms) * MINUTE_MS) < 8;
}

function abortErrorOf(name){
	const err = new Error(`${name || 'zeri'} scan aborted`);
	err.name = 'AbortError';
	return err;
}
function rangeError(code, detail){
	const err = new Error(detail || code);
	err.code = code;
	return err;
}

export function makeHourlyScanEngine({
	name,
	makeScanCtx,
	computePanAt,
	plateKeyOf,
	stateKeyOf,	// 一刻的完整状态(缺省 = 不带掩码的 plateKey);盘面隔一阵会重样的技法(刻家奇门)必须带上时辰与第几刻
	keyMaskOf,
	evaluateTree,
	rowExtras,
	maxHits = 1000,
	maxSpanDays = 1830,
	stepMs = 3600e3,
	chunkMs = 24,	// 连着算这么久就让一次主线程(一帧半)
}){
	if(typeof computePanAt !== 'function' || typeof plateKeyOf !== 'function' || typeof evaluateTree !== 'function'){
		throw new Error('makeHourlyScanEngine: computePanAt/plateKeyOf/evaluateTree 必填');
	}
	const extrasOf = typeof rowExtras === 'function' ? rowExtras : ()=>null;
	const stateOf = typeof stateKeyOf === 'function' ? stateKeyOf : (pan)=>plateKeyOf(pan, null);

	// 主入口。cfg: { startDate,startTime,endDate,endTime };geoParams: { zone,lon,lat,gpsLon,gpsLat,ad,gender };
	// options: 技法盘面全参数;tree: 各技法 compile 产物;onProgress({done,total,hits,partial,at});
	// signal: AbortSignal;limits.maxHits 仅供测试注入,生产恒默认。
	async function scan({ cfg, geoParams, options, tree, onProgress, signal, limits }){
		const missing = nonexistentWallDateMessage(cfg && cfg.startDate, cfg && cfg.endDate);
		if(missing){
			throw rangeError('invalid_date', missing);
		}
		const offsetMin = zoneOffsetMinutes(geoParams && geoParams.zone);
		const t0 = wallToMs(cfg && cfg.startDate, (cfg && cfg.startTime) || '00:00', offsetMin);
		const endText = scanEndTime(cfg && cfg.endTime);
		const endAt = wallToMs(cfg && cfg.endDate, endText, offsetMin);
		if(!Number.isFinite(t0) || !Number.isFinite(endAt) || !(endAt > t0)){
			throw rangeError('invalid_range', '时间范围无效：结束须晚于起始');
		}
		const t1 = endAt + (endText === '23:59:59' ? SECOND_MS : 0);
		const spanDays = (t1 - t0) / 86400e3;
		if(spanDays > maxSpanDays){
			throw rangeError('span_too_large', `跨度 ${Math.ceil(spanDays)} 天超上限 ${maxSpanDays} 天`);
		}
		const w0 = msToWall(t0, offsetMin);
		const w1 = msToWall(t1, offsetMin);
		const scanCtx = typeof makeScanCtx === 'function' ? makeScanCtx({ cfg, geoParams, options, w0, w1, tree }) : null;
		// 依赖感知掩码:整棵树算一次(树/参数扫描期不变);异常=null 回退全位(保守)。
		let keyMask = null;
		if(typeof keyMaskOf === 'function'){
			try{ keyMask = keyMaskOf({ tree, options }) || null; }catch(e){ keyMask = null; }
		}
		const effMaxHits = (limits && Number(limits.maxHits) > 0) ? Number(limits.maxHits) : maxHits;
		// 采样点:t0 起逐 step,尾段不足一步时恒补 t1 终点样本(把最后一段也钉到分钟语义)。
		const alignedCount = Math.floor((t1 - t0) / stepMs) + 1;
		const lastAligned = t0 + (alignedCount - 1) * stepMs;
		const total = alignedCount + (lastAligned < t1 ? 1 : 0);
		let evalCount = 0;

		// 一刻的状态:key 是完整状态(时辰一变它就变,不会出现「变过去又变回来」),行怎么合并看带掩码的 plateKey;
		// 判定每一刻都算、也参与比较 —— 万一哪条条件看的东西没写进整键,边界照样切得出来。
		const recAt = (ms)=>{
			const w = msToWall(ms, offsetMin);
			const pan = computePanAt(scanCtx, geoParams, options, wallDateStr(w), wallTimeStr(w));
			evalCount++;
			if(!pan){
				return { pass: false, key: '', plateKey: '', extras: null };
			}
			const verdict = evaluateTree(tree, pan, false);
			const pass = !!(verdict && verdict.pass);
			const key = stateOf(pan);
			return { pass, key, plateKey: pass ? plateKeyOf(pan, keyMask) : key, extras: pass ? extrasOf(pan, keyMask) : null };
		};
		const sameRec = (a, b)=>a.pass === b.pass && a.key === b.key;
		// 把状态不同的相邻样本 (tA,tB] 递归切成逐秒恒定的段边界(升序 push 进 out):
		// 中点与两端都不同 = 第三盘在场(至界翻局+时辰边界同小时),两半各自递归。
		const resolveTransition = (tA, recA, tB, recB, out)=>{
			if(sameRec(recA, recB)){
				return;
			}
			const mid = tA + Math.floor((tB - tA) / 2 / SECOND_MS) * SECOND_MS;
			if(tB - tA <= SECOND_MS || mid <= tA || mid >= tB){
				out.push({ ms: tB, rec: recB });
				return;
			}
			const recM = recAt(mid);
			resolveTransition(tA, recA, mid, recM, out);
			resolveTransition(mid, recM, tB, recB, out);
		};

		const rows = [];
		let truncated = false;
		let cur = null;
		const makeRow = (startMs, endMsRaw, extras)=>{
			const endMs = Math.min(endMsRaw, t1);
			const sw = msToWall(startMs, offsetMin);
			const ew = msToWall(endMs, offsetMin);
			const insetA = onSolarTerm(startMs, geoParams) ? TERM_INSET_MS : 0;
			const insetB = onSolarTerm(endMs, geoParams) ? TERM_INSET_MS : SECOND_MS;
			const pickMs = Math.min(startMs + insetA, Math.max(startMs, endMs - SECOND_MS));
			const pickW = msToWall(pickMs, offsetMin);
			const pw = msToWall(Math.max(endMs - insetB, pickMs), offsetMin);	// 下限=pickMs:很短的行不倒挂
			return {
				start: wallText(sw),
				end: wallText(ew),
				pick: `${wallDateStr(pickW)} ${wallTimeStr(pickW)}`,
				pickEnd: `${wallDateStr(pw)} ${wallTimeStr(pw)}`,
				startMs,
				endMs,
				...(startMs === t0 ? { openStart: true } : null),
				...(endMs === t1 ? { openEnd: true } : null),
				durationMin: Math.round((endMs - startMs) / MINUTE_MS),
				durationSec: Math.round((endMs - startMs) / SECOND_MS),
				...(extras && typeof extras === 'object' ? extras : null),
			};
		};
		const closeAt = (ms)=>{
			if(!cur){
				return;
			}
			if(ms > cur.startMs){
				rows.push(makeRow(cur.startMs, ms, cur.extras));
			}
			cur = null;
		};
		// 流式喂入逐秒的状态段:同盘连续命中并行,变盘/失配即在那一秒切行。
		const feed = (ms, rec)=>{
			if(rec.pass){
				if(!cur || cur.plateKey !== rec.plateKey){
					closeAt(ms);
					cur = { startMs: ms, plateKey: rec.plateKey, extras: rec.extras };
				}
			}else{
				closeAt(ms);
			}
		};

		let done = 0;
		const report = ()=>{
			if(typeof onProgress === 'function'){
				try{
					// at:已扫到的那一刻(扫描地点的墙钟;进度条写「已扫至 某日」)
					onProgress({ done, total, hits: rows.length, partial: rows.slice(), at: wallText(msToWall(prevMs, offsetMin)) });
				}catch(e){
					// 进度回调异常不阻断扫描
				}
			}
		};
		let prevMs = t0;
		let prevRec = recAt(t0);
		feed(t0, prevRec);
		// 变盘多半天天准点(时辰、日界;日出日落一天只挪一两分钟):记住前两天的分界,今天的照「昨天那一条 + 它前一天挪了多少」
		// 估出是哪一秒,先看估计的前一秒(应当还没变)与那一秒(应当已变)——对了只排两张盘,不对就从估计处往两边倍增着找。
		// 估计只决定先看哪里;有没有变、哪一秒变,一律以排出来的盘为准。
		const marks = [];
		let markAt = 0;
		// 一个时辰里整键只会往前变;只有高纬昼夜之交可能「入夜又天亮」,那里不跨过一小时
		const lat = Number(geoParams && geoParams.gpsLat);
		const lon = Number(geoParams && geoParams.gpsLon);
		const highLat = Number.isFinite(lat) && Math.abs(lat) >= 60 && Number.isFinite(lon);
		const maxJump = Number.isFinite(lat) && !highLat ? 2 * stepMs + 5 * MINUTE_MS : stepMs;
		let transit = highLat ? nextSunTransit(t0, lon) : Infinity;
		const expectNext = (after)=>{
			while(markAt < marks.length && marks[markAt].ms + DAY_MS + marks[markAt].drift <= after){ markAt++; }
			return markAt < marks.length ? marks[markAt].ms + DAY_MS + marks[markAt].drift : NaN;
		};
		const remember = (ms)=>{
			// 与昨天同一条分界差多少(差五分钟以上就是另一件事,不当作漂移)
			let drift = 0;
			let best = 5 * MINUTE_MS;
			for(let k = marks.length - 1; k >= 0 && marks[k].ms >= ms - DAY_MS - best; k--){
				const gap = ms - DAY_MS - marks[k].ms;
				if(Math.abs(gap) < best){ best = Math.abs(gap); drift = gap; }
			}
			marks.push({ ms, drift });
			if(marks.length > 400){ marks.splice(0, 200); markAt = Math.max(0, markAt - 200); }
		};
		const accept = (hi, hiRec)=>{
			const boundaries = [];
			resolveTransition(prevMs, prevRec, hi, hiRec, boundaries);
			for(let b = 0; b < boundaries.length; b++){
				feed(boundaries[b].ms, boundaries[b].rec);
				remember(boundaries[b].ms);
			}
			prevMs = hi;
			prevRec = hiRec;
		};
		const clock = typeof performance !== 'undefined' && performance.now ? ()=>performance.now() : ()=>Date.now();
		let sliceStart = clock();
		let sliceAt = 0;
		while(prevMs < t1){
			if(signal && signal.aborted){
				throw abortErrorOf(name);
			}
			if(highLat && transit <= prevMs){ transit = nextSunTransit(prevMs, lon); }
			const mustSee = highLat ? Math.floor(transit / SECOND_MS) * SECOND_MS : Infinity;
			const stop = mustSee > prevMs ? Math.min(t1, mustSee) : t1;
			const limit = Math.min(prevMs + stepMs, stop);
			const guess = expectNext(prevMs);
			if(guess > prevMs + SECOND_MS && guess <= Math.min(prevMs + maxJump, stop)){
				// 估计的前一秒
				let lo = guess - SECOND_MS;
				let rec = recAt(lo);
				if(sameRec(prevRec, rec)){
					prevMs = lo;
					// 那一秒起往后倍增着看,最多看出去一分多钟
					for(let d = SECOND_MS; d <= 64 * SECOND_MS && prevMs < t1; d *= 2){
						const hi = Math.min(prevMs + d, t1);
						rec = recAt(hi);
						if(!sameRec(prevRec, rec)){ accept(hi, rec); break; }
						prevMs = hi;
					}
				}else{
					// 已经变了:往回倍增,找到还没变的那一秒,夹出一小段再切
					let hi = lo;
					let hiRec = rec;
					const later = [];
					for(let d = SECOND_MS; ; d *= 2){
						lo = Math.max(prevMs, hi - d);
						rec = lo === prevMs ? prevRec : recAt(lo);
						if(sameRec(prevRec, rec)){ prevMs = lo; break; }
						later.push([hi, hiRec]);
						hi = lo;
						hiRec = rec;
					}
					accept(hi, hiRec);
					while(later.length){ const [ms, r0] = later.pop(); accept(ms, r0); }
				}
			}else{
				const rec = recAt(limit);
				if(sameRec(prevRec, rec)){ prevMs = limit; prevRec = rec; }else{ accept(limit, rec); }
			}
			if(rows.length >= effMaxHits){
				truncated = true;
				cur = null;
				break;
			}
			done = Math.min(total, Math.floor((prevMs - t0) / stepMs) + 1);
			if(clock() - sliceStart >= chunkMs){
				// 让出主线程,保持 UI 可交互/可取消;进度每四片报一次(部分结果要重画一遍)
				sliceAt++;
				if(sliceAt % 4 === 1){ report(); }
				await giveWay();
				sliceStart = clock();
			}
		}
		closeAt(t1);
		if(rows.length > effMaxHits){
			rows.length = effMaxHits;
			truncated = true;
		}
		done = total;
		report();
		return {
			intervals: rows,
			truncated,
			stats: { samples: total, evalCount, spanDays: Math.round(spanDays * 100) / 100 },
		};
	}

	// 单时刻判读(工作台结果行「详情」):t = 'YYYY-MM-DD HH:mm(:ss)' 墙钟文本。
	// scanCtx 可由调用方传入(复用已建种子),缺省按该时刻年份现建。
	function explainAt({ geoParams, options, tree, t, scanCtx }){
		const text = `${t || ''}`.trim().replace('T', ' ');
		const m = /^(-?\d{1,5})-(\d{2})-(\d{2})[ ](\d{2}):(\d{2})(?::(\d{2}))?/.exec(text);   // 年带符号 1–5 位(与日期串单源同口径)
		if(!m){
			return { t: text, tree: null, err: 'invalid_time' };
		}
		const dateStr = `${m[1]}-${m[2]}-${m[3]}`;
		const timeStr = `${m[4]}:${m[5]}:${m[6] || '00'}`;
		const wAt = { y: Number(m[1]), mo: Number(m[2]), dd: Number(m[3]), hh: Number(m[4]), mm: Number(m[5]), ss: Number(m[6] || 0) };
		const ctx = scanCtx !== undefined && scanCtx !== null
			? scanCtx
			: (typeof makeScanCtx === 'function' ? makeScanCtx({ cfg: null, geoParams, options, w0: wAt, w1: wAt }) : null);
		const pan = computePanAt(ctx, geoParams, options, dateStr, timeStr);
		if(!pan){
			return { t: text, tree: null, err: 'no_pan' };
		}
		const extras = extrasOf(pan);
		return { t: text, tree: evaluateTree(tree, pan, true), ...(extras && typeof extras === 'object' ? extras : null) };
	}

	return { scan, explainAt };
}
