// 天星那一家「这一刻是……」的读法:引擎给的是一行紧凑读数(「mover=日·from=木·to=金」「日 Long = 270.2190」),
// 这里拆成一两句短话;认不出的读数返回 null(由调用方原样显示)。每一句各自成段,英文 / 日文逐句换。
import { NUMERIC_FIELD_OPTIONS, DEGREE_QUALITY_OPTIONS, HAYYIZ_LEVEL_OPTIONS, PURITY_OPTIONS } from '../divination/zeri/conditionTypes.js';
import { starNameCn } from './zeriFieldWords.js';
import { isUiPhraseMode } from '../utils/uiEnglish.js';

const BODY = { 日: '太阳', 月: '月亮', 水: '水星', 金: '金星', 火: '火星', 木: '木星', 土: '土星', 天: '天王星', 海: '海王星', 冥: '冥王星', 北交: '北交点', 南交: '南交点' };
const LEVEL = { ruler: '庙', exalt: '旺', dayTrip: '昼三分', nightTrip: '夜三分', partTrip: '共管三分', trip: '三分', term: '界', face: '面', exile: '陷', fall: '弱' };
// 单字在译文表里另有所指(「庙」「旺」是七政的亮度,「刑」是地支相刑):英文 / 日文档写成不会认错的两三个字
const LEVEL_WIDE = { ruler: '庙宫', exalt: '旺宫', trip: '三分位', term: '界位', face: '面位', exile: '陷宫', fall: '弱宫' };
const ASPECT_WIDE = { trine: '三分相', square: '四分相', sextile: '六分相' };
const POINT = { sun: '太阳', moon: '月亮', asc: '上升', fortune: '福点', syzygy: '朔望点' };
const ASPECT = { trine: '拱', square: '刑', sextile: '六合' };
const TEMPER = { Chol: '胆汁', Mela: '抑郁', Sang: '多血', Phle: '黏液', Hot: '热', Cold: '冷', Dry: '干', Humi: '湿' };

const body = (s)=>BODY[s] || s;
const bodies = (s)=>s.split('/').map(body).join('、');
const levels = (s, wide)=>s.split('/').map((k)=>(wide && LEVEL_WIDE[k]) || LEVEL[k] || k).join('、');
const aspectWord = (k, wide)=>(wide ? ASPECT_WIDE : ASPECT)[k] || k;
// 选项名里括号补的说明与后面跟的外文不写
const label = (list, v)=>{ const o = list.find((x)=>x.value === v); return o ? o.label.replace(/\([^()]*\)/g, '').replace(/\s+[A-Za-z].*$/, '').replace(/^有情·/, '有情，') : v; };
const sign = (s)=>(/座$/.test(s) ? s : `${s}座`);
// 度数一律度分秒(D);存在事盘里的旧结果还有写小数度的,一样认
const D = '\\d+(?:\\.\\d+)?°(?:\\d+′)?(?:\\d+″)?';
const re = (text)=>new RegExp(text.replace(/<D>/g, D));
// 「日在摩羯 0°13′20″」→「太阳在摩羯座 0°13′20″」
const place = (s)=>{ const m = /^(.+?)在(.+?) (\d+°\d+′(?:\d+″)?)$/.exec(s.trim()); return m ? `${body(m[1])}在${sign(m[2])} ${m[3]}` : s.trim(); };
const RE = {
	aspect: re('^(.+?)—(.+?) 角距 (<D>)\\(距 ([\\d.]+)° 差 (<D>)\\)·(.+)$'),
	dignity: re('^(.+?) 尊贵[:：](.+?)[;；]速 ([+-])(<D>)\\/日$'),
	moon: re('^月速 (<D>)\\/日;(.+)$'),
	at: re('^(\\D+)(<D>)$'),
	toPoint: re('^(.+?)与点角距 (<D>)$'),
	numeric: re('^(\\S+) (\\S+) = (-?)([\\d.]+|<D>)$'),
	antiscia: re('^映点 (<D>)[,，]与目标差 (<D>)$'),
	star: re('^(.+?) (<D>)[,，]与点差 (<D>)$'),
};
const pairs = (s)=>{ const o = {}; s.split('·').forEach((x)=>{ const i = x.indexOf('='); if(i > 0){ o[x.slice(0, i)] = x.slice(i + 1); } }); return o; };

const LIGHT = {
	translation: (o)=>`${body(o.mover)}把光从${body(o.from)}传给${body(o.to)}`,
	collection: (o)=>`${body(o.collector)}收住${body(o.p1)}和${body(o.p2)}的光`,
	prohibition: (o)=>`${body(o.blocker)}抢在${body(o.between)}前面会了${body(o.to)}`,
	frustration: (o)=>`${body(o.frustrated)}要会${body(o.via)}，${body(o.via)}先会了${body(o.to)}`,
	refranation: (o)=>`${body(o.planet)}快要会上${body(o.to)}，却停住了`,
	aversion: (o)=>`${body(o.a)}和${body(o.b)}互相看不见`,
	bending: (o)=>`${body(o.planet)}在${o.at}附近`,
	void: (o)=>`${body(o.planet)}空亡`,
};

// 引擎的读数 → [短句…] | null(认不出) | [](这一类没有读数)。wide = 用不会认错的两三个字(界面按显示语言定;快照恒 false)
export function tianxingReading(type, params, text, wide = isUiPhraseMode()){
	const t = `${text || ''}`.trim();
	const p = params || {};
	let m;
	if(!t || t === '—' || /^实测不可得/.test(t)){ return []; }
	switch(type){
	case 'aspect':
		m = RE.aspect.exec(t);
		return m ? [`${body(m[1])}与${body(m[2])}相距 ${m[3]}`, `离 ${m[4]}° 差 ${m[5]}`, m[6]] : null;
	case 'in_sign': return [place(t)];
	case 'in_house':
		m = /^(.+?)在 (\d+) 宫$/.exec(t);
		return m ? [`${body(m[1])}在第 ${m[2]} 宫`] : null;
	case 'reception': case 'mutual_reception':
		m = /^(.+?)位含(.+?)尊贵[:：](.+?)[;；](.+?)位含(.+?)尊贵[:：](.+)$/.exec(t);
		return m ? [[m[1], m[2], m[3]], [m[4], m[5], m[6]]].map(([a, b, d])=>(d === '无' ? `${body(a)}不在${body(b)}的尊贵处` : `${body(a)}在${body(b)}的${levels(d, wide)}`)) : null;
	case 'rulership':
		m = /^(.+?)落(.+?)[,，]庙主=(.+)$/.exec(t);
		return m ? [`${body(m[1])}在${sign(m[2])}`, `归${body(m[3])}管`] : null;
	case 'dignity_state':
		m = RE.dignity.exec(t);
		return m ? [m[2] === '无' ? `${body(m[1])}没有本质尊贵` : `${body(m[1])}处于${levels(m[2], wide)}`, m[3] === '-' ? '逆行' : '顺行', `一天走 ${m[4]}`] : null;
	case 'considerations':
		m = RE.moon.exec(t);
		return m ? [place(m[2]), `一天走 ${m[1]}`] : null;
	case 'besieged':
		m = /^(.+?) 前=(.+?) 后=(.+)$/.exec(t);
		return m ? [`${body(m[1])}前面是${body(m[2])}`, `后面是${body(m[3])}`] : null;
	case 'aspect_pattern': case 'chart_shape':
		return t.replace(/^盘面七政:/, '').split(' ').map((x)=>{ const k = RE.at.exec(x); return k ? `${body(k[1])} ${k[2]}` : x; });
	case 'point_relation':
		m = RE.toPoint.exec(t);
		if(m){ return [`${body(m[1])}离这一点 ${m[2]}`]; }
		m = /^赤纬 (\S+) vs (\S+)$/.exec(t);
		return m ? [`赤纬 ${m[1]}`, `这一点的赤纬 ${m[2]}`] : null;
	case 'numeric':
		m = RE.numeric.exec(t);
		return m ? [`${body(m[1])}${label(NUMERIC_FIELD_OPTIONS, m[2])} ${/[1-9]/.test(m[4]) ? m[3] : ''}${m[4]}${/°/.test(m[4]) ? '' : '°'}${/Speed$/.test(m[2]) ? '（一天）' : ''}`] : null;
	case 'day_window': return [t.replace(/^当地时刻 /, '当地时间 ')];
	case 'light_dynamics': {
		if(t === '此刻无该学说记录'){ return ['这一刻没有出现']; }
		const say = LIGHT[p.item];
		return say ? t.split(';').map((x)=>say(pairs(x))) : null;
	}
	case 'royal_attendance':
		m = /^(.+?) 第一西没=(.+?),第一东升=(.+)$/.exec(t);
		return m ? [`${body(m[1])}的西没一侧最近的是${body(m[2])}`, `东升一侧最近的是${body(m[3])}`] : null;
	case 'sect_joy':
		if(t === '昼盘' || t === '夜盘'){ return [t]; }
		m = /^(.+?) 得时档=(.+)$/.exec(t);
		if(m){ return [m[2] === 'None' ? `${body(m[1])}不得时` : `${body(m[1])}${label(HAYYIZ_LEVEL_OPTIONS, m[2])}`]; }
		m = /^(.+?) 整宫 (\d+) 宫\(喜乐宫 (\d+)\)$/.exec(t);
		if(m){ return [`${body(m[1])}在第 ${m[2]} 宫`, `它的喜乐宫是第 ${m[3]} 宫`]; }
		m = /^(.+);(昼盘|夜盘)$/.exec(t);
		return m ? [place(m[1]), m[2]] : null;
	case 'degree_state': {
		m = /^(.+?);第(\d+)宿;单度主=(.+?);Darijan=(.+?);度质=(.)$/.exec(t);
		if(!m){ return null; }
		const one = { mansion: `第 ${m[2]} 月站`, monomoiria: `单度主是${body(m[3])}`, darijan: `十度分主是${body(m[4])}`, quality: m[5] === '-' ? '' : `这一度是${label(DEGREE_QUALITY_OPTIONS, m[5])}度` }[p.item];
		return [place(m[1]), one || ''].filter(Boolean);
	}
	case 'decan_state':
		m = /^ASC第(\d+)旬;月第(\d+)旬$/.exec(t);
		if(m){ return [`上升在第 ${m[1]} 旬`, `月亮在第 ${m[2]} 旬`]; }
		m = /^(.+?) 第(\d+)旬·旬主(.+)$/.exec(t);
		return m ? [`${body(m[1])}在第 ${m[2]} 旬`, `旬主是${body(m[3])}`] : null;
	case 'pattern_overview': {
		m = /^龙脉:(.+?)(?:·孤星(.+))?$/.exec(t);
		if(m){ return [m[2] ? `交点一侧只有${body(m[2])}` : ({ embrace: '七颗星都在交点同一侧', intercept: '交点一侧只有两颗互相联结的星' }[m[1]] || '交点两侧都有好几颗星')]; }
		if(t === '孤月独明'){ return ['只有月亮在地平线上']; }
		if(t === '非孤月'){ return ['地平线上不止月亮']; }
		m = /^联结:(.+)$/.exec(t);
		if(m){ return m[1] === '无' ? ['没有这种联结'] : m[1].split(';').map((x)=>{ const k = /^(.+?)-(.+?)\((\d+)_(\d+)\)$/.exec(x); return k ? `${body(k[1])}和${body(k[2])}成 ${k[3]}·${k[4]} 联结` : x; }); }
		m = /^木星(强吉|非强吉)·照耀(\d+)星$/.exec(t);
		if(m){ return [m[1] === '强吉' ? '木星强吉' : '木星不算强吉', `照到 ${m[2]} 颗星`]; }
		m = /^后天凶星:(.+)$/.exec(t);
		if(m){ return [m[1] === '无' ? '没有后天凶星' : `后天凶星是${bodies(m[1])}`]; }
		m = /^有情联结:(.+)$/.exec(t);
		return m ? (m[1] === '无' ? ['没有这种联结'] : m[1].split(';').map((x)=>{ const k = /^(.+?)-(.+?)·(.+)$/.exec(x); return k ? `${body(k[1])}和${body(k[2])}${label(PURITY_OPTIONS, k[3])}` : x; })) : null;
	}
	case 'dispositor_cycle':
		m = /^终极主宰:(.+?);环:(.+)$/.exec(t);
		return m ? [m[1] === '无' ? '没有终极主宰' : `终极主宰是${bodies(m[1])}`, ...(m[2] === '无' ? ['没有互容环'] : m[2].split(';').map((x)=>`互容环：${x.split('-').map(body).join('、')}`))] : null;
	case 'almuten_is':
		m = /^盘主=(.+?)\((\d+)分\)$/.exec(t);
		if(m){ return [`整张盘最有力的是${body(m[1])}`, `${m[2]} 分`]; }
		m = /^第(\d+)宫题主星=(.+)$/.exec(t);
		return m ? [`第 ${m[1]} 宫最有力的是${body(m[2])}`] : null;
	case 'temperament':
		return t.split(' ').map((x)=>{ const k = /^([A-Za-z]+)(-?[\d.]+)$/.exec(x); return k && TEMPER[k[1]] ? `${TEMPER[k[1]]} ${k[2]}` : x; });
	case 'accidental_score':
		m = /^(.+?) 偶然分=(-?\d+)$/.exec(t);
		return m ? [`${body(m[1])}偶然尊贵 ${m[2]} 分`] : null;
	case 'classical_pattern': {
		if(t === '命中:无'){ return ['这一刻没有出现']; }
		const hits = [...t.matchAll(/\{([^{}]*)\}/g)].map((x)=>{ const o = {}; [...x[1].matchAll(/'(\w+)': '([^']*)'/g)].forEach((k)=>{ o[k[1]] = k[2]; }); return o; });
		if(!hits.length){ return null; }
		return hits.map((o)=>(o.over ? `${body(o.over)}压着${body(o.under)}（${aspectWord(o.aspect, wide)}）` : (o.light ? `${body(o.planet)}护卫${body(o.light)}` : `${body(o.planet)}被${body(o.left)}和${body(o.right)}夹住`)));
	}
	case 'eminence_level':
		m = /^显赫 ([\d.]+)\/10·(.+)$/.exec(t);
		return m ? [`显赫分 ${m[1]}`, m[2]] : null;
	case 'lifespan_state':
		m = /^生命主=(.+?);寿主=(.+?);家主=(.+?);盘主=(.+?)(;受克)?$/.exec(t);
		return m ? [m[1] === '无' ? '没有生命主' : `生命主是${POINT[m[1]] || body(m[1])}`, m[2] === '无' ? '没有寿主星' : `寿主星是${body(m[2])}`, m[3] === '无' ? '' : `家主星是${body(m[3])}`, `盘主星是${body(m[4])}`, m[5] ? '生命主受克' : ''].filter(Boolean) : null;
	case 'antiscia':
		m = RE.antiscia.exec(t);
		return m ? [`映点在 ${m[1]}`, `离目标 ${m[2]}`] : null;
	case 'fixed_star':
		m = RE.star.exec(t);
		return m ? [`${starNameCn(m[1])} ${m[2]}`, `离目标 ${m[3]}`] : null;
	case 'planetary_hour':
		m = /^(.+?) 此刻(非?)值([时日])$/.exec(t);
		return m ? [`${m[3] === '日' ? '这一天' : '这会儿'}${m[2] ? '不' : ''}是${body(m[1])}${m[3]}`] : null;
	case 'distribution_state': return [];
	default: return null;
	}
}
