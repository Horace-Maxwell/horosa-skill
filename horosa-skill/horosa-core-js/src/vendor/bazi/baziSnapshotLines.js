// 八字快照文本的干支格式化与「多运限·指定时段」段(大运 / 流年 / 流月 / 流日 / 流时)。
// 普通模块:BaZi.js 的快照文本(buildBaziSnapshotText)从这里取 gzText / gzCells / buildBaziPeriodLines。
import { getSelfZuo, buildFlowMonthsByYear, buildFlowDays, buildFlowHours } from './baziLunarLocal.js';
import { parseDateParts } from './dateStrSafe.js';
import { Solar } from 'lunar-javascript';

export function gzText(zhu){
	if(!zhu){
		return '';
	}
	const gan = zhu.stem && zhu.stem.cell ? zhu.stem.cell : '';
	const zhi = zhu.branch && zhu.branch.cell ? zhu.branch.cell : '';
	const relGan = zhu.stem && zhu.stem.relative ? `，干十神:${zhu.stem.relative}` : '';
	const relZhi = zhu.branch && zhu.branch.relative ? `，支十神:${zhu.branch.relative}` : '';
	return `${gan}${zhi}${relGan}${relZhi}`;
}

// [四柱与三元]4 主柱 GFM 表化用:把每柱的干支 / 藏干 / 十神 / 纳音 / 星运 / 自坐 / 空亡逐字拆成单元格,与中栏四柱板(BaZiFineChart)同源
// (stem.cell / branch.cell / relative、stemInBranch、naying、getSelfZuo(日干或本柱干, 本柱支)、xunEmpty);子项缺数据留空。
export function gzCells(zhu, dayGan, phaseType){
	const gan = zhu && zhu.stem && zhu.stem.cell ? zhu.stem.cell : '';
	const zhi = zhu && zhu.branch && zhu.branch.cell ? zhu.branch.cell : '';
	const stemRel = zhu && zhu.stem && zhu.stem.relative ? zhu.stem.relative : '';
	const branchRel = zhu && zhu.branch && zhu.branch.relative ? zhu.branch.relative : '';
	const hidden = zhu && Array.isArray(zhu.stemInBranch)
		? zhu.stemInBranch.map((item)=>`${(item && item.cell) || ''}${(item && item.relative) || ''}`).filter(Boolean)
		: [];
	return {
		ganzhi: `${gan}${zhi}` || '—',
		cang: hidden.length ? hidden.join('、') : '—',
		shishen: [stemRel, branchRel].filter(Boolean).join('·') || '—',
		naying: (zhu && zhu.naying) || '—',
		// 纳音长生(各柱纳音五行坐该支的十二长生位;古法盘「纳音长生」行 / 纳音古法信息卡同源字段 nayingPhase)
		nayingPhase: (zhu && zhu.nayingPhase) || '—',
		xingYun: getSelfZuo(dayGan, zhi, phaseType) || '—',
		ziZuo: getSelfZuo(gan, zhi, phaseType) || '—',
		kong: (zhu && zhu.xunEmpty) || '—',
	};
}

// 多运限段数封顶（批A）：流年/流月/流日/流时合计封顶，防快照爆；超限截断 + 提示行。
const BAZI_PERIOD_MAX_SEGMENTS = 50;
const SHICHEN_LABEL = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
// 节气月号 1–12 → 该月起始「节」名（立春=1…小寒=12；万年不变常量，镜像 BaZiLuckFlowPanel.FLOW_JIEQI_TERMS）。
// 用于按节气月号匹配 flowMonths（生年的 flowMonths 会过滤掉出生前的早月、数组<12 项，不能用数组下标 ord-1 索引）。
const FLOW_MONTH_TERMS = ['立春', '惊蛰', '清明', '立夏', '芒种', '小暑', '立秋', '白露', '寒露', '立冬', '大雪', '小寒'];
// 按节气月号 ord(1–12) 在某流年的 flowMonths 中找对应项（按 term 匹配，非数组下标）。找不到 → null（生年早月被过滤）。
function findFlowMonthByOrd(months, ord){
	const term = FLOW_MONTH_TERMS[ord - 1];
	if(!term || !Array.isArray(months)){
		return null;
	}
	return months.find((m)=>m && m.term === term) || null;
}

// 在全部 direction 板块的 subDirect 中找某公历年的流年项（含其 ganzi/flowMonths）。
function findBaziLiunian(bazi, year){
	const blocks = (bazi && Array.isArray(bazi.direction)) ? bazi.direction : [];
	for(let i = 0; i < blocks.length; i++){
		const subs = (blocks[i] && Array.isArray(blocks[i].subDirect)) ? blocks[i].subDirect : [];
		const hit = subs.find((s)=>Number(s.year) === year);
		if(hit){
			return hit;
		}
	}
	return null;
}

// 多运限段（批A）：流年/流月读现成 subDirect[].flowMonths；流日/流时调 buildFlowDays/Hours（与四柱同口径）。
// period={liunian:[year...], liuyue:[月序1–12...], liuri:[公历日...], liushi:[时辰序0–11...]}。
// 语义：流年/流月对所选每项各一段（流年×流月笛卡尔）；流日/流时锚定到所选的第一个上层。总段数封顶。
export function buildBaziPeriodLines(bazi, period, params){
	if(!bazi || !period){
		return [];
	}
	const arr = (v)=>(Array.isArray(v) ? v : []);
	const liunianSel = arr(period.liunian);
	const liuyueSel = arr(period.liuyue);
	const liuriSel = arr(period.liuri);
	const liushiSel = arr(period.liushi);

	const four = bazi.fourColumns || {};
	const dayGz = gzText(four.day);
	const dayGan = (four.day && (four.day.ganzi || four.day.ganZhi) ? `${four.day.ganzi || four.day.ganZhi}` : `${dayGz}`).charAt(0);
	// perf 惰性化：非「当前公历年所在大运」的流年 flowMonths=null（buildLocalBaziResult 只 eager 算当前大运）。
	// 多运限读到 null 时按公历年 on-demand 补算（buildFlowMonthsByYear，与 eager 逐字等价）。birthSolar 仅用于
	// 生年早月过滤（大运流年几乎非生年，不影响），由 params.date 重建。
	let birthSolar = null;
	try{
		if(params && params.date){
			const _bp = parseDateParts(`${params.date}`) || {};
			const by = _bp.year, bm = _bp.month, bd = _bp.day;
			if(Number.isFinite(by) && Number.isFinite(bm) && Number.isFinite(bd)){
				birthSolar = Solar.fromYmd(by, bm, bd);
			}
		}
	}catch(e){ birthSolar = null; }
	const flowMonthsOf = (ln)=>{
		if(ln && Array.isArray(ln.flowMonths)){
			return ln.flowMonths;
		}
		if(ln && ln.flowMonths === null && Number.isFinite(Number(ln.year))){
			return buildFlowMonthsByYear(Number(ln.year), birthSolar, dayGan);
		}
		return [];
	};

	const body = [];
	let truncated = false;
	const pushLine = (line)=>{
		if(truncated){ return; }
		if(body.length >= BAZI_PERIOD_MAX_SEGMENTS){ truncated = true; return; }
		body.push(line);
	};
	const flowText = (item)=>gzText(item) || `${(item && (item.ganzi || item.ganZhi)) || ''}`;

	// 1) 流年：每个所选公历年各一段。
	liunianSel.forEach((year)=>{
		const ln = findBaziLiunian(bazi, year);
		if(ln){
			pushLine(`流年：${year}年 ${flowText(ln)}`);
		}else{
			pushLine(`流年：${year}年（超出大运范围，未列流年）`);
		}
	});

	// 流月/流日/流时所需的基准年集合：所选流年；若未选流年，则用大运数据里最早的流年兜底（绝不抛）。
	const firstAvailYear = (()=>{
		const blocks = Array.isArray(bazi.direction) ? bazi.direction : [];
		for(let i = 0; i < blocks.length; i++){
			const subs = (blocks[i] && Array.isArray(blocks[i].subDirect)) ? blocks[i].subDirect : [];
			if(subs.length && Number.isFinite(Number(subs[0].year))){
				return Number(subs[0].year);
			}
		}
		return null;
	})();
	const baseYears = liunianSel.length ? liunianSel : (firstAvailYear !== null ? [firstAvailYear] : []);

	// 2) 流月：流年 × 流月（节气月序1–12）笛卡尔。
	// 坑修：按节气月号(term)匹配 flowMonths，而非数组下标 ord-1。生年的 flowMonths 从「出生月之节气」起过滤
	// （数组<12 项），用 months[ord-1] 会整体错位、且选「第1月」可能取到非立春月或落空被静默丢。改 term 匹配后
	// 非生年逐字不变（全 12 项时 term 顺序 === ord 顺序），生年缺的早月 → 打印提示行而非静默丢。
	if(liuyueSel.length){
		baseYears.forEach((year)=>{
			const ln = findBaziLiunian(bazi, year);
			const months = flowMonthsOf(ln);
			liuyueSel.forEach((ord)=>{
				const fm = findFlowMonthByOrd(months, ord);
				if(fm){
					// 第12月(小寒)是命理年最后一个节气月,其公历日期落在「次年」年初(spillover,见 baziLunarLocal buildFlowMonths
					// year+1 分支)。故 date 显次年-01-… 属正常,加「(跨次年初)」注明,免与行首 ${year}年 看似错位。
					const crossYearNote = ord === 12 ? '（跨次年初）' : '';
					pushLine(`流月：${year}年 第${ord}月（${fm.term || ''}，${fm.date || ''}${crossYearNote}）${flowText(fm)}`);
				}else{
					pushLine(`流月：${year}年 第${ord}月（${FLOW_MONTH_TERMS[ord - 1] || ''}）（生年此月在出生前/无）`);
				}
			});
		});
	}

	// 锚定上层：流日 → 第一个 (流年, 流月)；流时 → 第一个 (流年, 流月, 流日)。
	const anchorYear = baseYears.length ? baseYears[0] : null;
	const anchorLn = anchorYear !== null ? findBaziLiunian(bazi, anchorYear) : null;
	const anchorMonths = flowMonthsOf(anchorLn);
	// 锚定流月对象（取所选首月序，否则首个 flowMonth）→ 其公历 (year, month) 供枚举流日。
	// 按节气月号匹配（与流月段同口径）；生年所选首月若被过滤则回退首个可用 flowMonth，避免流日/流时锚定落空。
	const anchorFm = liuyueSel.length
		? (findFlowMonthByOrd(anchorMonths, liuyueSel[0]) || anchorMonths[0])
		: anchorMonths[0];

	// 3) 流日：在锚定流月那个**节气月**里(本节交节日起、到下一节交节日前,与页面流日轴同一窗口)取所选公历日；
	// 此前按公历整月取,所选「第 2 日」会落到上一个节气月里(如卯月锚定取到 3 月 2 日,仍属寅月)。
	let windowDays = [];
	if((liuriSel.length || liushiSel.length) && anchorFm && Number.isFinite(anchorFm.year) && Number.isFinite(anchorFm.month)){
		const idx = anchorMonths.indexOf(anchorFm);
		const nextFm = anchorMonths[idx + 1] || (buildFlowMonthsByYear(anchorFm.year, null, dayGan) || [])[0] || null;
		const ord = (y, m, d)=>y * 10000 + m * 100 + d;
		const startOrd = ord(anchorFm.year, anchorFm.month, anchorFm.day || 1);
		const endOrd = nextFm ? ord(nextFm.year, nextFm.month, nextFm.day || 1) : Infinity;
		const span = [[anchorFm.year, anchorFm.month]];
		if(nextFm && (nextFm.year !== anchorFm.year || nextFm.month !== anchorFm.month)){ span.push([nextFm.year, nextFm.month]); }
		windowDays = span.flatMap(([y, m])=>buildFlowDays(y, m, dayGan))
			.filter((x)=>{ const o = ord(x.year, x.month, x.day); return o >= startOrd && o < endOrd; });
	}
	if(liuriSel.length && !windowDays.length){
		pushLine('流日：取不到所选流月的逐日干支（公元前与万年以后的年份不提供逐日）');
	}
	if(liuriSel.length && windowDays.length){
		liuriSel.forEach((d)=>{
			// 节气月跨两个公历月:同一个日号可能出现两次(如寅月 2-03 至 3-04 里的 3 号、4 号),两天都列
			const hits = windowDays.filter((x)=>x.day === d);
			if(hits.length){
				hits.forEach((fd)=>pushLine(`流日：${fd.date || `${fd.year}-${fd.month}-${d}`} ${flowText(fd)}`));
			}else{
				pushLine(`流日：${d}日（不在${anchorFm.term || '该'}月内，未列）`);
			}
		});
	}

	// 4) 流时：锚定首个所选流日(同一节气月窗口里的那一天;未选流日 = 本节气月首日);对每个所选时辰各一段。
	if(liushiSel.length && windowDays.length){
		const anchorDayItem = (liuriSel.length ? windowDays.find((x)=>x.day === liuriSel[0]) : null) || windowDays[0];
		const hours = buildFlowHours(anchorDayItem.year, anchorDayItem.month, anchorDayItem.day, dayGan);
		liushiSel.forEach((h)=>{
			const fh = hours.find((x)=>x.hourIdx === h);
			if(fh){
				pushLine(`流时：${anchorDayItem.year}-${anchorDayItem.month}-${anchorDayItem.day} ${SHICHEN_LABEL[h] || h}时 ${flowText(fh)}`);
			}
		});
	}

	if(body.length === 0){
		return [];
	}
	const lines = ['', '[多运限·指定时段]'];
	body.forEach((l)=>lines.push(l));
	if(truncated){
		lines.push(`（多运限段已达上限 ${BAZI_PERIOD_MAX_SEGMENTS} 段，余下所选组合已省略）`);
	}
	return lines;
}
