// 八字快照 builder —— 自上游 components/cntradition/BaZi.js **逐字**抽出（bespoke，derived_from 由
// contracts/vendor_manifest.json 的 derived_sha256 看守：上游 BaZi.js 一动即红，复核本文件后 --restamp）。
// 上游这些纯函数与 React 组件同在一个 1200+ 行文件里（整份 vendor 会把 JSX/antd 带进来），故只抽快照闭包：
//   · gzText / gzCells —— [四柱与三元] 表格单元（BaZi.js:51-60 / :98-117）
//   · buildBaziPeriodLines 及其常量/查找函数 —— [多运限·指定时段]（BaZi.js:120-282）
//   · buildBaziSnapshotText —— 整份八字 AI 快照（BaZi.js:284-638）
//   · normalizeBaziGender / normalizeBaziResult —— 取数后的结果归一（BaZi.js:687-716）
//   · alignJavaBaziAges —— Java 回退结果的岁数对齐为虚岁（BaZi.js:741-765；页面在 fetchBazi*Cached 取数入口调用，skill 在 tools/baziLocal.js 的 java_result 入口调用）
//   · v3.11.2 复核（上游 BaZi.js f7b3dbbb → 45bfa578）：[起盘信息] 南纬「南半球月令」行、小运 / 板块表岁数经 baziAgeText.js 单源、流年年份 addDisplayYears 跨纪元；其余闭包逐字未变。
//   · v3.13.0 复核（上游 BaZi.js 45bfa578 → d0257613）：农历行「闰」字改走 utils/lunarText.leapPrefix（上游自修「闰闰X月」，本文件原先的
//     同义声明式偏离随之撤除、改 import 已 vendored 的 lunarText.js）；[起盘信息]「节气修正」行改按实际口径写（仅回退 Java 且带 1 才写「调整」）。
//   · v3.16.0 复核（上游 BaZi.js 9420b2e0 → a993d785）：九个闭包函数按新上游逐字重抽——流日 / 流时按节气月窗口取日、本域说明 /
//     计算服务回退说明、「直接时间」改「钟表时间」、命宫起法标签、天医口径回退写法、[神煞] 三奇排布行、大运表「起运前」一格单列；
//     新增逐字 BAZI_JAVA_DOMAIN_NOTE / baziYearOutOfLocalDomain。React 组件内的改动（重试、覆盖层、javaBaziBody 请求体）在闭包外。
//   · v3.13.1 复核（上游 BaZi.js d0257613 → 07eb4ac4）：[神煞（四柱与三元）] 首行新增「天医口径」（BaZi.js:437，读 params.tianyiSchool，
//     缺省协纪恒印）；其余改动在 React 组件内（onFieldsChange 重取带覆盖层 / onBaziOptChange 指纹 / genParams 加 tianyiSchool），闭包外。
// 函数体与模块级常量逐字未改；只有下方 import 按 vendor 树改了路径（上游是 ../../utils/xxx）。
// 上游页面主路径（fetchBaziCached，BaZi.js:781-820）= 本地 buildLocalBaziResult 优先、抛错才回退 Java
// /bazi/birth；两条路都经 normalizeBaziResult → buildBaziSnapshotText。编排见 tools/baziLocal.js。
import { Solar } from 'lunar-javascript';
import { buildTimeBasisLine } from '../utils/timeBasisLine.js';
import { buildFlowDays, buildFlowHours, buildFlowMonthsByYear, getSelfZuo, isSouthLatitude } from './baziLunarLocal.js';
import { filterShenShaByGroups, sanqiArrangement } from './baziShenShaLocal.js';   // v3.16.0：[神煞] 三奇排布行
import { isLunarJsYearReliable } from './lunarDomainGuard.js';   // v3.16.0：本域说明（公元前 / 万年以后）
import { parseDateParts, parseYearFromDateStr, addDisplayYears, displayYearDiff } from './dateStrSafe.js';
import { baziAgeText, baziAgeValue } from './baziAgeText.js';
import { leapPrefix } from '../utils/lunarText.js';
import { Gua64 } from '../gua/GuaConst.js';   // v3.15.0 [卦释] 段取 64 卦全名

// 上游 v3.16.0 BaZi.js 逐字：本域说明常量与判定（快照首段与左栏同一依据）
// 公元前与万年以后:本地历法引擎不适用、改由计算服务排盘时,哪些设置不生效(快照首段与左栏同一句话的两种写法)
export const BAZI_JAVA_DOMAIN_NOTE = '本域说明：公元前与万年以后的年份由计算服务排盘——五行力量、格局·用神、月令司令三段不出；天医口径、藏干版本、月律分野、主用流派、起运精度五项未应用';
// 出生年份是否在本地历法引擎可靠域外(公元前 / 万年以后):快照「本域说明」与左栏置灰同一依据
export function baziYearOutOfLocalDomain(params){
	const p = params || {};
	const y = parseYearFromDateStr(`${p.date || ''}`);
	if(!Number.isFinite(y)){ return false; }
	const year = Number(p.ad) < 0 && y > 0 ? -y : y;
	return !isLunarJsYearReliable(year);
}
function gzText(zhu){
	if(!zhu){
		return '';
	}
	const gan = zhu.stem && zhu.stem.cell ? zhu.stem.cell : '';
	const zhi = zhu.branch && zhu.branch.cell ? zhu.branch.cell : '';
	const relGan = zhu.stem && zhu.stem.relative ? `，干十神:${zhu.stem.relative}` : '';
	const relZhi = zhu.branch && zhu.branch.relative ? `，支十神:${zhu.branch.relative}` : '';
	return `${gan}${zhi}${relGan}${relZhi}`;
}

// [四柱与三元]4 主柱 GFM 表化用:把 gzText/gzDetailText 的同源值逐字拆成单元格(干支/藏干/十神/纳音/星运/自坐/空亡)。
// 值表达式与 gzText/gzDetailText 逐字同源(stem.cell/branch.cell/relative、stemInBranch、naying、getSelfZuo、xunEmpty)。
function gzCells(zhu, dayGan, phaseType){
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
function buildBaziPeriodLines(bazi, period, params){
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

function buildBaziSnapshotText(params, result){
	const bazi = result && result.bazi ? result.bazi : {};
	const four = bazi.fourColumns || {};
	const lines = [];
	const labelMap = {
		gender: {
			'-1': '未知',
			'0': '女',
			'1': '男',
		},
		timeAlg: {
			'0': '真太阳时',
			'1': '直接时间',
			'2': '春分定卯时',
			'3': '平太阳时(仅经度)',
		},
		adjustJieqi: {
			'0': '不调整节气',
			'1': '节气按纬度调整',
		},
	};
	const getGz = (item)=>{
		if(!item){
			return '';
		}
		return item.ganzhi || item.ganzi || item.ganZhi || '';
	};
	const formatLabel = (dictName, value)=>{
		const dict = labelMap[dictName] || {};
		const key = `${value}`;
		if(dict[key] !== undefined){
			return dict[key];
		}
		return value;
	};
	const getNongliLine = (nongli)=>{
		if(!nongli){
			return '';
		}
		const leap = leapPrefix(nongli);
		return `${nongli.year || ''}年${leap}${nongli.month || ''}${nongli.day || ''}`;
	};
	const appendIf = (label, value)=>{
		if(value === undefined || value === null || value === ''){
			return;
		}
		lines.push(`${label}：${value}`);
	};
	const collectGodNames = (node)=>{
		if(!node){
			return [];
		}
		const all = [];
		if(Array.isArray(node.goodGods)){
			all.push(...node.goodGods);
		}
		if(Array.isArray(node.neutralGods)){
			all.push(...node.neutralGods);
		}
		if(Array.isArray(node.badGods)){
			all.push(...node.badGods);
		}
		// 神煞分组过滤(所见即所得:快照与面板同一 groups;默认全开=原样零回归)。
		return filterShenShaByGroups(all.filter(Boolean), params && params.shenshaGroups);
	};
	const gzGodText = (zhu)=>{
		if(!zhu){
			return '无';
		}
		const whole = collectGodNames(zhu);
		const stem = collectGodNames(zhu.stem);
		const branch = collectGodNames(zhu.branch);
		const taiSui = zhu.branch && Array.isArray(zhu.branch.taisuiGods) ? zhu.branch.taisuiGods.filter(Boolean) : [];
		const wholeTxt = whole.length ? whole.join('、') : '无';
		const stemTxt = stem.length ? stem.join('、') : '无';
		const branchTxt = branch.length ? branch.join('、') : '无';
		const taiSuiTxt = taiSui.length ? taiSui.join('、') : '无';
		return `整柱=${wholeTxt}；天干=${stemTxt}；地支=${branchTxt}；太岁=${taiSuiTxt}`;
	};
	let baziGender = bazi && bazi.gender === 'Female' ? '坤造' : (bazi && bazi.gender === 'Male' ? '乾造' : '');
	if(!baziGender){
		if(Number(params.gender) === 0){
			baziGender = '坤造';
		}else if(Number(params.gender) === 1){
			baziGender = '乾造';
		}
	}

	lines.push('[起盘信息]');
	appendIf('日期', `${params.date} ${params.time}`);
	appendIf('时区', params.zone);
	appendIf('经纬度', `${params.lon} ${params.lat}`);
	appendIf('性别', formatLabel('gender', params.gender));
	appendIf('时间算法', formatLabel('timeAlg', params.timeAlg));
	lines.push(buildTimeBasisLine({ timeAlg: params.timeAlg, lateZiHourUseNextDay: params.lateZiHourUseNextDay, after23NewDay: params.after23NewDay }));
	// 如实写实际口径:只有回退 Java 且确实带 1 起盘时节气才真被平移;本地引擎不实现该项,一律写「不调整」
	// (参数里没有这一项的调用方照旧不写这一行)。
	const adjustJieqiRaw = params.adjustJieqi;
	const jieqiShifted = !!result && !result.local && Number(adjustJieqiRaw) === 1;
	appendIf('节气修正', (adjustJieqiRaw === undefined || adjustJieqiRaw === null || adjustJieqiRaw === '')
		? adjustJieqiRaw : formatLabel('adjustJieqi', jieqiShifted ? 1 : 0));
	appendIf('命造', baziGender);
	// 公元前与万年以后的年份由计算服务排盘:本地才有的派生层与几项口径在这一域没有应用 —— 如实写出,不让 AI 以为已按所选口径算
	// 按出生年份判(与左栏置灰同一依据);年代域内本地没算出、退到计算服务的,另写一句,不冒称「公元前 / 万年以后」
	const javaDomain = !!result && !result.local && baziYearOutOfLocalDomain(params);
	const javaFallback = !!result && !result.local && !javaDomain;
	if(javaDomain){
		lines.push(BAZI_JAVA_DOMAIN_NOTE);
	}else if(javaFallback){
		lines.push('本盘说明：本地排盘没算出，这一盘由计算服务排出——五行力量、格局·用神、月令司令三段不出；天医口径、藏干版本、月律分野、主用流派、起运精度未应用');
	}
	const nongli = bazi && bazi.nongli ? bazi.nongli : {};
	const nltxt = getNongliLine(nongli);
	const clockTm = nongli.clockTime || `${params.date} ${params.time}`;
	const solarTm = nongli.solarTime || nongli.birth || `${params.date} ${params.time}`;
	lines.push(`农历：${nltxt || '未知'}`);
	// 生肖归属(立春 / 正月初一)此前只在页面卡片上出现,快照没有 —— AI 只能自己猜岁首,
	// 而两档在正月初一与立春之间出生的人正好差一个生肖。缺档按页面缺省(立春)。
	const zodiacByLunar = `${params.zodiacBoundary || ''}` === 'lunar';
	const shengXiao = zodiacByLunar ? nongli.shengXiaoLunar : nongli.shengXiaoLichun;
	if(shengXiao){
		lines.push(`生肖：${shengXiao}（岁首=${zodiacByLunar ? '正月初一' : '立春'}）`);
	}
	lines.push(`钟表时间：${clockTm || '未知'}　真太阳时：${solarTm || '未知'}`);
	const jiedelta = nongli.jiedelta || '';
	const chef = nongli.chef || '';
	const tiaohou = Array.isArray(bazi.tiaohou) ? bazi.tiaohou.join('，') : '';
	const fixedLine = [jiedelta, chef].filter(Boolean).join('，');
	const fixedBase = (fixedLine || '立春后信息：无').replace(/[；，\s]+$/g, '');
	lines.push(`${fixedBase}； 调候：${tiaohou || '无'}`);

	lines.push('');
	lines.push('[四柱与三元]');
	// 每柱行尾补明细括注（藏干/纳音/星运/自坐/空亡，中栏四柱板同源）；行首「干支+干支十神」前缀逐字不动（段内纯增）。
	const dayGanCell = four.day && four.day.stem ? four.day.stem.cell : '';
	// 加「纳音长生」列:按纳音古法论命时缺「纳音坐支长生」判据(此前只写纳音名)。
	lines.push('| 柱 | 干支 | 藏干 | 十神 | 纳音 | 纳音长生 | 星运 | 自坐 | 空亡 |');
	lines.push('| --- | --- | --- | --- | --- | --- | --- | --- | --- |');
	[['年柱', four.year], ['月柱', four.month], ['日柱', four.day], ['时柱', four.time]].forEach(([label, zhu])=>{
		const c = gzCells(zhu, dayGanCell, params && params.phaseType);
		lines.push(`| ${label} | ${c.ganzhi} | ${c.cang} | ${c.shishen} | ${c.naying} | ${c.nayingPhase} | ${c.xingYun} | ${c.ziZuo} | ${c.kong} |`);
	});
	lines.push(`胎元：${gzText(four.tai)}`);
	// 南纬出生标明月令口径(北纬不输出)
	if(isSouthLatitude(params)){
		lines.push(`南半球月令：${params && params.southMonth === 'chong' ? '对冲(月支取对冲之支)' : '不对冲(月柱同北半球)'}`);
	}
	// 公元前等回退 Java 的域:请求体把「通行版」映射为 Java 的 xingming(同式),两个年代域同一口径
	const _mgLabel = (params && params.minggongMethod === 'shufa') ? '子平数法' : '通行版';
	lines.push(`命宫：${gzText(four.ming)}（起法：${_mgLabel}）`);
	lines.push(`身宫：${gzText(four.shen)}`);
	// 十二串宫(中栏四柱板「串宫」芯片,快照曾恒缺——同段胎元/命宫/身宫都有独漏此项):
	// 支为主,星/神煞/卦 best-effort 随源(仅后端盘带),字段与 ZhuMing12 组件同源;缺 zhi 不产行。
	const m12 = four.ming12 || {};
	if(m12.zhi){
		const m12Extra = [m12.star, (Array.isArray(m12.gods) && m12.gods.length) ? m12.gods.join('，') : '', m12.gua]
			.filter(Boolean).join('；');
		lines.push(`十二串宫：${m12.zhi}${m12Extra ? `（${m12Extra}）` : ''}`);
	}

	lines.push('');
	lines.push('[神煞（四柱与三元）]');
	lines.push(`天医口径：${(javaDomain || javaFallback) ? '未应用所选口径（按计算服务排出的神煞）' : (params && params.tianyiSchool === 'ziping' ? '子平（月支退一位，无地医）' : '协纪辨方书（正月起戌顺行，地医为其对冲）')}`);
	lines.push(`年柱：${gzGodText(four.year)}`);
	lines.push(`月柱：${gzGodText(four.month)}`);
	lines.push(`日柱：${gzGodText(four.day)}`);
	lines.push(`时柱：${gzGodText(four.time)}`);
	lines.push(`胎元：${gzGodText(four.tai)}`);
	lines.push(`命宫：${gzGodText(four.ming)}`);
	lines.push(`身宫：${gzGodText(four.shen)}`);
	// 三奇的排布顺逆(神煞名只记「三奇」):《三命通会》〈论三奇〉以年月日时顺布为吉
	const sanqi = sanqiArrangement(four);
	if(sanqi.length){
		lines.push(`三奇排布：${sanqi.map((x)=>`${x.pillars}${x.stems}（${x.set}）${x.order}${x.note ? `——${x.note}` : ''}`).join('；')}（《三命通会》〈论三奇〉）`);
	}

	if(bazi.wuxingStat && Array.isArray(bazi.wuxingStat.scores) && bazi.wuxingStat.scores.length){
		const st = bazi.wuxingStat;
		lines.push('');
		lines.push('[五行力量]');
		lines.push(st.cangVersion === 'fenye'
			? '（分野加权：天干100/本气100/中气60/余气30；月柱仅当令司令吃月令×1.5，余月支藏干不加月乘）'
			: '（通行示例权重：天干100/本气100/中气60/余气30/月令×1.5）');
		lines.push('| 五行 | 占比 |');
		lines.push('| --- | --- |');
		st.scores.forEach((s)=>{ lines.push(`| ${s.label} | ${s.percent}% |`); });
		lines.push(`最旺：${st.dominant}　最弱：${st.weakest}`);
		if(st.dayMaster){
			lines.push(`日主${st.dayMaster.element}：${st.dayMaster.verdict}（同党印比 ${st.dayMaster.samePercent}% · 异党 ${Math.round((100 - st.dayMaster.samePercent) * 10) / 10}%）`);
		}
		if(st.dimensions){
			const d = st.dimensions;
			lines.push(`三维分列：${d.summary}`);
			if(d.deLing){ lines.push(`· 得令：月令${d.deLing.state}（${d.deLing.score > 0 ? '+' : ''}${d.deLing.score}）`); }
			if(d.deDi && d.deDi.roots && d.deDi.roots.length){
				lines.push(`· 得地：${d.deDi.roots.map((r)=>`${r.pillar}${r.branch}(${r.type})`).join('、')}（+${d.deDi.score}）`);
			}else{
				lines.push('· 得地：四支无根（虚浮）');
			}
			if(d.deShi && d.deShi.count){
				lines.push(`· 得势：${d.deShi.stems.map((s)=>`${s.pillar}${s.gan}(${s.rel})`).join('、')}（+${d.deShi.score}）`);
			}else{
				lines.push('· 得势：印比不透干');
			}
		}
	}

	if(bazi.gejuYongShen && (bazi.gejuYongShen.geju || bazi.gejuYongShen.yongshen)){
		const gy = bazi.gejuYongShen;
		const SCHOOL_LABEL = { zonghe: '传统综合', fuyi: '扶抑派', geju: '格局派', tiaohou: '调候派', bingyao: '病药派', mangpai: '盲派', nayin: '纳音古法', tongguan: '通关派' };
		lines.push('');
		lines.push('[格局·用神]');
		lines.push(`当前主用流派：${SCHOOL_LABEL[(params && params.school)] || '传统综合'}（各派取用可异，下列多派对照）`);
		if(gy.geju){
			lines.push(`格局：${gy.geju.name}（月令${gy.geju.tenGod || '—'}·${gy.geju.via}）`);
		}
		if(gy.chengBai){
			lines.push(`成败：${gy.chengBai.verdict}——${gy.chengBai.reason}（${gy.chengBai.note}）`);
		}
		if(Array.isArray(gy.schools) && gy.schools.length){
			lines.push('多派用神对照：');
			lines.push('| 流派 | 喜用 | 忌 | 备注 |');
			lines.push('| --- | --- | --- | --- |');
			gy.schools.forEach((s)=>{
				lines.push(`| ${s.school}${s.verdict ? `·${s.verdict}` : ''} | ${(s.xi && s.xi.join('·')) || '—'} | ${(s.ji && s.ji.length ? s.ji.join('·') : '—')} | ${s.note} |`);
			});
		}else if(gy.yongshen){
			const yo = gy.yongshen;
			lines.push(`用神（${yo.school}·${yo.verdict}）：喜用 ${yo.xi.join('·') || '—'}　忌 ${yo.ji.join('·') || '—'}`);
			lines.push(`说明：${yo.note}`);
		}
		if(Array.isArray(gy.bianGe) && gy.bianGe.length){
			lines.push('疑似变格（需复核）：');
			gy.bianGe.forEach((b)=>{
				lines.push(`· ${b.type}·${b.name}（${b.cond}）→ 若成立用${b.yong}、忌${b.bei}；${b.note}`);
			});
		}
		if(Array.isArray(gy.zaGe) && gy.zaGe.length){
			lines.push('杂格（正格优先，需复核填实刑冲；虚邀暗冲类附真/假判定）：');
			gy.zaGe.forEach((b)=>{
				const tag = b.quality ? `【${b.quality}${b.broken && b.broken.length ? `·${b.broken.join('、')}` : ''}】` : '';
				lines.push(`· ${b.name}${tag}（${b.cond}）：${b.note}`);
			});
		}
	}

	if(bazi.mangpai && Array.isArray(bazi.mangpai.cells)){
		const mp = bazi.mangpai;
		lines.push('');
		lines.push('[盲派结构]');
		lines.push('（象法·参考，与扶抑/格局体系不同）');
		lines.push(`宾主：${mp.cells.map((c)=>`${c.label}${c.role}(${c.gan}${c.zhi})`).join(' ')}`);
		if(mp.zuogong && mp.zuogong.length){
			lines.push('做功路线：');
			mp.zuogong.forEach((z)=>lines.push(`· ${z.text}`));
		}else{
			lines.push('做功：主位之体未直接取宾位之用（多看刑冲合害引动）。');
		}
		if(mp.feishen && mp.feishen.length){ lines.push(`废神：${mp.feishen.join('、')}`); }
	}

	if(bazi.fenYe && bazi.fenYe.ruler){
		const fy = bazi.fenYe;
		lines.push('');
		lines.push('[月令司令（分野）]');
		lines.push(`版本：${fy.versionLabel}`);
		lines.push(`节后 ${fy.daysAfterJie} 日，当令：${fy.ruler.gan}（${fy.ruler.pos}）`);
		lines.push(`轮值：${fy.segments.map((s)=>`${s.gan}${s.pos}${s.days}日`).join(' → ')}`);
	}

	// [干支合冲] legacy 天干/地支两 tab 的刑冲合害全表,快照曾恒缺。字段与 GanHeCong/ZiHeCong
	// 组件同源(four.ganHe/ganCong + ziHe6合/ziHe3拱/ziHui会/ziXing刑/ziCong冲/ziCuan穿/ziPo破);全空不产段。
	const relLine = (label, rec)=>{
		const parts = [];
		Object.keys(rec || {}).forEach((key)=>{
			const ary = rec[key];
			if(Array.isArray(ary) && ary.length){
				parts.push(`${ary.map((item)=>`${(item && item.cell) || ''}（${(item && item.zhu) || ''}）`).join(' ')}→${key}`);
			}
		});
		return parts.length ? `${label}：${parts.join('；')}` : '';
	};
	const heCongLines = [
		relLine('干合', four.ganHe), relLine('干冲', four.ganCong),
		relLine('支合', four.ziHe6), relLine('支拱', four.ziHe3), relLine('支会', four.ziHui),
		relLine('支刑', four.ziXing), relLine('支冲', four.ziCong), relLine('支穿', four.ziCuan), relLine('支破', four.ziPo),
	].filter(Boolean);
	if(heCongLines.length){
		lines.push('');
		lines.push('[干支合冲]');
		lines.push(...heCongLines);
	}

	// [卦释]:legacy「卦释」页签逐柱卦象(干配上卦、支配下卦为本卦;互卦取爻 234 / 345;旁通取全爻反转),快照曾恒缺。
	// 卦名按六爻自下而上对 64 卦表取全名(取不到用上下卦名);各柱都没有卦数据不产段。
	const guaFull = (g)=>{
		if(!g){ return ''; }
		const yao = Array.isArray(g.yao) ? g.yao.join('') : '';
		const hit = yao ? Gua64.find((x)=>Array.isArray(x.value) && x.value.join('') === yao) : null;
		return (hit && hit.name) || `${g.name || ''}`;
	};
	const guaLines = [['胎元', four.tai], ['年柱', four.year], ['月柱', four.month], ['日柱', four.day], ['时柱', four.time]]
		.filter(([, zhu])=>zhu && zhu.gua64)
		.map(([label, zhu])=>`${label} ${zhu.ganzi || ''}:本卦 ${guaFull(zhu.gua64)} · 互卦 ${guaFull(zhu.huGua)} · 旁通 ${guaFull(zhu.tongGua)}`);
	if(guaLines.length){
		lines.push('');
		lines.push('[卦释]');
		lines.push(...guaLines);
	}

	// 小运(legacy 小运 tab,快照曾恒缺):逐年小运/流年并列,字段与 SmallDirection 同源(d.direct/d.yearGanzi)。
	const smallDirs = Array.isArray(bazi.smallDirection) ? bazi.smallDirection : [];
	if((bazi.mainDirection && bazi.mainDirection.length) || smallDirs.length){
		lines.push('');
		lines.push('[大运]');
		// 起运(页面信息面板恒显;精度随「起运精度」档):快照此前只有逐步起运年 → AI 不知几岁几月起运,且精度齿轮无处落地。
		if(bazi.directInfo){ lines.push(`起运：${bazi.directInfo}`); }
		if(bazi.mainDirection && bazi.mainDirection.length){
			// 同构逐条行改 GFM 表（紫微宫位总览范式）：段头/值表达式零变更
			// （第N步/item.year/getGz 逐字复用），仅排版骨架换表头+分隔行+数据行；归一器/docx/PDF 表块直通。
			lines.push('| 步序 | 起运年 | 干支 |');
			lines.push('| --- | --- | --- |');
			// 起运前那一格(本地引擎的第 0 项,干支为空)单列,真正的大运从第 1 步编起 —— 与「流年行运概略」板块序一致
			let step = 0;
			bazi.mainDirection.forEach((item)=>{
				const y = item.year !== undefined ? `${item.year}` : '';
				const gz = getGz(item);
				if(!gz){
					lines.push(`| 起运前 | ${y} | 未起运（行小运） |`);
					return;
				}
				step += 1;
				lines.push(`| 第${step}步 | ${y} | ${gz} |`);
			});
		}
		if(smallDirs.length){
			// 表头此前恒写「周岁」,而 d.age 是虚岁(出生=1 岁,与页面小运表同源)——
			// AI 按周岁读会整体差一岁。改为跟「年龄」档(虚岁默认 / 周岁 = 虚岁 −1),表头与数值同一口径。
			const realAge = `${params.ageStyle || ''}` === 'real';
			lines.push('小运（逐年，与流年并列）：');
			lines.push(`| 年份 | ${realAge ? '周岁' : '虚岁'} | 小运 | 流年 |`);
			lines.push('| --- | --- | --- | --- |');
			smallDirs.forEach((dir)=>{
				const d = dir || {};
				const sub = d.direct || {};
				const yr = d.yearGanzi || {};
				const ageVal = d.age === undefined || d.age === null || !Number.isFinite(Number(d.age))
					? '无'
					: baziAgeValue(d.age, realAge ? 'real' : 'nominal');
				lines.push(`| ${d.year !== undefined ? d.year : '无'} | ${ageVal} | ${sub.ganzi || '无'} | ${yr.ganzi || '无'} |`);
			});
		}
	}

	if(bazi.direction && bazi.direction.length){
		lines.push('');
		lines.push('[流年行运概略]');
		// 每板块「概略+流年」两行并为一表行：值表达式逐字复用
		// （startYear/startAge/dayunGz/yearGzs 组装式不动），旧行标签词（起始年/起始年龄/大运/流年）上移表头。
		lines.push('| 板块 | 起始年 | 起始年龄 | 大运 | 流年 |');
		lines.push('| --- | --- | --- | --- | --- |');
		// 起始年龄随「年龄」档(虚岁默认「N岁」逐字不变 / 周岁「N−1周岁」),与上面小运表同一口径 —— 此前恒写虚岁。
		const overviewAgeStyle = `${(params && params.ageStyle) || ''}` === 'real' ? 'real' : 'nominal';
		bazi.direction.forEach((block, idx)=>{
			const startYear = block && block.startYear !== undefined ? `${block.startYear}` : '';
			const startAge = block && block.age !== undefined ? baziAgeText(block.age, overviewAgeStyle) : '';
			const dayunGz = getGz(block ? block.mainDirect : null);
			const startYearNum = block && block.startYear !== undefined ? Number(block.startYear) : null;
			const yearGzs = (block && block.subDirect && block.subDirect.length ? block.subDirect : [])
				.map((sub, subIdx)=>{
					const gz = getGz(sub);
					if(!gz){
						return '';
					}
					const yearNum = Number.isFinite(startYearNum) ? addDisplayYears(startYearNum, subIdx) : null;   // 跨公元纪元不出 0 年
					if(Number.isFinite(yearNum)){
						return `${yearNum}-${gz}`;
					}
					return gz;
				})
				.filter(Boolean);
			lines.push(`| 板块${idx + 1} | ${startYear} | ${startAge} | ${dayunGz} | ${yearGzs.join(' ')} |`);
		});
	}

	// 多运限（批A）：仅挂载「每技法设置」显式选了流年/流月/流日/流时时追加；缺省不追加 → 快照与现状逐字一致。
	if(params && params.period){
		const periodLines = buildBaziPeriodLines(bazi, params.period, params);
		if(periodLines.length > 0){
			lines.push(...periodLines);
		}
	}
	return lines.join('\n');
}

function normalizeBaziGender(gender){
	if(gender === 'Male' || gender === 'Female'){
		return gender;
	}
	if(gender === false || `${gender}` === '0'){
		return 'Female';
	}
	if(gender === true || `${gender}` === '1'){
		return 'Male';
	}
	return '';
}

// [八字·年龄口径] 页面各处(行运面板 / 细盘 / 旧版界面 / AI 快照)把 direction[].age、smallDirection[].age 当虚岁读
// (出生即 1 岁,本地引擎原生口径)。Java /bazi/birth、/bazi/direct 的大运岁是「起运年 − 出生年」、小运岁从 0 起 ——
// 公元前 / 域外年份回退 Java 时,页面上的大运 / 流年 / 小运岁数整体小一岁。取数入口统一对齐为虚岁:
// 大运按天文年差算(公元前 1 年之后即公元 1 年,跨纪元不多算一年),小运逐年 +1。
export function alignJavaBaziAges(result){
	const bazi = result && result.bazi;
	if(!bazi || typeof bazi !== 'object'){
		return result;
	}
	const nongli = bazi.nongli || {};
	const birthYear = parseYearFromDateStr(nongli.clockTime || nongli.birth || '');
	(Array.isArray(bazi.direction) ? bazi.direction : []).forEach((d)=>{
		if(!d){
			return;
		}
		const startYear = Number(d.startYear);
		if(Number.isFinite(startYear) && Number.isFinite(birthYear) && d.startYear !== null && d.startYear !== ''){
			d.age = displayYearDiff(birthYear, startYear) + 1;
		}else if(d.age !== undefined && d.age !== null && Number.isFinite(Number(d.age))){
			d.age = Number(d.age) + 1;
		}
	});
	(Array.isArray(bazi.smallDirection) ? bazi.smallDirection : []).forEach((d)=>{
		if(d && d.age !== undefined && d.age !== null && Number.isFinite(Number(d.age))){
			d.age = Number(d.age) + 1;
		}
	});
	return result;
}

function normalizeBaziResult(result, params){
	if(!result){
		return result;
	}
	const next = {
		...result,
	};
	const bazi = {
		...(next.bazi || {}),
	};
	if(!bazi.gender){
		bazi.gender = next.gender || normalizeBaziGender(params ? params.gender : null);
	}
	next.bazi = bazi;
	next.coreOnly = !Array.isArray(bazi.direction) || bazi.direction.length === 0;
	return next;
}

export { gzText, gzCells, buildBaziPeriodLines, buildBaziSnapshotText, normalizeBaziGender, normalizeBaziResult };
