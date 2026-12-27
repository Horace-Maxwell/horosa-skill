// 七政四余 政余格局（Moira DSL，星阙 v2.6.x；verbatim 抽取自 GuoLaoChartMain.js）。
// buildLocalMoiraPatterns(chartObj, fields, params, godRows) → [{name,level:'good'|'bad',detail,dsl},...]
// + buildGodRowsFromChart(chartObj, fields)。纯函数闭包(34 fns + consts)，零 React/this。
// v3.11 wave3b 同源追加（与格局闭包共用 msg / objectLon / houseFullLabel / computeAscSignIndex / orderGods，
// 及同一个 SNAPSHOT_PREFER_LON 黄仪窗口）：[七政四余宫位与二十八宿星曜] buildHouseSuAndGodsSection、
// [神煞] buildRulesGodsSection → buildHouseGodsSection 回退、[相位] buildGuolaoAspectSection
// （含 buildGuolaoAspectRows；v3.13.1 前为 GUOLAO_ASPECT_LABEL_CN / aspectName / buildAspectRows 通用占星相位表）与 signDegMin，逐字。
// 🔴 v3.13.1：[相位] 改与盘面连线同一单源 computeMoiraAspectPairs（GuoLaoMoiraWheel.js，取自 guolaoMoiraWheelLimits.js）——
//   七政七相（會衝刑合半合半刑四合）、按显示偏好勾选与容许度、入相/离相按与位置同口径的日速判；不再读后端 chart.aspects。
// 🔴 v3.13.0：上游 GuoLaoChartMain.js 把这些闭包拆进 components/guolao/main/ ——
//   snapshot.js（格局闭包 / 快照段 / objectLon / orderGods / getZiGods …）、moiraConst.js（MOIRA_* 常量）、
//   format.js（safeList / safeMap / normDegree）、fieldModes.js（signFromLon / guolaoLifeModeFromFields /
//   computeAscSignIndex / houseFullLabel）、aspectsNodeMode.js（buildGuolaoAspectRows；v3.13.1 前 GUOLAO_ASPECT_LABEL_CN / aspectName / buildAspectRows）；
//   msg = components/astro/AstroHelper.js astroMsgPlainText、splitDegree 改名 AstroHelper.signDegMin（函数体逐字同旧），
//   formatGodName 改取 GuoLaoMoiraWheel 的 moiraFormatGodName（cleanText ≡ 旧 replace(/\s+/g,'')）。
//   main/*.js 顶层 import request / services / DateTime（取数编排与 React 页面状态），整份 vendor 仍不可行，故仍逐字抽取。
import * as AstroConst from '../../constants/AstroConst.js';
import * as AstroText from '../../constants/AstroText.js';
import * as SZConst from '../suzhan/SZConst.js';
import * as Su28Helper from '../su28/Su28Helper.js';
import {
	GUOLAO_LIFE_MODE_ASC, GUOLAO_LIFE_MODE_COTRANS, GUOLAO_LIFE_MODE_YUMAO, normalizeGuolaoLifeMode,
	moiraGodsFromRuleHits, moiraLongLifeCharFor, moiraFormatGodName as formatGodName, computeMoiraAspectPairs,
} from './guolaoMoiraWheelLimits.js';
import { parseDateParts } from '../bazi/dateStrSafe.js';
import { MOIRA_PLANET_DEFS } from './moiraWheelDefs.js';

// 七政四余 命主取法 / 宿度制（上游 GuoLaoChartStyle.js，localStorage 偏好）。headless 无持久化 →
// getStored* 回退 星阙 缺省（命主=ASC 命度、宿度制=GUOLAO_DEFAULT_SU28_MODE；v3.13.0 起上游缺省 2→0 荀爽距星，
// 与新盘种子 / 后端缺省同值）。
// 🔴 normalizeGuolaoLifeMode 取上游 GuoLaoChartStyle 现行逐字版（guolaoMoiraWheelLimits.js 同一份）：此前这里是只认
// yumao/cotrans 的旧平移件，gumao（遇卯安命）与地支（自定命宫）被归一成 asc —— computeAscSignIndex/lifeDegree
// 于是不取命度点 LifeMasterDeg74，与上游 GuoLaoMoiraWheel.lifeDegree 分叉。
const getStoredGuolaoLifeMode = () => GUOLAO_LIFE_MODE_ASC;
const getStoredGuolaoSu28Mode = () => 0;

const SIMPLE_TOKEN_MAP = {
	A: '日',
	B: '月',
	C: '水',
	D: '金',
	E: '火',
	F: '木',
	G: '土',
	H: '天王',
	I: '海王',
	J: '冥王',
	K: '北交',
	L: '南交',
	p: '福点',
	v: '暗月',
	w: '紫气',
	y: '凯龙',
	z: '月亮朔望点',
	Y: '月亮插值远地点',
	$: '月亮插值近地点',
	a: '白羊',
	b: '金牛',
	c: '双子',
	d: '巨蟹',
	e: '狮子',
	f: '处女',
	g: '天秤',
	h: '天蝎',
	i: '射手',
	j: '摩羯',
	k: '水瓶',
	l: '双鱼',
	0: '上升',
	1: '天顶',
	2: '天底',
	3: '下降',
	4: '谷神星',
	5: '智神星',
	6: '婚神星',
	7: '灶神星',
	8: '人龙星',
};


const MOIRA_PLANET_ORDER = [
	{id: AstroConst.SUN, name: '日'},
	{id: AstroConst.MOON, name: '月'},
	{id: AstroConst.VENUS, name: '金'},
	{id: AstroConst.JUPITER, name: '木'},
	{id: AstroConst.MERCURY, name: '水'},
	{id: AstroConst.MARS, name: '火'},
	{id: AstroConst.SATURN, name: '土'},
	{id: AstroConst.SOUTH_NODE, name: '计'},
	{id: AstroConst.NORTH_NODE, name: '罗'},
	{id: AstroConst.PURPLE_CLOUDS, name: '炁'},
	{id: AstroConst.DARKMOON, name: '孛'},
];


const MOIRA_BIRTH_GOD_ORDER = ['劫杀', '文昌', '禄勋', '大耗', '月杀', '咸池', '唐符', '天厨', '伏尸', '三刑', '勾神', '蓦越', '黄幡', '的杀', '孤辰', '天喜', '注受', '剑锋', '飞廉', '病符', '紫微', '华盖', '天贵', '六害', '孤虚', '游奕', '年符', '死符', '地雌', '卷舌', '绞杀', '天德', '贯索', '亡神', '国印', '岁殿', '卦气', '空亡', '豹尾', '擎天', '天空', '大杀', '天厄', '月廉', '天雄', '天哭', '天狗', '地耗', '月符', '披头', '红鸾', '岁驾', '小耗', '寡宿', '飞刃', '天耗', '斗杓', '驿马', '阳刃', '阑干', '玉贵', '血刃', '浮沉', '解神'];

const MOIRA_TRANSIT_GOD_ORDER = ['岁驾', '天空', '地雌', '贯索', '五鬼', '死符', '大耗', '天厄', '天雄', '大杀', '卷舌', '天德', '天狗', '蓦越', '亡神', '天喜', '披头', '血刃', '解神', '天哭', '地解', '劫杀', '的杀', '红鸾', '驿马', '游奕', '擎天', '黄幡', '豹尾', '天厨', '三刑', '六害', '咸池', '阳刃', '禄勋', '天贵'];

const MOIRA_PLANET_CN_TO_ID = {
	日: AstroConst.SUN,
	月: AstroConst.MOON,
	水: AstroConst.MERCURY,
	金: AstroConst.VENUS,
	火: AstroConst.MARS,
	木: AstroConst.JUPITER,
	土: AstroConst.SATURN,
	罗: AstroConst.NORTH_NODE,
	计: AstroConst.SOUTH_NODE,
	炁: AstroConst.PURPLE_CLOUDS,
	孛: AstroConst.DARKMOON,
};

const MOIRA_RULER_BY_SIGN = {
	Aries: AstroConst.MARS,
	Taurus: AstroConst.VENUS,
	Gemini: AstroConst.MERCURY,
	Cancer: AstroConst.MOON,
	Leo: AstroConst.SUN,
	Virgo: AstroConst.MERCURY,
	Libra: AstroConst.VENUS,
	Scorpio: AstroConst.MARS,
	Sagittarius: AstroConst.JUPITER,
	Capricorn: AstroConst.SATURN,
	Aquarius: AstroConst.SATURN,
	Pisces: AstroConst.JUPITER,
};

const MOIRA_OVERCOMING = {
	日: '月',
	月: '日',
	金: '火',
	木: '金',
	水: '土',
	火: '水',
	土: '木',
	炁: '金',
	孛: '土',
	罗: '水',
	计: '木',
};


function addLocalMoiraPattern(list, name, level, score, detail, dsl){
	list.push({
		name,
		level,
		score,
		source: 'moira_s.prop-local',
		dsl,
		detail,
	});
}


function buildGodRowsFromChart(result, fields){
	const chart = getChart(result);
	const houses = safeList(chart.houses);
	const ziGods = getZiGods(result);
	const ascSignIndex = computeAscSignIndex(result, chart, fields);
	return houses.map((house, idx)=>{
		const sign = signFromLon(house && house.lon);
		const zi = sign ? SZConst.SignZi[sign] : '';
		const one = zi && ziGods ? safeMap(ziGods[zi]) : {};
		return {
			house: houseFullLabel(house, idx, ascSignIndex),
			zi,
			signName: sign ? msg(sign) : '',
			goodGods: orderGods(one.goodGods, MOIRA_BIRTH_GOD_ORDER),
			neutralGods: orderGods(one.neutralGods, MOIRA_BIRTH_GOD_ORDER),
			badGods: orderGods(one.badGods, MOIRA_BIRTH_GOD_ORDER),
			taisuiGods: orderGods(one.taisuiGods, MOIRA_TRANSIT_GOD_ORDER),
		};
	});
}


function buildLocalMoiraPatterns(chartObj, fields, params, godRows){
	const chart = getChart(chartObj);
	const lifeObj = localLifeObject(chart, fields);
	const lifeLon = objectLon(lifeObj);
	const lifeSignIndex = localLifeSignIndex(chart, fields);
	const selfSignIndex = objectSignIndex(chart, AstroConst.MOON);
	const godSigns = localMoiraGodSigns(godRows);
	const signOf = (name)=>localSignOfCn(chart, name, lifeSignIndex, selfSignIndex, godSigns);
	const same = (a, b)=>a >= 0 && b >= 0 && a === b;
	const rel = (base, offset)=>(base + offset + 12) % 12;
	const sun = signOf('日');
	const moon = signOf('月');
	const venus = signOf('金');
	const mercury = signOf('水');
	const darkMoon = signOf('孛');
	const northNode = signOf('罗');
	const guan = signOf('官');
	const fu = signOf('福');
	const patterns = [];
	const isDay = localMoiraIsDay(params);
	const lifeZi = lifeSignIndex >= 0 ? localSignZi(lifeSignIndex) : '';

	if(lifeSignIndex >= 0 && lifeZi && ('戌亥'.indexOf(lifeZi) >= 0)){
		const diseaseRulerCn = localPlanetCnById(MOIRA_RULER_BY_SIGN[AstroConst.LIST_SIGNS[signOf('疾')]]);
		if(same(signOf(diseaseRulerCn), lifeSignIndex)){
			addLocalMoiraPattern(patterns, '八杀朝天', 'good', '3.2.0', '政余喜格：疾厄宫主入命，且命临戌亥。', '@{@{疾厄}[1]}=@命');
		}
	}
	const moonSign = moon;
	if(moonSign >= 0){
		const sameMoonSignCount = MOIRA_PLANET_ORDER
			.map((item)=>objectSignIndex(chart, item.id))
			.filter((idx)=>idx === moonSign).length;
		if(!isDay && sameMoonSignCount === 1){
			addLocalMoiraPattern(patterns, '孤月独明', 'good', '2.3.0', '政余喜格：夜生月曜独居一方。', '?{孤月} & ?夜');
		}
	}
	if(same(sun, rel(guan, 4)) && same(moon, rel(guan, -4)) || same(sun, rel(guan, -4)) && same(moon, rel(guan, 4))){
		addLocalMoiraPattern(patterns, '日月拱官', 'good', '2.3.0', '政余喜格：日月分拱官禄。', '@日=@官禄+4 & @月=@官禄-4');
	}
	if(same(venus, mercury) && !localMoiraIsWinter(params)){
		addLocalMoiraPattern(patterns, '金水相涵', 'good', '2.3.0', '政余喜格：金水同宫，且不以冬令破格。', '?{金水会} & !?冬');
	}
	const noble = signOf(isDay ? '天贵' : '玉贵');
	if(same(sun, rel(noble, 4)) && same(moon, rel(noble, -4)) || same(sun, rel(noble, -4)) && same(moon, rel(noble, 4))){
		addLocalMoiraPattern(patterns, '日月拱贵人', 'good', '2.2.0', `政余喜格：${isDay ? '昼取天贵' : '夜取玉贵'}，日月分拱。`, '?昼/夜 & 日月拱贵人');
	}
	if(same(lifeSignIndex, signOf('岁驾'))){
		addLocalMoiraPattern(patterns, '命登岁驾', 'good', '2.0.3', '政余喜格：命度临岁驾。', '@命=@{岁驾}');
	}
	if(sun >= 0 && moon >= 0){
		const sunZi = localSignZi(sun);
		const moonZi = localSignZi(moon);
		if(('申酉戌亥子丑'.indexOf(sunZi) >= 0) && ('寅卯辰巳午未'.indexOf(moonZi) >= 0)){
			addLocalMoiraPattern(patterns, '日月失所', 'bad', '2.3.0', '政余忌格：日居西北、月居东南。', '(?{日西}|?{日北}) & (?{月东}|?{月南})');
		}
	}
	if(localMoiraLostRulership(chart, '官', lifeSignIndex, selfSignIndex, godSigns) && localMoiraLostRulership(chart, '福', lifeSignIndex, selfSignIndex, godSigns)){
		addLocalMoiraPattern(patterns, '官福失垣', 'bad', '2.2.0', '政余忌格：官禄、福德主失垣。', '?{官失垣} & ?{福失垣}');
	}
	if(same(darkMoon, sun)){
		addLocalMoiraPattern(patterns, '孛犯太阳', 'bad', '2.2.0', '政余忌格：孛与太阳同宫。', '?{日孛遇}');
	}
	if(same(northNode, sun)){
		addLocalMoiraPattern(patterns, '罗犯太阳', 'bad', '2.2.0', '政余忌格：罗与太阳同宫。', '?{日罗遇}');
	}
	if(same(northNode, darkMoon)){
		addLocalMoiraPattern(patterns, '孛罗交战', 'bad', '2.2.0', '政余忌格：罗孛同宫。', '?{罗孛遇}');
	}
	if(localMoiraNearSignBoundary(lifeLon) || localMoiraNearSuBoundary(chart, lifeLon)){
		addLocalMoiraPattern(patterns, '命坐两歧', 'bad', '2.0.4', '政余忌格：命度近宫界或宿界。', '?{命宫歧} | ?{命宿歧}');
	}
	return patterns.sort((a, b)=>{
		const la = a.level === 'good' ? 0 : (a.level === 'bad' ? 1 : 2);
		const lb = b.level === 'good' ? 0 : (b.level === 'bad' ? 1 : 2);
		return la - lb;
	});
}


function computeAscSignIndex(result, chart, fields){
	const objects = chart && chart.objects ? chart.objects : [];
	if(!objects.length){
		return -1;
	}
	const life = Number(lifeDegree(chart, fields, true));
	if(!Number.isFinite(life)){
		return -1;
	}
	return Math.floor((((life % 360) + 360) % 360) / 30);
}


function findChartObject(chart, id){
	return safeList(chart.objects).find((obj)=>obj && obj.id === id);
}


function getChart(result){
	const root = getChartRoot(result);
	return root.chart || {};
}


function getChartRoot(result){
	return result || {};
}


function getZiGods(result){
	const root = getChartRoot(result);
	const chart = getChart(root);
	const rootGods = root.nongli && root.nongli.bazi && root.nongli.bazi.guolaoGods
		? root.nongli.bazi.guolaoGods.ziGods : null;
	const chartGods = chart.nongli && chart.nongli.bazi && chart.nongli.bazi.guolaoGods
		? chart.nongli.bazi.guolaoGods.ziGods : null;
	return chartGods || rootGods || {};
}


function guolaoLifeModeFromFields(fields){
	if(fields && fields.guolaoLifeMode && fields.guolaoLifeMode.value !== undefined && fields.guolaoLifeMode.value !== null){
		return normalizeGuolaoLifeMode(fields.guolaoLifeMode.value);
	}
	return getStoredGuolaoLifeMode();
}

// 七政宿度制(su28Mode 0-4)：优先 fields.doubingSu28（页面选/存盘值，数据丢失修复后保真），
// 缺省回退 getStoredGuolaoSu28Mode（AI 挂载抽屉「宿度制」/全局默认 2）。与 命度/罗计 同口径。

function houseFullLabel(house, idx, ascSignIndex){
	let houseName = msg(house && house.id ? house.id : null) || `第${idx + 1}宫`;
	const sign = signFromLon(house ? house.lon : null);
	if(!sign){
		return houseName;
	}
	const signIdx = AstroConst.LIST_SIGNS.indexOf(sign);
	if(signIdx >= 0 && ascSignIndex >= 0){
		const hnum = (signIdx - ascSignIndex + 12) % 12 + 1;
		houseName = `第${hnum}宫`;
	}
	const zi = SZConst.SignZi[sign] || '';
	const area = (SZConst.SZSigns[signIdx] && SZConst.SZSigns[signIdx].length >= 2)
		? `${SZConst.SZSigns[signIdx][0]}${SZConst.SZSigns[signIdx][1]}`
		: '';
	const signName = AstroText.AstroMsgCN[sign] || msg(sign);
	return `${zi}—${area}—${signName}座—${houseName}`;
}


function isEncodedToken(text){
	return /^[A-Za-z0-9${}]$/.test((text || '').trim());
}


function localLifeObject(chart, fields){
	const mode = guolaoLifeModeFromFields(fields);
	const life = findChartObject(chart, AstroConst.LIFEMASTERDEG74);
	const asc = findChartObject(chart, AstroConst.ASC);
	const sun = findChartObject(chart, AstroConst.SUN);
	if(mode === GUOLAO_LIFE_MODE_YUMAO || mode === GUOLAO_LIFE_MODE_COTRANS){
		return life || asc || sun || null;
	}
	return asc || life || sun || null;
}


function localLifeSignIndex(chart, fields){
	const life = localLifeObject(chart, fields);
	const lon = objectLon(life);
	return lon === null ? -1 : signIndexFromLon(lon);
}


function localMoiraGodSigns(godRows){
	const res = {};
	safeList(godRows).forEach((row)=>{
		const signIdx = ['戌', '酉', '申', '未', '午', '巳', '辰', '卯', '寅', '丑', '子', '亥'].indexOf(row.zi);
		if(signIdx < 0){
			return;
		}
		['goodGods', 'neutralGods', 'badGods', 'taisuiGods'].forEach((key)=>{
			safeList(row[key]).forEach((name)=>{
				const val = formatGodName(name);
				if(val && res[val] === undefined){
					res[val] = signIdx;
				}
			});
		});
	});
	return res;
}


function localMoiraHouseSign(lifeSignIndex, houseOffset){
	return lifeSignIndex < 0 ? -1 : (lifeSignIndex + houseOffset + 12) % 12;
}


function localMoiraIsDay(params){
	const hour = Number(`${params && params.time ? params.time : '12:00:00'}`.split(':')[0]);
	return Number.isFinite(hour) ? hour >= 6 && hour < 18 : true;
}


function localMoiraIsWinter(params){
	// 日期串单源拆(公元前 '-0300-12-10' 不会把年当成月)
	const p = parseDateParts(params && params.date ? params.date : '');
	const month = p ? p.month : NaN;
	return month === 11 || month === 12 || month === 1;
}


function localMoiraLostRulership(chart, subject, lifeSignIndex, selfSignIndex, godSigns){
	const signIdx = localSignOfCn(chart, subject, lifeSignIndex, selfSignIndex, godSigns);
	if(signIdx < 0){
		return false;
	}
	const sign = AstroConst.LIST_SIGNS[signIdx];
	const rulerId = MOIRA_RULER_BY_SIGN[sign];
	const rulerCn = localPlanetCnById(rulerId);
	const rulerSign = objectSignIndex(chart, rulerId);
	if(rulerSign < 0){
		return false;
	}
	const rulerOfRulerSign = localPlanetCnById(MOIRA_RULER_BY_SIGN[AstroConst.LIST_SIGNS[rulerSign]]);
	return rulerOfRulerSign === MOIRA_OVERCOMING[rulerCn];
}


function localMoiraNearSignBoundary(lon){
	if(lon === null){
		return false;
	}
	const val = ((lon % 30) + 30) % 30;
	return val <= 1 || val >= 29;
}


function localMoiraNearSuBoundary(chart, lon){
	if(lon === null){
		return false;
	}
	return safeList(chart && chart.fixedStarSu28).some((item)=>{
		const ra = normDegree(item && item.ra);
		if(ra === null){
			return false;
		}
		const diff = Math.abs(normDegree(lon) - ra);
		return Math.min(diff, 360 - diff) <= 1;
	});
}


function localPlanetCnById(id){
	const row = MOIRA_PLANET_ORDER.find((item)=>item.id === id);
	return row ? row.name : msg(id);
}


function localSignOfCn(chart, name, lifeSignIndex, selfSignIndex, godSigns){
	const houseMap = {
		命: localMoiraHouseSign(lifeSignIndex, 0),
		命宫: localMoiraHouseSign(lifeSignIndex, 0),
		财: localMoiraHouseSign(lifeSignIndex, 1),
		财帛: localMoiraHouseSign(lifeSignIndex, 1),
		兄弟: localMoiraHouseSign(lifeSignIndex, 2),
		田: localMoiraHouseSign(lifeSignIndex, 3),
		田宅: localMoiraHouseSign(lifeSignIndex, 3),
		嗣: localMoiraHouseSign(lifeSignIndex, 4),
		男女: localMoiraHouseSign(lifeSignIndex, 4),
		奴: localMoiraHouseSign(lifeSignIndex, 5),
		奴仆: localMoiraHouseSign(lifeSignIndex, 5),
		妻: localMoiraHouseSign(lifeSignIndex, 6),
		夫妻: localMoiraHouseSign(lifeSignIndex, 6),
		疾: localMoiraHouseSign(lifeSignIndex, 7),
		疾厄: localMoiraHouseSign(lifeSignIndex, 7),
		迁: localMoiraHouseSign(lifeSignIndex, 8),
		迁移: localMoiraHouseSign(lifeSignIndex, 8),
		官: localMoiraHouseSign(lifeSignIndex, 9),
		官禄: localMoiraHouseSign(lifeSignIndex, 9),
		福: localMoiraHouseSign(lifeSignIndex, 10),
		福德: localMoiraHouseSign(lifeSignIndex, 10),
		相: localMoiraHouseSign(lifeSignIndex, 11),
		相貌: localMoiraHouseSign(lifeSignIndex, 11),
		身: selfSignIndex,
	};
	if(Object.prototype.hasOwnProperty.call(houseMap, name)){
		return houseMap[name];
	}
	if(godSigns && godSigns[name] !== undefined){
		return godSigns[name];
	}
	if(MOIRA_PLANET_CN_TO_ID[name]){
		return objectSignIndex(chart, MOIRA_PLANET_CN_TO_ID[name]);
	}
	const signs = ['戌', '酉', '申', '未', '午', '巳', '辰', '卯', '寅', '丑', '子', '亥'];
	const idx = signs.indexOf(name);
	return idx >= 0 ? idx : -1;
}


function localSignZi(signIdx){
	const sign = AstroConst.LIST_SIGNS[(signIdx + 12) % 12];
	return sign ? (SZConst.SignZi[sign] || '') : '';
}


function msg(id){
	if(id === undefined || id === null){
		return '';
	}
	if(AstroText.AstroTxtMsg[id]){
		return AstroText.AstroTxtMsg[id];
	}
	if(AstroText.AstroMsg[id]){
		const val = AstroText.AstroMsg[id];
		if(!isEncodedToken(val)){
			return `${val}`;
		}
	}
	const one = `${id}`.trim();
	if(one.length === 1 && SIMPLE_TOKEN_MAP[one]){
		return SIMPLE_TOKEN_MAP[one];
	}
	return `${id}`;
}


function normDegree(val){
	let deg = Number(val);
	if(!Number.isFinite(deg)){
		return null;
	}
	deg %= 360;
	if(deg < 0){
		deg += 360;
	}
	return deg;
}


let SNAPSHOT_PREFER_LON = false;
function objectLon(obj){
	const raw = obj && (SNAPSHOT_PREFER_LON && obj.lon !== undefined ? obj.lon : (obj.ra !== undefined ? obj.ra : obj.lon));
	const lon = normDegree(raw);
	if(lon !== null){
		return lon;
	}
	const sign = obj && obj.sign ? AstroConst.LIST_SIGNS.indexOf(obj.sign) : -1;
	const signlon = Number(obj && obj.signlon);
	if(sign >= 0 && Number.isFinite(signlon)){
		return normDegree(sign * 30 + signlon);
	}
	return null;
}


function objectSignIndex(chart, id){
	const obj = findChartObject(chart, id);
	const lon = objectLon(obj);
	return lon === null ? -1 : signIndexFromLon(lon);
}


function orderGods(list, order){
	const priority = new Map(order.map((name, idx)=>[name, idx]));
	const seen = new Set();
	return safeList(list).map(formatGodName).filter((item)=>{
		if(!item || seen.has(item)){
			return false;
		}
		seen.add(item);
		return true;
	}).sort((a, b)=>{
		const ia = priority.has(a) ? priority.get(a) : 999;
		const ib = priority.has(b) ? priority.get(b) : 999;
		if(ia !== ib){
			return ia - ib;
		}
		return `${a}`.localeCompare(`${b}`, 'zh-Hans-CN');
	});
}




function safeList(val){
	return Array.isArray(val) ? val : [];
}


function safeMap(val){
	return val && typeof val === 'object' ? val : {};
}


function signFromLon(lon){
	if(lon === undefined || lon === null || Number.isNaN(Number(lon))){
		return null;
	}
	let val = Number(lon) % 360;
	if(val < 0){
		val += 360;
	}
	const idx = Math.floor(val / 30) % 12;
	return AstroConst.LIST_SIGNS[idx];
}


function signIndexFromLon(lon){
	const sign = signFromLon(lon);
	return sign ? AstroConst.LIST_SIGNS.indexOf(sign) : -1;
}




// ── 以下逐字取自上游 GuoLaoMoiraWheel.js：computeAscSignIndex（v3.11.0 Q-200/T-127「第 N 宫以七政自身命宫为第 1 宫」）
// 改读命度 lifeDegree（命主取法 asc/日出/赤黄/古法遇卯/自定），不再读宿占页「人事十二宫起盘」键。依赖闭包 = 下列 6 个声明
// + 本文件既有的 normalizeGuolaoLifeMode / getStoredGuolaoLifeMode / GUOLAO_LIFE_MODE_ASC + AstroConst.LIFEMASTERDEG74/ASC/SUN。

function findObject(chart, id){
	const objects = chart && chart.objects ? chart.objects : [];
	return objects.find((obj)=>obj.id === id);
}

function objectRa(obj, preferLon = false){
	const num = Number(obj && (preferLon && obj.lon !== undefined ? obj.lon : (obj.ra !== undefined ? obj.ra : obj.lon)));
	return Number.isFinite(num) ? num : null;
}

function isZhengSiderealChart(chart){
	const params = chart && chart.params ? chart.params : {};
	return Number(params.doubingSu28) === 4 || Number(params.guolaoZhengSidereal) === 1;
}

function isEclipticDisplayChart(chart){
	const coord = chart && chart.displayCoord;
	if(coord === 'ecliptic'){ return true; }
	if(coord === 'equatorial'){ return false; }
	return isZhengSiderealChart(chart);
}

function lifeModeFromFields(fields){
	if(fields && fields.guolaoLifeMode && fields.guolaoLifeMode.value !== undefined && fields.guolaoLifeMode.value !== null){
		return normalizeGuolaoLifeMode(fields.guolaoLifeMode.value);
	}
	return getStoredGuolaoLifeMode();
}

function lifeDegree(chart, fields, forceLon){
	const life = findObject(chart, AstroConst.LIFEMASTERDEG74);
	const asc = findObject(chart, AstroConst.ASC);
	const sun = findObject(chart, AstroConst.SUN);
	const lifeMode = lifeModeFromFields(fields);
	// R: 除「占星上升」外(asc 直接用上升点),日出/赤黄/古法遇卯/自定命宫(地支)均以 BaZi 算出的 LifeMasterDeg74 为命度起宫。
	const useLifeMaster = lifeMode !== GUOLAO_LIFE_MODE_ASC;
	// forceLon=true:恒取黄经命度(供 12 宫/地支/小限飞限用,宫位系黄道划分,不随宿度制显示坐标变)。
	const preferLon = forceLon === true ? true : isEclipticDisplayChart(chart);
	const primary = useLifeMaster ? objectRa(life, preferLon) : objectRa(asc, preferLon);
	const secondary = useLifeMaster ? objectRa(asc, preferLon) : objectRa(life, preferLon);
	const val = primary !== null ? primary : (secondary !== null ? secondary : objectRa(sun, preferLon));
	return val === null ? 0 : val;
}


// skill 侧桥接：上游模块级 SNAPSHOT_PREFER_LON 只在 buildGuolaoSnapshotTextV2 生命周期内为真（黄仪盘
// displayCoord==='ecliptic' 时快照整段走黄经），盘面 UI 路径恒 false；skill 只产快照 → 以同一判据置位、finally 复位。
// godRows 与格局都在该窗口内求值，与上游 buildGuolaoPatternSection 同序。
function buildLocalMoiraPatternsForSnapshot(result, fields, params){
	const _snapChart = result && result.chart ? result.chart : result;
	SNAPSHOT_PREFER_LON = !!(_snapChart && _snapChart.displayCoord === 'ecliptic');
	try{
		const godRows = buildGodRowsFromChart(result, fields);
		return { godRows, patterns: buildLocalMoiraPatterns(result, fields, params, godRows) || [] };
	}finally{
		SNAPSHOT_PREFER_LON = false;
	}
}


// ── 以下逐字取自上游（v3.11 wave3b 抽自 GuoLaoChartMain.js；v3.13.0 起在 main/snapshot.js / main/aspectsNodeMode.js）──

// 上游 components/astro/AstroHelper.js signDegMin（v3.13.0 前为 GuoLaoChartMain.js 私有 splitDegree，函数体逐字同）
// 座内度分:黄经(可负,先补 360)→ [座内整度, 整分](均向下取整);非数 → [0, 0]。
// 从宿头量起的度分:宿有宽过三十度的(井宿约三十三度),不按一座三十度折回
function suDegMin(degree){
	const d = Number(degree);
	if(!Number.isFinite(d)){ return [0, 0]; }
	const all = (d < 0 ? d + 360 : d) % 360;   // 正数不先加再减一圈:会丢末位,分数少一分
	const deg = Math.floor(all);
	return [deg, Math.floor((all - deg) * 60)];
}

function signDegMin(degree){
	let d = Number(degree);
	if(Number.isNaN(d)){
		return [0, 0];
	}
	if(d < 0){
		d += 360;
	}
	const deg = Math.floor(d % 30);
	const min = Math.floor(((d % 30) - deg) * 60);
	return [deg, min];
}

// main/aspectsNodeMode.js（v3.16.0，逐字）：七政里两个交点按「罗睺 / 计都」写，不写「北交 / 南交」。
// 本页盘上 NORTH_NODE 这个 id 就是罗睺、SOUTH_NODE 就是计都(缺省北计南罗档已把两交点 id 对调,见 applyGuolaoNodeMode),
// 照通用占星名写会把缺省档的升交点(计都所在)标成「南交」,与 [起盘信息] 的罗计档、帮助说法自相矛盾。
function guolaoObjName(id){
	if(id === AstroConst.NORTH_NODE){ return '罗睺'; }
	if(id === AstroConst.SOUTH_NODE){ return '计都'; }
	if(id === AstroConst.DARKMOON){ return '月孛'; }
	return msg(id);
}

// main/aspectsNodeMode.js:8-23（v3.13.1 起逐字；v3.16.0 起行名走 guolaoObjName）
// 七政相位行(右栏「相位」页与 AI 快照同用):与盘面连线同一单源 computeMoiraAspectPairs ——
// 七种七政相位(會 0° / 衝 180° / 刑 90° / 合 120° / 半合 60° / 半刑 45°·135° / 四合 30°·150°),
// 只列已勾选的相位药丸、按左栏容许度设置、隐藏的曜不列。曾按通用占星相位表列(合 = 0°,名称与容许度都与盘面不同)。
// prefs = 七政显示偏好(guolaoDisplay:aspects / aspectOrbs / hiddenPlanets)。
function buildGuolaoAspectRows(chart, prefs){
	const p = prefs || {};
	const pairs = computeMoiraAspectPairs(chart, { aspectSet: p.aspects, aspectOrbs: p.aspectOrbs, hiddenPlanets: p.hiddenPlanets });
	return pairs.map((pr)=>({
		key: `${pr.a.id}-${pr.b.id}-${pr.aspect.key}`,
		from: guolaoObjName(pr.a.id),
		to: guolaoObjName(pr.b.id),
		aspect: `${pr.aspect.key} ${pr.angle}°`,
		state: pr.state,
		orb: `${Math.round(pr.orb * 1000) / 1000}`,
	}));
}

// main/snapshot.js:674-762
// GFM 表化(段内排版,值零变化):行=宫×宿(空宫一行 无/无),宫内星列表一 cell 内联「；」相接,
// 星字串(曜 d˚宿m分)与旧「星曜：」行逐字同。(宫位,宿,星)元组集合证明见 guolaoSnapshotTables.test.js。
export function buildHouseSuAndGodsSection(result, planetDisplay, fields, hiddenPlanets){
	const chart = result && result.chart ? result.chart : {};
	const houses = chart && chart.houses ? chart.houses : [];
	const objects = chart && chart.objects ? chart.objects : [];
	const ascSignIndex = computeAscSignIndex(result, chart, fields);
	const visibleSet = planetDisplay && planetDisplay.length ? new Set(planetDisplay) : null;
	const own = {};
	MOIRA_PLANET_DEFS.forEach((d)=>{ own[d.id] = (hiddenPlanets || []).indexOf(d.label) < 0; });
	const lines = [];
	// 每颗星归哪一宫:与盘面、「庙旺」一表同一算法,按落在哪一支归。后端的 house 贴着宫界时会差一宫
	const palaceSigns = houses.map((h)=>signFromLon(h ? h.lon : null));
	const oneSignEach = new Set(palaceSigns.filter(Boolean)).size === houses.length;   // 一宫一支才这样归;不等宫制照后端
	const inPalace = (obj, house, idx)=>{
		const sign = oneSignEach && obj.house && signFromLon(objectLon(obj));   // 四轴不带宫,本来就不列
		return sign ? palaceSigns[idx] === sign : obj.house === house.id;
	};

	houses.forEach((house, idx)=>{
		const label = houseFullLabel(house, idx, ascSignIndex);
		let inHouse = objects.filter((obj)=>{
			if(!inPalace(obj, house, idx)){
				return false;
			}
			if(own[obj.id] !== undefined){
				return own[obj.id];
			}
			if(visibleSet){
				return visibleSet.has(obj.id);
			}
			return AstroConst.isTraditionPlanet(obj.id);
		});
		inHouse = inHouse.sort((a, b)=>{
			if(a.ra > 300 && b.ra < 30){
				return -1;
			}
			// 环形序须对称全序:跨 0°RA 两向都判,单侧判 = 非对称比较器,sort 行为未定义。
			if(b.ra > 300 && a.ra < 30){
				return 1;
			}
			return a.ra - b.ra;
		});

		if(inHouse.length === 0){
			lines.push(`| ${label} | 无 | 无 |`);
			return;
		}
		const suMap = new Map();
		inHouse.forEach((obj)=>{
			const su = obj.su28 || '未知宿';
			if(!suMap.has(su)){
				suMap.set(su, []);
			}
			suMap.get(su).push(obj);
		});

		const suKeys = Array.from(suMap.keys()).sort((a, b)=>{
			const ia = Su28Helper.Su28.indexOf(a);
			const ib = Su28Helper.Su28.indexOf(b);
			if(ia < 0 && ib < 0){
				return `${a}`.localeCompare(`${b}`, 'zh-Hans-CN');
			}
			if(ia < 0){
				return 1;
			}
			if(ib < 0){
				return -1;
			}
			return ia - ib;
		});

		suKeys.forEach((su)=>{
			const list = suMap.get(su) || [];
			const stars = list.map((obj)=>{
				let radeg = Number(objectLon(obj));
				if(!Number.isNaN(radeg)){
					const suRef = (chart.fixedStarSu28 || []).find((it)=>it.name === su);
					if(suRef && suRef.ra !== undefined && suRef.ra !== null){
						radeg = Number(objectLon(obj)) - Number(suRef.ra);
						if(radeg < 0){
							radeg += 360;
						}
					}else{
						radeg = Number(obj.signlon);
					}
				}else{
					radeg = Number(obj.signlon);
				}
				const sd = suDegMin(radeg);
				return `${guolaoObjName(obj.id)} ${sd[0]}˚${su}${sd[1]}分`;
			});
			lines.push(`| ${label} | ${su} | ${stars.join('；') || '无'} |`);
		});
	});
	if(!lines.length){
		return '';
	}
	return ['| 宫位 | 二十八宿 | 星曜 |', '| --- | --- | --- |'].concat(lines).join('\n').trim();
}

// main/snapshot.js:764-791
function buildHouseGodsSection(result, fields){
	const chart = result && result.chart ? result.chart : {};
	const houses = chart && chart.houses ? chart.houses : [];
	const ascSignIndex = computeAscSignIndex(result, chart, fields);
	const rootZiGods = result && result.nongli && result.nongli.bazi && result.nongli.bazi.guolaoGods
		? result.nongli.bazi.guolaoGods.ziGods : null;
	const chartZiGods = chart && chart.nongli && chart.nongli.bazi && chart.nongli.bazi.guolaoGods
		? chart.nongli.bazi.guolaoGods.ziGods : null;
	const ziGods = chartZiGods || rootZiGods || null;
	const lines = [];

	houses.forEach((house, idx)=>{
		lines.push(`宫位：${houseFullLabel(house, idx, ascSignIndex)}`);
		const sign = signFromLon(house.lon);
		const zi = sign ? SZConst.SignZi[sign] : null;
		const gz = ziGods && zi ? ziGods[zi] : null;
		const allGods = orderGods(gz ? []
			.concat(gz.goodGods || [])
			.concat(gz.neutralGods || [])
			.concat(gz.badGods || []) : [], MOIRA_BIRTH_GOD_ORDER);
		const taiGods = orderGods(gz ? (gz.taisuiGods || []) : [], MOIRA_TRANSIT_GOD_ORDER);
		lines.push(`神煞：${allGods.join('、') || '无'}`);
		lines.push(`太岁神：${taiGods.join('、') || '无'}`);
		lines.push('');
	});

	return lines.join('\n').trim();
}

// main/snapshot.js:837-853
// AI 快照·神煞段与盘面同源(rules 引擎 godHits+十二长生;rules 未到回退历法 ziGods)——
// 「显示什么就导出什么」:盘面/右栏已切 rules 源,快照必须同步,防 AI 拿到另一套神煞。
function buildRulesGodsSection(moiraRules){
	const hits = moiraRules && moiraRules.godHits;
	if(!hits || !hits.length){
		return '';
	}
	const ZHI12 = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
	const out = [];
	ZHI12.forEach((zi)=>{
		const gods = moiraGodsFromRuleHits(moiraRules, zi, 'birth') || [];
		const ll = moiraLongLifeCharFor(moiraRules, zi, 'birth');
		const all = (ll ? [ll] : []).concat(gods);
		if(all.length){
			out.push(`${zi}：${all.join('、')}`);
		}
	});
	return out.join('\n');
}

// main/snapshot.js:1250-1271（v3.13.1，逐字）
// AI 快照·相位段:与右栏「相位」页、盘上的相位连线同一单源(buildGuolaoAspectRows → computeMoiraAspectPairs):
// 七政相位、按显示偏好的相位勾选与容许度;异常降级「无」。displayPrefs 缺省 = 出厂(會衝刑合半合、内置容许度)。
export function buildGuolaoAspectSection(result, displayPrefs){
	try{
		const chart = getChart(result);
		const rows = buildGuolaoAspectRows(chart, displayPrefs);
		if(!rows || !rows.length){
			return '无';
		}
		// GFM 表化(段内排版,值零变化):五元组(主体/相位/对象/状态/误差)与旧行一一对应,
		// 无误差值 cell='—'(旧行该情形整个省略「，误差X」)。元组集合证明见 guolaoSnapshotTables.test.js。
		const out = [];
		out.push('| 主体 | 相位 | 对象 | 状态 | 误差 |');
		out.push('| --- | --- | --- | --- | --- |');
		rows.forEach((row)=>{
			out.push(`| ${row.from} | ${row.aspect} | ${row.to} | ${row.state} | ${row.orb || '—'} |`);
		});
		return out.join('\n');
	}catch(e){
		return '无';
	}
}

// skill 侧桥接（同 buildLocalMoiraPatternsForSnapshot）：上游 _buildGuolaoSnapshotTextV2Core（:2031-2140）在一次
// SNAPSHOT_PREFER_LON 黄仪窗口内依次产 [七政四余宫位与二十八宿星曜]（:2079 buildHouseSuAndGodsSection(result,
// planetDisplay, fields)——无头 buildGuolaoSnapshotForFields 传 null）、[神煞]（:2086 rules 源 → 历法 ziGods 回退）
// 与 [相位]（main/snapshot.js:1221 buildGuolaoAspectSection(result, _gDisp)）。三段取值表达式与各自 `|| '无'` 兜底逐字照搬。
// displayPrefs = 上游 _gDisp（页面显示偏好；headless 由 Python 给，缺 aspects/aspectOrbs/hiddenPlanets → 出厂缺省，
// 同上游 getStoredGuolaoDisplay 读不到键时的 GUOLAO_DEFAULT_DISPLAY）。
function buildGuolaoSnapshotTablesForSnapshot(result, fields, moiraRules, displayPrefs){
	const _snapChart = result && result.chart ? result.chart : result;
	SNAPSHOT_PREFER_LON = !!(_snapChart && _snapChart.displayCoord === 'ecliptic');
	try{
		return {
			houseSu: buildHouseSuAndGodsSection(result, null, fields) || '无',
			gods: buildRulesGodsSection(moiraRules) || buildHouseGodsSection(result, fields) || '无',
			aspects: buildGuolaoAspectSection(result, displayPrefs) || '无',
		};
	}finally{
		SNAPSHOT_PREFER_LON = false;
	}
}

export {
	buildLocalMoiraPatterns, buildGodRowsFromChart, buildLocalMoiraPatternsForSnapshot,
	buildGuolaoSnapshotTablesForSnapshot, buildHouseGodsSection, buildRulesGodsSection,
};
