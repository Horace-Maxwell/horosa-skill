import { computeTaiyiShuli } from './taiyiShuli.js';
import { leapPrefix } from '../../utils/lunarText.js';
import { computeGeju } from './taiyiGeju.js';
import { computeVictory, computeFenye, computeShenSuan, computeTaisuiAlias, activeDoorJixiong, computeEhui, computeSanyuan, computeLimitYun, computeShiJing, computeWuziyuan, computeHeShen, suanFrom } from './taiyiDuanfa.js';
import { computeTaiyiNayin } from './taiyiNayin.js';
import { parseDateParts, addDisplayYears } from '../../bazi/dateStrSafe.js';
import { civilWallMs } from '../../utils/civilCalendar.js';

// 下拉显示用简体;value(数字档)不动,存档 / 请求 / 缓存键一律按 value。
export const TAIYI_STYLE_OPTIONS = [
	{ value: 3, label: '时计太乙' },
	{ value: 0, label: '年计太乙' },
	{ value: 1, label: '月计太乙' },
	{ value: 2, label: '日计太乙' },
	{ value: 4, label: '分计太乙' },
];

export const TAIYI_ACCUM_OPTIONS = [
	{ value: 0, label: '太乙统宗' },
	{ value: 1, label: '太乙金镜' },
	{ value: 2, label: '太乙淘金歌' },
	{ value: 3, label: '太乙局' },
];

// 年月计交界(yearBound):年计 / 月计积数与「年」以什么换年换月。随四柱 = 年计随年柱立春换年、月计随月柱交节换月
// (诸书积数与历上干支同步,计神「四计皆同」);按农历 = 正月初一换年、农历月(闰月同本月数),即原引擎取法。
// 五福 / 大游 / 小游、阳九 / 百六、太岁禽星同用这一年。与计算服务 Taiyi(year_bound=…) 同口径。
export const TAIYI_YEAR_BOUND_OPTIONS = [
	{ value: 'pillar', label: '随四柱（立春换年、交节换月）' },
	{ value: 'lunar', label: '按农历（正月初一换年、农历月）' },
];
// 日计积日(dayConst):与日辰同步 = 各家积日逐日与日柱同步(统宗 / 淘金歌取金镜积日);各派原常数 = 统宗 708011105、
// 金镜 708010920、淘金歌 697857188(原引擎所设)照字面加日数、不对日辰。太乙局两档同以书中实例为锚。与计算服务 day_const 同口径。
export const TAIYI_DAY_CONST_OPTIONS = [
	{ value: 'sync', label: '与日辰同步' },
	{ value: 'literal', label: '各派原常数' },
];
export function resolveTaiyiYearBound(v){ return v === 'lunar' ? 'lunar' : 'pillar'; }
export function resolveTaiyiDayConst(v){ return v === 'literal' ? 'literal' : 'sync'; }

export const TAIYI_METHOD_SOURCE_OPTIONS = [
	{ value: 0, source: '《太乙統宗寶鑑》' },
	{ value: 1, source: '《太乙金鏡式經》' },
	{ value: 2, source: '《太乙淘金歌》' },
	{ value: 3, source: '《太乙局》' },
];

const DI_ZHI = '子丑寅卯辰巳午未申酉戌亥'.split('');
const GONG16_ORDER = '子丑艮寅卯辰巽巳午未坤申酉戌乾亥'.split('');
const JIEQI_ORDER = ['小寒', '大寒', '立春', '雨水', '惊蛰', '春分', '清明', '谷雨', '立夏', '小满', '芒种', '夏至', '小暑', '大暑', '立秋', '处暑', '白露', '秋分', '寒露', '霜降', '立冬', '小雪', '大雪', '冬至'];

// 🔴 模式第 30 位曾作「丑」:立成表客算反解+太乙秘书「武德(申)」三路收敛应为「申」
//   (命中阳/阴遁局 30、66 共 4 局;《古今圖書集成·太乙局》阴阳遁三十局原文「始擊在申」)。
// 立成表 YANG_CAL/YIN_CAL 与 vendor find_cal 逐格相同;2026-12 依同书逐局原文与顺数复算订正四格(阳44 主 33、阴34 主 26、阴61 客 12、阴10 客 34);
//   另订正定算八格(阳6 / 27 / 57 / 58 → 32 / 24 / 1 / 37,阴6 / 13 / 27 / 60 → 30 / 13 / 16 / 23)。盘上定算从定目起数(countSuanFromMu),表的定算一格只作回落。
const SF_LIST = '坤戌亥丑寅辰巳坤酉乾丑寅辰午坤酉亥子艮辰巳未申戌亥艮卯巽未申戌子艮卯巳午坤戌亥丑寅辰巳坤酉乾丑寅辰午坤酉亥子艮辰巳未申戌亥艮卯巽未申戌子艮卯巳午'.split('');
const SKYEYES_YANG = '申酉戌乾乾亥子丑艮寅卯辰巽巳午未坤坤申酉戌乾乾亥子丑艮寅卯辰巽巳午未坤坤申酉戌乾乾亥子丑艮寅卯辰巽巳午未坤坤申酉戌乾乾亥子丑艮寅卯辰巽巳午未坤坤'.split('');
const SKYEYES_YIN = '寅卯辰巽巽巳午未坤申酉戌乾亥子丑艮艮寅卯辰巽巽巳午未坤申酉戌乾亥子丑艮艮寅卯辰巽巽巳午未坤申酉戌乾亥子丑艮艮寅卯辰巽巽巳午未坤申酉戌乾亥子丑艮艮'.split('');
const FOUR_GOD = '乾乾乾午午午艮艮艮卯卯卯中中中酉酉酉坤坤坤子子子巽巽巽巳巳巳申申申寅寅寅'.split('');
const SKY_YI = '酉酉酉坤坤坤子子子巽巽巽巳巳巳申申申寅寅寅乾乾乾午午午艮艮艮卯卯卯中中中'.split('');
const EARTH_YI = '巽巽巽巳巳巳申申申寅寅寅乾乾乾午午午艮艮艮卯卯卯中中中酉酉酉坤坤坤子子子'.split('');
const ZHI_FU = '中中中酉酉酉坤坤坤子子子巽巽巽巳巳巳申申申寅寅寅乾乾乾午午午艮艮艮卯卯卯'.split('');
const OFFICER_BASE = '巳巳午午午未未未申申申酉酉酉戌戌戌亥亥亥子子子丑丑丑寅寅寅卯卯卯辰辰辰巳'.split('');

const YANG_CAL = [[7,13,13],[6,1,1],[1,40,32],[25,17,10],[25,14,1],[25,10,32],[8,25,9],[1,22,3],[3,15,33],[1,12,25],[4,4,13],[37,1,4],[18,19,19],[10,9,9],[9,7,6],[1,33,26],[7,27,16],[7,26,11],[8,32,14],[7,26,2],[2,17,33],[16,30,1],[16,23,32],[16,17,23],[39,40,40],[32,31,31],[31,28,24],[14,9,38],[13,39,26],[10,32,17],[33,10,34],[25,8,24],[24,3,15],[26,4,11],[25,28,1],[25,27,36],[1,7,7],[6,35,35],[35,34,26],[27,19,12],[27,16,3],[27,12,34],[8,17,1],[33,14,32],[32,7,25],[5,16,29],[4,8,17],[1,5,8],[24,25,25],[16,15,15],[15,13,6],[39,31,24],[38,25,14],[38,24,9],[16,3,22],[15,34,10],[10,25,1],[12,26,37],[12,19,28],[12,13,19],[33,34,34],[26,25,25],[25,22,18],[16,11,7],[15,1,28],[12,34,19],[25,2,26],[17,8,16],[16,32,7],[30,4,15],[29,32,5],[29,31,9]];
const YIN_CAL = [[5,29,7],[4,17,1],[1,16,30],[25,33,2],[25,30,1],[17,26,30],[2,3,3],[1,7,7],[7,33,27],[1,34,25],[6,26,19],[35,23,8],[12,37,13],[12,27,11],[11,25,4],[1,15,24],[3,9,16],[3,8,9],[14,16,16],[13,10,10],[10,1,39],[24,14,1],[24,7,40],[16,1,29],[31,16,32],[30,7,29],[29,4,16],[8,25,32],[7,15,26],[2,8,15],[27,28,28],[27,26,26],[26,18,15],[26,22,9],[25,10,1],[25,9,34],[1,25,3],[4,13,37],[37,12,26],[33,1,10],[33,38,9],[25,34,38],[2,1,1],[39,38,38],[38,31,25],[7,1,31],[6,32,25],[1,29,14],[16,1,17],[16,31,15],[15,29,4],[33,7,16],[32,1,8],[32,8,1],[16,18,18],[15,12,12],[12,3,1],[18,8,35],[18,1,34],[10,35,23],[27,12,28],[26,3,25],[25,4,12],[16,33,3],[15,23,34],[10,16,23],[25,26,26],[25,24,24],[24,16,13],[32,28,15],[31,16,7],[31,15,1]];

const BRANCH_ALIAS = { 巽: '辰', 坤: '申', 艮: '丑', 乾: '亥' };

function normalizeNum(v, def = 0){
	const n = parseInt(v, 10);
	return Number.isNaN(n) ? def : n;
}

function mod(v, m){
	const n = v % m;
	return n < 0 ? n + m : n;
}

function rotateFrom(arr, startVal){
	const idx = arr.indexOf(startVal);
	if(idx < 0){
		return arr.slice(0);
	}
	return arr.slice(idx).concat(arr.slice(0, idx));
}

function toCnNum(num){
	const d = ['零', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
	if(num < 10){
		return d[num];
	}
	if(num < 20){
		return `十${d[num % 10] === '零' ? '' : d[num % 10]}`;
	}
	const ten = Math.floor(num / 10);
	const one = num % 10;
	return `${d[ten]}十${one === 0 ? '' : d[one]}`;
}

function safeFirstChar(gz){
	const text = `${gz || ''}`.trim();
	return text ? text.substring(0, 1) : '';
}

function safeSecondChar(gz){
	const text = `${gz || ''}`.trim();
	if(!text){
		return '';
	}
	return text.length >= 2 ? text.substring(1, 2) : text.substring(0, 1);
}

function parseDateTime(fields){
	if(!fields || !fields.date || !fields.time){
		return null;
	}
	const dateStr = fields.date.value.format('YYYY-MM-DD');
	const timeStr = fields.time.value.format('HH:mm:ss');
	// 日期串的年带符号、1–5 位(公元前 '-300-03-10'):经单源拆,不按「-」裸拆(裸拆会把公元前拆成年 0、月 300)
	const d = parseDateParts(dateStr);
	const t = timeStr.split(':');
	if(!d || t.length < 2){
		return null;
	}
	return {
		year: d.year,
		month: d.month,
		day: d.day,
		hour: normalizeNum(t[0], 0),
		minute: normalizeNum(t[1], 0),
		second: normalizeNum(t[2], 0),
		dateStr,
		timeStr,
	};
}

function extractCurrentJieqi(nongli){
	if(!nongli){
		return '';
	}
	const delta = `${nongli.jiedelta || ''}`;
	const idx = delta.indexOf('后第');
	if(idx > 0){
		return delta.substring(0, idx);
	}
	return `${nongli.jieqi || ''}`;
}

function guessLunarYear(dateParts, nongli){
	if(!dateParts){
		return 0;
	}
	let year = dateParts.year;
	if(nongli && typeof nongli.monthInt === 'number' && dateParts.month <= 2 && nongli.monthInt >= 11){
		year = addDisplayYears(year, -1);   // 显示年减一(公元 1 年的上一年是公元前 1 年,没有 0 年)
	}
	return year;
}

// 积日:民用历墙钟轴(civilCalendar 单源)上两刻相减。1582-10-15 以前按儒略历、公元前按历史纪年、0–99 年不当 19xx;
// 1582-10-15 以后与 Date.UTC 逐位相同。
function dayDiffUTC(dateParts, baseYear, baseMonth, baseDay){
	const dateWall = civilWallMs(dateParts.year, dateParts.month, dateParts.day, dateParts.hour, dateParts.minute, 0);
	const baseWall = civilWallMs(baseYear, baseMonth, baseDay, 0, 0, 0);
	return Math.floor((dateWall - baseWall) / (24 * 3600 * 1000));
}

function buildGanZhi(nongli){
	return {
		year: nongli ? (nongli.yearJieqi || nongli.year || '') : '',
		month: nongli ? (nongli.monthGanZi || '') : '',
		day: nongli ? (nongli.dayGanZi || '') : '',
		time: nongli ? (nongli.time || '') : '',
		minute: nongli ? (nongli.minute || '') : '',
	};
}

function divideFactor(num, division){
	if(!Number.isInteger(num) || num <= 0){
		return 0;
	}
	let n = num;
	while(n % division === 0){
		n = Math.floor(n / division);
	}
	return n;
}

function lunarMonthOf(dateParts, nongli){
	return nongli && nongli.monthInt ? normalizeNum(nongli.monthInt, dateParts.month) : dateParts.month;
}

// 积数对齐历上之柱(年 / 日计;月计直接由月柱推,见 getAccNum)的修正量,与后端 _pillar_shift 同口径。
// 诸书积数都与历上干支同步:《统宗》积年「以纪法六十去之,命起甲子,即得太岁」、积月取「天正十一月气应积月」
// (按节气月)、积日「即得天正冬至积日之辰」;《金镜》月计「若有闰月,只以逐月节气时刻为正」;计神「岁月日时四计皆同」
// 由入局积数除十二、命起寅逆行。故积数须与年柱(立春换年)、月柱(节气换月)、日柱(随子时换日设置)同一交界。
// 以未修正的农历 / 民用历积数为底,在 ±2 内找使「积数 - 1」与柱的地支同序的修正量;柱不可得时不修正。
function pillarShift(style, dateParts, nongli, jopt){
	if(!dateParts || (style !== 0 && style !== 2)){
		return 0;
	}
	// 年月计交界 = 按农历:照原引擎,不对齐历上之柱(日计积日 = 各派原常数的同类豁免在 accNum 日计分支,
	// 只豁免统宗 / 金镜 / 淘金歌三家;太乙局两档同锚,仍对齐日柱)
	if(style === 0 && resolveTaiyiYearBound(jopt && jopt.yearBound) === 'lunar'){
		return 0;
	}
	const gz = buildGanZhi(nongli || {});
	const zhi = DI_ZHI.indexOf(safeSecondChar(style === 0 ? gz.year : gz.day));
	if(zhi < 0){
		return 0;
	}
	const lunarYear = guessLunarYear(dateParts, nongli);
	let base;
	if(style === 0){
		base = 10153917 + lunarYear + (lunarYear < 0 ? 1 : 0);
	}else{
		base = 708010920 + dayDiffUTC(dateParts, 1900, 6, 19);
	}
	const found = [0, -1, 1, -2, 2].find((d)=>mod(base + d - 1 - zhi, 12) === 0);
	return found === undefined ? 0 : found;
}

// 年神虚星(五福 / 大游 / 小游)所用的「年」:与年计积年同一年口径(缺省随年柱立春换年;年月计交界选按农历时取农历年);
// 与后端 _taiyi_year 同口径
function taiyiYearOf(dateParts, nongli, jopt){
	return addDisplayYears(guessLunarYear(dateParts, nongli), pillarShift(0, dateParts, nongli, jopt));
}

// jopt:{ yearBound, dayConst }(见 TAIYI_YEAR_BOUND_OPTIONS / TAIYI_DAY_CONST_OPTIONS;缺 = 缺省档)
function getAccNum(style, tn, dateParts, nongli, jopt){
	const lunarYear = guessLunarYear(dateParts, nongli);
	const lunarMonth = lunarMonthOf(dateParts, nongli);
	const lunarDay = nongli && nongli.dayInt ? normalizeNum(nongli.dayInt, dateParts.day) : dateParts.day;
	const tndict = { 0: 10153917, 1: 1936557, 2: 10154193, 3: 10153917 };
	const tnc = tndict[tn] !== undefined ? tndict[tn] : tndict[0];
	if(style === 0){
		return tnc + lunarYear + (lunarYear < 0 ? 1 : 0) + pillarShift(0, dateParts, nongli, jopt);
	}
	if(style === 1){
		// 统宗「置所求积年减一,以十二乘之,为所求岁前天正十一月之积月」、太乙局「一年减一,以月法十二乘之……另加
		// 十一月、十二月、正月三数」:积月 = (年计积年 − 1) × 12 + 2 + 月柱自寅起的月序(寅 1 … 丑 12);月柱不可得才退回农历月
		// 年月计交界 = 按农历时:积年按农历年、月序按农历月(闰月同本月数),即原引擎取法
		const accyear = tnc + lunarYear + (lunarYear < 0 ? 1 : 0) + pillarShift(0, dateParts, nongli, jopt);
		const mz = resolveTaiyiYearBound(jopt && jopt.yearBound) === 'lunar' ? -1 : DI_ZHI.indexOf(safeSecondChar(buildGanZhi(nongli || {}).month));
		const m = mz >= 0 ? mod(mz - 2, 12) + 1 : lunarMonth;
		return (accyear - 1) * 12 + 2 + m;
	}
	if(style === 2){
		// 诸书积日都与日辰同步(同后端 accnum 注):金镜积日与日辰同步、与书中天监三年一例只差一天;统宗所给常数照字面推
		// 与日辰不同步、淘金歌无日计法,缺省(与日辰同步)两档取金镜之数;太乙局取以书中「天启三年十一月初八甲子日 积日 438301、阳遁三十七局」
		// 为锚的连续日数。四家日计逐日同局;太乙局与另三家八门等另按积数推的项目仍有别。
		// 日计积日 = 各派原常数时:统宗 708011105、金镜 708010920、淘金歌 697857188(原引擎所设;淘金歌书中本无日计法)
		// 照字面加日数、不对日辰;太乙局两档同锚(原引擎近似式不计农历月、与书中例差三局,不恢复)
		const diff = dayDiffUTC(dateParts, 1900, 6, 19);
		const literal = resolveTaiyiDayConst(jopt && jopt.dayConst) === 'literal';
		const configNum = tn === 3 ? 539280 : (literal ? ({ 0: 708011105, 1: 708010920, 2: 697857188 }[tn] || 708011105) : 708010920);
		const literalFree = literal && tn !== 3;   // 三家原常数照字面、不对日辰
		return configNum + diff + (literalFree ? 0 : pillarShift(2, dateParts, nongli, jopt));
	}
	if(style === 3){
		const diff = dayDiffUTC(dateParts, 1900, 12, 21);
		const configNum = 708011105 - ({ 0: 0, 1: 10153917, 2: 10153917, 3: 0 }[tn] || 0);
		const accday = configNum + diff;
		return ((accday - 1) * 12) + Math.floor((dateParts.hour + 1) / 2) + (tn !== 1 ? 1 : -11);
	}
	if(style === 4){
		const diff = dayDiffUTC(dateParts, 1900, 12, 21);
		const configNum = 708011105 - ({ 0: 0, 1: 10153917, 2: 10153917, 3: 0 }[tn] || 0);
		const accday = configNum + diff;
		return ((accday - 1) * 23) + (dateParts.hour * 10500) + (dateParts.minute + 1);
	}
	return lunarDay;
}

function normalizeJieqiName(jieqi){
	const map = { 驚蟄: '惊蛰', 穀雨: '谷雨', 處暑: '处暑' };
	return map[jieqi] || jieqi;
}

function getYinYang(style, jieqi, dayGan, timeZhi){
	if(style === 0 || style === 1 || style === 2 || style === 5){
		return '阳';
	}
	const jq = normalizeJieqiName(`${jieqi || ''}`);
	const winterPart = rotateFrom(JIEQI_ORDER, '冬至').slice(0, 12);
	const summerPart = rotateFrom(JIEQI_ORDER, '夏至').slice(0, 12);
	let season = '冬至';
	if(summerPart.indexOf(jq) >= 0){
		season = '夏至';
	}else if(winterPart.indexOf(jq) >= 0){
		season = '冬至';
	}
	if(style === 3){
		return season === '夏至' ? '阴' : '阳';
	}
	const dayIsYang = '甲丙戊庚壬'.indexOf(dayGan) >= 0;
	const inA = '申酉戌亥子丑'.indexOf(timeZhi) >= 0;
	if(season === '冬至'){
		if(dayIsYang){
			return inA ? '阳' : '阴';
		}
		return inA ? '阴' : '阳';
	}
	if(dayIsYang){
		return inA ? '阴' : '阳';
	}
	return inA ? '阳' : '阴';
}

function getKook(accNum, yinYang){
	const num = mod(accNum, 72) || 72;
	return {
		num,
		yinYang,
		text: `${yinYang === '阳' ? '阳遁' : '阴遁'}${toCnNum(num)}局`,
		year: ['理天', '理地', '理人'][(num - 1) % 3],
	};
}

function getTaiyiNum(yinYang, kookNum){
	const base = [];
	for(let i=0; i<10; i++){
		for(let j=0; j<3; j++){
			base.push(i);
		}
	}
	if(yinYang === '阳'){
		const one = base.slice(3, 15).concat(base.slice(18));
		return one.concat(one).concat(one)[kookNum - 1] || 0;
	}
	const rev = base.slice(0).reverse();
	const one = rev.slice(0, 12).concat(rev.slice(15, rev.length - 3));
	return one.concat(one).concat(one)[kookNum - 1] || 0;
}

function getTaiSui(style, gz){
	const map = { 0: gz.year, 1: gz.month, 2: gz.day, 3: gz.time, 4: gz.minute || gz.time, 5: gz.year };
	return safeSecondChar(map[style] || gz.year);
}

function getHeGod(taishui){
	return rotateFrom(DI_ZHI.slice(0).reverse(), '丑')[DI_ZHI.indexOf(taishui)] || '';
}

function getJiGod(yinYang, taishui){
	if(yinYang === '阳'){
		return rotateFrom(DI_ZHI.slice(0).reverse(), '寅')[DI_ZHI.indexOf(taishui)] || '';
	}
	return rotateFrom(DI_ZHI, '酉')[DI_ZHI.slice(0).reverse().indexOf(taishui)] || '';
}



function getSe(skyeyes, hegod, taishui){
	if(!skyeyes || !hegod || !taishui){
		return '';
	}
	const start = rotateFrom(GONG16_ORDER, hegod);
	const idx = start.indexOf(taishui);
	if(idx < 0){
		return '';
	}
	return rotateFrom(GONG16_ORDER, skyeyes)[idx] || '';
}

// 主客定算同一数法(《太乙淘金歌·主客定计》「依数筭来太乙前,亦如主客推之法」,《太乙秘书》「计算与主客算同」):
// 从目所在起,顺十六神数到太乙宫前一宫止;途经正宫加宫数,间神不计;目本身落在间神记一;目落在太乙宫取该宫数。
// 这套数法把立成表的主算、客算 144 局逐局复现。实现单源 = taiyiDuanfa.suanFrom(间辰加一)。
// 始击(客目):计神加和德(艮),顺行十六神,视天目所临之下(《太乙局·求客目》;阴遁同法),落间神照用。
// 计神随太岁(年 / 月 / 日 / 时 / 分支)变,始击随之;立成始击表 SF_LIST 按局数排(所设太岁 = 积数之支),
// 年 / 月 / 日 / 时计积数与历上之柱同步(pillarShift),逐局相同;分计常不合 —— 以此推为准,取不到才回落表
// (与后端 shiji_from_jigod 同一口径)。
export function deriveShiji(skyeyes, jigod){
	const w = GONG16_ORDER.indexOf(skyeyes), j = GONG16_ORDER.indexOf(jigod);
	if(w < 0 || j < 0){ return ''; }
	return GONG16_ORDER[(w + GONG16_ORDER.indexOf('艮') - j + 16) % 16];
}

// 客大将:客算尾数,零作五(与后端 away_general 同)
export function awayGeneralOf(awayCal){
	const v = mod(Number(awayCal) || 0, 10);
	return v === 0 ? 5 : v;
}

export function countSuanFromMu(mu, taiyiPalace){
	const v = suanFrom(mu, taiyiPalace, true);
	return v == null ? 0 : v;
}

export function findCal(yinYang, kookNum){
	return (yinYang === '阳' ? YANG_CAL : YIN_CAL)[kookNum - 1] || [0, 0, 0];
}

function num2gong(num){
	return { 1: '乾', 2: '午', 3: '艮', 4: '卯', 5: '中', 6: '酉', 7: '坤', 8: '子', 9: '巽' }[num] || '';
}

function getHomeGeneral(yinYang, kookNum){
	const c = findCal(yinYang, kookNum)[0] || 0;
	if(c < 10){ return c; }
	if(c % 10 === 0){ return 1; }
	if(c < 20){ return c - 10; }
	if(c < 30){ return c - 20; }
	if(c < 40){ return c - 30; }
	return 1;
}


function getSetGeneral(setCal){
	const v = mod(setCal, 10);
	return v === 0 ? 5 : v;
}

function getVGen(general){
	const v = mod(general * 3, 10);
	return v === 0 ? 5 : v;
}

function getCycleValue(arr, count){
	if(!arr || arr.length === 0){
		return '';
	}
	return arr[mod(count - 1, arr.length)] || '';
}

function getKingBase(accNum){
	let idx = Math.floor(mod(accNum + 250, 360) / 30);
	if(idx === 0){
		idx = 1;
	}
	return rotateFrom(DI_ZHI, '午')[idx - 1] || '';
}

function getFlyFu(accNum){
	return rotateFrom(DI_ZHI, '辰')[Math.floor((mod(accNum, 360) % 36) / 3) - 1] || '中';
}

// 五福:按「年」算(对齐后端 wufu_year),起乾序乾艮巽坤中=1,3,9,7,5,45 年/宫;返回宫数,外层 num2gong 包装不变。
export function getWufu(year){
	const a = 12607 + year + (year < 0 ? 1 : 0);
	return [1, 3, 9, 7, 5][Math.floor((((a % 225) + 225) % 225) / 45)];
}

function getKingFu(accNum){
	let v = mod(accNum, 20);
	if(v === 0){
		v = mod(divideFactor(accNum, 20), 20);
	}
	if(v > 16){
		v -= 16;
	}
	return rotateFrom(GONG16_ORDER, '戌')[v - 1] || '';
}

function getTaiJun(accNum){
	let v = mod(accNum, 4);
	if(v === 0){
		v = mod(divideFactor(accNum, 4), 4);
		return GONG16_ORDER[v - 1] || '';
	}
	return { 1: '子', 2: '午', 3: '卯', 4: '酉' }[v] || '';
}

function getFlyBird(accNum){
	const v = mod(accNum, 8);
	if(v === 0){
		return '坤';
	}
	return num2gong({ 1: 1, 2: 8, 3: 3, 4: 4, 5: 9, 6: 2, 7: 7, 8: 6 }[v]);
}

function getThreeWind(accNum){
	const v = mod(accNum, 9);
	if(v === 0){
		return mod(divideFactor(accNum, 9), 9) || 9;
	}
	return [7, 2, 6, 1, 3, 9, 4, 8][v - 1] || 1;
}

function getFiveWind(accNum){
	const v = mod(accNum, 29);
	if(v === 0){
		return mod(divideFactor(accNum, 29), 9) || 9;
	}
	const idx = v % 9 === 0 ? Math.floor(v / 9) : mod(v, 9);
	return [1, 3, 5, 7, 9, 2, 4, 6, 8][idx - 1] || 1;
}

function getEightWind(accNum){
	const v = mod(accNum, 9);
	if(v === 0){
		return mod(divideFactor(accNum, 9), 9) || 9;
	}
	const idx = v % 9 === 0 ? Math.floor(v / 9) : mod(v, 9);
	return [2, 3, 4, 6, 7, 8, 9, 1][idx - 1] || 1;
}

// 大游:按「年」算(对齐后端 bigyo_year),起七宫序 7,8,9,1,2,3,4,6(不入中5),36 年/宫;返回宫数。
export function getBigYo(year){
	const a = 12607 + year + (year < 0 ? 1 : 0);
	return [7, 8, 9, 1, 2, 3, 4, 6][Math.floor((((a % 4320) % 288 + 288) % 288) / 36)];
}

// 小游:按「年」算(对齐后端 smyo_year),演纪上元积年 2637+年,起一宫序 1,2,3,4,6,7,8,9(不入中5),3 年/宫;返回宫数。
export function getSmallYo(year){
	const a = 2637 + year + (year < 0 ? 1 : 0);
	return [1, 2, 3, 4, 6, 7, 8, 9][Math.floor((((a % 240) % 24 + 24) % 24) / 3)];
}

function normOptionSex(sex){
	return (sex === 0 || sex === '女') ? '女' : '男';
}

function normalizePalace(palace){
	return BRANCH_ALIAS[palace] || palace;
}

function calcJiyuan(style, accNum){
	if(style !== 0 && style !== 1 && style !== 2){
		return '';
	}
	let jiNum = accNum % 360 === 1 ? 1 : Math.floor((mod(accNum, 360) / 60) + 1);
	let yuanNum = Math.floor(mod(mod(mod(accNum, 360), 72), 24) / 3) || 1;
	if(jiNum > 6){ jiNum -= 6; }
	if(yuanNum > 6){ yuanNum -= 6; }
	const cnum = '一二三四五六';
	return `第${cnum[jiNum - 1] || '一'}纪第${cnum[yuanNum - 1] || '一'}元`;
}

// [择日宿主] 加性导出:改了 taiyiPalace 的调用方须同源重建 marks/palace16/branch12
// (只改 taiyiPalace 一键会让 gong16_has 与 taiyi_gong 互斥——审查实抓)。
export function buildPalaceMarks(pan){
	const marks = [
		{ label: '太乙', palace: pan.taiyiPalace },
		{ label: '文昌', palace: pan.skyeyes },
		{ label: '太岁', palace: pan.taishui },
		{ label: '合神', palace: pan.hegod },
		{ label: '计神', palace: pan.jigod },
		{ label: '始击', palace: pan.sf },
		{ label: '定目', palace: pan.se },
		{ label: '君基', palace: pan.kingbase },
		{ label: '臣基', palace: pan.officerbase },
		{ label: '民基', palace: pan.pplbase },
		{ label: '四神', palace: pan.fgd },
		{ label: '天乙', palace: pan.skyyi },
		{ label: '地乙', palace: pan.earthyi },
		{ label: '直符', palace: pan.zhifu },
		{ label: '飞符', palace: pan.flyfu },
		{ label: '主大', palace: pan.homeGeneralPalace },
		{ label: '主参', palace: pan.homeVGenPalace },
		{ label: '客大', palace: pan.awayGeneralPalace },
		{ label: '客参', palace: pan.awayVGenPalace },
		{ label: '定大', palace: pan.setGeneralPalace },	// 与后端 _build_palace_marks 同一张表(曾缺这两项,本地布神表与用户所见不一)
		{ label: '定参', palace: pan.setVGenPalace },
		{ label: '五福', palace: pan.wufuPalace },
		{ label: '帝符', palace: pan.kingfu },
		{ label: '太尊', palace: pan.taijun },
		{ label: '飞鸟', palace: pan.flybird },
		{ label: '三风', palace: pan.threewindPalace },
		{ label: '五风', palace: pan.fivewindPalace },
		{ label: '八风', palace: pan.eightwindPalace },
		{ label: '大游', palace: pan.bigyoPalace },
		{ label: '小游', palace: pan.smyoPalace },
	];
	const map16 = {};
	[...GONG16_ORDER, '中'].forEach((palace)=>{ map16[palace] = []; });
	const map12 = {};
	DI_ZHI.forEach((branch)=>{ map12[branch] = []; });
	marks.forEach((item)=>{
		if(!item.palace){
			return;
		}
		if(map16[item.palace]){
			map16[item.palace].push(item.label);
		}
		const branch = normalizePalace(item.palace);
		if(map12[branch]){
			map12[branch].push(item.label);
		}
	});
	return {
		marks,
		palace16: [...GONG16_ORDER, '中'].map((palace)=>({ palace, items: map16[palace] })),
		branch12: DI_ZHI.map((branch)=>({ branch, items: map12[branch] })),
	};
}

export function calcTaiyiPanFromKintaiyi(fields, nongli, options){
	const dateParts = parseDateTime(fields);
	if(!dateParts){
		return null;
	}
	const opt = options || {};
	const style = opt.style !== undefined ? opt.style : 3;
	const tn = opt.tn !== undefined ? opt.tn : 0;
	const styleForPan = style === 5 ? 3 : style;
	const tnForPan = style === 5 ? 0 : tn;
	const sex = normOptionSex(opt.sex);

	const gz = buildGanZhi(nongli || {});
	const currentJie = extractCurrentJieqi(nongli);
	const yinYang = getYinYang(styleForPan, currentJie, safeFirstChar(gz.day), safeSecondChar(gz.time));
	// 年月计交界 / 日计积日(命法 style 5 走时计,两项不涉)
	const jopt = { yearBound: style === 5 ? 'pillar' : resolveTaiyiYearBound(opt.yearBound), dayConst: resolveTaiyiDayConst(opt.dayConst) };
	const accNum = getAccNum(styleForPan, tnForPan, dateParts, nongli || {}, jopt);
	const kook = getKook(accNum, yinYang);

	const taishui = getTaiSui(styleForPan, gz);
	const hegod = getHeGod(taishui);
	const jigod = getJiGod(yinYang, taishui);
	const skyeyes = (yinYang === '阳' ? SKYEYES_YANG : SKYEYES_YIN)[kook.num - 1] || '';
	const sf = deriveShiji(skyeyes, jigod) || SF_LIST[kook.num - 1] || '';
	const taiyiNum = getTaiyiNum(yinYang, kook.num);
	// 🔴 落宫恒由太乙数派生:旧阳遁落宫表阴遁曾照抄 → 72/72 局「太乙数」与
	// 盘面「太乙」指向不同宫(掩迫挟提对/诸神之算/大限/数理全被污染)。阳遁下
	// num2gong(taiyiNum) 与旧表逐局全等(72/72 已验),字节零回归;阴遁按秘书归正。
	const taiyiPalace = num2gong(taiyiNum) || '';
	const se = getSe(skyeyes, hegod, taishui);

	// 主算与主大将同源立成表(文昌只随局数,表与从文昌起数逐局相同;对齐后端 find_cal[0])。
	// 定算从盘上的定目起数(与后端 set_cal 同一口径):定目随太岁(年 / 月 / 日 / 时 / 分支)变,
	// 立成表只按局数、默认太岁 = 该局对应的地支。年 / 月 / 日 / 时计积数与历上之柱同步,两者逐局相同;
	// 分计太岁取分钟干支、不随积数,查表会与盘上定目对不上。
	const homeCal = findCal(yinYang, kook.num)[0];
	// 客算从盘上的始击起数(《太乙局》「求客筭者,视始击所在,亦如主筭法」),与后端 away_cal 同口径
	const awayCal = (sf && countSuanFromMu(sf, taiyiPalace)) || findCal(yinYang, kook.num)[1];
	const setCal = (se && countSuanFromMu(se, taiyiPalace)) || findCal(yinYang, kook.num)[2];
	const homeGeneral = getHomeGeneral(yinYang, kook.num);
	const awayGeneral = awayGeneralOf(awayCal);
	const setGeneral = getSetGeneral(setCal);
	const homeVGen = getVGen(homeGeneral);
	const awayVGen = getVGen(awayGeneral);
	const setVGen = getVGen(setGeneral);

	const kingbase = getKingBase(accNum);
	const officerbase = getCycleValue(OFFICER_BASE, kook.num);
	const pplbase = getCycleValue(rotateFrom(DI_ZHI, '申'), kook.num);
	const fgd = getCycleValue(FOUR_GOD, kook.num);
	const skyyi = getCycleValue(SKY_YI, kook.num);
	const earthyi = getCycleValue(EARTH_YI, kook.num);
	const zhifu = getCycleValue(ZHI_FU, kook.num);
	const flyfu = getFlyFu(accNum);

	// 五福/大游/小游按「年」算(与后端 _taiyi_year 同口径);三/五/八风仍随当前位积数。
	const taiyiYear = taiyiYearOf(dateParts, nongli || {}, jopt);
	const wufuNum = getWufu(taiyiYear);
	const threewindNum = getThreeWind(accNum);
	const fivewindNum = getFiveWind(accNum);
	const eightwindNum = getEightWind(accNum);
	const bigyoNum = getBigYo(taiyiYear);
	const smyoNum = getSmallYo(taiyiYear);

	const pan = {
		style,
		styleForPan,
		tn,
		tnForPan,
		sex,
		zhao: sex === '女' ? '坤造' : '乾造',
		dateStr: dateParts.dateStr,
		timeStr: dateParts.timeStr,
		realSunTime: nongli ? (nongli.birth || '') : '',
		lunarText: nongli ? `${nongli.year || ''}年${leapPrefix(nongli)}${nongli.month || ''}${nongli.day || ''}` : '',
		jiedelta: nongli ? (nongli.jiedelta || '') : '',
		jieqi: currentJie,
		ganzhi: gz,
		accNum,
		jiyuan: calcJiyuan(styleForPan, accNum),
		// 三元(纪元推)是年计概念:时计/日计/月计盘 jiyuan 为空 → 择日「三元」判面恒不命中;按同盘年计积年另给一份纪元供其取用。
		jiyuanByYear: styleForPan === 0 ? calcJiyuan(0, accNum) : calcJiyuan(0, getAccNum(0, tnForPan, dateParts, nongli || {}, jopt)),
		kook,
		taishui,
		hegod,
		jigod,
		sf,
		skyeyes,
		se,
		taiyiNum,
		taiyiPalace,
		homeCal,
		awayCal,
		setCal,
		homeGeneral,
		homeVGen,
		awayGeneral,
		awayVGen,
		setGeneral,
		setVGen,
		kingbase,
		officerbase,
		pplbase,
		fgd,
		skyyi,
		earthyi,
		zhifu,
		flyfu,
		wufuNum,
		wufuPalace: num2gong(wufuNum),
		kingfu: getKingFu(accNum),
		taijun: getTaiJun(accNum),
		flybird: getFlyBird(accNum),
		threewindNum,
		threewindPalace: num2gong(threewindNum),
		fivewindNum,
		fivewindPalace: num2gong(fivewindNum),
		eightwindNum,
		eightwindPalace: num2gong(eightwindNum),
		bigyoNum,
		bigyoPalace: num2gong(bigyoNum),
		smyoNum,
		smyoPalace: num2gong(smyoNum),
		homeGeneralPalace: num2gong(homeGeneral),
		homeVGenPalace: num2gong(homeVGen),
		awayGeneralPalace: num2gong(awayGeneral),
		awayVGenPalace: num2gong(awayVGen),
		setGeneralPalace: num2gong(setGeneral),
		setVGenPalace: num2gong(setVGen),
		options: {
			styleLabel: getTaiyiStyleLabel(style),
			methodLabel: style === 5 ? '命法不适用' : getTaiyiAccumLabel(tnForPan),
			methodSource: style === 5 ? '命法不适用' : getTaiyiMethodSource(tnForPan),
			accumLabel: getTaiyiAccumLabel(tnForPan),
			sexLabel: sex,
		},
	};

	const marks = buildPalaceMarks(pan);
	pan.palaceMarks = marks.marks;
	pan.palace16 = marks.palace16;
	pan.branch12 = marks.branch12;
	return pan;
}

export function getTaiyiStyleLabel(value){
	const one = TAIYI_STYLE_OPTIONS.find((item)=>item.value === value);
	return one ? one.label : `${value}`;
}

export function getTaiyiAccumLabel(value){
	const one = TAIYI_ACCUM_OPTIONS.find((item)=>item.value === value);
	return one ? one.label : `${value}`;
}

export function buildTaiyiSnapshotLines(pan){
	if(!pan){
		return [];
	}
	const lines = [];
	if(pan._schoolNote){ lines.push(`流派覆盖：${pan._schoolNote}（其余从盘）`); }
	lines.push(`盘式：${pan.options ? pan.options.styleLabel : ''}`);
	lines.push(`古法公式：${pan.options ? (pan.options.methodLabel || pan.options.accumLabel) : ''}`);
	if(pan.options && pan.options.methodSource && pan.options.methodSource !== '命法不适用'){
		lines.push(`古法出处：${pan.options.methodSource}`);
	}
	if(pan.jiyuan){
		const _sy = computeSanyuan(pan);
		lines.push(`纪元：${pan.jiyuan}${_sy ? `·${_sy}` : ''}`);
	}
	lines.push(`局式：${pan.kook ? pan.kook.text : ''}（${pan.kook ? pan.kook.year : ''}）`);
	lines.push(`积数：${pan.accNum}`);
	lines.push(`太乙：${pan.taiyiPalace}宫（太乙数${pan.taiyiNum}）`);
	lines.push(`文昌：${pan.skyeyes} 始击：${pan.sf} 定目：${pan.se || '—'}`);
	lines.push(`太岁：${pan.taishui} 合神：${pan.hegod} 计神：${pan.jigod}`);
	lines.push(`主算：${pan.homeCal} 客算：${pan.awayCal} 定算：${pan.setCal}`);
	const _nayin = computeTaiyiNayin(pan);
	if(_nayin){ lines.push(`纳音：${_nayin.pillar}柱 ${_nayin.ganzhi}·${_nayin.nayin}`); }
	const _wzy = computeWuziyuan(pan);
	if(_wzy){ lines.push(`五子元：${_wzy}`); }
	const _he = computeHeShen(pan);
	if(_he && _he.he){ lines.push(`合神六合：合神${_he.hegod}·六合${_he.he}`); }
	const _shijing = computeShiJing(pan);
	if(_shijing){ lines.push(`十精(二目·八将)：${_shijing.map((it) => `${it.name}·${it.at}`).join(' ')}`); }
	const _shuli = computeTaiyiShuli(pan);
	if(_shuli){ lines.push(`数理(主/客/定算)：主[${_shuli.home.join('、')}] 客[${_shuli.away.join('、')}] 定[${_shuli.set.join('、')}]`); }
	const _geju = computeGeju(pan);
	const _victory = computeVictory(pan, _geju);
	if(_victory){ lines.push(`主客胜负：${_victory.side} — ${_victory.verdict}`); }
	lines.push(`格局：${_geju.length ? _geju.map((g) => `${g.name}(${g.text})`).join('；') : '无显著掩迫囚格对'}`);
	const _fenye = computeFenye(pan);
	if(_fenye && _fenye.taiyi){ lines.push(`分野占：太乙临${_fenye.taiyi.gong}${_fenye.taiyi.gua}·${_fenye.taiyi.zhou}(${_fenye.taiyi.men}·${_fenye.taiyi.qi})·主象${_fenye.taiyi.omen}${_fenye.shiji ? `；始击临${_fenye.shiji.zhou}` : ''}`); }
	const _alias = computeTaisuiAlias(pan);
	if(_alias){ lines.push(`太岁古名：${_alias}`); }
	const _shen = computeShenSuan(pan);
	if(_shen){ lines.push(`诸神之算：${Object.keys(_shen).map((k) => _shen[k] ? `${k}${_shen[k].value}[${(_shen[k].tags || []).join('、')}]` : '').filter(Boolean).join(' ')}`); }
	const _door = activeDoorJixiong(pan);
	if(_door){ lines.push(`值使门：${_door.door}门·${_door.jixiong}`); }
	const _ehui = computeEhui(pan);
	if(_ehui.length){ lines.push(`厄会：${_ehui.join('、')}`); }
	const _ly = computeLimitYun(pan);
	if(_ly){ lines.push(`限运：大限太乙临${_ly.daxian.at}(${_ly.daxian.span})、小限文昌临${_ly.xiaoxian.at}(${_ly.xiaoxian.span})、二限大游${_ly.erxian.dayou}/小游${_ly.erxian.xiaoyou}`); }
	lines.push(`主大/主参：${pan.homeGeneralPalace}/${pan.homeVGenPalace} 客大/客参：${pan.awayGeneralPalace}/${pan.awayVGenPalace}`);
	lines.push(`君臣民基：${pan.kingbase}/${pan.officerbase}/${pan.pplbase}`);
	lines.push(`四神/天乙/地乙/直符/飞符：${pan.fgd}/${pan.skyyi}/${pan.earthyi}/${pan.zhifu}/${pan.flyfu}`);
	lines.push(`五福/帝符/太尊/飞鸟：${pan.wufuPalace}/${pan.kingfu}/${pan.taijun}/${pan.flybird}`);
	lines.push(`三风/五风/八风：${pan.threewindPalace}/${pan.fivewindPalace}/${pan.eightwindPalace}`);
	lines.push(`大游/小游：${pan.bigyoPalace}/${pan.smyoPalace}`);
	return lines;
}

export function getTaiyiMethodSource(value){
	const one = TAIYI_METHOD_SOURCE_OPTIONS.find((item)=>item.value === value);
	return one ? one.source : '';
}
