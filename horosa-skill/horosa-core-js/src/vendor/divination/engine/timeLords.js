// 时主推运(time lords)纯函数:Profection 小限(年/月/日) / Firdaria 法达(大运+子运,夜序两制) /
// ZR(Zodiacal Releasing)L1+L2(含解结与峰期)。传统时主推运术。
// 择日与本命合参:当前年主星/运主星在事盘有力者尤佳。
import { SIGNS, SIGN_ORDER } from '../data/signs.js';

// 'YYYY-MM-DD' → {y,m,d};失败 null
export function parseYmd(str){
	const m = /^\s*(-?\d{1,4})-(\d{1,2})-(\d{1,2})/.exec(String(str || ''));
	if(!m) return null;
	return { y: parseInt(m[1], 10), m: parseInt(m[2], 10), d: parseInt(m[3], 10) };
}

// 整数周岁(按公历生日是否已过)
export function ageAt(birthStr, onStr){
	const b = parseYmd(birthStr); const o = parseYmd(onStr);
	if(!b || !o) return null;
	let age = o.y - b.y;
	if(o.m < b.m || (o.m === b.m && o.d < b.d)) age -= 1;
	return age >= 0 ? age : null;
}

// Profection 小限:年宫 = (age mod 12)+1(自命宫顺数)
export function profectionHouse(age){
	return ((age % 12) + 12) % 12 + 1;
}

// Firdaria 75 年表:昼盘自太阳起,夜盘自月亮起(含二交点,合 75 年循环)
export const FIRDARIA_DAY = [
	['sun', 10], ['venus', 8], ['mercury', 13], ['moon', 9], ['saturn', 11],
	['jupiter', 12], ['mars', 7], ['north_node', 3], ['south_node', 2],
];
export const FIRDARIA_NIGHT = [
	['moon', 9], ['saturn', 11], ['jupiter', 12], ['mars', 7], ['north_node', 3],
	['south_node', 2], ['sun', 10], ['venus', 8], ['mercury', 13],
];

// 夜序单源:缺省(未传 / 'nodes_end')= 二交点缀于七曜之末(原序);'nodes_after_mars' = 交点承火星后(拉丁传本)。昼盘恒 FIRDARIA_DAY。
export function firdariaSeq(isDiurnal, nightOrder){
	if(isDiurnal){ return FIRDARIA_DAY; }
	return nightOrder === 'nodes_after_mars' ? FIRDARIA_NIGHT : FIRDARIA_NIGHT_NODES_END;
}
export function firdariaAt(age, isDiurnal, nightOrder){
	if(age === null || age === undefined || age < 0) return null;
	const seq = firdariaSeq(isDiurnal, nightOrder);
	let t = age % 75;
	for(let i = 0; i < seq.length; i++){
		if(t < seq[i][1]){
			const from = age - t;
			return { lord: seq[i][0], years: seq[i][1], from, to: from + seq[i][1] };
		}
		t -= seq[i][1];
	}
	return null;
}

// ZR 小年表(黄道释放各座主星年数)
export const ZR_YEARS = {
	aries: 15, taurus: 8, gemini: 20, cancer: 25, leo: 19, virgo: 20,
	libra: 8, scorpio: 15, sagittarius: 12, capricorn: 27, aquarius: 30, pisces: 12,
};

// ZR L1:自福点星座起顺行连续期;返回 {sign, lord, from, to}(age 以「释放年」计,见 zrYearsAt)。与 zrL1AtF 同一实现(旧名保留)
export function zrL1At(fortuneSign, age){
	return zrL1AtF(fortuneSign, age);
}

// ── R2 扩展:月限/日限、法达子期与夜序两制、ZR L2+解结+峰期、回归常数 ─────────────

// 公历 → JDN(整数;现代日期域;不走 Date.UTC 以避 proleptic 口径坑)
export function gregorianJdn(y, m, d){
	const a = Math.floor((14 - m) / 12);
	const yy = y + 4800 - a;
	const mm = m + 12 * a - 3;
	return d + Math.floor((153 * mm + 2) / 5) + 365 * yy + Math.floor(yy / 4) - Math.floor(yy / 100) + Math.floor(yy / 400) - 32045;
}
export function jdnOfYmd(str){
	const p = parseYmd(str);
	return p ? gregorianJdn(p.y, p.m, p.d) : null;
}
// 分数年龄(回归年 365.2425);无效/倒挂返回 null
export function fractionalAge(birthStr, onStr){
	const a = jdnOfYmd(birthStr); const b = jdnOfYmd(onStr);
	if(a === null || b === null || b < a) return null;
	return (b - a) / 365.2425;
}
// 黄道释放的「年」是 360 日:一级期一单位 360 日、二级期一单位 30 日(与后端 zreleasing、黄道星释页同一口径;
// 依据:黄道释放通行讲法按 360 日年 / 30 日月起算;Valens《Anthologies》IV 同把年数折成 360 日)。
// 此前择日合参按回归年 365.2425 日折算(一级期还用整数周岁),约四成日子的二级期与黄道星释页对不上。
export const ZR_YEAR_DAYS = 360;
export function zrYearsAt(birthStr, onStr){
	const a = jdnOfYmd(birthStr); const b = jdnOfYmd(onStr);
	if(a === null || b === null || b < a) return null;
	return (b - a) / ZR_YEAR_DAYS;
}
// 释放年数 → 回归年龄(只用于给人看的「x 岁」)
export function zrYearsToAge(y){ return y * ZR_YEAR_DAYS / 365.2425; }

// 月限/日限:自年限宫起每月(≈30.44日)进一宫;日限≈2.5日/宫(月限宫内细分)。
// 返回 {annual, monthly, daily, monthsSinceBirthday};无效返回 null。
export function profectionMD(birthStr, onStr){
	const b = parseYmd(birthStr); const o = parseYmd(onStr);
	const age = ageAt(birthStr, onStr);
	if(!b || !o || age === null) return null;
	const annual = profectionHouse(age);
	// 最近一次生日(年限起点)
	let by = o.y;
	if(o.m < b.m || (o.m === b.m && o.d < b.d)) by -= 1;
	// 年限起点 = 当年生日;当年没有这一天(2-29 生人逢平年)才落到当月末日。此前一律截到 28 日:29-31 日生人的月限 / 日限提前 1~3 天换宫
	const leap = (by % 4 === 0 && by % 100 !== 0) || by % 400 === 0;
	const monthDays = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][b.m - 1] || 28;
	const days = jdnOfYmd(onStr) - gregorianJdn(by, b.m, Math.min(b.d, monthDays));
	if(days === null || days < 0) return null;
	const months = Math.max(0, Math.min(11, Math.floor(days / 30.4375)));
	const monthly = ((annual - 1 + months) % 12) + 1;
	const daysIntoMonth = days - months * 30.4375;
	const daily = ((monthly - 1 + Math.max(0, Math.floor(daysIntoMonth / 2.5))) % 12) + 1;
	return { annual, monthly, daily, monthsSinceBirthday: months };
}

// 法达夜序两制:FIRDARIA_NIGHT=交点承火星之后(拉丁传本);FIRDARIA_NIGHT_NODES_END=二交点缀于七曜之末(原序,起为缺省)。
export const FIRDARIA_NIGHT_NODES_END = [
	['moon', 9], ['saturn', 11], ['jupiter', 12], ['mars', 7], ['sun', 10],
	['venus', 8], ['mercury', 13], ['north_node', 3], ['south_node', 2],
];
// 子期环=迦勒底降序(自日起表即是):主期均分七段,自主期主星起循环;交点期不分子期。
const FIRDARIA_SUB_RING = ['sun', 'venus', 'mercury', 'moon', 'saturn', 'jupiter', 'mars'];
export function firdariaSubAt(ageF, isDiurnal, nightOrder){
	if(ageF === null || ageF === undefined || ageF < 0) return null;
	const seq = firdariaSeq(isDiurnal, nightOrder);   // 与 firdariaAt 同一序表(此前大运恒承火星后、子运随开关 → 同盘两序)
	let t = ageF % 75;
	let from = ageF - t;
	for(let i = 0; i < seq.length; i++){
		if(t < seq[i][1]){
			const major = { lord: seq[i][0], years: seq[i][1], from, to: from + seq[i][1] };
			if(major.lord === 'north_node' || major.lord === 'south_node'){
				return { major, sub: null };   // 交点期不分子期(通行)
			}
			const subLen = major.years / 7;
			const idx = Math.max(0, Math.min(6, Math.floor((ageF - from) / subLen)));
			const start = FIRDARIA_SUB_RING.indexOf(major.lord);
			return {
				major,
				sub: {
					lord: FIRDARIA_SUB_RING[(start + idx) % 7], idx: idx + 1, years: subLen,
					from: from + idx * subLen, to: from + (idx + 1) * subLen,
				},
			};
		}
		t -= seq[i][1];
		from += seq[i][1];
	}
	return null;
}

// ZR:L1(分数年)+L2(月;各座年数改读为月)+解结(某级跑满一周回起座→跳对座,同一上级期内只跳一次)+峰期
// (释放所至之座为福点之角座——福点本座或其 4/7/10 座)。lotSign = 释放点之座(福点或精神点);
// peakSign = 量峰期的参照座,缺省同 lotSign —— 从精神点释放时峰期仍按福点量(黄道释放通行讲法:
// 从精神点释放时看的仍是福点的峰期),调用方传福点之座。
export function zrL1AtF(lotSign, ageF){
	if(!lotSign || !SIGNS[lotSign] || ageF === null || ageF === undefined || ageF < 0) return null;
	let idx = SIGN_ORDER.indexOf(lotSign);
	if(idx < 0) return null;
	let from = 0;
	for(let guard = 0; guard < 40; guard++){
		const sg = SIGN_ORDER[idx % 12];
		const span = ZR_YEARS[sg];
		if(ageF < from + span){ return { sign: sg, lord: SIGNS[sg].domicile, from, to: from + span }; }
		from += span;
		idx += 1;
	}
	return null;
}
export function zrL2At(lotSign, ageF, peakSign){
	const l1 = zrL1AtF(lotSign, ageF);
	if(!l1) return null;
	const startIdx = SIGN_ORDER.indexOf(l1.sign);
	// 进入 L1 的月数:释放年 = 日数 / 360,二级期边界在整 30 日上 —— (日数/360 − 起)×12 在边界上可能差一个浮点末位(14.999…)
	// 而落回上一子期;离整数 1e-9 月以内的按整数算(与按整日数 (日 − 起×360)/30 取同一边)
	const monthsRaw = (ageF - l1.from) * 12;
	const monthsInto = Math.abs(monthsRaw - Math.round(monthsRaw)) < 1e-9 ? Math.round(monthsRaw) : monthsRaw;
	const l1Months = (l1.to - l1.from) * 12;
	let cur = startIdx;
	let acc = 0;
	let loosedBond = false;
	let steps = 0;
	for(let guard = 0; guard < 60; guard++){
		const sg = SIGN_ORDER[cur % 12];
		const span = ZR_YEARS[sg];   // 月
		if(monthsInto < acc + span){
			const lotIdx = SIGN_ORDER.indexOf(peakSign && SIGNS[peakSign] ? peakSign : lotSign);
			const offL2 = ((cur % 12) - lotIdx + 12) % 12;
			const offL1 = (startIdx - lotIdx + 12) % 12;
			return {
				l1,
				// 子期序列在 L1 期满处截断(各座月数之和 211 月,多半长过 L1):最后一段止于 L1 期末,标 truncated
				l2: { sign: sg, lord: SIGNS[sg].domicile, fromMonths: acc, toMonths: Math.min(acc + span, l1Months), truncated: acc + span > l1Months },
				loosedBond,
				l1Peak: offL1 % 3 === 0,
				l2Peak: offL2 % 3 === 0,
			};
		}
		acc += span;
		steps += 1;
		let next = (cur + 1) % 12;
		if(!loosedBond && steps >= 12 && next === startIdx){
			// 解结:跑满一周将回起座 → 跳至对座续行;之后再回起座照常进入,不再跳(与后端 zreleasing 同一规则)
			next = (startIdx + 6) % 12;
			loosedBond = true;
		}
		cur = next;
	}
	return null;
}

// 回归周期常数(择日合参用):日返≈365.25 日;月返=27.3 恒星月(还度),勿与 29.5 朔望月混。
export const SOLAR_RETURN_DAYS = 365.25;
export const LUNAR_RETURN_DAYS = 27.321661;

export default { ageAt, profectionHouse, firdariaAt, zrL1At, profectionMD, firdariaSubAt, zrL2At };
