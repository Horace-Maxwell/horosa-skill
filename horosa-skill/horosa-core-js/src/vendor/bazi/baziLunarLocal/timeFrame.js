// 八字本地引擎 · 时刻与坐标:经纬度解析、出生时刻拆分、真太阳时 / 平太阳时换算、按出生绝对时刻比交节的农历视图(年 / 月柱)与当地钟表坐标视图(起运 / 节后天数)、南半球月令对冲
// 从 baziLunarLocal.js 按职责拆出(门面保留原导入路径与对外导出;读源码的检查读「子模块 + 门面」全集,见 scripts/source-sets.json)。
import { parseDateParts } from '../dateStrSafe.js';
import { parseZoneHours, bjShiftMinutes, shiftSolarSeconds } from '../../utils/beijingTimeShift.js';
import { civilYmdExists, civilWallMs, civilPartsFromWallMs } from '../../utils/civilCalendar.js';
import { Solar, LunarUtil, EightChar, ShouXingUtil } from 'lunar-javascript';

// parseZoneHours / bjShiftMinutes / shiftSolarMinutes 已抽到 ./beijingTimeShift(与节气种子、河洛等同用一份)。

export function parseGeoDegrees(value, limit){
	if(value === undefined || value === null || value === ''){
		return null;
	}
	if(typeof value === 'number'){
		return Math.abs(value) <= limit ? value : null;
	}
	const text = `${value}`.trim().toLowerCase();
	const compass = text.match(/^(\d+(?:\.\d+)?)([ewns])(?:(\d+(?:\.\d+)?))?$/);
	if(compass){
		const deg = Number(compass[1]);
		const min = Number(compass[3] || 0);
		if(!Number.isFinite(deg) || !Number.isFinite(min)){
			return null;
		}
		const sign = compass[2] === 'w' || compass[2] === 's' ? -1 : 1;
		const result = sign * (deg + min / 60);
		return Math.abs(result) <= limit ? result : null;
	}
	const n = Number(text);
	return Number.isFinite(n) && Math.abs(n) <= limit ? n : null;
}

export function parseDateTime(params){
	const _dp = parseDateParts(`${params.date || ''}`) || {};
	const year = _dp.year, month = _dp.month, day = _dp.day;
	const [hour, minute, second] = `${params.time || '00:00:00'}`.split(':').map((item)=>Number(item));
	return {
		year,
		month,
		day,
		hour: Number.isFinite(hour) ? hour : 0,
		minute: Number.isFinite(minute) ? minute : 0,
		second: Number.isFinite(second) ? second : 0,
	};
}

// 均时差(视太阳时 − 平太阳时):太阳视黄经用排历库自带的行星级数算,加章动、光行差,化成赤经后与平太阳相减。
// 与星历表逐点比:1700–2050 年差不到 0.06 秒,公元前 500 – 公元 2500 年差不到 0.4 秒 —— 时辰、交节卡在哪一秒,
// 本地排的盘与后端排的盘说的是同一秒。(先前用的短级数差到 3 秒,公元前 2000 年差 17 秒。)
// 返回分钟(视−平,+=真太阳快);输入=UTC 毫秒。
export function equationOfTime(utcMs){
	return equationOfTimeAtJd(utcMs / 86400000 + 2440587.5);
}

const RAD = Math.PI / 180;
const EOT_FROM = -54786.5;   // 1850 年
const EOT_TO = 18262.5;      // 2050 年
const EOT_TERMS = 60;
// 平太阳赤经(度)。近两百年按世界时走(恒星时的定义式);更早更晚按历书时走 —— 平太阳时要一直跟着太阳,
// 不能把地球自转变慢的那几小时算进去;两头接缝处补一个常数,接得上
function meanSunNear(ut){
	return 280.46061837 + 36000.770053608 * ut + 0.000387933 * ut * ut - ut * ut * ut / 38710000;
}
function meanSunFar(t){
	return 280.46073853 + 36000.76982779 * t + 0.0003032028 * t * t + t * t * t / 49931000 - t * t * t * t / 153000000 - t * t * t * t * t / 200000000000;
}
const seam = (d)=>meanSunNear(d / 36525) - meanSunFar((d + ShouXingUtil.dtT(d)) / 36525);
const SEAM_FROM = seam(EOT_FROM);
const SEAM_TO = seam(EOT_TO);

// 太阳视黄经(弧度)与算均时差要用的几个量,同一趟算出
function sunAt(d){
	const t = (d + ShouXingUtil.dtT(d)) / 36525;
	const node = (125.04452 - 1934.136261 * t) * RAD;
	const sun = (280.4665 + 36000.7698 * t) * RAD;
	const moon = (218.3165 + 481267.8813 * t) * RAD;
	const dPsi = (-17.20 * Math.sin(node) - 1.32 * Math.sin(2 * sun) - 0.23 * Math.sin(2 * moon) + 0.21 * Math.sin(2 * node)) / 3600;
	const dEps = (9.20 * Math.cos(node) + 0.57 * Math.cos(2 * sun) + 0.10 * Math.cos(2 * moon) - 0.09 * Math.cos(2 * node)) / 3600;
	const eps = (23.4392911 - (46.8150 * t + 0.00059 * t * t - 0.001813 * t * t * t) / 3600 + dEps) * RAD;
	return { t, dPsi, eps, lon: ShouXingUtil.eLon(t, EOT_TERMS) + Math.PI + dPsi * RAD + ShouXingUtil.gxcSunLon(t) };
}

// 同上,输入儒略日(远端农历路径按儒略 / 格里历日序算出的时刻用它,与本地引擎同一公式)
export function equationOfTimeAtJd(jd){
	const d = jd - 2451545;
	const { t, dPsi, eps, lon } = sunAt(d);
	const ra = Math.atan2(Math.cos(eps) * Math.sin(lon), Math.cos(lon)) / RAD;
	const mean = d > EOT_FROM && d < EOT_TO ? meanSunNear(d / 36525) : meanSunFar(t) + (d < 0 ? SEAM_FROM : SEAM_TO);
	const deg = mean + dPsi * Math.cos(eps) - ra;
	return (((deg + 180) % 360 + 360) % 360 - 180) * 4;	// 度→分钟(1°=4min)
}

// 太阳此刻的视黄经(度,0–360;0 = 春分点)
export function sunLongitudeAt(utcMs){
	return ((sunAt(utcMs / 86400000 + 2440587.5 - 2451545).lon / RAD) % 360 + 360) % 360;
}

// 太阳离子午线多少度(格林尼治时角 + 经度;向西为正,0 = 正南正北那一刻)与赤纬
function sunHourAngle(utcMs, lonDeg){
	const d = utcMs / 86400000 + 2440587.5 - 2451545;
	const { dPsi, eps, lon } = sunAt(d);
	const ra = Math.atan2(Math.cos(eps) * Math.sin(lon), Math.cos(lon)) / RAD;
	const sidereal = meanSunNear(d / 36525) + dPsi * Math.cos(eps) + (d % 1) * 360;
	return { h: ((sidereal + lonDeg - ra + 180) % 360 + 360) % 360 - 180, decl: Math.asin(Math.sin(eps) * Math.sin(lon)) };
}

// 太阳中心在不在地平线上(只看几何位置,不计大气折射):与星历排盘判昼夜同一条式子,翻的是同一秒。极昼恒真、极夜恒假
export function sunAboveHorizon(utcMs, latDeg, lonDeg){
	const { h, decl } = sunHourAngle(utcMs, lonDeg);
	const x = -Math.tan(latDeg * RAD) * Math.tan(decl);
	return Math.abs(h) <= Math.acos(Math.max(-1, Math.min(1, x))) / RAD + 0.0003;
}

// 下一次太阳正中天或正在脚底的时刻(昼、夜各在这两刻最深;一昼或一夜再短也跨不过去)
export function nextSunTransit(utcMs, lonDeg){
	const { h } = sunHourAngle(utcMs, lonDeg);
	const left = 180 - ((h + 360) % 180);
	return utcMs + (left < 0.01 ? left + 180 : left) * 240000;
}

// 离最近一个交节还有多少秒(按太阳视黄经到 15° 整数倍算;只在交节前后用得准)
export function secondsFromSolarTerm(utcMs){
	const deg = sunAt(utcMs / 86400000 + 2440587.5 - 2451545).lon / RAD;
	const off = ((deg % 15) + 22.5) % 15 - 7.5;
	return Math.abs(off) * 87660;	// 太阳一天走约 0.9856°
}

export function applyApparentSolarTime(parts, params, quiet){
	// timeAlg=0 真太阳时（经度差 + 均时差 EoT）；timeAlg=3 平太阳时（仅经度差，去 EoT）；其余不调整。
	const alg = Number(params.timeAlg);
	if(alg !== 0 && alg !== 3){
		return parts;
	}
	// lon 缺失回退 gpsLon(曾有「只认 lon 键,缺失=真太阳静默不生效」的情形
	// 修法收编到源头;六壬工作台 geo 曾只发 gpsLon=整条校正静默跳过退化成钟表口径)。
	let lon = parseGeoDegrees(params.lon, 180);
	if(!Number.isFinite(lon)){
		lon = parseGeoDegrees(params.gpsLon, 180);
	}
	if(!Number.isFinite(lon)){
		// quiet:只为显示「真太阳时」那一行而算(调用方没选真太阳时档)—— 缺经度是常态,不报
		if(!quiet && !applyApparentSolarTime._warnedNoLon){
			applyApparentSolarTime._warnedNoLon = true;
			console.warn('[baziLunarLocal] 真太阳时档缺经度(lon/gpsLon 均无)：校正跳过，退化为钟表口径');
		}
		return parts;
	}
	const zoneHours = parseZoneHours(params.zone);
	// 民用日期不存在(1582-10-05 … 10-14 之类):不校正,原样交给历法引擎报错(与「直接时间」档同一结果)
	if(!civilYmdExists(parts.year, parts.month, parts.day)){
		return parts;
	}
	// 校正在民用历墙钟轴上做(civilCalendar 单源):1582-10-15 以前按儒略历(世纪年 2 月 29 日、1582-10-04 → 10-15 跨日都对),
	// 公元 1–99 年不会被当成 19xx;1582-10-15 以后与 Date.UTC 逐位相同。拆回年月日也走同一单源,不经 JS Date(外推格里历)。
	const wallMs = civilWallMs(parts.year, parts.month, parts.day, parts.hour, parts.minute, parts.second);
	const utcForEotMs = wallMs - zoneHours * 3600000;
	const ltcSeconds = (lon - zoneHours * 15) * 4 * 60;
	const eotSeconds = alg === 0 ? equationOfTime(utcForEotMs) * 60 : 0;
	const adjusted = civilPartsFromWallMs(wallMs + Math.round(ltcSeconds + eotSeconds) * 1000);
	return {
		year: adjusted.year,
		month: adjusted.month,
		day: adjusted.day,
		hour: adjusted.hour,
		minute: adjusted.minute,
		second: adjusted.second,
	};
}

export function solarFromParts(parts){
	return Solar.fromYmdHms(parts.year, parts.month, parts.day, parts.hour, parts.minute, parts.second);
}

// 年柱 / 月柱 / 交节距离(起运、节后天数)以出生的**绝对时刻**为准。lunar-javascript 的节气表按北京时间
// (UTC+8)排,非东八区若直接喂当地钟表,交节在当地钟表上偏「8 − 时区」小时(巴黎交节后 2 小时仍判上月)。
// 故另建一份「出生绝对时刻的北京时间」农历:年 / 月相关读取与上一节 / 下一节(折回当地钟表)取自它,
// 日 / 时与农历日期仍取出生时刻那份(真太阳时档即视时)。东八区且不做视时换算时原样返回 → 逐字节不变。
const ABS_TIME_LUNAR_GETTERS = [
	'getYearInGanZhiExact', 'getYearGanExact', 'getYearZhiExact', 'getYearGanIndexExact', 'getYearZhiIndexExact', 'getYearXunExact', 'getYearXunKongExact',
	'getMonthInGanZhiExact', 'getMonthGanExact', 'getMonthZhiExact', 'getMonthGanIndexExact', 'getMonthZhiIndexExact', 'getMonthXunExact', 'getMonthXunKongExact',
	'getJieQiTable',
	'getYearInGanZhiByLiChun', 'getYearGanByLiChun', 'getYearZhiByLiChun', 'getYearGanIndexByLiChun', 'getYearZhiIndexByLiChun', 'getYearShengXiaoByLiChun',
	'getYearShengXiaoExact',
];
const ABS_TIME_JIEQI_GETTERS = ['getPrevJie', 'getNextJie', 'getPrevJieQi', 'getNextJieQi', 'getPrevQi', 'getNextQi'];
// 南纬判定:纬度串带 s(33s52)/ 负的十进制纬度;缺纬度串时看数值 gpsLat。
export function isSouthLatitude(params){
	const v = parseGeoDegrees(params && params.lat, 90);
	if(Number.isFinite(v)){ return v < 0; }
	const g = parseGeoDegrees(params && params.gpsLat, 90);
	return Number.isFinite(g) && g < 0;
}
// 南半球月令「对冲」:月支取对冲之支(寅↔申 …),月干按年干五虎遁重起;胎元 / 命宫 / 大运等派生随之由 lunar-javascript 自算。
function flipMonthPillar(hybrid, base){
	const zhiIdx = (base.getMonthZhiIndexExact() + 6) % 12;
	const monthNum = (zhiIdx + 10) % 12 + 1;   // 寅 → 1 … 丑 → 12
	const ganIdx = ((hybrid.getYearGanIndexExact() % 5) * 2 + 2 + monthNum - 1) % 10;
	const gan = LunarUtil.GAN[ganIdx + 1];
	const zhi = LunarUtil.ZHI[zhiIdx + 1];
	const gz = gan + zhi;
	hybrid.getMonthZhiIndexExact = ()=>zhiIdx;
	hybrid.getMonthGanIndexExact = ()=>ganIdx;
	hybrid.getMonthZhiExact = ()=>zhi;
	hybrid.getMonthGanExact = ()=>gan;
	hybrid.getMonthInGanZhiExact = ()=>gz;
	hybrid.getMonthXunExact = ()=>LunarUtil.getXun(gz);
	hybrid.getMonthXunKongExact = ()=>LunarUtil.getXunKong(gz);
}
// 交节比较口径(八字左栏「交节比较」,值进 params.jieqiFrame;其余技法不传 = 缺省档):
//   apparent(缺省)= 选了真太阳时 / 平太阳时,就拿换算后的出生时刻去比节气表 —— 年柱、月柱、起运、节后天数都按视时,
//     这是传统排法(先把出生时间校成真太阳时,再整盘照排);
//   absolute = 拿出生的**绝对时刻**(当地钟表折到北京时间)比交节,视时只定日柱、时柱 —— 把交节看作与出生地无关的天文瞬间
//     (太阳视黄经到 15° 整数倍那一刻;国标 GB/T 33661—2017 以北京时间表示)。两档只在离时区中央经线远、又恰在交节前后出生时不同
//     (如乌鲁木齐 2024-02-04 17:30:真太阳时档 癸卯 乙丑、大运逆行;绝对时刻档 甲辰 丙寅、顺行)。直接时间档两档相同。
// rawSolar = 当地钟表那一刻;localSolar = 视时那一刻。不传 rawSolar = 真太阳时档(交节在视时坐标里比)。
function solarSecondsBetween(a, b){
	return a.subtract(b) * 86400 + (a.getHour() * 3600 + a.getMinute() * 60 + a.getSecond()) - (b.getHour() * 3600 + b.getMinute() * 60 + b.getSecond());
}
// jieShiftSecs = 节气按纬度平移的秒数(见 latitudeJieqiShiftDays;0 = 不平移)。节气整体推后 D,等价于拿「出生 − D」去比原节气表:
// 年 / 月读法取「出生 − D」那一刻,上一节 / 下一节取回来再加 D 折回出生所在的坐标 —— 起运时长、节后天数照常是「出生 − 交节」。
export function absoluteTimeLunar(localLunar, localSolar, zone, southFlip, rawSolar, jieShiftSecs){
	const shift = bjShiftMinutes(zone);
	const appSecs = rawSolar && rawSolar !== localSolar ? solarSecondsBetween(localSolar, rawSolar) : 0;   // 视时 − 钟表(秒)
	const latSecs = jieShiftSecs || 0;
	if(!shift && !appSecs && !southFlip && !latSecs){
		return localLunar;
	}
	const absMoved = shift || appSecs || latSecs;
	const bjLunar = absMoved ? shiftSolarSeconds(rawSolar || localSolar, shift * 60 - latSecs).getLunar() : localLunar;
	const hybrid = Object.create(localLunar);
	if(absMoved){
		ABS_TIME_LUNAR_GETTERS.forEach((name)=>{
			hybrid[name] = function(){ return bjLunar[name].apply(bjLunar, arguments); };
		});
		// 上一节 / 下一节:按绝对时刻取,交节时刻折回出生时刻所在的坐标(当地钟表再加视时差)——
		// 起运的时长与节后天数都是「出生 − 交节」,两头同一坐标,差值即绝对间隔
		const foldSecs = appSecs - shift * 60 + latSecs;
		const toLocalFrame = (jq)=>{
			if(!jq || !jq.getSolar){ return jq; }
			const local = shiftSolarSeconds(jq.getSolar(), foldSecs);
			const view = Object.create(jq);
			view.getSolar = function(){ return local; };
			return view;
		};
		ABS_TIME_JIEQI_GETTERS.forEach((name)=>{
			if(typeof bjLunar[name] === 'function'){
				hybrid[name] = function(){ return toLocalFrame(bjLunar[name].apply(bjLunar, arguments)); };
			}
		});
	}
	if(southFlip){
		flipMonthPillar(hybrid, bjLunar);
	}
	let eightChar = null;
	hybrid.getEightChar = function(){
		if(!eightChar){ eightChar = EightChar.fromLunar(hybrid); }
		return eightChar;
	};
	return hybrid;
}

// 「当地钟表」坐标下的农历视图:出生取钟表那一刻,年 / 月读法与上一节 / 下一节按绝对时刻取、交节时刻折回当地钟表。
// 起运(三日一岁、一时辰十日 —— 两头各取时辰序号再相减)、「某节后第 N 天」、月律分野的节后天数都在这里算:
// 两头同一个钟,结果不随时间算法变(视时只定日柱、时柱)。若放在视时坐标里比,时辰的切分随算法移动,起运会差一个时辰(±10 日)。
// southFlip:南半球月令对冲同样作用在这里(大运从月柱推,月柱对冲后首运随之换)。
export function clockFrameLunar(rawSolar, zone, southFlip, jieShiftSecs){
	const shift = bjShiftMinutes(zone);
	const latSecs = jieShiftSecs || 0;
	const rawLunar = rawSolar.getLunar();
	if(!shift && !southFlip && !latSecs){ return rawLunar; }
	const moved = shift || latSecs;
	const bjLunar = moved ? shiftSolarSeconds(rawSolar, shift * 60 - latSecs).getLunar() : rawLunar;
	const view = Object.create(rawLunar);
	if(moved){
		ABS_TIME_LUNAR_GETTERS.forEach((name)=>{
			view[name] = function(){ return bjLunar[name].apply(bjLunar, arguments); };
		});
		const toClock = (jq)=>{
			if(!jq || !jq.getSolar){ return jq; }
			const local = shiftSolarSeconds(jq.getSolar(), -shift * 60 + latSecs);
			const v = Object.create(jq);
			v.getSolar = function(){ return local; };
			return v;
		};
		ABS_TIME_JIEQI_GETTERS.forEach((name)=>{
			if(typeof bjLunar[name] === 'function'){
				view[name] = function(){ return toClock(bjLunar[name].apply(bjLunar, arguments)); };
			}
		});
	}
	if(southFlip){
		flipMonthPillar(view, bjLunar);   // 年干已按绝对时刻取,再改写月柱读法
	}
	return view;
}

export function resolveJieqiFrame(params){
	return params && params.jieqiFrame === 'absolute' ? 'absolute' : 'apparent';
}

// 「节气按纬度调整」(八字左栏「节气」,记录字段 adjustJieqi = 1 才生效)平移的天数,与计算服务 BaZi.jieqiShiftDays 同式:
//   北纬 (纬度 − 35) × 2 天、南纬 (纬度 + 35) × 2 天(北纬 40° → 节气整体推后 10 天;北纬 30° → 提前 10 天;
//   南纬 40° → 提前 10 天);纬度在南北回归线(±23.5°)以内或极圈(±66.5°)以外不调。正数 = 节气推后。
//   以北纬 35° 为不动点(与早先版本计算服务的实现同式;未查到古书出处)。缺纬度 = 不调。
export function latitudeJieqiShiftDays(params){
	if(!params || Number(params.adjustJieqi) !== 1){ return 0; }
	let lat = parseGeoDegrees(params.lat, 90);
	if(!Number.isFinite(lat)){ lat = parseGeoDegrees(params.gpsLat, 90); }
	if(!Number.isFinite(lat)){ return 0; }
	if((lat < 23.5 && lat > -23.5) || lat > 66.5 || lat < -66.5){ return 0; }
	return lat < 0 ? (lat + 35) * 2 : (lat - 35) * 2;
}

// 按交节比较口径取三样:baziLunar(年 / 月柱读法)、frameLunar + frameSolar(起运、「某节后第 N 天」、月律分野节后天数
// 所在的坐标:两头必须同一个钟)。
//   absolute:年 / 月按绝对时刻;交节距离在当地钟表坐标里比(clockFrameLunar)—— 不随时间算法变。
//   apparent:年 / 月与交节距离都在视时坐标里比(出生取视时、交节折回当地钟表),与 11-30 之前的排法逐项相同。
// shiftDays:节气按纬度平移的天数(latitudeJieqiShiftDays;两档都作用在年 / 月读法与上一节 / 下一节上)。
export function jieqiFrameViews(lunar, solar, rawSolar, zone, southFlip, frame, shiftDays){
	const latSecs = Math.round((shiftDays || 0) * 86400);
	if(frame === 'absolute'){
		return {
			baziLunar: absoluteTimeLunar(lunar, solar, zone, southFlip, rawSolar, latSecs),
			frameLunar: clockFrameLunar(rawSolar, zone, southFlip, latSecs),
			frameSolar: rawSolar,
		};
	}
	const baziLunar = absoluteTimeLunar(lunar, solar, zone, southFlip, undefined, latSecs);
	return { baziLunar, frameLunar: baziLunar, frameSolar: solar };
}
