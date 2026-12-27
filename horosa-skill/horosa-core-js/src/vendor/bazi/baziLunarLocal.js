import { Solar, LunarUtil, Lunar, LunarMonth, EightChar } from 'lunar-javascript';
import '../utils/lunarSharedTables.js';
import { onceOf, lazyValue } from '../utils/lazyValue.js';
import { baziLocalFastEnabled, fourPillarLazyEnabled } from '../utils/perfFlags.js';
import { isLunarJsYearReliable, lunarDomainNotice } from './lunarDomainGuard.js';
import { lunarYearSafe } from '../utils/lunarText.js';
import { NaYin } from './ZWConst.js';
import { calcFourPillarShenSha } from './baziShenShaLocal.js';
import { computeWuxingStrength } from './baziWuxing.js';
import { computeFenYe } from './baziFenYe.js';
import { computeGejuYongShen } from './baziGejuYongShen.js';
import { computeMangPai } from './baziMangPai.js';
import { civilMonthDays } from '../utils/civilCalendar.js';
import { bjShiftMinutes, shiftSolarMinutes } from '../utils/beijingTimeShift.js';
import { resolveAfter23NewDay, resolveLateZiHourUseNextDay } from '../utils/dayBoundaryResolve.js';
import { parseDateTime, equationOfTime, applyApparentSolarTime, solarFromParts, isSouthLatitude, resolveJieqiFrame, jieqiFrameViews, latitudeJieqiShiftDays } from './baziLunarLocal/timeFrame.js';
export { parseGeoDegrees, equationOfTimeAtJd, isSouthLatitude, latitudeJieqiShiftDays } from './baziLunarLocal/timeFrame.js';

const GANS = ['甲', '乙', '丙', '丁', '戊', '己', '庚', '辛', '壬', '癸'];
const ZHIS = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];

// 纳音长生：纳音五行在各地支的十二长生（子→亥序），供八字各视图(旧版界面 / 古式表 / 细盘 / 大运)显示「纳音·长生」。
// 与后端 wuxingphase.json「纳音{五行}_{支}」逐项一致（土从水土同长生）。纳音末字即其五行（如「天河水」→水）。
// 注：细盘「星运」= 日干十二长生、「自坐」= 本柱干自坐长生，均走 getSelfZuo，与此纳音长生无关。
const NAYIN_PHASE = {
	木: ['沐浴', '冠带', '临官', '帝旺', '衰', '病', '死', '墓', '绝', '胎', '养', '长生'],
	火: ['胎', '养', '长生', '沐浴', '冠带', '临官', '帝旺', '衰', '病', '死', '墓', '绝'],
	土: ['帝旺', '衰', '病', '死', '墓', '绝', '胎', '养', '长生', '沐浴', '冠带', '临官'],
	金: ['死', '墓', '绝', '胎', '养', '长生', '沐浴', '冠带', '临官', '帝旺', '衰', '病'],
	水: ['帝旺', '衰', '病', '死', '墓', '绝', '胎', '养', '长生', '沐浴', '冠带', '临官'],
};
function naYinPhase(naying, zhi){
	if(!naying || !zhi){ return ''; }
	const el = naying.charAt(naying.length - 1);
	const zi = ZHIS.indexOf(zhi);
	const row = NAYIN_PHASE[el];
	return (row && zi >= 0) ? row[zi] : '';
}

// ── 与 Java 权威 wuxingphase.json 三表逐格全等(360 格对拍金标锁):
//   0 火土同  :全干不分阴阳(阴干随其阳干搭档同起同顺),土随火(戊己与丙丁同起寅顺)
//   1 水土同  :同上不分阴阳,但土(戊己)寄水从申起顺(off=4)
//   2 阳顺阴逆:阳干顺、阴干逆(= lunar.js 现状口径)
// 曾为半截接线:档0 与档2 恒等、档1 只动戊己(乙丁辛癸仍逆)——主盘/细盘上 0↔2 死档对、
// 档1 名不副实(与 Java 三档真分裂成双端两口径)。P012 时代「档0 不覆盖」golden 锚锚住的是错值,
// 按「golden 是法律,错了重生成」纪律更新;档2 恒 = lunar 原值(byte-perfect 锚转移到此档)。
const CHANG_SHENG_SEQ = ['长生', '沐浴', '冠带', '临官', '帝旺', '衰', '病', '死', '墓', '绝', '胎', '养'];
const SHUITU_EARTH_OFFSET = 4;   // 水土同:戊/己 长生在申(zhiIdx 8)顺行 → off=4(申=(4+8)%12=0=长生)
const YIN_YANG_PAIR = { 乙: '甲', 丁: '丙', 己: '戊', 辛: '庚', 癸: '壬' };   // 阴干→阳干搭档(不分阴阳档随之起顺)
export function changShengOf(gan, zhi, phaseType){
	if(!gan || !zhi){ return ''; }
	const bv = ZHIS.indexOf(zhi);
	if(bv < 0){ return ''; }
	const pt = Number(phaseType);
	if(pt === 0 || pt === 1){
		const base = YIN_YANG_PAIR[gan] || gan;
		let off = LunarUtil.CHANG_SHENG_OFFSET && LunarUtil.CHANG_SHENG_OFFSET[base];
		if(off === undefined){ return ''; }
		if(pt === 1 && base === '戊'){ off = SHUITU_EARTH_OFFSET; }
		return CHANG_SHENG_SEQ[((off + bv) % 12 + 12) % 12] || '';
	}
	// 档2/缺参:阳顺阴逆(= lunar 原式,byte-perfect)
	const sv = GANS.indexOf(gan) + 1;
	const off = LunarUtil.CHANG_SHENG_OFFSET && LunarUtil.CHANG_SHENG_OFFSET[gan];
	if(sv < 1 || off === undefined){ return ''; }
	let i = off + (((sv - 1) % 2 === 0) ? bv : -bv);
	i = ((i % 12) + 12) % 12;
	return (LunarUtil.CHANG_SHENG && LunarUtil.CHANG_SHENG[i]) || '';
}

// 天干在地支的十二长生。星运=日干vs各支;自坐=本柱干vs本柱支。
// [B 三档接活] 第三参 phaseType:缺省(全部旧调用)= 阳顺阴逆旧口径,字节零回归;
// 显式传 0/1/2 则按三派统一内核(细盘/快照星运·自坐行随「长生」档跟随)。
export function getSelfZuo(gan, zhi, phaseType){
	if(phaseType === undefined || phaseType === null){
		return changShengOf(gan, zhi, 2);
	}
	return changShengOf(gan, zhi, phaseType);
}

// 四柱「星运」(日元十二长生 diShi)按 phaseType 覆盖:档2/缺参恒返 fallback(= lunar 原值,byte-perfect);
// 档0/1 走统一内核(阳干在档0 下与 fallback 同值=幂等覆盖,阴干/档1 土干真变)。
export function resolveDiShiByPhaseType(dayGan, zhi, phaseType, fallback){
	const pt = Number(phaseType);
	if(pt !== 0 && pt !== 1){
		return fallback;
	}
	return changShengOf(dayGan, zhi, pt) || fallback;
}

// 地支藏干 + 相对日干十神（供流年/大运列就地补算，与四柱同口径）。
export function hiddenStemsOf(zhi, dayGan){
	const list = (LunarUtil.ZHI_HIDE_GAN && LunarUtil.ZHI_HIDE_GAN[zhi]) || [];
	return list.map((g)=>({ cell: g, relative: shortShiShen(LunarUtil.SHI_SHEN[`${dayGan}${g}`]) }));
}
// 旬空（空亡）：按干支所在旬。
export function xunKongOf(ganzi){
	return (ganzi && LunarUtil.getXunKong ? LunarUtil.getXunKong(ganzi) : '') || '';
}

const GAN_ELEMENT = {
	甲: 'Wood', 乙: 'Wood',
	丙: 'Fire', 丁: 'Fire',
	戊: 'Earth', 己: 'Earth',
	庚: 'Metal', 辛: 'Metal',
	壬: 'Water', 癸: 'Water',
};

const ZHI_ELEMENT = {
	寅: 'Wood', 卯: 'Wood',
	巳: 'Fire', 午: 'Fire',
	辰: 'Earth', 戌: 'Earth', 丑: 'Earth', 未: 'Earth',
	申: 'Metal', 酉: 'Metal',
	亥: 'Water', 子: 'Water',
};

const SHI_SHEN_SHORT = {
	比肩: '比',
	劫财: '劫',
	食神: '食',
	伤官: '伤',
	偏财: '才',
	正财: '财',
	七杀: '杀',
	正官: '官',
	偏印: '枭',
	正印: '印',
	日主: '日元',
};

const GAN_HE_RULES = [
	{ key: '甲己合土', cells: ['甲', '己'] },
	{ key: '乙庚合金', cells: ['乙', '庚'] },
	{ key: '丙辛合水', cells: ['丙', '辛'] },
	{ key: '丁壬合木', cells: ['丁', '壬'] },
	{ key: '戊癸合火', cells: ['戊', '癸'] },
];

const GAN_CONG_RULES = [
	{ key: '甲庚冲', cells: ['甲', '庚'] },
	{ key: '乙辛冲', cells: ['乙', '辛'] },
	{ key: '丙壬冲', cells: ['丙', '壬'] },
	{ key: '丁癸冲', cells: ['丁', '癸'] },
];

const ZHI_HE6_RULES = [
	{ key: '子丑合土', cells: ['子', '丑'] },
	{ key: '寅亥合木', cells: ['寅', '亥'] },
	{ key: '卯戌合火', cells: ['卯', '戌'] },
	{ key: '辰酉合金', cells: ['辰', '酉'] },
	{ key: '巳申合水', cells: ['巳', '申'] },
	{ key: '午未合土', cells: ['午', '未'] },
];

// 六合化神单一来源:细盘等显示层从这里取([支, 支, 化神五行])
export const ZHI_LIUHE_PAIRS = ZHI_HE6_RULES.map((r)=>[r.cells[0], r.cells[1], r.key.charAt(r.key.length - 1)]);

const ZHI_HE3_RULES = [
	{ key: '申子辰合水', cells: ['申', '子', '辰'] },
	{ key: '亥卯未合木', cells: ['亥', '卯', '未'] },
	{ key: '寅午戌合火', cells: ['寅', '午', '戌'] },
	{ key: '巳酉丑合金', cells: ['巳', '酉', '丑'] },
];

const ZHI_HUI_RULES = [
	{ key: '寅卯辰会木', cells: ['寅', '卯', '辰'] },
	{ key: '巳午未会火', cells: ['巳', '午', '未'] },
	{ key: '申酉戌会金', cells: ['申', '酉', '戌'] },
	{ key: '亥子丑会水', cells: ['亥', '子', '丑'] },
];

const ZHI_CONG_RULES = [
	{ key: '子午冲', cells: ['子', '午'] },
	{ key: '丑未冲', cells: ['丑', '未'] },
	{ key: '寅申冲', cells: ['寅', '申'] },
	{ key: '卯酉冲', cells: ['卯', '酉'] },
	{ key: '辰戌冲', cells: ['辰', '戌'] },
	{ key: '巳亥冲', cells: ['巳', '亥'] },
];

const ZHI_XING_RULES = [
	{ key: '寅巳申三刑', cells: ['寅', '巳', '申'] },
	{ key: '丑戌未三刑', cells: ['丑', '戌', '未'] },
	{ key: '子卯刑', cells: ['子', '卯'] },
	{ key: '辰辰自刑', cells: ['辰', '辰'] },
	{ key: '午午自刑', cells: ['午', '午'] },
	{ key: '酉酉自刑', cells: ['酉', '酉'] },
	{ key: '亥亥自刑', cells: ['亥', '亥'] },
];

const ZHI_CUAN_RULES = [
	{ key: '子未穿', cells: ['子', '未'] },
	{ key: '丑午穿', cells: ['丑', '午'] },
	{ key: '寅巳穿', cells: ['寅', '巳'] },
	{ key: '卯辰穿', cells: ['卯', '辰'] },
	{ key: '申亥穿', cells: ['申', '亥'] },
	{ key: '酉戌穿', cells: ['酉', '戌'] },
];

const ZHI_PO_RULES = [
	{ key: '子酉破', cells: ['子', '酉'] },
	{ key: '丑辰破', cells: ['丑', '辰'] },
	{ key: '寅亥破', cells: ['寅', '亥'] },
	{ key: '卯午破', cells: ['卯', '午'] },
	{ key: '巳申破', cells: ['巳', '申'] },
	{ key: '未戌破', cells: ['未', '戌'] },
];

const TRIGRAMS = {
	乾: { name: '乾', yao: [1, 1, 1] },
	兑: { name: '兑', yao: [1, 1, 0] },
	离: { name: '离', yao: [1, 0, 1] },
	震: { name: '震', yao: [1, 0, 0] },
	巽: { name: '巽', yao: [0, 1, 1] },
	坎: { name: '坎', yao: [0, 1, 0] },
	艮: { name: '艮', yao: [0, 0, 1] },
	坤: { name: '坤', yao: [0, 0, 0] },
};

// 卦释配卦(与计算服务 gua.json 同一张表):天干按纳甲 ——《欽定協紀辨方書》卷一〈納甲〉「震納庚。巽納辛。坎納戊。離納己。
// 艮納丙。兌納丁」,乾納甲壬、坤納乙癸;地支按二十四方位 ——《御定星歷考原》卷一〈二十四方位〉「戌乾亥也壬子癸也丑艮寅也
// 甲卯乙也辰巽巳也丙午丁也未坤申也庚酉辛也」。
const GAN_GUA = {
	甲: TRIGRAMS.乾, 乙: TRIGRAMS.坤, 丙: TRIGRAMS.艮, 丁: TRIGRAMS.兑, 戊: TRIGRAMS.坎,
	己: TRIGRAMS.离, 庚: TRIGRAMS.震, 辛: TRIGRAMS.巽, 壬: TRIGRAMS.乾, 癸: TRIGRAMS.坤,
};

const ZHI_GUA = {
	子: TRIGRAMS.坎, 丑: TRIGRAMS.艮, 寅: TRIGRAMS.艮, 卯: TRIGRAMS.震, 辰: TRIGRAMS.巽, 巳: TRIGRAMS.巽,
	午: TRIGRAMS.离, 未: TRIGRAMS.坤, 申: TRIGRAMS.坤, 酉: TRIGRAMS.兑, 戌: TRIGRAMS.乾, 亥: TRIGRAMS.乾,
};
// 干支 → 卦名(与计算服务 gua.json「干支」逐项相同,合同测试核对)
export const BAZI_GANZHI_GUA_NAMES = Object.freeze(Object.fromEntries([...Object.entries(GAN_GUA), ...Object.entries(ZHI_GUA)].map(([k, v])=>[k, v.name])));

// 卦释配卦另一种取法(八字左栏「卦释配卦」= fangwei;缺省 najia 即上面的纳甲表):天干按方位 —— 甲乙震、丙丁离、
// 庚辛兑、壬癸坎,戊己无定位、寄四维看季节:月令在寅至未(春夏)戊寄巽、己寄坤,在申至丑(秋冬)戊寄乾、己寄艮;
// 胎元的戊己按胎元自己的地支看(命宫 / 身宫看月令)。地支两种取法同为二十四方位。与计算服务 gua.json「干支方位」同一张表(合同测试核对)。
const GAN_GUA_FANGWEI = { 甲: TRIGRAMS.震, 乙: TRIGRAMS.震, 丙: TRIGRAMS.离, 丁: TRIGRAMS.离, 庚: TRIGRAMS.兑, 辛: TRIGRAMS.兑, 壬: TRIGRAMS.坎, 癸: TRIGRAMS.坎 };
const SPRING_SUMMER_ZHI = { 寅: 1, 卯: 1, 辰: 1, 巳: 1, 午: 1, 未: 1 };
export function resolveGuaScheme(v){ return v === 'fangwei' ? 'fangwei' : 'najia'; }
export function fangweiGanGuaName(gan, seasonZhi){
	if(gan === '戊'){ return SPRING_SUMMER_ZHI[seasonZhi] ? '巽' : '乾'; }
	if(gan === '己'){ return SPRING_SUMMER_ZHI[seasonZhi] ? '坤' : '艮'; }
	const t = GAN_GUA_FANGWEI[gan];
	return t ? t.name : '';
}

function shortShiShen(label){
	return SHI_SHEN_SHORT[label] || label || '';
}

function polarFromGan(gan){
	const idx = GANS.indexOf(gan);
	return idx >= 0 && idx % 2 === 0 ? 'Positive' : 'Negative';
}

function polarFromZhi(zhi){
	const idx = ZHIS.indexOf(zhi);
	return idx >= 0 && idx % 2 === 0 ? 'Positive' : 'Negative';
}

function emptyGods(){
	return {
		goodGods: [],
		neutralGods: [],
		badGods: [],
		taisuiGods: [],
	};
}

function makeStem(gan, relative){
	return {
		...emptyGods(),
		cell: gan || '',
		element: GAN_ELEMENT[gan] || '',
		polar: polarFromGan(gan),
		relative: shortShiShen(relative),
		gua: GAN_GUA[gan] || TRIGRAMS.乾,
	};
}

function makeBranch(zhi, relative){
	return {
		...emptyGods(),
		cell: zhi || '',
		element: ZHI_ELEMENT[zhi] || '',
		polar: polarFromZhi(zhi),
		relative: shortShiShen(relative),
		gua: ZHI_GUA[zhi] || TRIGRAMS.坤,
	};
}

// 爻数组(自初至上,1=阳) → 八卦对象。三爻一组按 TRIGRAMS 的 yao 顺序反查。
function trigramOfYao(three){
	const keys = Object.keys(TRIGRAMS);
	for(let i = 0; i < keys.length; i++){
		const t = TRIGRAMS[keys[i]];
		if(t.yao[0] === three[0] && t.yao[1] === three[1] && t.yao[2] === three[2]){
			return t;
		}
	}
	return TRIGRAMS.乾;
}

function guaFromYao(yao){
	const down = trigramOfYao(yao.slice(0, 3));
	const up = trigramOfYao(yao.slice(3, 6));
	const name = `${up.name}${down.name}`;
	return { name, abrname: name, desc: '', url: '', yao: yao.slice() };
}

function makeGua(gan, zhi, upOverride){
	const up = upOverride || GAN_GUA[gan] || TRIGRAMS.乾;
	const down = ZHI_GUA[zhi] || TRIGRAMS.坤;
	const yao = [...down.yao, ...up.yao];
	const name = `${up.name}${down.name}`;
	return {
		name,
		abrname: name,
		desc: '',
		url: '',
		yao,
	};
}

// 互卦:下互=爻2·3·4、上互=爻3·4·5(与 guice/core/guiceGuaBian.huGua 同口径)。
function makeHuGua(yao){
	if(!Array.isArray(yao) || yao.length !== 6){ return null; }
	const xia = yao.slice(1, 4);
	const shang = yao.slice(2, 5);
	return guaFromYao([...xia, ...shang]);
}

// 旁通(错卦):全爻反转。
function makeTongGua(yao){
	if(!Array.isArray(yao) || yao.length !== 6){ return null; }
	return guaFromYao(yao.map((b)=>(b ? 0 : 1)));
}

function makeStarChargerFromSolar(solar){
	if(!solar || !solar.getLunar){
		return null;
	}
	try{
		const lunar = solar.getLunar();
		const name = lunar && lunar.getXiu ? lunar.getXiu() : '';
		if(!name){
			return null;
		}
		const luck = lunar.getXiuLuck ? lunar.getXiuLuck() : '';
		const song = lunar.getXiuSong ? lunar.getXiuSong() : '';
		return {
			name,
			luck,
			event: [luck ? `${luck}宿` : '', song].filter(Boolean).join('。'),
		};
	}catch(e){
		return null;
	}
}

// 脱句柄版：按 (年, 出生月, 出生日) 安全取该公历年的 Solar（逐字等价 safeSolarAtYear）。
function safeSolarAtYearMD(year, birthMonth, birthDay){
	const month = Number.isFinite(birthMonth) ? birthMonth : 7;
	const day = Number.isFinite(birthDay) ? birthDay : 1;
	for(let d = day; d >= 1; d--){
		try{
			return Solar.fromYmd(year, month, d);
		}catch(e){
			// Try the previous day for leap-day and month-edge cases.
		}
	}
	return Solar.fromYmd(year, 7, 1);
}

function safeSolarAtYear(year, baseSolar){
	const month = baseSolar && baseSolar.getMonth ? baseSolar.getMonth() : 7;
	const day = baseSolar && baseSolar.getDay ? baseSolar.getDay() : 1;
	return safeSolarAtYearMD(year, month, day);
}

// 脱句柄版：按公历年补算「值年星宿」（28 宿），与 buildDirection/buildSmallDirection 内
// makeStarChargerFromSolar(safeSolarAtYear(year, birthSolar)) 逐字等价。供 starCharger 惰性化后
// legacy 消费端（MainDirection/SmallDirection/MDSYear）在 null 时按公历年 on-demand 补算。
export function buildStarChargerForYear(year, birthMonth, birthDay){
	if(!Number.isFinite(year)){
		return null;
	}
	return makeStarChargerFromSolar(safeSolarAtYearMD(year, birthMonth, birthDay));
}

function makeRelationItem(pillar, zhu){
	const source = pillar || {};
	return {
		cell: source.cell || '',
		zhu: zhu || source.zhu || '',
		polar: source.polar,
		element: source.element,
		relative: source.relative,
	};
}

function collectRelationSources(four, part){
	const keys = [
		['year', '年'],
		['month', '月'],
		['day', '日'],
		['time', '时'],
		['tai', '胎'],
		['ming', '命'],
		['shen', '身'],
	];
	return keys.map(([key, label])=>{
		const item = four && four[key] ? four[key] : {};
		const node = part === 'stem' ? item.stem : item.branch;
		return makeRelationItem(node, label);
	}).filter((item)=>item.cell);
}

function relationMapByRules(items, rules, minUniqueCount){
	const result = {};
	rules.forEach((rule)=>{
		const matched = [];
		const requiredCount = {};
		rule.cells.forEach((cell)=>{
			requiredCount[cell] = (requiredCount[cell] || 0) + 1;
		});
		Object.keys(requiredCount).forEach((cell)=>{
			const found = items.filter((item)=>item.cell === cell);
			if(found.length >= requiredCount[cell]){
				matched.push(...found);
			}
		});
		const need = minUniqueCount || rule.cells.length;
		const matchedUniqueCount = Array.from(new Set(matched.map((item)=>item.cell))).length;
		const selfRule = Object.keys(requiredCount).length === 1 && rule.cells.length > 1;
		if((selfRule && matched.length >= rule.cells.length) || (!selfRule && matchedUniqueCount >= need)){
			result[rule.key] = matched;
		}
	});
	return result;
}

function nameTwoBranchXing(map){
	const out = {};
	Object.keys(map || {}).forEach((key)=>{
		const rule = ZHI_XING_RULES.find((r)=>r.key === key);
		const cells = Array.from(new Set((map[key] || []).map((it)=>it && it.cell))).filter(Boolean);
		if(rule && rule.cells.length === 3 && cells.length === 2){
			const ordered = rule.cells.filter((c)=>cells.indexOf(c) >= 0);
			out[`${ordered.join('')}相刑（${key}之二支）`] = map[key];
		}else{
			out[key] = map[key];
		}
	});
	return out;
}

function buildStemBranchRelations(four){
	const stems = collectRelationSources(four, 'stem');
	const branches = collectRelationSources(four, 'branch');
	return {
		ganHe: relationMapByRules(stems, GAN_HE_RULES),
		ganCong: relationMapByRules(stems, GAN_CONG_RULES),
		ziHe6: relationMapByRules(branches, ZHI_HE6_RULES),
		ziHe3: relationMapByRules(branches, ZHI_HE3_RULES, 2),
		ziHui: relationMapByRules(branches, ZHI_HUI_RULES),
		// 三刑两两相刑即成立(《三命通會》卷二〈論三刑〉:巳中之丙刑申中之庚、申中之庚刑寅中之甲),与细盘逐对判、「拱」两支即列同口径;
		// 只到两支时写「巳申相刑(寅巳申三刑之二支)」,不让人读成三刑已全
		ziXing: nameTwoBranchXing(relationMapByRules(branches, ZHI_XING_RULES, 2)),
		ziCong: relationMapByRules(branches, ZHI_CONG_RULES),
		ziCuan: relationMapByRules(branches, ZHI_CUAN_RULES),
		ziPo: relationMapByRules(branches, ZHI_PO_RULES),
	};
}

// 两人之间(跨盘)的干支对照:与本盘「刑冲合会」同一套规则表,不另抄一份。
// 逐对判:天干五合 / 相冲;地支六合 / 三合(两支同局,与本盘「两支即列」同口径)/ 六冲 / 相刑(三刑任两支、子卯、同支自刑)/ 六害(穿)。
// 返回 [{ kind, key }]:kind 与本盘关系键同名(ganHe / ganCong / ziHe6 / ziHe3 / ziCong / ziXing / ziCuan),key = 规则名。
function pairRuleHits(a, b, groups){
	const out = [];
	if(!a || !b){ return out; }
	groups.forEach(([kind, rules])=>{
		rules.forEach((rule)=>{
			const cells = rule.cells;
			const hit = cells.length === 2
				? ((cells[0] === a && cells[1] === b) || (cells[0] === b && cells[1] === a))
				: (a !== b && cells.indexOf(a) >= 0 && cells.indexOf(b) >= 0);
			if(hit){ out.push({ kind, key: rule.key }); }
		});
	});
	return out;
}
export function pairStemRelations(a, b){
	return pairRuleHits(a, b, [['ganHe', GAN_HE_RULES], ['ganCong', GAN_CONG_RULES]]);
}
export function pairBranchRelations(a, b){
	return pairRuleHits(a, b, [['ziCong', ZHI_CONG_RULES], ['ziHe6', ZHI_HE6_RULES], ['ziHe3', ZHI_HE3_RULES], ['ziXing', ZHI_XING_RULES], ['ziCuan', ZHI_CUAN_RULES]]);
}
// 两组地支合起来才齐的三合局 / 三会局 / 三刑:三支齐全、任一方自己凑不齐(两人各出至少一支)。
// listA / listB = [{ cell, label }];返回 [{ kind, key, fromA, fromB }](fromA / fromB = 该方出的那几项)。
export function crossBranchFormations(listA, listB){
	const A = (Array.isArray(listA) ? listA : []).filter((x)=>x && x.cell);
	const B = (Array.isArray(listB) ? listB : []).filter((x)=>x && x.cell);
	const has = (list, c)=>list.some((x)=>x.cell === c);
	const out = [];
	[['ziHe3', ZHI_HE3_RULES], ['ziHui', ZHI_HUI_RULES], ['ziXing', ZHI_XING_RULES]].forEach(([kind, rules])=>{
		rules.forEach((rule)=>{
			const cells = rule.cells;
			if(cells.length !== 3){ return; }
			if(!cells.every((c)=>has(A, c) || has(B, c))){ return; }
			if(cells.every((c)=>has(A, c)) || cells.every((c)=>has(B, c))){ return; }
			out.push({ kind, key: rule.key, fromA: A.filter((x)=>cells.indexOf(x.cell) >= 0), fromB: B.filter((x)=>cells.indexOf(x.cell) >= 0) });
		});
	});
	return out;
}

function makePillar(label, ganzi, data){
	const gan = `${ganzi || ''}`.charAt(0);
	const zhi = `${ganzi || ''}`.charAt(1);
	const hidden = data.hideGan || [];
	const hiddenRel = data.hideRel || [];
	const gua64 = makeGua(gan, zhi);
	// 🔴 互卦/旁通曾与本卦同一表达式(三行并排显示恒同一卦);现按真定义算:
	// 互=爻234/345、旁通=错卦全爻反转(与 guice 引擎同口径)。
	const huGua = makeHuGua(gua64.yao) || gua64;
	return {
		...emptyGods(),
		zhu: label,
		ganzi,
		ganZhi: ganzi,
		stem: makeStem(gan, data.stemRel),
		branch: makeBranch(zhi, hiddenRel[0] || data.branchRel),
		stemInBranch: hidden.map((item, idx)=>makeStem(item, hiddenRel[idx])),
		naying: data.nayin || NaYin[ganzi] || '',
		nayingPhase: naYinPhase(data.nayin || NaYin[ganzi], zhi),
		ganziPhase: data.diShi || '',
		xunEmpty: data.xunKong || '',
		zhiStarGod: { gua: '' },
		gua64,
		huGua,
		tongGua: makeTongGua(gua64.yao) || gua64,
		huGuaUp: GAN_GUA[gan] || TRIGRAMS.乾,
		huGuaDown: ZHI_GUA[zhi] || TRIGRAMS.坤,
	};
}

function pillarFromGanzi(label, ganzi, dayGan){
	const gan = `${ganzi || ''}`.charAt(0);
	const zhi = `${ganzi || ''}`.charAt(1);
	const hideGan = (LunarUtil.ZHI_HIDE_GAN && LunarUtil.ZHI_HIDE_GAN[zhi]) || [];
	const hideRel = hideGan.map((item)=>shortShiShen(LunarUtil.SHI_SHEN[`${dayGan}${item}`]));
	return makePillar(label, ganzi, {
		stemRel: shortShiShen(LunarUtil.SHI_SHEN[`${dayGan}${gan}`]),
		hideGan,
		hideRel,
		nayin: LunarUtil.NAYIN && LunarUtil.NAYIN[ganzi] ? LunarUtil.NAYIN[ganzi] : NaYin[ganzi],
		xunKong: LunarUtil.getXunKong ? LunarUtil.getXunKong(ganzi) : '',
	});
}

// 一柱的内容只由(柱名, 干支, 日干)决定:一张盘的流年 / 小运 / 流月三百多格里,同一组合反复出现,跨盘更是如此。
// 按这三样记住,取用时给一层新对象 —— 顶层键(神煞、卦、四吉四凶)可以各自改写,里层对象(干、支、藏干、卦)共用、只读。
// 组合总数有限(柱名 7 × 干支 60 × 日干 10),留个上限只防干支缺失时的零散键。
const PILLAR_MEMO_MAX = 4800;
const pillarMemo = new Map();
const pillarStats = { built: 0 };
export function baziPillarStats(){ return { ...pillarStats }; }
function sharedPillarFromGanzi(label, ganzi, dayGan){
	const key = `${label}|${ganzi}|${dayGan}`;
	let base = pillarMemo.get(key);
	if(!base){
		base = pillarFromGanzi(label, ganzi, dayGan);
		pillarStats.built += 1;
		if(process.env.NODE_ENV === 'test'){ freezeInside(base); }   // 测试里冻住里层:有谁改写共用对象,当场报错
		if(pillarMemo.size >= PILLAR_MEMO_MAX){ pillarMemo.clear(); }
		pillarMemo.set(key, base);
	}
	const out = Object.assign({}, base);   // 不写成展开:产物里展开会编成逐键定义,一张盘三百多格就是近一毫秒
	out.goodGods = [];
	out.neutralGods = [];
	out.badGods = [];
	out.taisuiGods = [];
	return out;
}
function freezeInside(obj){
	Object.keys(obj).forEach((k)=>{
		const v = obj[k];
		if(v && typeof v === 'object' && !Object.isFrozen(v)){
			Object.freeze(v);
			freezeInside(v);
		}
	});
}
// 本次计算用哪一个造柱函数(开关只在每次计算的入口读一次)
function pillarMaker(){
	return baziLocalFastEnabled() ? sharedPillarFromGanzi : pillarFromGanzi;
}

// 用户拍板·v3 第二开关:
// 算「按今日干起子时」的 timeGan/timeZhi 返回; 如 lateZi=1 (默认 = lunar.js 现行) 或非晚子时 (hour!=23),
// 返回 null 让上游用 lunar.js 原始 eightChar.getTime()。
function computeOverrideTimeGan(eightChar, lateZiHourUseNextDay){
	if(lateZiHourUseNextDay !== 0 && lateZiHourUseNextDay !== '0' && lateZiHourUseNextDay !== false){
		return null; // 默认: 按 lunar.js Exact 行为(用次日干起), 不覆盖
	}
	try{
		const lunar = eightChar._p && eightChar._p.lunar;
		if(!lunar){
			return null;
		}
		const hour = lunar.getHour ? lunar.getHour() : null;
		if(hour !== 23){
			return null; // 仅在 hour∈[23,24) 即晚子时,时干起算才在两派间分歧
		}
		const timeZhiIdx = lunar.getTimeZhiIndex();
		const dayGanIdxToday = lunar.getDayGanIndexExact2(); // 今日干 idx (不进位)
		const timeGanIdx = (dayGanIdxToday % 5 * 2 + timeZhiIdx) % 10;
		return {
			gan: GANS[timeGanIdx],
			zhi: ZHIS[timeZhiIdx],
		};
	}catch(e){
		return null;
	}
}

// 命宫起法三档归一:tongxing 通行版(缺省)/ shufa 子平数法 / fengyou 星命式(逢卯安命、逢酉安身)。
export function normalizeMinggongMethod(v){
	return v === 'shufa' || v === 'fengyou' ? v : 'tongxing';
}

// 身宫「星命式·逢酉安身」:子上起正月顺数至生月,生月上加生时逆数,逢酉安身;天干按月干推到该支当月
// (= 年干五虎遁)。命宫照通行版「逢卯安命」。与计算服务 FourColumns.setupShengFengYou 同式(两个年代域一致)。
function computeShenFengYou(eightChar, timeZhi){
	const monthGz = `${eightChar.getMonth() || ''}`;
	const monthNo = (zhi)=>((ZHIS.indexOf(zhi) - 2 + 12) % 12) + 1;   // 寅=1…丑=12
	const m = monthNo(monthGz.charAt(1));
	const t = ZHIS.indexOf(timeZhi);
	const g = GANS.indexOf(monthGz.charAt(0));
	if(ZHIS.indexOf(monthGz.charAt(1)) < 0 || t < 0 || g < 0){ return eightChar.getShenGong(); }
	const zhi = ZHIS[(((m - 1) - (t - 9)) % 12 + 12) % 12];   // 9 = 酉
	const gan = GANS[((g + monthNo(zhi) - m) % 10 + 10) % 10];
	return gan + zhi;
}

// 命宫/身宫「子平数法」(对照表法, 八字大全 §4.4/§4.6, 与 bazi.py 逐字一致):
//   月序 m: 寅=1…丑=12(节气月); 时序 h: 子=1…亥=12; 命宫数=26−(m+h)(>12 则−12), 身宫基数=32。
//   命宫支/身宫支 = 数→地支; 天干 = 年干五虎遁推到该支当月取干。
//   与 lunar.js getMingGong/getShenGong(时支从寅起的「通行版」)并列为可选流派, 默认本法。
function computeMingShenShuFa(eightChar){
	const monthZhi = eightChar.getMonthZhi();
	const timeZhi = eightChar.getTimeZhi();
	const yearGan = eightChar.getYearGan();
	const mbi = ZHIS.indexOf(monthZhi);   // 子=0…亥=11
	const hbi = ZHIS.indexOf(timeZhi);
	const ystem = GANS.indexOf(yearGan);
	if(mbi < 0 || hbi < 0 || ystem < 0){
		return { ming: eightChar.getMingGong(), shen: eightChar.getShenGong() };
	}
	const yinStem = ((ystem % 5) * 2 + 2) % 10;       // 五虎遁: 寅月干
	const mNum = ((mbi - 2 + 12) % 12) + 1;           // 寅=1…丑=12
	const hNum = hbi + 1;                             // 子=1…亥=12
	let mg = 26 - (mNum + hNum);
	if(mg > 12){ mg -= 12; }
	const mgBranch = (mg + 1) % 12;
	const mgStem = (yinStem + ((mgBranch - 2 + 12) % 12)) % 10;
	let sg = 32 - (mNum + hNum);
	while(sg > 12){ sg -= 12; }
	while(sg < 1){ sg += 12; }
	const sgBranch = (sg + 1) % 12;
	const sgStem = (yinStem + ((sgBranch - 2 + 12) % 12)) % 10;
	return {
		ming: GANS[mgStem] + ZHIS[mgBranch],
		shen: GANS[sgStem] + ZHIS[sgBranch],
	};
}

function buildFourColumns(eightChar, opts){
	const dayGan = eightChar.getDayGan();
	// 用户拍板·v3 第二开关「晚子时·时柱起干模式」(独立于 after23NewDay 日柱开关):
	//   opts.lateZiHourUseNextDay=1 (默认, = lunar.js Exact 现行行为): 时干用次日日干起子时
	//   opts.lateZiHourUseNextDay=0: 时干用今日日干起子时 (hour==23 子时跨日,但起干用今日)
	// lunar.js EightChar.getTimeGan() 硬编码用 dayGanIndexExact(进位日干),
	// 所以 lateZi=0 时,我们必须自己算 time.gan 并重算下游 hideGan/shishen/nayin。
	let timeGanZhi = eightChar.getTime();
	let timeShiShenGan = eightChar.getTimeShiShenGan();
	let timeShiShenZhi = eightChar.getTimeShiShenZhi();
	let timeHideGan = eightChar.getTimeHideGan();
	let timeNaYin = eightChar.getTimeNaYin();
	let timeDiShi = eightChar.getTimeDiShi();
	let timeXunKong = eightChar.getTimeXunKong();
	const lateZiHourUseNextDay = resolveLateZiHourUseNextDay(opts && opts.lateZiHourUseNextDay);
	const overrideTimeGan = computeOverrideTimeGan(eightChar, lateZiHourUseNextDay);
	if(overrideTimeGan){
		// 替换 time ganzi 的天干,zhi 保持(子时跨日,zhi 永远是子);
		// 重算 nayin / shishen(都是基于 timeGan + timeZhi 的纯函数计算)
		const newGanZhi = overrideTimeGan.gan + overrideTimeGan.zhi;
		timeGanZhi = newGanZhi;
		const newShiShenGanRaw = LunarUtil.SHI_SHEN && LunarUtil.SHI_SHEN[`${dayGan}${overrideTimeGan.gan}`];
		if(newShiShenGanRaw){
			timeShiShenGan = newShiShenGanRaw;
		}
		const newNaYin = (LunarUtil.NAYIN && LunarUtil.NAYIN[newGanZhi]) || NaYin[newGanZhi];
		if(newNaYin){
			timeNaYin = newNaYin;
		}
		// hideGan/shishenZhi 仅由 zhi 决定(zhi 没变)、diShi 由 dayGan+zhi 决定(不变)故保持;
		// 🔴 xunKong 由**完整时柱干支**定旬(改天干即换旬:壬子属甲辰旬空寅卯,甲子属
		// 甲子旬空戌亥)——曾连同 diShi 一起「保持」,晚子改干后旬空恒显旧值。
		timeXunKong = xunKongOf(newGanZhi) || timeXunKong;
	}
	// 命宫/身宫流派: 默认「通行版」(lunar.js 现行算法，与原星阙零回归); 'shufa' 走子平数法对照表;
	// 'fengyou' 星命式:命宫同通行版(逢卯安命),身宫逢酉安身。
	const minggongMethod = normalizeMinggongMethod(opts && opts.minggongMethod);
	let mingGanZhi = eightChar.getMingGong();
	let shenGanZhi = eightChar.getShenGong();
	if(minggongMethod === 'shufa'){
		const ms = computeMingShenShuFa(eightChar);
		mingGanZhi = ms.ming;
		shenGanZhi = ms.shen;
	}else if(minggongMethod === 'fengyou'){
		shenGanZhi = computeShenFengYou(eightChar, `${timeGanZhi || ''}`.charAt(1) || eightChar.getTimeZhi());
	}
	// 死选项接线·phaseType：四柱「星运」diShi（日元十二长生）经 resolveDiShiByPhaseType 覆盖。
	// 默认 0 / 非土日元 → 恒返回 lunar 原值（byte-perfect）；仅 phaseType=1 土日元（戊/己）改起点。
	const phaseType = opts && opts.phaseType !== undefined ? opts.phaseType : 0;
	const pillarOf = pillarMaker();
	const resolveDiShi = (zhi, fallback)=>resolveDiShiByPhaseType(dayGan, zhi, phaseType, fallback);
	const four = {
		year: makePillar('年', eightChar.getYear(), {
			stemRel: eightChar.getYearShiShenGan(),
			hideGan: eightChar.getYearHideGan(),
			hideRel: eightChar.getYearShiShenZhi(),
			nayin: eightChar.getYearNaYin(),
			diShi: resolveDiShi(`${eightChar.getYear() || ''}`.charAt(1), eightChar.getYearDiShi()),
			xunKong: eightChar.getYearXunKong(),
		}),
		month: makePillar('月', eightChar.getMonth(), {
			stemRel: eightChar.getMonthShiShenGan(),
			hideGan: eightChar.getMonthHideGan(),
			hideRel: eightChar.getMonthShiShenZhi(),
			nayin: eightChar.getMonthNaYin(),
			diShi: resolveDiShi(`${eightChar.getMonth() || ''}`.charAt(1), eightChar.getMonthDiShi()),
			xunKong: eightChar.getMonthXunKong(),
		}),
		day: makePillar('日', eightChar.getDay(), {
			stemRel: '日主',
			hideGan: eightChar.getDayHideGan(),
			hideRel: eightChar.getDayShiShenZhi(),
			nayin: eightChar.getDayNaYin(),
			diShi: resolveDiShi(`${eightChar.getDay() || ''}`.charAt(1), eightChar.getDayDiShi()),
			xunKong: eightChar.getDayXunKong(),
		}),
		time: makePillar('时', timeGanZhi, {
			stemRel: timeShiShenGan,
			hideGan: timeHideGan,
			hideRel: timeShiShenZhi,
			nayin: timeNaYin,
			diShi: resolveDiShi(`${timeGanZhi || ''}`.charAt(1), timeDiShi),
			xunKong: timeXunKong,
		}),
		tai: pillarOf('胎', eightChar.getTaiYuan(), dayGan),
		ming: pillarOf('命', mingGanZhi, dayGan),
		shen: pillarOf('身', shenGanZhi, dayGan),
		ganHe: {},
		ganCong: {},
		ziHe6: {},
		ziHe3: {},
		ziHui: {},
		ziXing: {},
		ziCong: {},
		ziCuan: {},
		ziPo: {},
	};
	four.ming12 = {
		zhi: four.ming.branch.cell,
	};
	// 死选项接线·godKeyPos（神煞主位 年/日/年日）：默认 '年'。透传给逐柱神煞查法。
	const godKeyPos = (opts && (opts.godKeyPos === '日' || opts.godKeyPos === '年日')) ? opts.godKeyPos : '年';
	const tianyi = { tianyiSchool: opts && opts.tianyiSchool };
	const cellOf = (p, part)=>(p && p[part] && p[part].cell) || '';
	const { year, month, day, time } = four;
	// 神煞与刑冲合会占这一步的大半,而只要干支的调用方(择日扫描逐刻起四柱、奇门 / 六壬 / 太乙排盘)从不读:
	// 缺省先挂着,谁读谁算、算过记住;读到的值、键序、拷贝与成文的结果都与当场算好时相同。查法只看各柱干支,取的是起好那一刻的四柱
	if(fourPillarLazyEnabled()){
		const base = { year, month, day, time };
		const ofFour = onceOf(()=>calcFourPillarShenSha(base, godKeyPos, tianyi));
		['year', 'month', 'day', 'time'].forEach((key)=>lazyShenSha(four[key], ()=>ofFour()[key] || []));
		['tai', 'ming', 'shen'].forEach((key)=>{
			const p = four[key];
			if(p && (cellOf(p, 'stem') || cellOf(p, 'branch'))){
				lazyShenSha(p, ()=>(calcFourPillarShenSha({ ...base, time: p }, godKeyPos, tianyi).time || []).filter((x)=>x !== '三奇'));
			}
		});
		const all = { ...base, tai: four.tai, ming: four.ming, shen: four.shen };
		const relations = onceOf(()=>buildStemBranchRelations(all));
		RELATION_KEYS.forEach((key)=>Object.defineProperty(four, key, lazyValue(()=>relations()[key])));
	}else{
		attachShenShaAndRelations(four, godKeyPos, tianyi, cellOf);
	}
	if(resolveGuaScheme(opts && opts.guaScheme) === 'fangwei'){
		applyFangweiGua(four);
	}
	return four;
}

const RELATION_KEYS = ['ganHe', 'ganCong', 'ziHe6', 'ziHe3', 'ziHui', 'ziXing', 'ziCong', 'ziCuan', 'ziPo'];
function lazyShenSha(pillar, compute){
	const read = onceOf(compute);
	Object.defineProperty(pillar, 'neutralGods', lazyValue(read));
	Object.defineProperty(pillar, 'shenSha', lazyValue(read));
}

// 当场算好、逐键写入
function attachShenShaAndRelations(four, godKeyPos, tianyi, cellOf){
	const shenSha = calcFourPillarShenSha(four, godKeyPos, tianyi);
	['year', 'month', 'day', 'time'].forEach((key)=>{
		if(four[key]){
			four[key].shenSha = shenSha[key] || [];
			four[key].neutralGods = four[key].shenSha;
		}
	});
	// 三元(胎元 / 命宫 / 身宫)的神煞:与四柱同一套查法(同主位、同天医口径,放在「非日柱」那一格查;
	// 整盘三奇只看四柱天干,不算到三元上)。此前恒空,快照却写「无」
	['tai', 'ming', 'shen'].forEach((key)=>{
		const p = four[key];
		if(p && (cellOf(p, 'stem') || cellOf(p, 'branch'))){
			const ss = calcFourPillarShenSha({ ...four, time: p }, godKeyPos, tianyi);
			p.shenSha = (ss.time || []).filter((x)=>x !== '三奇');
			p.neutralGods = p.shenSha;
		}
	});
	Object.assign(four, buildStemBranchRelations(four));
}

// 卦释配卦 = 天干按方位:重配四柱与三元(胎元 / 命宫 / 身宫)的天干卦,本卦 / 互卦 / 旁通随之重起;地支卦不变(两法同为二十四方位)。
// 戊己寄四维看月令(胎元看胎元自己的地支)。藏干的卦不动(计算服务这一法本不给藏干配卦)。
function applyFangweiGua(four){
	const monZhi = four.month && four.month.branch ? four.month.branch.cell : '';
	['year', 'month', 'day', 'time', 'tai', 'ming', 'shen'].forEach((key)=>{
		const p = four[key];
		if(!p || !p.stem || !p.branch || !p.stem.cell){ return; }
		const name = fangweiGanGuaName(p.stem.cell, key === 'tai' ? p.branch.cell : monZhi);
		const up = TRIGRAMS[name];
		if(!up){ return; }
		const gua64 = makeGua(p.stem.cell, p.branch.cell, up);
		p.stem = { ...p.stem, gua: up };
		p.gua64 = gua64;
		p.huGua = makeHuGua(gua64.yao) || gua64;
		p.tongGua = makeTongGua(gua64.yao) || gua64;
		p.huGuaUp = up;
	});
}

// 流月的历法部分(哪一天交节、月柱干支),与日干无关
function flowMonthOfSolar(year, term, solar){
	return { year, month: solar.getMonth(), day: solar.getDay(), term, date: solar.toYmd(), ganzi: solar.getLunar().getMonthInGanZhi() };
}

// 流日（批A）：枚举某公历 year-month 的全部日，逐日干支用 lunar.js 原生 getDayInGanZhi，
// 十神/纳音/空亡复用 pillarFromGanzi（与四柱同口径）。坏月/越界静默跳过，绝不抛。
function buildFlowDays(year, month, dayGan){
	if(!Number.isFinite(year) || !Number.isFinite(month) || month < 1 || month > 12 || !isLunarJsYearReliable(year)){
		return [];
	}
	// lunar.js Solar.fromYmd 不校验越界日（31 号也照存），故按民用历取该月真实存在的日号
	// (civilCalendar 单源:1500-02 有 29 日、1582-10 没有 5–14 日;不经 JS Date 的外推格里历)。
	const monthDays = civilMonthDays(year, month);
	if(!monthDays.length){
		return [];
	}
	const out = [];
	const pillarOf = pillarMaker();
	for(const d of monthDays){
		let solar = null;
		try{
			solar = Solar.fromYmd(year, month, d);
		}catch(e){
			continue;
		}
		if(!solar){
			continue;
		}
		const ganzi = solar.getLunar().getDayInGanZhi();
		out.push({
			year,
			month,
			day: d,
			date: solar.toYmd(),
			ganzi,
			ganzhi: ganzi,
			...pillarOf('日', ganzi, dayGan),
		});
	}
	return out;
}

// 流时（批A）：枚举某公历 year-month-day 的 12 时辰（子起，0–11），时干支用 lunar.js 原生 getTimeInGanZhi。
// 每个时辰取该时辰中点小时（子=0,丑=2,…亥=22）；十神/纳音/空亡复用 pillarFromGanzi。
function buildFlowHours(year, month, day, dayGan){
	if(!Number.isFinite(year) || !Number.isFinite(month) || !Number.isFinite(day) || !isLunarJsYearReliable(year)){
		return [];
	}
	const out = [];
	const pillarOf = pillarMaker();
	for(let h = 0; h < 12; h++){
		const hour = (h * 2) % 24; // 子=0,丑=2,…,亥=22
		let solar = null;
		try{
			solar = Solar.fromYmdHms(year, month, day, hour, 0, 0);
		}catch(e){
			break;
		}
		if(!solar){
			break;
		}
		const ganzi = solar.getLunar().getTimeInGanZhi();
		out.push({
			year,
			month,
			day,
			hourIdx: h,
			hour,
			ganzi,
			ganzhi: ganzi,
			...pillarOf('时', ganzi, dayGan),
		});
	}
	return out;
}

// 某一时刻属于哪个流年(返回该流年的公历年号):流年与年柱同一口径,以立春交节换年 ——
// 1 月 1 日到立春前仍属上一年。date 是本盘时区的钟面时刻(Date 的本地字段),zone 用来把它折到节气表的北京时间。
export function baziFlowYearOfDate(date, zone){
	if(!(date instanceof Date) || !Number.isFinite(date.getTime())){
		return NaN;
	}
	const y = date.getFullYear();
	if(!isLunarJsYearReliable(y) || !isLunarJsYearReliable(y - 1)){
		return y;
	}
	try{
		let solar = Solar.fromYmdHms(y, date.getMonth() + 1, date.getDate(), date.getHours(), date.getMinutes(), date.getSeconds());
		const shift = bjShiftMinutes(zone);
		if(shift){ solar = shiftSolarMinutes(solar, shift); }
		const exact = solar.getLunar().getYearInGanZhiExact();
		const ofYear = Solar.fromYmd(y, 7, 1).getLunar().getYearInGanZhiExact();
		return exact === ofYear ? y : y - 1;
	}catch(e){
		return y;
	}
}

// 脱离 liuNian 句柄、纯按公历年算某流年的流月列表（与 buildFlowMonths 逐字等价）。
// 依据：lunar.js LiuNian.getLiuYue() 恒返回 i=0..11 共 12 项、getIndex()===i，且整段逻辑只用
// liuNian.getYear()（=公历年）与 month.getIndex()（=0..11）；故用 0..11 直接替代即可逐字复刻。
// 供「惰性化后非当前大运流年 flowMonths=null」的消费端按公历年 on-demand 补算。
export function buildFlowMonthsByYear(year, birthSolar, dayGan){
	// 本地历法引擎只在可靠域内算:域外(公元前 / 万年后)节气静默错位,月柱会整排错成同一个干支 —— 返回空,由调用方走后端节气
	if(!Number.isFinite(year) || !isLunarJsYearReliable(year) || !isLunarJsYearReliable(year + 1)){
		return [];
	}
	const fromMonth = birthSolar && year === birthSolar.getYear() ? birthSolar.getMonth() : 1;
	const pillarOf = pillarMaker();
	return flowMonthCalendar(year, fromMonth).map((m)=>({ ...m, ganzhi: m.ganzi, ...pillarOf('月', m.ganzi, dayGan) }));
}

// 某年从某月起的流月历法表:只由(年, 起始月)决定,同一年被不同的盘反复问 —— 记住(只读,取用方各自铺成新对象)
const FLOW_MONTH_CALENDAR_MAX = 512;
const flowMonthCalendars = new Map();
function flowMonthCalendar(year, fromMonth){
	if(!baziLocalFastEnabled()){ return computeFlowMonthCalendar(year, fromMonth); }
	const key = `${year}|${fromMonth}`;
	let table = flowMonthCalendars.get(key);
	if(!table){
		table = computeFlowMonthCalendar(year, fromMonth);
		if(flowMonthCalendars.size >= FLOW_MONTH_CALENDAR_MAX){ flowMonthCalendars.clear(); }
		flowMonthCalendars.set(key, table);
	}
	return table;
}
function computeFlowMonthCalendar(year, fromMonth){
	const monthIdxs = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].filter((mi)=>mi + 1 >= fromMonth);
	const seen = {};
	const result = [];
	monthIdxs.forEach((monthIdx, idx)=>{
		const seed = Solar.fromYmd(year, monthIdx + 1, 1);
		const jie = seed.getLunar().getNextJie(true);
		const term = jie.getName();
		if(monthIdx === 0 && term === '小寒'){
			return;
		}
		if(!seen[term]){
			seen[term] = true;
			result.push(flowMonthOfSolar(year, term, jie.getSolar()));
		}
		if(idx === monthIdxs.length - 1 && term === '大雪'){
			const nextSeed = Solar.fromYmd(year + 1, 1, 1);
			const nextJie = nextSeed.getLunar().getNextJie(true);
			result.push(flowMonthOfSolar(year + 1, nextJie.getName(), nextJie.getSolar()));
		}
	});
	return result;
}

function buildFlowMonths(liuNian, birthSolar, dayGan){
	return buildFlowMonthsByYear(liuNian.getYear(), birthSolar, dayGan);
}

// 流年干支:库里每问一年都从「出生年立春那一刻」重建一次农历对象再往下数,一张盘要问两百次,起点却是同一个 ——
// 起点只取一次,各年按虚岁往下数(第 n 岁 = 起点往下数 n − 1 位),与库的数法逐位相同。
function liuNianGanZhiReader(daYunList){
	if(!baziLocalFastEnabled()){ return (liuNian)=>liuNian.getGanZhi(); }
	const size = LunarUtil.JIA_ZI.length;
	let start = -1;
	return (liuNian)=>{
		if(start < 0){
			const idx = LunarUtil.getJiaZiIndex(liuNian.getGanZhi());
			if(idx < 0){ return liuNian.getGanZhi(); }
			start = ((idx - liuNian.getAge() + 1) % size + size) % size;
		}
		return LunarUtil.JIA_ZI[(start + liuNian.getAge() - 1) % size];
	};
}

// perf：daYunList 由上层 buildLocalBaziResult 算一次（yun.getDaYun(10)）后传入三个 builder，
// 避免每个 builder 各自重复调 getDaYun(10)（之前 3 次，每次都重算大运表，是热路径冗余）。逐字等价。
//
// perf · flowMonths/starCharger 惰性化：旧版对每个大运的每个流年都 eager 算 buildFlowMonths（节气查找）
// 与 makeStarChargerFromSolar（getXiu 28 宿天文计算 ~1.6ms），合计上百次重活；而现代默认 UI 只有
// 「当前公历年所在大运」会被展开看流月、且现代 UI 不读 starCharger（仅 legacy MainDirection/SmallDirection/
// MDSYear 读）。改为只对「当前公历年所在大运」eager 算，其余大运的流年 flowMonths=null / starCharger=null；
// 消费端 null 时按公历年 on-demand 补算（buildFlowMonthsByYear / buildStarChargerForYear，逐字等价）。
function buildDirection(daYunList, dayGan, birthSolar){
	const currentYear = new Date().getFullYear();
	const pillarOf = pillarMaker();
	const liuNianGanZhi = liuNianGanZhiReader(daYunList);
	return daYunList.slice(1).map((item)=>{
		const mainDirect = pillarOf('运', item.getGanZhi(), dayGan);
		const startYear = item.getStartYear();
		const endYear = item.getEndYear();
		// 当前公历年是否落在该大运区间内（含端点）→ 该大运的流年 eager 算 flowMonths/starCharger，其余惰性。
		const isCurrentDaYun = Number.isFinite(startYear) && Number.isFinite(endYear)
			&& currentYear >= startYear && currentYear <= endYear;
		return {
			age: item.getStartAge(),
			startYear,
			endYear,
			mainDirect,
			subDirect: item.getLiuNian().map((year)=>Object.assign({
				year: year.getYear(),
				age: year.getAge(),
				index: year.getIndex(),
				flowMonths: isCurrentDaYun ? buildFlowMonths(year, birthSolar, dayGan) : null,
				starCharger: isCurrentDaYun ? makeStarChargerFromSolar(safeSolarAtYear(year.getYear(), birthSolar)) : null,
			}, pillarOf('年', liuNianGanZhi(year), dayGan))),
		};
	});
}

function buildMainDirection(daYunList, dayGan){
	const pillarOf = pillarMaker();
	return daYunList.map((item, idx)=>{
		const ganzi = item.getGanZhi();
		return {
			age: item.getStartAge(),
			startYear: item.getStartYear(),
			year: item.getStartYear(),
			ganzi,
			ganzhi: ganzi,
			index: idx,
			...(ganzi ? pillarOf('运', ganzi, dayGan) : {}),
		};
	});
}

function buildSmallDirection(daYunList, dayGan, birthSolar){
	const currentYear = new Date().getFullYear();
	// 小运每一格的「流年」= 该公历年的流年干支,与大运下的流年同取 lunar 的 LiuNian(同一年同一份)。
	// 曾取「该年 + 生日月日」那一天的立春年干支:生日在立春前时取到的是上一年(1990-01-15 生 → 1996 写成乙亥,应丙子)
	const liunianOf = {};
	const pillarOf = pillarMaker();
	const liuNianGanZhi = liuNianGanZhiReader(daYunList);
	daYunList.forEach((dayun)=>{ (dayun.getLiuNian ? dayun.getLiuNian() : []).forEach((ln)=>{ liunianOf[ln.getYear()] = liuNianGanZhi(ln); }); });
	return daYunList.flatMap((dayun)=>dayun.getXiaoYun()).map((item)=>{
		const year = item.getYear();
		const yearSolar = safeSolarAtYear(year, birthSolar);
		// 表外(没有对应流年)才按年中取立春年干支(7 月 1 日必在该年立春之后)
		const midLunar = liunianOf[year] ? null : safeSolarAtYearMD(year, 7, 1).getLunar();
		const yearGanzi = liunianOf[year] || (midLunar.getYearInGanZhiByLiChun ? midLunar.getYearInGanZhiByLiChun() : midLunar.getYearInGanZhi());
		const direct = pillarOf('小', item.getGanZhi(), dayGan);
		// starCharger 惰性化：现代默认 UI 不读小运 starCharger（仅 legacy SmallDirection 读），
		// 仅当前公历年那条 eager 算，其余 null；legacy 消费端 null 时按公历年补算 buildStarChargerForYear。
		const liunian = Object.assign({
			year,
			age: item.getAge(),
			starCharger: year === currentYear ? makeStarChargerFromSolar(yearSolar) : null,
		}, pillarOf('年', yearGanzi, dayGan));
		return Object.assign({
			year,
			age: item.getAge(),
			ganzi: item.getGanZhi(),
			ganzhi: item.getGanZhi(),
			direct,
			yearGanzi: liunian,
		}, direct);
	});
}

function formatStartLuck(yun, precision){
	const y = yun.getStartYear();
	const mo = yun.getStartMonth();
	const d = yun.getStartDay();
	if(precision === 'integer'){
		// 起运整数：按 3 天折 1 岁折出的年月日就近取整为整岁（通行口径）。
		// 不足半年就近取整得 0:命理通行不说「约 0 年起运」,写「不足 1 年起运」(此前 Math.max(1, …) 硬记 1 年,与「就近取整」不符)。
		const rounded = Math.round(y + mo / 12 + d / 365);
		return rounded < 1 ? '出生后不足1年起运' : `出生后约${rounded}年起运`;
	}
	// 起运按「三日折一岁、一时辰折十日」(lunar-javascript 流派 1)折算,最细到日 —— 不写「0小时」那一位(这一法里恒为 0)
	return `出生后${y}年${mo}个月${d}天起运`;
}

// 晚子时·紫微所用农历(月/日/闰)。after23NewDay=1 且本命落 23 点子时段时,日柱已进位次日,
// 但 lunar.getDay() 仍是当日历日 → 紫微/命宫/农历日须随日柱同步进位(否则 zi_chu/midnight_split/
// zi_zheng 三方案紫微落宫完全相同=死)。这里照日柱口径(_computeDay:hm∈[23:00,23:59] 才进位)用次日
// 历日重算一个 lunar,正确处理月/年/闰跨界;非进位场景退回当日 lunar(零回归)。
// 仅紫微读 ziweiMonthNum/ziweiDayNum/ziweiLeap;八字 fourColumns 与展示用 monthNum/dayNum 不变。
function ziweiLunarFor(lunar, solar, dayPillarShift, apparentHour){
	const shifted = dayPillarShift && Number(apparentHour) === 23;
	if(!shifted || !solar || !solar.next){ return lunar; }
	try{
		const nextLunar = solar.next(1).getLunar();
		return nextLunar || lunar;
	}catch(e){
		return lunar; // 跨界容错:取不到次日 lunar 时退回当日,不阻断排盘
	}
}

// 紫微闰月两口径派生字段(仅生辰落闰月时计算;非闰返回 {} 零成本零影响;八字侧不读)。
// ziweiPassedNextJie 按**日粒度**判(getPrevJie(true) 含当日):农历排盘以日为粒度,节当日视为已过节。
function ziweiLeapMonthFields(zwLunar){
	try{
		if(!zwLunar || !zwLunar.getMonth || zwLunar.getMonth() >= 0){ return {}; }
		const y = zwLunar.getYear();
		const m = zwLunar.getMonth();               // 负值=闰月(lunar-javascript 约定)
		let monthDays = null;
		try{
			const lm = LunarMonth.fromYm(y, m);
			if(lm && typeof lm.getDayCount === 'function'){ monthDays = lm.getDayCount(); }
		}catch(e){ monthDays = null; }
		let passed = false;
		try{
			// 闰月无中气必含恰一「节」:该节的儒略日 ≥ 本闰月初一儒略日 ⇒ 生辰已过节
			const firstJD = Lunar.fromYmd(y, m, 1).getSolar().getJulianDay();
			const jie = zwLunar.getPrevJie(true);
			const jieSolar = jie && jie.getSolar ? jie.getSolar() : null;
			passed = !!(jieSolar && jieSolar.getJulianDay() >= firstJD);
		}catch(e){ passed = false; }
		return { ziweiMonthDays: monthDays, ziweiPassedNextJie: passed };
	}catch(e){ return {}; }
}

function buildNongli(lunar, solar, apparentSolar, ziweiLunar, jieqiLunar, jieqiSolar){
	// 「某节气后第 N 天」在交节比较口径那个坐标里数(jieqiLunar / jieqiSolar = 该坐标的农历视图与出生时刻;
	// 绝对时刻档 = 当地钟表、不随时间算法变,真太阳时档 = 视时)
	const jq = jieqiLunar || lunar;
	const js = jieqiSolar || solar;
	const prev = jq.getPrevJieQi ? jq.getPrevJieQi(false) : jq.getPrevJie(false);
	const prevSolar = prev && prev.getSolar ? prev.getSolar() : null;
	let dayDiff = '';
	if(prevSolar && js.subtract){
		dayDiff = `${prev.getName()}后第${Math.max(1, js.subtract(prevSolar) + 1)}天`;
	}
	const zwLunar = ziweiLunar || lunar;
	return {
		year: lunarYearSafe(lunar.getYearInChinese()),
		month: `${lunar.getMonthInChinese()}月`,
		day: lunar.getDayInChinese(),
		leap: lunar.getMonth ? lunar.getMonth() < 0 : false,
		// 数字农历(紫微排盘等需要):monthNum=农历月1-12(闰月取绝对值)、dayNum=农历日1-30。
		monthNum: lunar.getMonth ? Math.abs(lunar.getMonth()) : null,
		dayNum: lunar.getDay ? lunar.getDay() : null,
		// 晚子时·紫微专用农历(随日柱进位口径;默认=与 monthNum/dayNum/leap 同值,仅 after23 子时段次日不同)。
		ziweiMonthNum: zwLunar.getMonth ? Math.abs(zwLunar.getMonth()) : (lunar.getMonth ? Math.abs(lunar.getMonth()) : null),
		ziweiDayNum: zwLunar.getDay ? zwLunar.getDay() : (lunar.getDay ? lunar.getDay() : null),
		ziweiLeap: zwLunar.getMonth ? zwLunar.getMonth() < 0 : (lunar.getMonth ? lunar.getMonth() < 0 : false),
		// 同上,随日界进位后的那一天(除夕 23 点「算第二天」即入新年);按农历年起数的技法(奇门阴盘·时间起局)与 ziweiMonthNum / ziweiDayNum 配套读
		ziweiYearGZByLunar: zwLunar.getYearInGanZhi ? zwLunar.getYearInGanZhi() : (lunar.getYearInGanZhi ? lunar.getYearInGanZhi() : null),
		// 正月初一口径年干支(紫微「定年界线=初一」用;纯新增字段,八字/奇门等不读→零影响。八字 fourColumns.year 仍走立春不变)。
		yearGZByLunar: lunar.getYearInGanZhi ? lunar.getYearInGanZhi() : null,
		// 紫微闰月两口径所需(纯新增,仅 leap 时有值;八字侧不读→零影响):
		// ziweiMonthDays=生辰农历月总天数(split_days 真半点);ziweiPassedNextJie=闰月内是否已过「节」(solar_term 档)。
		...ziweiLeapMonthFields(zwLunar),
		// 生肖两口径(立春=与年柱一致默认 / 正月初一=民俗);纯展示,年柱永按立春不变。
		// 立春口径按交节时刻取(与年柱同在交节比较坐标里比到时分):只按日期取的 ByLiChun 在立春当天交节之前也算新年,
		// 会出现年柱癸卯、生肖却是龙
		shengXiaoLichun: jq.getYearShengXiaoExact ? jq.getYearShengXiaoExact()
			: (jq.getYearShengXiaoByLiChun ? jq.getYearShengXiaoByLiChun() : (lunar.getYearShengXiao ? lunar.getYearShengXiao() : '')),
		shengXiaoLunar: lunar.getYearShengXiao ? lunar.getYearShengXiao() : '',
		birth: apparentSolar.toYmdHms(),
		jieqi: prev && prev.getName ? prev.getName() : '',
		jiedelta: dayDiff,
		chef: '',
	};
}

// 时空核心(solar/lunar/eightChar/yun/大运/紫微农历)只依赖下列键;
// 五个派生开关(minggongMethod/phaseType/godKeyPos/fenyeVersion/cangVersion)与 lateZiHourUseNextDay/
// dayunPrecision 均在核心之外 —— 用户在选项轴来回拨时核心层零重算(实测核心占大头)。
// 状态安全:唯一 setter eightChar.setSect 由 after23NewDay 驱动且 after23 在核心键内 → 每个缓存桶
// 构造时定终身,复用零漂移;daYunList 消费者全只读(map/slice/flatMap)。开关 horosa.perf.baziCoreMemo
// (localStorage 置 '0' 关=旧行为逐次全算);字节等价由全部八字 golden/压测(同日期×选项笛卡尔)裁决。
const BAZI_CORE_KEYS = ['date', 'time', 'zone', 'ad', 'lon', 'lat', 'gpsLon', 'gpsLat', 'timeAlg', 'after23NewDay', 'gender', 'southMonth', 'jieqiFrame', 'adjustJieqi'];
const baziCoreMemo = new Map();   // key -> bundle(插入序 LRU,8 桶)
const BAZI_CORE_MEMO_MAX = 8;
function baziCoreMemoEnabled(){
	try{
		if(typeof localStorage === 'undefined'){ return true; }
		return localStorage.getItem('horosa.perf.baziCoreMemo') !== '0';
	}catch(e){ return true; }
}
function buildBaziCore(params){
	const rawParts = parseDateTime(params);
	if(!Number.isFinite(rawParts.year) || !Number.isFinite(rawParts.month) || !Number.isFinite(rawParts.day)){
		throw new Error('invalid bazi date');
	}
	// lunar-javascript 可靠域 AD1~9999:域外(公元前/万年后)其节气静默错位 → 月柱错干支,
	// 比报错更危险。此处硬挡,域外历法走后端星历实算路径(错误信息供上层提示)。
	if(!isLunarJsYearReliable(rawParts.year)){
		throw new Error(lunarDomainNotice(rawParts.year));
	}
	const apparentParts = applyApparentSolarTime(rawParts, params || {});
	const solar = solarFromParts(apparentParts);
	const lunar = solar.getLunar();
	const southFlip = !!(params && params.southMonth === 'chong' && isSouthLatitude(params));
	const rawSolar = apparentParts === rawParts ? solar : solarFromParts(rawParts);
	// 交节比较口径(缺省真太阳时档;见 timeFrame.jieqiFrameViews)
	// 节气按纬度调整(记录字段 adjustJieqi;缺键 / 0 = 不调):节气整体平移,作用于年柱、月柱、起运与节后天数
	const { baziLunar, frameLunar, frameSolar } = jieqiFrameViews(lunar, solar, rawSolar, params && params.zone, southFlip, resolveJieqiFrame(params), latitudeJieqiShiftDays(params));
	const eightChar = baziLunar.getEightChar();
	// 用户语义（拍板，字面直觉版）:
	//   after23NewDay=1「23点算第二天」= 23点起日柱进位次日 → setSect(1)=Exact 进位
	//   after23NewDay=0「24点算第二天」= 23点仍属今日、24点才换日柱 → setSect(2)=Exact2 不进位
	// 对应 lunar.js: setSect(1)在 hour∈[23,24) 时 dayGan+1；setSect(2) 不进位。
	const dayPillarShift = resolveAfter23NewDay(params && params.after23NewDay) === 1;   // 缺键取全局现值(此前缺键 = 不进位)
	eightChar.setSect(dayPillarShift ? 1 : 2);
	const gender = Number(params.gender) === 0 ? 0 : 1;
	// 起运在交节比较口径那个坐标里算(两头同一个钟):绝对时刻档 = 当地钟表(不随时间算法变,交运时刻即钟表时刻);
	// 真太阳时档 = 视时坐标(交运时刻随之按视时写,与 11-30 之前相同)
	const yun = EightChar.fromLunar(frameLunar).getYun(gender);
	// perf · A1：大运表算一次，喂给三个推运 builder（旧版三 builder 各自调 yun.getDaYun(10)，3 次重活）。
	const daYunList = yun.getDaYun(10);
	// 晚子时·紫微所用农历:after23NewDay=1 且本命落 23 点子时段 → 日柱已进位次日,紫微随之取次日历日。
	const ziweiLunar = ziweiLunarFor(lunar, solar, dayPillarShift, apparentParts.hour);
	// 三推运 builder(流年/主运/小运,lunar.js 逐年重演)≈ 全函数 97% 耗时,
	// 且只依赖核心键参数 → 随核心一并缓存;消费侧以 slice() 发新数组防外部 push/splice 互染。
	// 惰性:第一次有人读运限才算(随核心一并缓存);只要四柱 / 农历的调用方(太乙排盘、东亚诸术、择日扫描)不再白算三推运
	const dayGan = eightChar.getDayGan();
	const bundle = { rawParts, apparentParts, solar, rawSolar, frameLunar, frameSolar, lunar, baziLunar, eightChar, dayPillarShift, gender, yun, daYunList, ziweiLunar };
	let luck = null;
	const luckOf = ()=>{
		if(!luck){
			luck = { direction: buildDirection(daYunList, dayGan, solar), mainDirection: buildMainDirection(daYunList, dayGan), smallDirection: buildSmallDirection(daYunList, dayGan, solar) };
		}
		return luck;
	};
	['direction', 'mainDirection', 'smallDirection'].forEach((k)=>{
		Object.defineProperty(bundle, k, { enumerable: true, get: ()=>luckOf()[k] });
	});
	return bundle;
}
function getBaziCore(params){
	if(!baziCoreMemoEnabled()){
		return buildBaziCore(params);
	}
	// 日界缺键时按全局现值算(resolveAfter23NewDay),键也按解析后的值记 —— 不然全局日界改了,不传这个键的调用方仍拿到旧日柱
	const key = BAZI_CORE_KEYS.map((k)=>(k === 'after23NewDay'
		? `${resolveAfter23NewDay(params && params.after23NewDay)}`
		: `${params && params[k] !== undefined && params[k] !== null ? params[k] : ''}`)).join('|');
	const hit = baziCoreMemo.get(key);
	if(hit){
		// 访问提升(Map 重插=LRU 触底保护)
		baziCoreMemo.delete(key);
		baziCoreMemo.set(key, hit);
		return hit;
	}
	const bundle = buildBaziCore(params);
	baziCoreMemo.set(key, bundle);
	while(baziCoreMemo.size > BAZI_CORE_MEMO_MAX){
		const first = baziCoreMemo.keys().next().value;
		baziCoreMemo.delete(first);
	}
	return bundle;
}

// 「节气按纬度调整」取值单源:记录字段 adjustJieqi 只认 1 / 0(其余归 0)。八字页 / AI 无头重算同一函数;
// 本引擎(timeFrame.latitudeJieqiShiftDays)与计算服务(BaZi.jieqiShiftDays)同式,两个年代域口径一致。
export function baziAdjustJieqiValue(v){
	return Number(v) === 1 ? 1 : 0;
}

// 东亚诸术(算命学 / 九星气学 / 蒙古 Zurkhai)要的历法事实:按直接时间(不做真太阳时)、0 点换日,
// 年柱按立春、月柱按节,节气时刻已按出生时区换算(与八字页同一核心,不另起一套干支历)。
// 东亚诸术的日界是技法定义(0 点换日),不随全局日界设置
const EAST_ASIA_DAY_BOUNDARY = 0;
export function eastAsiaPillarFacts(params){
	const core = getBaziCore({ ...(params || {}), timeAlg: 1, after23NewDay: EAST_ASIA_DAY_BOUNDARY, southMonth: '', adjustJieqi: 0 });
	const { rawParts, solar, baziLunar, eightChar } = core;
	let prevJieName = '';
	let daysAfterJie = null;
	try{
		const prevJie = baziLunar.getPrevJie();
		prevJieName = prevJie.getName();
		daysAfterJie = solar.getJulianDay() - prevJie.getSolar().getJulianDay();
	}catch(e){ /* 节气边缘容错:缺节入日数时只少藏干分段 */ }
	const yearGz = eightChar.getYear();
	const ganzhi = ['甲子','乙丑','丙寅','丁卯','戊辰','己巳','庚午','辛未','壬申','癸酉','甲戌','乙亥','丙子','丁丑','戊寅','己卯','庚辰','辛巳','壬午','癸未','甲申','乙酉','丙戌','丁亥','戊子','己丑','庚寅','辛卯','壬辰','癸巳','甲午','乙未','丙申','丁酉','戊戌','己亥','庚子','辛丑','壬寅','癸卯','甲辰','乙巳','丙午','丁未','戊申','己酉','庚戌','辛亥','壬子','癸丑','甲寅','乙卯','丙辰','丁巳','戊午','己未','庚申','辛酉','壬戌','癸亥'];
	const yearIdx = ganzhi.indexOf(yearGz);
	const civilYear = rawParts.year;
	// 立春年:干支年序与民用年对不上(立春前出生)就是上一年
	const lichunYear = yearIdx >= 0 && ((civilYear - 4) % 60 + 60) % 60 !== yearIdx ? civilYear - 1 : civilYear;
	return {
		year: { gan: eightChar.getYearGan(), zhi: eightChar.getYearZhi(), gz: yearGz },
		month: { gan: eightChar.getMonthGan(), zhi: eightChar.getMonthZhi(), gz: eightChar.getMonth() },
		day: { gan: eightChar.getDayGan(), zhi: eightChar.getDayZhi(), gz: eightChar.getDay() },
		hour: { gan: eightChar.getTimeGan(), zhi: eightChar.getTimeZhi(), gz: eightChar.getTime() },
		civil: { year: rawParts.year, month: rawParts.month, day: rawParts.day, hour: rawParts.hour, minute: rawParts.minute },
		lichunYear,
		prevJieName,
		daysAfterJie,
		julianDay: solar.getJulianDay(),
	};
}

export function buildLocalBaziResult(params){
	const core = getBaziCore(params);
	const { solar, lunar, eightChar, gender, yun, ziweiLunar } = core;
	// v3 第二开关 lateZiHourUseNextDay: 默认 1 (跟现有 lunar.js Exact 行为一致, 时干用次日干起子时)。
	const lateZiHourUseNextDay = resolveLateZiHourUseNextDay(params && params.lateZiHourUseNextDay);
	const minggongMethod = normalizeMinggongMethod(params && params.minggongMethod);
	// [B 三档接活] phaseType 归一:显式 0/1/2 才按档生效;缺参恒 2(= lunar 原值,byte-perfect)。
	// 🔴 缺参不许归 0:档0 已补全火土同语义(覆盖阴干 diShi),而 9 个不传参的技法调用方
	// (紫微/择时/运势/一掌经/日历…)只要干支、期望旧字节——「显式才变,缺省恒旧」。
	// 八字主盘 genParams 恒显式带档(fields 默认 0)→ 默认档=真火土同(名实相符修正,仅八字自身可见)。
	const phaseType = (params && ['0', '1', '2'].indexOf(`${params.phaseType}`) >= 0)
		? Number(params.phaseType) : 2;
	// 死选项接线·godKeyPos（神煞主位 年/日/年日）：默认 '年'（与 Java GodsHelper/BaZiDirect 一致；
	// 旧本地实现恒并年+日是 bug）。月柱基组恒含；按年/日/年日切年柱与日柱基组（见 calcFourPillarShenSha）。
	const godKeyPos = (params && (params.godKeyPos === '日' || params.godKeyPos === '年日')) ? params.godKeyPos : '年';
	// 天医口径(协纪 xieji 缺省 / 子平 ziping):只换天医 / 地医落支,进 params → 缓存键随之变
	const tianyiSchool = params && params.tianyiSchool === 'ziping' ? 'ziping' : 'xieji';
	// 卦释配卦(guaScheme:纳甲 najia 缺省 / 天干按方位 fangwei)只换各柱天干所配之卦与由它起的本卦、互卦、旁通
	const guaScheme = resolveGuaScheme(params && params.guaScheme);
	const fourColumns = buildFourColumns(eightChar, { lateZiHourUseNextDay, minggongMethod, phaseType, godKeyPos, tianyiSchool, guaScheme });
	// 月律分野（人元司令）：节后天数 → 司令藏干（版本可切，纯展示派生）
	let fenYe = null;
	try{
		// 节后天数与起运、「某节后第 N 天」同一坐标(交节比较口径定)
		const prevJie = core.frameLunar.getPrevJie();
		const daysAfterJie = core.frameSolar.getJulianDay() - prevJie.getSolar().getJulianDay();
		const fenyeVersion = (params && params.fenyeVersion === 'fajue') ? 'fajue' : 'common';
		fenYe = computeFenYe(eightChar.getMonthZhi(), daysAfterJie, fenyeVersion);
	}catch(e){ /* 节气边缘容错，分野缺省不阻断排盘 */ }
	// 五行力量·藏干版本：cangVersion='fenye'（分野加权）→ 月柱仅当令司令之干吃 monthMult，其余月支藏干不加月乘。
	// 默认 'common'（通行版）与历史口径字节一致（零回归）。司令干取 fenYe.ruler.gan（按 fenyeVersion 表轮值）。
	const cangVersion = (params && params.cangVersion === 'fenye') ? 'fenye' : 'common';
	const wuxingStat = computeWuxingStrength(fourColumns, {
		cangVersion,
		siLingGan: (fenYe && fenYe.ruler) ? fenYe.ruler.gan : '',
	});
	// 禄刃定格(luRenGe:按禄刃位 luren 缺省 / 按月令本气比劫 benqi)只换建禄 / 阳刃 / 月劫的定格,其余取格不变
	const gejuYongShen = computeGejuYongShen(fourColumns, wuxingStat, { luRenGe: params && params.luRenGe });
	const mangpai = computeMangPai(fourColumns);
	// (daYunList/ziweiLunar 已随核心层缓存,见 buildBaziCore)
	const bazi = {
		gender: gender === 1 ? 'Male' : 'Female',
		nongli: buildNongli(lunar, solar, solar, ziweiLunar, core.frameLunar, core.frameSolar),
		fourColumns,
			wuxingStat,
			gejuYongShen,
			mangpai,
			fenYe,
			gong12God: {},
			// withoutLuck:只要四柱 / 农历的调用方(太乙盘显示行)不算运限,三表给空
			direction: params && params.withoutLuck ? [] : core.direction.slice(),
			mainDirection: params && params.withoutLuck ? [] : core.mainDirection.slice(),
			smallDirection: params && params.withoutLuck ? [] : core.smallDirection.slice(),
		// 交运时刻:起运在当地钟表坐标里算,这一刻即当地钟表时刻
		directTime: yun.getStartSolar().toYmdHms(),
		directInfo: formatStartLuck(yun, params && params.dayunPrecision),
		// 调候用神:与快照「调候派」一行同一来源(computeTiaoHou,经格局用神层),不再恒空
		tiaohou: (gejuYongShen && gejuYongShen.tiaohou && Array.isArray(gejuYongShen.tiaohou.yong)) ? gejuYongShen.tiaohou.yong.slice() : [],
		source: 'lunar-local',
	};
	// Always expose both the clock/direct input time and the true solar time,
	// independent of the selected timeAlg, so the UI can show both without the
	// displayed value jumping when the user toggles the algorithm (the pillar
	// calc above still follows timeAlg). Mirrors the Java backend (BaZi.java).
	if(bazi.nongli){
		attachClockTimes(bazi.nongli, params);
	}
	return {
		bazi,
		gender: bazi.gender,
		local: true,
	};
}

// 钟面时刻与真太阳时两行(与所选时间算法无关,界面两行都显示)
export function attachClockTimes(nongli, params){
	try{
		const rawParts = parseDateTime(params);
		nongli.clockTime = solarFromParts(rawParts).toYmdHms();
		nongli.solarTime = solarFromParts(applyApparentSolarTime(rawParts, { ...(params || {}), timeAlg: 0 }, true)).toYmdHms();
	}catch(e){
		// keep going even if either time cannot be formatted for an edge-case date
	}
	return nongli;
}

// [奇门择日] 扫描专用轻量 nongli:与 buildLocalBaziResult 同链(视太阳时→lunar.js→四柱→buildNongli),
// 但跳过三推运/五行力量/格局用神/盲派等排盘无关派生(三推运≈97% 耗时),
// 也不走 baziCoreMemo(8 桶,扫描逐时全 miss 反会把交互命中挤出)。产出仅含奇门引擎消费面:
// { bazi: { gender, nongli, fourColumns } };组装范式与 dunjiaBackendParity.test.js 一致:
//   calcDunJia(fields, { ...lite.bazi.nongli, bazi: lite.bazi }, options, ctx)
// 与全量版在 nongli 全键 + fourColumns 干支上的一致性由 qimenScanEngine.test.js parity 网格钉死。
export function buildLocalNongliLite(params){
	const rawParts = parseDateTime(params);
	if(!Number.isFinite(rawParts.year) || !Number.isFinite(rawParts.month) || !Number.isFinite(rawParts.day)){
		throw new Error('invalid bazi date');
	}
	if(!isLunarJsYearReliable(rawParts.year)){
		throw new Error(lunarDomainNotice(rawParts.year));
	}
	const apparentParts = applyApparentSolarTime(rawParts, params || {});
	const solar = solarFromParts(apparentParts);
	const lunar = solar.getLunar();
	// 南半球月令 / 命宫起法与全量版同口径(择日扫描按内嵌八字页的这两项起盘);不传 = 不对冲 / 通行版,其它技法零变化
	const southFlip = !!(params && params.southMonth === 'chong' && isSouthLatitude(params));
	const rawSolarLite = apparentParts === rawParts ? solar : solarFromParts(rawParts);
	const { baziLunar, frameLunar: frameLunarLite, frameSolar: frameSolarLite } = jieqiFrameViews(lunar, solar, rawSolarLite, params && params.zone, southFlip, resolveJieqiFrame(params));
	const eightChar = baziLunar.getEightChar();
	const dayPillarShift = resolveAfter23NewDay(params && params.after23NewDay) === 1;   // 缺键取全局现值(此前缺键 = 不进位)
	eightChar.setSect(dayPillarShift ? 1 : 2);
	const lateZiHourUseNextDay = resolveLateZiHourUseNextDay(params && params.lateZiHourUseNextDay);
	// [B 三档接活] 兼容出口钉 phaseType:2(=lunar 原值):此前硬码 0 的原意即「lunar 现状」(旧世界 0≡2),
	// 档0 补全火土同语义后,0 会覆盖阴干 diShi——其他技法(遁甲/三式等)消费面保持逐字节不变须钉 2。
	const minggongMethod = normalizeMinggongMethod(params && params.minggongMethod);
	const fourColumns = buildFourColumns(eightChar, { lateZiHourUseNextDay, minggongMethod, phaseType: 2, godKeyPos: '年' });
	const ziweiLunar = ziweiLunarFor(lunar, solar, dayPillarShift, apparentParts.hour);
	const gender = Number(params && params.gender) === 0 ? 0 : 1;
	const genderText = gender === 1 ? 'Male' : 'Female';
	return {
		bazi: {
			gender: genderText,
			nongli: buildNongli(lunar, solar, solar, ziweiLunar, frameLunarLite, frameSolarLite),
			fourColumns,
		},
		gender: genderText,
		local: true,
	};
}

// 批A：供 AI 挂载多运限按所选流日/流时无头复算（与四柱同口径，纯 lunar.js）。
export { buildFlowDays, buildFlowHours };

export default buildLocalBaziResult;

// 测试内窥(跨链判别网 zeriCrossChainParity 用;生产勿引)。
export const __testing__ = { equationOfTime, applyApparentSolarTime };
