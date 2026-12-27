// 梅花易数 · 断语。全部查表:大字结论由「用」与「变」两卦对体的关系定,占类断语照录十八占原文,不生成文字。
//
// 大字结论的来历:
//   「用吉變凶者，先吉後凶；用凶變吉者，先凶後吉。體剋用，諸事吉；用剋體，諸事凶。體生用，有耗失之患；用生體，有進益之喜。體用比和，則百事順遂」(卷二 體用總訣)
//   「變卦剋體，事於末後，必有不吉。變生體及比和，則事事臨終有吉利」(卷三 體用互變之訣)
// 「先吉后凶」「先凶后吉」是原话;其余几句由这两条合成,用平常话写。
import { GUA_ELEM } from './bagua.js';
import { SHIBAZHAN, SHIBAZHAN_KEYS, TIANSHI_BY_GUA, TIANSHI_XIA, TIANSHI_DONG } from './data/shibazhan.js';
import { SHENG_TI, KE_TI, NEITHER, ZHUSHI_SRC } from './data/shengkeZhushi.js';

// ── 占测事项(两种盘共用)→ 十八占。对应关系是本软件配的,书里没有这张表 ──
export const TOPIC_BY_ASK = {
	self: 'renshi', opponent: 'yejian', wealth: 'qiucai', career: 'qiuming',
	marriage_m: 'hunyin', marriage_f: 'hunyin', illness: 'jibing', doctor: 'jibing', children: 'shengchan',
	lost: 'shiwu', travel: 'chuxing', lawsuit: 'guansong', thief: 'guansong', home: 'jiazhai', study: 'qiuming',
	weather_rain: 'tianshi', weather_sun: 'tianshi',
	parents: 'renshi', sibling: 'renshi', guochao: 'renshi', guishen: 'renshi',
};
// 「看成」哪一占:每个占测事项给几个相近的,第一个是缺省
const ALTS = {
	self: ['renshi', 'qiumou', 'yinshi'], opponent: ['yejian', 'renshi', 'qiumou'], wealth: ['qiucai', 'jiaoyi', 'qiumou'],
	career: ['qiuming', 'qiumou'], study: ['qiuming', 'qiumou'], home: ['jiazhai', 'wushe', 'fenmu'],
	travel: ['chuxing', 'xingren'], lost: ['shiwu', 'qiucai'], thief: ['guansong', 'shiwu'], lawsuit: ['guansong', 'renshi'],
	parents: ['renshi', 'wushe', 'jiaoyi'], sibling: ['renshi', 'qiumou'], guishen: ['renshi', 'jibing'], children: ['shengchan', 'renshi'],
};
/** 占类:手选的「看成」优先,否则按占测事项 */
export function topicOf(askType, picked){
	const auto = TOPIC_BY_ASK[askType] || 'renshi';
	const key = SHIBAZHAN_KEYS.indexOf(picked) >= 0 ? picked : auto;
	return { key, auto, alts: ALTS[askType] || [auto] };
}

// 占某事时类象先看哪几类(原书类象表里的项名;配法是本软件的)
export const TOPIC_LEIXIANG = {
	tianshi: ['天时', '时序'], renshi: ['人事', '人物', '时序'], jiazhai: ['家宅', '屋舍', '人物'], wushe: ['屋舍', '地理', '家宅'],
	hunyin: ['婚姻', '人物', '时序'], shengchan: ['生产', '人物', '时序'], yinshi: ['饮食', '五味', '人物'], qiumou: ['谋望', '人物', '时序'],
	qiuming: ['求名', '方道', '时序'], qiucai: ['求利', '静物', '方道'], jiaoyi: ['交易', '静物', '时序'], chuxing: ['出行', '方道', '时序'],
	xingren: ['出行', '方道', '人物'], yejian: ['谒见', '人物', '方道'], shiwu: ['静物', '方道', '屋舍', '人物'], jibing: ['疾病', '身体', '时序'],
	guansong: ['官讼', '人物', '时序'], fenmu: ['坟墓', '地理', '方道'],
};

// 体这一边看过去的短名(盘上写在卦旁)
export const REL_SHORT = { 用生体: '生体', 体克用: '受体克', 比和: '比和', 体生用: '泄体', 用克体: '克体' };

// 用卦落在哪一等。体克用一般是吉,这几占原书另有说法:成得慢、有阻,不能一律写顺
const TI_KE_CHI = ['hunyin', 'qiumou', 'qiuming', 'xingren', 'shiwu'];
const TI_KE_ZU = ['yinshi', 'shengchan'];
function frontOf(rel, topic){
	if(rel === '用克体'){ return 'ke'; }
	if(rel === '体生用'){ return topic === 'shengchan' ? 'shun' : 'hao'; }   // 生产占「體生用，利於子」
	if(rel === '体克用'){ return TI_KE_CHI.indexOf(topic) >= 0 ? 'chi' : (TI_KE_ZU.indexOf(topic) >= 0 ? 'zu' : 'shun'); }
	return 'shun';
}
const endOf = (rel)=>({ 用生体: 'shun', 比和: 'shun', 用克体: 'ke', 体克用: 'ping', 体生用: 'hao' }[rel]);

// 大字:前 = 用卦,后 = 变卦。[字, 轻重]
export const VERDICT_TITLE = {
	shun: { shun: ['前后都顺', 'good'], ke: ['先吉后凶', 'mixed'], ping: ['眼前顺，末后平', 'good'], hao: ['眼前顺，末后还有耗费', 'mixed'] },
	chi: { shun: ['成得慢，末后顺', 'good'], ke: ['成得慢，末后不吉', 'mixed'], ping: ['成得慢，末后平', 'flat'], hao: ['成得慢，末后还有耗费', 'mixed'] },
	zu: { shun: ['先有阻，末后顺', 'mixed'], ke: ['先有阻，末后不吉', 'bad'], ping: ['先有阻，末后平', 'flat'], hao: ['先有阻，末后还有耗费', 'bad'] },
	ke: { shun: ['先凶后吉', 'mixed'], ke: ['前后都受克', 'bad'], ping: ['眼前受克，末后平', 'bad'], hao: ['眼前受克，末后还有耗费', 'bad'] },
	hao: { shun: ['先有耗费，末后转好', 'mixed'], ke: ['先有耗费，末后不吉', 'bad'], ping: ['眼前有耗费，末后平', 'flat'], hao: ['前后都有耗费', 'bad'] },
};

// 前后都顺、互卦却克体:「互乃中間之應」「有生體之卦，又有剋體之卦，則事有阻節，好中不足」(卷二 體用總訣、卷三 占卦訣)
export const TITLE_MID_KE = ['前后顺，中间有阻', 'mixed'];

const FRONT_SAY = {
	用生体: '生体，有进益', 比和: '与体同气，顺', 体生用: '泄体，有耗费', 用克体: '克体，是难处',
};
const END_SAY = { 用生体: '生体，有好收场', 比和: '与体同气，安稳', 体克用: '受体克，平', 体生用: '泄体，还有耗费', 用克体: '克体，末后不吉' };

/** 四行(用 / 体互 / 用互 / 变)→ 体党、用党。「體黨多而體勢盛，用黨多則體勢衰」(卷二 體用總訣) */
export function dangOf(tiGua, rows){
	const te = GUA_ELEM[tiGua];
	const ye = rows[0].elem;
	const ti = rows.filter((r)=>r.elem === te).length;
	const yong = ye === te ? 0 : rows.slice(1).filter((r)=>r.elem === ye).length;
	const note = ti > yong ? '体党多，体势盛' : (yong > ti ? '用党多，体势衰' : '');
	return { ti, yong, note };
}

/** 哪几卦生体、哪几卦克体,各主什么;生体的又受别卦克、克体的又受别卦克,都记下(「此卦生體，諸卦有剋此卦者…此卦剋體，諸卦又有剋此卦者，稍解其窮」,卷二 體用) */
export function zhuShi(rows, keOf){
	const seen = {};
	const items = [];
	rows.forEach((r)=>{
		if(r.rel !== '用生体' && r.rel !== '用克体'){ return; }
		if(seen[r.gua]){ seen[r.gua].from.push(r.key); return; }
		const kind = r.rel === '用生体' ? 'sheng' : 'ke';
		const it = { gua: r.gua, elem: r.elem, kind, from: [r.key], text: (kind === 'sheng' ? SHENG_TI : KE_TI)[r.gua], src: ZHUSHI_SRC,
			beiKe: Array.from(new Set(rows.filter((x)=>keOf(x.elem, r.elem)).map((x)=>x.gua))) };
		seen[r.gua] = it;
		items.push(it);
	});
	return { items, neither: items.length ? '' : NEITHER };
}

function tiSentence(ti, rows){
	const z = ti.yueZhi;
	if(!z || !ti.qi){ return ''; }
	const ke = rows.some((r)=>r.rel === '用克体');
	const sheng = rows.some((r)=>r.rel === '用生体');
	const head = `体卦${ti.gua}${ti.elem}在${z}月`;
	if(ti.qi === '旺'){ return ke ? `${head}正旺，受克也无大害。` : `${head}正旺。`; }   // 「乘旺之氣，雖有他卦剋之，亦無大害」(卷三 體用衰旺之訣)
	if(ti.qi === '衰'){   // 「若體衰而逢剋，則其凶甚矣。體衰而有生體之卦，則衰稍解」(卷二 衰旺論)
		if(sheng){ return `${head}衰弱，好在有卦生它。`; }
		return ke ? `${head}衰弱，又受克，更要当心。` : `${head}衰弱。`;
	}
	return `${head}不旺不衰。`;
}

// ── 天时占:不分体用,看全部卦里哪几个多 ──
const TIANSHI_TITLE = { 离: '多主晴', 乾: '主晴', 坎: '多主雨', 坤: '多主阴', 兑: '不下雨也阴', 震: '有雷', 巽: '有风', 艮: '久雨会停' };
const TIANSHI_ORDER = ['坎', '离', '乾', '坤', '兑', '艮', '巽', '震'];
export function tianShi(trigs, yueZhi){
	const count = {};
	trigs.forEach((g)=>{ count[g] = (count[g] || 0) + 1; });
	const c = (g)=>count[g] || 0;
	// 「如論卦中乾、兌多，則震無雷，巽亦無風」「坤、艮多則坎無雨；坎多，則離亦不晴」(卷二 體用、體用論)
	const off = {};
	if(c('乾') + c('兑') > c('震') + c('巽')){ off.震 = true; off.巽 = true; }
	if(c('坤') + c('艮') > c('坎')){ off.坎 = true; }
	if(c('坎') > c('离')){ off.离 = true; }
	const live = TIANSHI_ORDER.filter((g)=>c(g) && !off[g]);
	const pool = live.length ? live : TIANSHI_ORDER.filter((g)=>c(g));
	const max = Math.max(...pool.map(c));
	const lead = pool.filter((g)=>c(g) === max);
	const extra = [];
	if(['巳', '午', '未'].indexOf(yueZhi) >= 0 && c('离') >= 2 && !c('坎')){ extra.push(TIANSHI_XIA); }
	if(['亥', '子', '丑'].indexOf(yueZhi) >= 0 && c('坎') >= 2 && !c('离')){ extra.push(TIANSHI_DONG); }
	return {
		title: TIANSHI_TITLE[lead[0]], lead,
		counts: TIANSHI_ORDER.filter((g)=>c(g)).map((g)=>({ gua: g, n: c(g), off: !!off[g] })),
		lines: lead.map((g)=>TIANSHI_BY_GUA[g]), extra,
	};
}

/** 占类:照录原文。byYong / byBian 按用卦、变出的卦各取一条 */
export function topicLines(topicKey, rows){
	const z = SHIBAZHAN[topicKey];
	if(!z){ return null; }
	const yong = rows[0]; const bian = rows[rows.length - 1];
	return {
		key: topicKey, name: z.name, src: z.src,
		line: z.lines ? z.lines[yong.rel] : '',
		notes: z.notes.slice(),
		byGua: z.byYong ? { on: 'yong', gua: yong.gua, text: z.byYong[yong.gua] } : (z.byBian ? { on: 'bian', gua: bian.gua, text: z.byBian[bian.gua] } : null),
		full: (z.full || []).slice(),
	};
}

/** 大字结论 + 逐句说明。rows[0] = 用、末行 = 变 */
export function verdictOf({ ti, rows, topicKey, trigs }){
	if(topicKey === 'tianshi'){
		const t = tianShi(trigs, ti.yueZhi);
		return { title: t.title, tone: 'flat', lines: [...t.lines, ...t.extra], body: [...t.lines, ...t.extra].map((x)=>x.replace(/。$/, '')).join('；') + '。', rules: ['tianshi'], tianshi: t };
	}
	const yong = rows[0]; const bian = rows[rows.length - 1];
	const f = frontOf(yong.rel, topicKey); const e = endOf(bian.rel);
	const mids = rows.slice(1, -1);
	const midOf = (rel)=>Array.from(new Set(mids.filter((r)=>r.rel === rel).map((r)=>`${r.gua}${r.elem}`)));
	const midKe = midOf('用克体'); const midSheng = midOf('用生体');
	const [title, tone] = f === 'shun' && e === 'shun' && midKe.length ? TITLE_MID_KE : VERDICT_TITLE[f][e];
	const kSay = f === 'chi' ? '受体克，能成但慢' : (f === 'zu' ? '受体克，有阻' : '受体克，吉');   // 「體剋用，諸事吉」
	const front = yong.rel === '体克用' ? kSay : (yong.rel === '体生用' && f === 'shun' ? '泄体，利于孩子' : FRONT_SAY[yong.rel]);
	const lines = [
		`眼前${yong.gua}${yong.elem}${front}。`,
		...midKe.map((x)=>`中间${x}克体，有阻。`),
		...midSheng.map((x)=>`中间${x}生体，有帮手。`),
		`末后变出${bian.gua}${bian.elem}${f === 'ke' && e === 'shun' ? (bian.rel === '用生体' ? '生体，有救' : '与体同气，有救') : END_SAY[bian.rel]}。`,
	];
	const tl = tiSentence(ti, rows);
	if(tl){ lines.push(tl); }
	return { title, tone, front: f, end: e, lines, tiLine: tl, body: lines.join(''), rules: [`yong:${yong.rel}`, `bian:${bian.rel}`] };
}

/** 内卦算不算吉:末后顺就是吉;末后平,看眼前是不是走得通(顺,或只是成得慢);末后不吉、还有耗费都不算 */
export function innerGood(verdict){
	return verdict.end === 'shun' || (verdict.end === 'ping' && (verdict.front === 'shun' || verdict.front === 'chi'));
}

/** 天时占「不分體用，全觀諸卦」(卷二 天時占):没有体卦可比,见闻只记下来 */
export const YING_TIANSHI = { outerGood: null, effect: 'none', text: '问天时不分体用，只记下来' };

/** 当时看见听见的:拿外卦与体卦比,再对内卦的吉凶说是解还是破(「內卦不吉而外卦又吉，可以解其不吉；內卦吉而外卦不吉，反破其吉」,卷二 十應) */
export function yingOf(rel, innerIsGood){
	const outerGood = rel === '用生体' || rel === '比和' || rel === '体克用';
	if(outerGood === innerIsGood){ return { outerGood, effect: 'tong', text: outerGood ? '内外都吉' : '内外都不吉' }; }
	return outerGood ? { outerGood, effect: 'jie', text: '内不吉而外吉，可以解' } : { outerGood, effect: 'po', text: '内吉而外不吉，反破其吉' };
}

export default { topicOf, topicLines, verdictOf, tianShi, zhuShi, dangOf, yingOf };
