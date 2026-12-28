// 本地供数层:chartObj-lite 合成(替代后端 /liureng 响应的排盘消费面)。
// 判定单源:排盘=LiuRengMain 加性导出的 buildLiuRengLayout/buildKeData/buildSanChuanData
// (与主六壬页同一函数,涉害 byte-perfect 三传在 ChuangChart);此处只产它们的输入:
// ①四柱 nongli(buildLocalNongliLite 同源) ②月将(两档:中气=太阳此刻所在的宫,节气=提前 15° 换将;
// 与主页同一判据,按绝对时刻算太阳黄经,不经真太阳时坐标 —— 换将那一刻全世界是同一刻)
// ③昼夜(太阳中心过地平,与主功能的盘同一条式子、翻在同一秒)
// ④神煞(fillLrGods/fillLrXun=Java LiuReng.fillGods/fillXun 逐构 JS 化,表=liurengGodsData
//   生成物,liurengGodsParity 直读 Java 资源机械同源)。
import { buildLocalNongliLite } from '../../bazi/baziLunarLocal.js';
import { zoneOffsetMinutes } from './hourlyScanEngine.js';
import { parseDateParts } from '../../bazi/dateStrSafe.js';
import { civilWallMs } from '../../utils/civilCalendar.js';
import { sunAboveHorizon, sunLongitudeAt } from '../../bazi/baziLunarLocal/timeFrame.js';
import { SignZiList } from '../../liureng/LRConst.js';
import { defaultAfter23NewDay, defaultLateZiHourUseNextDay } from '../../bazi/dayBoundary.js';
import { LR_GODS_RULES, LR_TAISUI_GODS } from './liurengGodsData.js';

export const LR_ZHI12 = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
const STEMS = ['甲', '乙', '丙', '丁', '戊', '己', '庚', '辛', '壬', '癸'];

// ── 神煞(Java LiuReng.fillGods/fillXun 同构) ──
export function findLrGods(key, names){
	const res = {};
	names.forEach((n)=>{
		const rule = LR_GODS_RULES[n];
		res[n] = (rule && rule[key]) ? rule[key].slice(0) : null;
	});
	return res;
}
export function findLrTaiSuiGods(yearZhi){
	const yi = LR_ZHI12.indexOf(yearZhi);
	const out = { taisui1: {}, taisui2: {}, taisui3: {} };
	if(yi < 0){ return out; }
	for(let i = 0; i < 12; i++){
		const zi = LR_ZHI12[i];
		const idx = ((i - yi) % 12 + 12) % 12;
		[['taisui1', LR_TAISUI_GODS.gods1], ['taisui2', LR_TAISUI_GODS.gods2], ['taisui3', LR_TAISUI_GODS.gods3]].forEach(([k, arr])=>{
			if(arr[idx]){ out[k][arr[idx]] = zi; }
		});
	}
	return out;
}
export function fillLrXun(dayGanZi){
	const gan = dayGanZi.charAt(0);
	const zhi = dayGanZi.charAt(1);
	const gi = STEMS.indexOf(gan);
	const zi = LR_ZHI12.indexOf(zhi);
	if(gi < 0 || zi < 0){ return null; }
	let n = -1;
	for(let i = 0; i < 60; i++){ if(i % 10 === gi && i % 12 === zi){ n = i; break; } }
	if(n < 0){ return null; }
	const xunIdx = Math.floor(n / 10);
	const first = xunIdx * 10;
	const jz = (k)=>`${STEMS[k % 10]}${LR_ZHI12[k % 12]}`;
	const dingIdx = n + (3 - gi);	// 丁=STEMS[3]
	const kong1 = LR_ZHI12[(first + 10) % 12];
	const kong2 = LR_ZHI12[(first + 11) % 12];
	return {
		旬丁: jz(dingIdx),
		遁丁: jz(dingIdx).charAt(1),
		旬空: `${kong1}${kong2}`,
		旬首: jz(first),
		旬尾: jz(first + 9),
	};
}
// LiuReng.fillGods 同构:五组神煞(年支太岁环/月支二德一破/日干三神/日支七煞/日干二德+日支驿马)。
export function fillLrGods(fc){
	const gz = (k)=>(fc[k] && (fc[k].ganzi || fc[k].ganZhi)) || '';
	const dayGan = gz('day').charAt(0);
	const dayZhi = gz('day').charAt(1);
	const godsYear = findLrTaiSuiGods(gz('year').charAt(1));
	const godsMonth = findLrGods(gz('month').charAt(1), ['天德', '月德', '月破']);
	const godsGan = findLrGods(dayGan, ['长生(水土同)', '干墓(水土同)', '游都']);
	const godsZi = findLrGods(dayZhi, ['金神', '亡神', '劫煞', '咸池', '华盖', '支将', '日破']);
	const gods = findLrGods(dayGan, ['日德', '禄勋']);
	Object.assign(gods, findLrGods(dayZhi, ['驿马']));
	return { gods, godsZi, godsGan, godsMonth, godsYear, season: seasonStateOf(gz('month').charAt(1)) };
}

// ── 月将(两档) ──
// 中气档(默认)= 太阳此刻所在的宫;节气档(流派:立节就换将)= 黄经加 15° 再取宫。与主页 getYueJiangByMethod 同式。
export function yueJiangAt(utcMs, mode){
	return SignZiList[Math.floor(((sunLongitudeAt(utcMs) + (mode === 'jieqi' ? 15 : 0)) % 360) / 30) % 12];
}
// 当地这一天里交的节气(没有 → '');主页的「节气」一栏也是按日给的
const TERM_BY_LON = ['春分', '清明', '谷雨', '立夏', '小满', '芒种', '夏至', '小暑', '大暑', '立秋', '处暑', '白露', '秋分', '寒露', '霜降', '立冬', '小雪', '大雪', '冬至', '小寒', '大寒', '立春', '雨水', '惊蛰'];
export function termOfCivilDay(dateStr, zoneHours){
	const d = parseDateParts(dateStr);
	if(!d){ return ''; }
	const from = civilWallMs(d.year, d.month, d.day, 0, 0, 0) - zoneHours * 3600000;
	const at = (ms)=>Math.floor(sunLongitudeAt(ms) / 15) % 24;
	const last = at(from + 86400000 - 1000);
	return at(from) === last ? '' : TERM_BY_LON[last];
}

// ── 旺相休囚死 ── 按月支分季,土在四季月恒旺(与计算服务 season.json 同表,liurengZeriEngine.test 逐格核对)
const SEASON_STATE = [
	{ 木: '王', 火: '相', 水: '休', 金: '囚', 土: '死' },   // 寅卯辰
	{ 火: '王', 土: '相', 木: '休', 水: '囚', 金: '死' },   // 巳午未
	{ 金: '王', 水: '相', 土: '休', 火: '囚', 木: '死' },   // 申酉戌
	{ 水: '王', 木: '相', 金: '休', 土: '囚', 火: '死' },   // 亥子丑
];
export function seasonStateOf(monthZhi){
	const i = LR_ZHI12.indexOf(monthZhi);
	if(i < 0){ return {}; }
	const state = SEASON_STATE[Math.floor(((i + 10) % 12) / 3)];
	return i % 3 === 1 ? { ...state, 土: '王' } : { ...state };
}

// ── 昼夜 ──
// 与主功能的盘(/chart 的 isDiurnal)同一条式子:太阳中心过地平的那一秒翻昼夜,不计大气折射(看得见的日出早约 4 分钟)。
// 高纬照算:极昼恒昼、极夜恒夜,同主盘。经纬度认不出才按钟点(05–19 为昼)。
export function isDiurnalLocal(dateStr, timeStr, gpsLat, gpsLon, zoneHours){
	const lat = Number(gpsLat);
	const lon = Number(gpsLon);
	const dp = parseDateParts(dateStr);
	const [hh, mm, ss] = `${timeStr}`.split(':').map(Number);
	if(!dp || !Number.isFinite(lat) || !Number.isFinite(lon)){
		return hh >= 5 && hh < 19;
	}
	return sunAboveHorizon(civilWallMs(dp.year, dp.month, dp.day, hh, mm, ss || 0) - zoneHours * 3600000, lat, lon);
}

// ── chartObj-lite 合成:主六壬页排盘函数(buildLiuRengLayout/buildKeData/buildSanChuanData/
//    ChuangChart)的消费面最小闭包。月将经 castOverride.yue 旁路注入(零需 objects 行星表)。──
export function buildLrChartLite(geoParams, options, dateStr, timeStr){
	const o = options || {};
	const lite = buildLocalNongliLite({
		...geoParams,
		date: dateStr,
		time: timeStr,
		gender: 1,
		// 🔴 缺省恒真太阳(0):主六壬页 gods 请求不带 timeAlg=后端恒真太阳口径(真机确认),
		// 六壬择日扫描对齐主页所见;此档不入六壬择日工作台参数区(拨了主页不跟=假自由度,死开关律),其 options 不带 timeAlg。
		// 三式择日例外:三式合一页的六壬层用奇门的时柱,随本页「时间算法」走 —— 经 sanshiOptionSplit 把工作台的 timeAlg
		// 交给六壬家(1=直接时间),点结果行起出的三式盘六壬层与扫描判的是同一时柱
		timeAlg: o.timeAlg === 1 || o.timeAlg === '1' ? 1 : 0,
		after23NewDay: o.after23NewDay !== undefined ? o.after23NewDay : defaultAfter23NewDay(),	// 🔴 默认=全局日界**现值**(主六壬页同源;曾写死 0/1 两轮各错半边,复审 F8 定谳动态读)
		lateZiHourUseNextDay: o.lateZiHourUseNextDay !== undefined ? o.lateZiHourUseNextDay : defaultLateZiHourUseNextDay(),
	});
	if(!lite || !lite.bazi){ return null; }
	const fc = lite.bazi.fourColumns || {};
	const nl = lite.bazi.nongli || {};
	const gz = (k)=>(fc[k] && (fc[k].ganzi || fc[k].ganZhi)) || '';
	// 🔴 zone 解析走外壳 zoneOffsetMinutes(兼容 8/8.5/-3/'8' 历史数字形态——外壳明文
	// 承诺支持;曾自带正则强制「符号+两位」,数字 zone 静默回落 +8 → 昼夜界整小时偏移,
	// 四柱对而昼夜贵错,审查实抓)。
	const zoneHours = zoneOffsetMinutes((geoParams && geoParams.zone)) / 60;
	const diurnal = isDiurnalLocal(dateStr, timeStr, geoParams && geoParams.gpsLat, geoParams && geoParams.gpsLon, zoneHours);
	const dp = parseDateParts(dateStr);
	const [hh, mm, ss] = `${timeStr}`.split(':').map(Number);
	const yue = yueJiangAt(civilWallMs(dp.year, dp.month, dp.day, hh || 0, mm || 0, ss || 0) - zoneHours * 3600000, o.yueMode);
	const chartLite = {
		nongli: {
			yearGanZi: gz('year'),
			monthGanZi: gz('month'),
			dayGanZi: gz('day'),
			time: gz('time'),
			year: gz('year'),
			month: gz('month'),
			day: gz('day'),
			jieqi: termOfCivilDay(dateStr, zoneHours),
		},
		isDiurnal: diurnal,
	};
	const lrGods = fillLrGods(fc);
	const xun = fillLrXun(gz('day'));
	return { chartLite, yue, diurnal, fourColumns: fc, nongli: nl, lrGods, xun };
}
