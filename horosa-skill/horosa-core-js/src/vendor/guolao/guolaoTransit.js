// 七政四余 行运(洞微大限 / 小限 / 月限 / 童限)纯前端 compute —— 据古籍 §10 确切口径,从命宫地支 + 太阳躔度 + 岁数派生。
// 零后端、零 Java、additive 零回归(作为现「古度限度法」之外的可选行运法)。中性词。
import { DONGWEI_PALACE_YEARS } from './guolaoData.js';

const ZHI = '子丑寅卯辰巳午未申酉戌亥'.split('');
// 十二宫逆布名序(§7.2):命宫起逆布 —— 小限 age 序(出生当年命宫、二岁财帛、三岁兄弟…)即此序(§10.2)。
const PALACE_NAMES_REVERSE = ['命宫', '财帛', '兄弟', '田宅', '男女', '奴仆', '妻妾', '疾厄', '迁移', '官禄', '福德', '相貌'];

function ziIndex(zi){ const s = String(zi || ''); for(let i = 0; i < s.length; i++){ const k = ZHI.indexOf(s[i]); if(k >= 0){ return k; } } return -1; }

// 洞微大限:命宫这一限就是童限,走到「出限」那一岁为止,接着行相貌、福德、官禄……(次序与年数见 DONGWEI_PALACE_YEARS)。
// 《星学大成》起大限例:太阳在翼十度「即十三岁出童限入寅二十三……」—— 十三岁离开命宫,相貌十年到二十三。
// 出限虚岁 = 10 + 太阳宫内度/3 + 生月/12(节气月 寅=1…丑=12;不取整,早则十一岁、晚则二十岁)。
// 例:太阳宫内 19.5°、八月生 → 17.17(17 岁 2 月),命宫扣 16.5 年、每年行 30/16.5 ≈ 1.82°。
// birthMonthSeq 缺省 0 = 生月不明,不加这一项。逐宫吊度:每年 30/宫年数,入度 = 太阳宫内度。
export function computeDongwei(sunLonInSign, birthMonthSeq){
	const inSign = Number.isFinite(Number(sunLonInSign)) ? ((Number(sunLonInSign) % 30) + 30) % 30 : 0;
	const monthSeq = Number.isFinite(Number(birthMonthSeq)) ? Number(birthMonthSeq) : 0;
	const lifeYears = 10 + inSign / 3;
	const startAge = lifeYears + monthSeq / 12;
	const r2 = (x)=> Math.round(x * 100) / 100;
	let acc = 1;
	let entryDeg = inSign;
	const rows = [];
	DONGWEI_PALACE_YEARS.forEach(([palace, fixed], i)=>{
		const years = i === 0 ? lifeYears : fixed;
		const end = i === 0 ? startAge : acc + years;
		const perYearDeg = 30 / years;   // 每年吊度
		const diaodu = [];
		for(let y = 0; acc + y < end - 1e-9; y++){
			diaodu.push({ age: r2(acc + y), deg: r2(((entryDeg + perYearDeg * y) % 30 + 30) % 30) });
		}
		rows.push({ index: i + 1, palace, years: r2(years), fromAge: r2(acc), toAge: r2(end),
			perYearDeg: Math.round(perYearDeg * 1000) / 1000, entryDeg: r2(entryDeg), diaodu });
		entryDeg = ((entryDeg + perYearDeg * years) % 30 + 30) % 30;   // 链式:下一宫入度
		acc = end;
	});
	return { startAge: r2(startAge), rows, totalSpan: r2(acc - 1) };
}

// 小限(§10.2):生年支加命宫逆数;age1=命宫宫支,逐年逆行一宫(12年一轮)。宫名按逆布序。
export function computeXiaoxian(mingZhi, age){
	const mi = ziIndex(mingZhi);
	const a = Math.max(1, Number(age) || 1);
	if(mi < 0){ return null; }
	const k = (a - 1) % 12;
	return { age: a, palaceZi: ZHI[((mi - k) % 12 + 12) % 12], palaceName: PALACE_NAMES_REVERSE[k] };
}

// 月限:「小限宫中起生月」,往后每月逆退一宫(《星学大成》卷三)。
// 一年十二个月逐月排出(节气月,寅=正月):到了生月才换今年的小限宫;生月以前仍从去年的小限宫接着数
// (与「概览」里那一格月限同一算法,见 guolaoMoiraTables monthLimitBranch)。
export function computeYuexianYear(mingZhi, age, birthMonth){
	const mi = ziIndex(mingZhi);
	const a = Math.max(1, Math.floor(Number(age) || 1));
	const b = Number(birthMonth);
	if(mi < 0 || !(b >= 1 && b <= 12)){ return []; }
	return Array.from({ length: 12 }, (_, x)=>{
		const month = x + 1;
		const steps = month >= b ? (a - 1) + (month - b) : Math.max(0, a - 2) + (12 + month - b);
		const k = steps % 12;
		return { month, palaceZi: ZHI[((mi - k) % 12 + 12) % 12], palaceName: PALACE_NAMES_REVERSE[k] };
	});
}

// 童限(§10.2):一命二财三疾四妻五福 顺排;出童限年 ≈ 逆数至太阳交中气(三日一年)+ 基数。
// 太阳交中气:中气为黄经 15° 整数倍;逆数 = 太阳黄经距上一中气度数 ≈ 天数(太阳约 1°/日)。
// 基数分歧(古籍 ch.4 作者三页论辩,坊间排盘软件即出 9 岁/10 岁两版;PDF 主张「虚十上本生度起行、早不过十一晚不过二十」):
//   tong10=通行十年(默认·现状零回归) / gu9=古九岁 / xu11=虚十一(PDF 早不过11晚不过20,加界钳)。基准之争(命宫躔度 vs 太阳中气)留作后续,此处先把「基数」分歧做成可选。
const TONGXIAN_PALACES = ['命宫', '财帛', '疾厄', '妻妾', '福德'];
export function computeTongxian(sunLon, baseVariant){
	const lon = Number(sunLon);
	const backDeg = Number.isFinite(lon) ? (((lon % 15) + 15) % 15) : 0;   // 距上一中气(15°)度数≈天数
	const v = (baseVariant === 'gu9' || baseVariant === 'xu11') ? baseVariant : 'tong10';
	const base = v === 'gu9' ? 9 : (v === 'xu11' ? 11 : 10);   // 三日一年 + 基数(派别分歧)
	let exitAge = backDeg / 3 + base;
	if(v === 'xu11'){ exitAge = Math.min(20, Math.max(11, exitAge)); }   // PDF「早不过十一、晚不过二十」界钳
	return { palaces: TONGXIAN_PALACES.slice(), exitAge: Math.round(exitAge * 10) / 10, backDays: Math.round(backDeg * 10) / 10, baseVariant: v };
}
