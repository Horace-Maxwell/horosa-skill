// 梅花易数 · 起卦各法。纯函数、全整数。六爻页的「梅花」与皇极轨策共用这一份。
//
// 两条通则(诸法都依此):
//   · 卦以八除 ——「過八數即以八數遞除…以餘數作卦。如得八數整，即坤卦，更不必除也」(卷一 卦以八除):整除得坤,不是零。
//   · 爻以六除 ——「以重卦總數除六，以餘數作動爻。如不滿六，止用此數為動爻，不必再除」(卷一 爻以六除):整除得上爻。
//
// 返回 { up, lo, upNum, loNum, dongYao, steps[], fa };steps 就是给人看的演算过程。
// 起出来的卦与动爻是当时那一刻的结果,起完即冻结:上层存下来,之后绝不按时间再起一遍。
import { GUA_NAMES, zhiNum } from './bagua.js';

export { zhiNum };

const intOf = (n)=>Math.abs(Math.trunc(Number(n) || 0));

/** 数 → 卦 { num, gua };0 或非数返 null */
export function guaByNumber(n){
	const v = intOf(n);
	if(!v){ return null; }
	const r = v % 8 || 8;
	return { num: r, gua: GUA_NAMES[r - 1] };
}
/** 数 → 动爻 1..6 */
export function yaoByNumber(n){
	const v = intOf(n);
	if(!v){ return null; }
	return v % 6 || 6;
}

const mk = (up, lo, yao, steps, extra = {})=>(up && lo && yao
	? { up: up.gua, lo: lo.gua, upNum: up.num, loNum: lo.num, dongYao: yao, steps, ...extra } : null);

// ── 年月日时 ── 上卦 = 年 + 月 + 日;下卦 = 再加时;动爻 = 四数之和(卷一 年月日時起例)
// extra = 同一时刻几家来问时各加各的数:原例加姓的笔画,「乃以各家之姓起數」(卷二 起卦加數例)
export function qiGuaByTime({ yearZhi, lunarMonth, lunarDay, hourZhi, extra, extraLabel }){
	const y = zhiNum(yearZhi); const m = Number(lunarMonth); const d = Number(lunarDay); const h = zhiNum(hourZhi);
	if(!y || !(m >= 1 && m <= 12) || !(d >= 1 && d <= 30) || !h){ return null; }
	const e = intOf(extra);
	const s1 = y + m + d + e; const s2 = s1 + h;
	return mk(guaByNumber(s1), guaByNumber(s2), yaoByNumber(s2), [
		{ label: '上卦', detail: `年${y} + 月${m} + 日${d}${e ? ` + ${extraLabel || '加数'}${e}` : ''} = ${s1}，÷8 余`, value: guaByNumber(s1).gua },
		{ label: '下卦', detail: `${s1} + 时${h} = ${s2}，÷8 余`, value: guaByNumber(s2).gua },
		{ label: '动爻', detail: `${s2} ÷6 余`, value: `${yaoByNumber(s2)} 爻动` },
	], { fa: e ? 'jiashu' : 'time' });
}

// ── 报数 ── 报一数:此数为上卦、时数为下卦;报两数:前为上、后为下。动爻都加时数(卷一 鄰夜扣門借物占:先一声、后五声,加酉时十)
export function qiGuaByBaoShu({ nums, hourZhi }){
	const ns = (Array.isArray(nums) ? nums : [nums]).map(intOf).filter(Boolean);
	const h = zhiNum(hourZhi);
	if(!ns.length || !h){ return null; }
	if(ns.length === 1){
		const total = ns[0] + h;
		return mk(guaByNumber(ns[0]), guaByNumber(h), yaoByNumber(total), [
			{ label: '上卦', detail: `所报之数 ${ns[0]} ÷8 余`, value: guaByNumber(ns[0]).gua },
			{ label: '下卦', detail: `时数 ${h} ÷8 余`, value: guaByNumber(h).gua },
			{ label: '动爻', detail: `${ns[0]} + 时${h} = ${total}，÷6 余`, value: `${yaoByNumber(total)} 爻动` },
		], { fa: 'baoshu', danShu: true });
	}
	const [a, b] = ns; const total = a + b + h;
	return mk(guaByNumber(a), guaByNumber(b), yaoByNumber(total), [
		{ label: '上卦', detail: `先数 ${a} ÷8 余`, value: guaByNumber(a).gua },
		{ label: '下卦', detail: `后数 ${b} ÷8 余`, value: guaByNumber(b).gua },
		{ label: '动爻', detail: `${a} + ${b} + 时${h} = ${total}，÷6 余`, value: `${yaoByNumber(total)} 爻动` },
	], { fa: 'baoshu', danShu: false });
}

/** 物数 / 声音:其数为上卦、时数为下卦、两数之和为动爻(卷一 物數占例、聲音占例) */
function qiGuaByShuAndHour(n, hourZhi, fa, label){
	const v = intOf(n); const h = zhiNum(hourZhi);
	if(!v || !h){ return null; }
	const total = v + h;
	return mk(guaByNumber(v), guaByNumber(h), yaoByNumber(total), [
		{ label: '上卦', detail: `${label} ${v} ÷8 余`, value: guaByNumber(v).gua },
		{ label: '下卦', detail: `时数 ${h} ÷8 余`, value: guaByNumber(h).gua },
		{ label: '动爻', detail: `${v} + 时${h} = ${total}，÷6 余`, value: `${yaoByNumber(total)} 爻动` },
	], { fa });
}
export const qiGuaByWuShu = ({ wuShu, hourZhi })=>qiGuaByShuAndHour(wuShu, hourZhi, 'wushu', '物数');
export const qiGuaByShengYin = ({ shengShu, hourZhi })=>qiGuaByShuAndHour(shengShu, hourZhi, 'shengyin', '声数');

// ── 字占 ── 字数停匀则平分上下;不匀则少一字为上卦(取天轻清)、多一字为下卦(取地重浊)(卷一 字占)
export const PING_ZE = { 平: 1, 上: 2, 去: 3, 入: 4 };

// 只数字:空白与标点不算字
const NOT_ZI = /[\s\u00b7\u2000-\u206f\u3001-\u3004\u3008-\u3020\u3030\u303d\uff01-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65!-/:-@[-`{-~]/g;
export function ziOf(text){ return Array.from(`${text === undefined || text === null ? '' : text}`.replace(NOT_ZI, '')); }

export function ziZhanSplit(n){
	if(n === 1){ return { up: 0, lo: 0, special: 'yizi' }; }
	if(n === 2){ return { up: 1, lo: 1, note: '两仪平分' }; }
	if(n === 3){ return { up: 1, lo: 2, note: '三才' }; }
	if(n === 4){ return { up: 2, lo: 2, note: '四象平分' }; }
	if(n === 5){ return { up: 2, lo: 3, note: '五行' }; }
	if(n === 6){ return { up: 3, lo: 3, note: '六爻平分' }; }
	if(n === 7){ return { up: 3, lo: 4, note: '齐七政' }; }
	if(n === 8){ return { up: 4, lo: 4, note: '八卦定位平分' }; }
	if(n === 9){ return { up: 4, lo: 5, note: '九畴' }; }
	if(n === 10){ return { up: 5, lo: 5, note: '成数平分' }; }
	if(n >= 11 && n <= 100){
		const up = Math.floor(n / 2);
		return { up, lo: n - up, note: '十一字以上至百字：不用平仄，止用字数；均平则半上半下' };
	}
	return null;
}
/** 这几个字按哪条取数:yizi 左右笔画 / bihua 笔画 / shengdiao 声调 / zishu 字数;超过一百字返 null */
export function ziZhanWay(n){
	if(n === 1){ return 'yizi'; }
	if(n === 2 || n === 3){ return 'bihua'; }
	if(n >= 4 && n <= 10){ return 'shengdiao'; }
	return n >= 11 && n <= 100 ? 'zishu' : null;
}

const sumOf = (arr)=>arr.reduce((a, b)=>a + b, 0);

/**
 * 字占。
 *   一字:草书混沌不可起;楷书「以左為陽畫，右為陰畫」,左为上卦、右为下卦,全字笔画取爻。
 *   两字、三字:数笔画。原书到「四字以上，不必數畫數」,两字的例子是西林寺额(西七画、林八画)。
 *   四至十字:「只以平仄聲音調之」,平一上二去三入四。
 *   十一字以上至百字:「止用字數」。
 * 动爻取两卦总数,不加时:西林寺额十五画取三、「今日動靜如何」十三数取一,都没有加时。addHour 开了才加。
 * strokes:两三字时每字一个笔画数;一字时 [左, 右](也认 tones.leftStrokes / rightStrokes)。tones:每字一个声调。
 */
export function qiGuaByZi({ text, shu = 'kai', tones, strokes, hourZhi, addHour = false }){
	const chars = ziOf(text);
	const n = chars.length;
	if(!n){ return null; }
	const h = addHour ? zhiNum(hourZhi) : null;
	if(addHour && !h){ return null; }
	const st = Array.isArray(strokes) ? strokes.map(intOf) : [];
	if(n === 1){
		if(shu === 'cao'){ return { error: '草书混沌未判，一字不可得卦' }; }
		const l = st[0] || intOf(tones && tones.leftStrokes);
		const r = st[1] || intOf(tones && tones.rightStrokes);
		if(!l || !r){ return { error: '一字须取其字画：左为阳画（上卦）、右为阴画（下卦）' }; }
		const all = l + r;
		const yaoOne = yaoByNumber(h ? all + h : all);
		return mk(guaByNumber(l), guaByNumber(r), yaoOne, [
			{ label: '上卦', detail: `左之阳画 ${l} ÷8 余`, value: guaByNumber(l).gua },
			{ label: '下卦', detail: `右之阴画 ${r} ÷8 余`, value: guaByNumber(r).gua },
			{ label: '动爻', detail: `合二卦之数 ${h ? `${all} + 时${h}` : all} ÷6 余`, value: `${yaoOne} 爻动` },
		], { fa: 'zizhan', dang: 1, note: '一字：太极未判，取字画左右' });
	}
	const sp = ziZhanSplit(n);
	if(!sp){ return { error: '字过百者，本法不载' }; }
	const way = ziZhanWay(n);
	let upVals; let loVals; let how;
	if(way === 'bihua'){
		if(st.length !== n || st.some((v)=>!v)){ return { error: `两字、三字按笔画取数，要给出 ${n} 个字各自的笔画` }; }
		upVals = st.slice(0, sp.up); loVals = st.slice(sp.up);
		how = '按笔画取数';
	}else if(way === 'shengdiao'){
		const ts = Array.isArray(tones) ? tones : [];
		if(ts.length !== n){ return { error: `四字以上至十字须以平仄声调取数（平1 上2 去3 入4），当出 ${n} 个声调` }; }
		const val = ts.map((t)=>PING_ZE[t] || 0);
		if(val.some((v)=>!v)){ return { error: '声调只取 平／上／去／入' }; }
		upVals = val.slice(0, sp.up); loVals = val.slice(sp.up);
		how = '以平仄声调取数';
	}else{
		upVals = [sp.up]; loVals = [sp.lo];
		how = '不用平仄，止用字数';
	}
	const upSum = sumOf(upVals); const loSum = sumOf(loVals);
	const total = upSum + loSum;
	const yao = yaoByNumber(h ? total + h : total);
	const eq = (vals, sum)=>(vals.length > 1 ? `${vals.join(' + ')} = ${sum}` : `${sum}`);
	return mk(guaByNumber(upSum), guaByNumber(loSum), yao, [
		{ label: '分字', detail: `${n} 字 —— ${sp.note}${sp.up === sp.lo ? '' : '（少一字为上卦、多一字为下卦）'}`, value: `上 ${sp.up} 字／下 ${sp.lo} 字` },
		{ label: '上卦', detail: `${how}：上 ${eq(upVals, upSum)} ÷8 余`, value: guaByNumber(upSum).gua },
		{ label: '下卦', detail: `${how}：下 ${eq(loVals, loSum)} ÷8 余`, value: guaByNumber(loSum).gua },
		{ label: '动爻', detail: `合二卦之总数 ${h ? `${total} + 时${h}` : total} ÷6 余`, value: `${yao} 爻动` },
	], { fa: 'zizhan', dang: n, note: sp.note });
}

// ── 丈尺 ── 丈为上、尺为下,「合丈尺之數取爻。寸數不用」:不加时(卷一 丈尺占)
export function qiGuaByZhangChi({ zhang, chi }){
	const z = intOf(zhang); const c = intOf(chi);
	if(!z || !c){ return null; }
	const total = z + c;
	return mk(guaByNumber(z), guaByNumber(c), yaoByNumber(total), [
		{ label: '上卦', detail: `丈数 ${z} ÷8 余`, value: guaByNumber(z).gua },
		{ label: '下卦', detail: `尺数 ${c} ÷8 余`, value: guaByNumber(c).gua },
		{ label: '动爻', detail: `丈${z} + 尺${c} = ${total}，÷6 余（本法不加时；寸数不用）`, value: `${yaoByNumber(total)} 爻动` },
	], { fa: 'zhangchi' });
}

// ── 尺寸 ── 尺为上、寸为下,「合尺寸之數加時取爻。分數不用」(卷一 尺寸占)
export function qiGuaByChiCun({ chi, cun, hourZhi }){
	const c = intOf(chi); const u = intOf(cun); const h = zhiNum(hourZhi);
	if(!c || !u || !h){ return null; }
	const total = c + u + h;
	return mk(guaByNumber(c), guaByNumber(u), yaoByNumber(total), [
		{ label: '上卦', detail: `尺数 ${c} ÷8 余`, value: guaByNumber(c).gua },
		{ label: '下卦', detail: `寸数 ${u} ÷8 余`, value: guaByNumber(u).gua },
		{ label: '动爻', detail: `尺${c} + 寸${u} + 时${h} = ${total}，÷6 余（本法加时；分数不用）`, value: `${yaoByNumber(total)} 爻动` },
	], { fa: 'chicun' });
}

// ── 端法 / 占动物 ── 物为上卦、所在或所来的方位为下卦,「合物卦之數與方卦之數加時數以取動爻」(卷一 物卦起例、占動物)
export function qiGuaByWuFang({ wuGuaNum, fangGuaNum, hourZhi, fa = 'duanfa' }){
	const w = intOf(wuGuaNum); const f = intOf(fangGuaNum); const h = zhiNum(hourZhi);
	if(!(w >= 1 && w <= 8) || !(f >= 1 && f <= 8) || !h){ return null; }
	const total = w + f + h;
	const wg = GUA_NAMES[w - 1]; const fg = GUA_NAMES[f - 1];
	return mk({ num: w, gua: wg }, { num: f, gua: fg }, yaoByNumber(total), [
		{ label: '上卦', detail: `物之卦 ${wg}（${w}）`, value: wg },
		{ label: '下卦', detail: `所来方位之卦 ${fg}（${f}）`, value: fg },
		{ label: '动爻', detail: `物${w} + 方${f} + 时${h} = ${total}，÷6 余`, value: `${yaoByNumber(total)} 爻动` },
	], { fa });
}

// ── 占静物 ── 屋宅初创、树木初置、器物置成之时按年月日时起;「江河山石，不可起卦」「群物之動，不可起卦」(卷一 占靜物、占動物)
export const JING_WU_BU_KE = ['群物之动', '江河山石'];
export function qiGuaByJingWu({ kind, yearZhi, lunarMonth, lunarDay, hourZhi }){
	if(JING_WU_BU_KE.indexOf(kind) >= 0){
		return { error: `${kind}：本法不可起卦（无初创之时可稽）` };
	}
	const r = qiGuaByTime({ yearZhi, lunarMonth, lunarDay, hourZhi });
	return r ? { ...r, fa: 'jingwu', note: `以${kind || '初创'}之时起卦` } : null;
}

// ── 为人占 / 自己占 ── 先从语声、人品、身、物、服色、时间、来意里取到数,再照物数起(卷一 為人占)
export const WEIREN_QU = [
	{ key: 'yusheng', label: '语声字数' }, { key: 'renpin', label: '人品' },
	{ key: 'shen', label: '取诸身' }, { key: 'wu', label: '取诸物' },
	{ key: 'fuse', label: '服色' }, { key: 'shijian', label: '年月日时' },
	{ key: 'laiyi', label: '书写来意' },
];
export const WEIREN_YUDUO = '语多则只用初听一句或末后一句';

export const QI_GUA_FA = [
	{ key: 'time', label: '年月日时起例' }, { key: 'baoshu', label: '卦数起例（报数）' },
	{ key: 'wushu', label: '物数占' }, { key: 'shengyin', label: '声音占' },
	{ key: 'zizhan', label: '字占' }, { key: 'zhangchi', label: '丈尺占' },
	{ key: 'chicun', label: '尺寸占' }, { key: 'weiren', label: '为人占' },
	{ key: 'ziji', label: '自己占' }, { key: 'dongwu', label: '占动物' },
	{ key: 'jingwu', label: '占静物' }, { key: 'duanfa', label: '端法后天起卦' },
];

/** 统一入口:按起法分派 */
export function qiGua(fa, input = {}){
	switch(fa){
		case 'time': return qiGuaByTime({ ...input, extra: 0 });
		case 'jiashu': return intOf(input.extra) ? qiGuaByTime(input) : null;
		case 'baoshu': return qiGuaByBaoShu(input);
		case 'wushu': return qiGuaByWuShu(input);
		case 'shengyin': return qiGuaByShengYin(input);
		case 'zizhan': return qiGuaByZi(input);
		case 'zhangchi': return qiGuaByZhangChi(input);
		case 'chicun': return qiGuaByChiCun(input);
		case 'dongwu': return qiGuaByWuFang({ ...input, fa: 'dongwu' });
		case 'duanfa': return qiGuaByWuFang({ ...input, fa: 'duanfa' });
		case 'jingwu': return qiGuaByJingWu(input);
		case 'weiren': case 'ziji': {
			// 「其数」控件写 shu2(与字占的 shu 分键);旧调用方传 shu 的也认
			const wr = input.shu2 !== undefined && input.shu2 !== null ? input.shu2 : input.shu;
			const r = qiGuaByWuShu({ wuShu: wr, hourZhi: input.hourZhi });
			return r ? { ...r, fa, qu: input.qu, note: WEIREN_YUDUO } : null;
		}
		default: return null;
	}
}

// ── 起法总表(六爻、梅花两种盘共用)──
// xian:先得数后得卦 = 先天(「以上並是先得數，以數起卦，所謂先天之數也」);先得卦后得数 = 后天(「以上諸占例，並是先得卦，以卦起數，所謂後天之數也」),卷一。
//   摇钱、蓍草、直接选卦也是先得卦。先天的卦以体用为主、爻辞参看,后天的兼用爻辞(卷二 先天後天論)。
// duan:物 + 方位的端法。只有它用「成卦之数」定日子。
export const CAST_FA = {
	time: { label: '年月日时', xian: true }, jiashu: { label: '年月日时加数', xian: true }, jingwu: { label: '静物初成之时', xian: true },
	baoshu: { label: '报数', xian: true }, wushu: { label: '物数', xian: true }, shengyin: { label: '声音', xian: true },
	zizhan: { label: '字占', xian: true }, zhangchi: { label: '丈尺', xian: true }, chicun: { label: '尺寸', xian: true },
	weiren: { label: '为人占', xian: true }, ziji: { label: '自己占', xian: true },
	duanfa: { label: '端法（见物）', xian: false, duan: true }, dongwu: { label: '占动物', xian: false, duan: true },
	number: { label: '数字起卦', xian: true }, mi: { label: '米卦', xian: true }, dice: { label: '掷骰', xian: true },
	cezi: { label: '测字两数', xian: true }, sound: { label: '两次声音', xian: true },
	fangwei: { label: '方位外应', xian: false }, cust: { label: '上下卦自定', xian: false },
	coins: { label: '摇钱', xian: false }, toss: { label: '逐掷录入', xian: false }, yarrow: { label: '蓍草', xian: false },
	four: { label: '逐爻四态', xian: false }, yao: { label: '逐爻随机', xian: false }, pick: { label: '直接选卦', xian: false },
};
export const isXianTian = (fa)=>!!(CAST_FA[fa] && CAST_FA[fa].xian);
export const isDuanFa = (fa)=>!!(CAST_FA[fa] && CAST_FA[fa].duan);
export const castFaLabel = (fa)=>(CAST_FA[fa] ? CAST_FA[fa].label : '');

export default { qiGua, guaByNumber, yaoByNumber, zhiNum, ziZhanSplit };
