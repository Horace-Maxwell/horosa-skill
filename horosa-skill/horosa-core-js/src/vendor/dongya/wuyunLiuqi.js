// 五运六气:按《素问》运气七篇的通行推法,由年干支排中运、主运、客运,由年支排司天、在泉、主气、客气,
// 再看客主加临、运气同化(天符 / 岁会 / 太乙天符 / 同天符 / 同岁会)与平气;交运交气时刻读节气表。
// 全部纯算术,不读后端。页面、AI 快照与无头挂载共用这一份。
//
// 口径(都有经文或通行注本可查,不是拟合):
// - 中运:甲己化土、乙庚化金、丙辛化水、丁壬化木、戊癸化火(《五运行大论》);阳干太过、阴干不及,五音标太 / 少。
// - 主运:每年恒从角起,角徵宫商羽五步;太少按「太少相生」由中运所在的音向两头相间推出(甲乙丙壬癸年初运太角,丁戊己庚辛年少角)。
// - 客运:以中运为初运,按五行相生依次五步,太少相间。
// - 司天在泉:子午少阴君火、丑未太阴湿土、寅申少阳相火、卯酉阳明燥金、辰戌太阳寒水、巳亥厥阴风木;在泉与司天一阴一阳相对。
// - 主气:初之气厥阴风木、二少阴君火、三少阳相火、四太阴湿土、五阳明燥金、终之气太阳寒水,年年不变。
// - 客气:厥阴→少阴→太阴→少阳→阳明→太阳循环,司天居三之气、在泉居终之气(《六微旨大论》)。
// - 交气:初之气起大寒,二春分、三小满、四大暑、五秋分、终之气小雪,各按交节时刻;运气年以大寒交节为界。
// - 交运:初运大寒日,二运春分后十三日,三运芒种后十日,四运处暑后七日,终运立冬后四日(刘温舒《运气论奥》),各自交节时刻起算。
import { Solar } from 'lunar-javascript';
import { isLunarJsYearReliable } from '../bazi/lunarDomainGuard.js';
import { parseDateParts } from '../bazi/dateStrSafe.js';
import { bjShiftMinutes, shiftSolarMinutes } from '../utils/beijingTimeShift.js';

const GAN = '甲乙丙丁戊己庚辛壬癸'.split('');
const ZHI = '子丑寅卯辰巳午未申酉戌亥'.split('');
const ELEMENTS = ['木', '火', '土', '金', '水'];
// 五行 → 五音
const TONE = { 木: '角', 火: '徵', 土: '宫', 金: '商', 水: '羽' };
// 十干化运(甲己土 乙庚金 丙辛水 丁壬木 戊癸火)
const GAN_YUN = { 甲: '土', 己: '土', 乙: '金', 庚: '金', 丙: '水', 辛: '水', 丁: '木', 壬: '木', 戊: '火', 癸: '火' };

// 六气:key = 三阴三阳,el = 所化五行,full = 全称;君火 / 相火同属火
export const LIUQI = {
	jueyin: { key: 'jueyin', name: '厥阴', full: '厥阴风木', el: '木', qi: '风' },
	shaoyin: { key: 'shaoyin', name: '少阴', full: '少阴君火', el: '火', qi: '热' },
	taiyin: { key: 'taiyin', name: '太阴', full: '太阴湿土', el: '土', qi: '湿' },
	shaoyang: { key: 'shaoyang', name: '少阳', full: '少阳相火', el: '火', qi: '火' },
	yangming: { key: 'yangming', name: '阳明', full: '阳明燥金', el: '金', qi: '燥' },
	taiyang: { key: 'taiyang', name: '太阳', full: '太阳寒水', el: '水', qi: '寒' },
};
// 客气循环(一阴 二阴 三阴 一阳 二阳 三阳)
const KEQI_CYCLE = ['jueyin', 'shaoyin', 'taiyin', 'shaoyang', 'yangming', 'taiyang'];
// 主气六步(按五行相生:木 → 君火 → 相火 → 土 → 金 → 水)
const ZHUQI_ORDER = ['jueyin', 'shaoyin', 'shaoyang', 'taiyin', 'yangming', 'taiyang'];
// 年支 → 司天
const ZHI_SITIAN = { 子: 'shaoyin', 午: 'shaoyin', 丑: 'taiyin', 未: 'taiyin', 寅: 'shaoyang', 申: 'shaoyang', 卯: 'yangming', 酉: 'yangming', 辰: 'taiyang', 戌: 'taiyang', 巳: 'jueyin', 亥: 'jueyin' };
// 年支本身的五行(平气「不及得岁支之助」用)
const ZHI_ELEMENT = { 寅: '木', 卯: '木', 巳: '火', 午: '火', 辰: '土', 戌: '土', 丑: '土', 未: '土', 申: '金', 酉: '金', 亥: '水', 子: '水' };
// 岁会:运临本气之正位(木运临卯、火运临午、土运临四季、金运临酉、水运临子 —— 《六微旨大论》)
const SUIHUI_ZHI = { 木: ['卯'], 火: ['午'], 土: ['辰', '戌', '丑', '未'], 金: ['酉'], 水: ['子'] };

export const YUN_STEP_NAMES = ['初运', '二运', '三运', '四运', '终运'];
export const QI_STEP_NAMES = ['初之气', '二之气', '三之气', '四之气', '五之气', '终之气'];

const sheng = (a, b)=>ELEMENTS[(ELEMENTS.indexOf(a) + 1) % 5] === b;   // a 生 b
const ke = (a, b)=>ELEMENTS[(ELEMENTS.indexOf(a) + 2) % 5] === b;      // a 克 b

function yunStep(el, tai){ return { el, tone: TONE[el], tai, label: `${tai ? '太' : '少'}${TONE[el]}` }; }

// 主运五步(角起):中运那一音取本年太少,向两头一太一少相间
function zhuYun(midEl, midTai){
	const at = ELEMENTS.indexOf(midEl);
	return ELEMENTS.map((el, i)=>yunStep(el, ((Math.abs(i - at) % 2) === 0) === midTai));
}

// 客运五步:中运为初运,按五行相生,太少相间
function keYun(midEl, midTai){
	const at = ELEMENTS.indexOf(midEl);
	return [0, 1, 2, 3, 4].map((i)=>yunStep(ELEMENTS[(at + i) % 5], (i % 2 === 0) === midTai));
}

// 客主加临:客气加于主气之上,看相得与否(《五运行大论》「气相得则和,不相得则病」;
// 《至真要大论》「主胜逆,客胜从」;《六微旨大论》「君位臣则顺,臣位君则逆」)
export function jialinRelation(keKey, zhuKey){
	const k = LIUQI[keKey];
	const z = LIUQI[zhuKey];
	if(keKey === zhuKey){ return { kind: 'same', label: '同气', good: true }; }
	if(keKey === 'shaoyin' && zhuKey === 'shaoyang'){ return { kind: 'junchen', label: '君位臣(顺)', good: true }; }
	if(keKey === 'shaoyang' && zhuKey === 'shaoyin'){ return { kind: 'chenjun', label: '臣位君(逆)', good: false }; }
	if(sheng(k.el, z.el)){ return { kind: 'keshengzhu', label: '相得·客生主', good: true }; }
	if(sheng(z.el, k.el)){ return { kind: 'zhushengke', label: '相得·主生客', good: true }; }
	if(ke(k.el, z.el)){ return { kind: 'kekezhu', label: '不相得·客胜主(从)', good: false }; }
	return { kind: 'zhukeke', label: '不相得·主胜客(逆)', good: false };
}

// 运与司天之气的生克(顺化 / 天刑 / 小逆 / 不和 / 天符 五格)
function yunQiRelation(yunEl, qiEl){
	if(yunEl === qiEl){ return { kind: 'tianfu', label: '天符(运气同)' }; }
	if(sheng(qiEl, yunEl)){ return { kind: 'shunhua', label: '顺化(气生运)' }; }
	if(ke(qiEl, yunEl)){ return { kind: 'tianxing', label: '天刑(气克运)' }; }
	if(sheng(yunEl, qiEl)){ return { kind: 'xiaoni', label: '小逆(运生气)' }; }
	return { kind: 'buhe', label: '不和(运克气)' };
}

/** 一个干支年的运气结构(不含时刻)。gz:如「甲辰」。 */
export function wuyunOfGanzhi(gz){
	const gan = `${gz || ''}`.charAt(0);
	const zhi = `${gz || ''}`.charAt(1);
	if(GAN.indexOf(gan) < 0 || ZHI.indexOf(zhi) < 0 || GAN.indexOf(gan) % 2 !== ZHI.indexOf(zhi) % 2){ return null; }
	const tai = GAN.indexOf(gan) % 2 === 0;   // 阳干太过
	const midEl = GAN_YUN[gan];
	const sitian = ZHI_SITIAN[zhi];
	const si = KEQI_CYCLE.indexOf(sitian);
	const zaiquan = KEQI_CYCLE[(si + 3) % 6];
	const keqi = [0, 1, 2, 3, 4, 5].map((i)=>KEQI_CYCLE[(si - 2 + i + 6) % 6]);
	const stEl = LIUQI[sitian].el;
	const zqEl = LIUQI[zaiquan].el;
	const tianfu = midEl === stEl;
	const suihui = SUIHUI_ZHI[midEl].indexOf(zhi) >= 0;
	const tonghua = [];
	if(tianfu && suihui){ tonghua.push('太乙天符'); }
	if(tianfu){ tonghua.push('天符'); }
	if(suihui){ tonghua.push('岁会'); }
	if(tai && midEl === zqEl){ tonghua.push('同天符'); }
	if(!tai && midEl === zqEl){ tonghua.push('同岁会'); }
	// 平气:运太过而被司天之气所抑,或运不及而得司天 / 岁支同气之助(交运日时干德符一说此处不计)
	let pingqi = null;
	if(tai && ke(stEl, midEl)){ pingqi = '太过被司天所抑'; }
	else if(!tai && stEl === midEl){ pingqi = '不及得司天之助'; }
	else if(!tai && ZHI_ELEMENT[zhi] === midEl){ pingqi = '不及得岁支之助'; }
	return {
		gz: `${gan}${zhi}`, gan, zhi,
		zhongyun: { ...yunStep(midEl, tai), excess: tai, text: `${midEl}运${tai ? '太过' : '不及'}` },
		zhuyun: zhuYun(midEl, tai),
		keyun: keYun(midEl, tai),
		sitian, zaiquan,
		zhuqi: ZHUQI_ORDER.slice(),
		keqi,
		jialin: ZHUQI_ORDER.map((z, i)=>jialinRelation(keqi[i], z)),
		yunqi: yunQiRelation(midEl, stEl),
		tonghua,
		pingqi,
	};
}

// 公历年 → 该年(大寒起)的运气干支
export function wuyunGanzhiOfYear(year){
	const y = Number(year);
	const i = (((y - 4) % 60) + 60) % 60;
	return `${GAN[i % 10]}${ZHI[i % 12]}`;
}

const pad = (n)=>`${n}`.padStart(2, '0');
function localText(bjSolar, zone){
	const s = shiftSolarMinutes(bjSolar, -bjShiftMinutes(zone));
	// 年份补足四位:公元 1–999 年也是「YYYY-MM-DD」,按位截月日不错位
	return `${`${s.getYear()}`.padStart(4, '0')}-${pad(s.getMonth())}-${pad(s.getDay())} ${pad(s.getHour())}:${pad(s.getMinute())}`;
}

/**
 * 公历 year 那一运气年(year 年大寒 → 次年大寒)的交运、交气时刻。zone:当地时区串。
 * 返回 { start, end, yun:[5], qi:[6] },每项 { jd(北京时间儒略日,只作比较), at(当地钟表文字) };
 * 节气表覆盖不到的年份返回 null。
 */
export function wuyunTimeline(year, zone){
	const y = Number(year);
	if(!isLunarJsYearReliable(y) || !isLunarJsYearReliable(y + 1)){ return null; }
	let t;
	try{ t = Solar.fromYmd(y, 7, 1).getLunar().getJieQiTable(); }catch(e){ return null; }
	const need = ['大寒', '春分', '芒种', '小满', '大暑', '处暑', '秋分', '立冬', '小雪', 'DA_HAN'];
	if(need.some((k)=>!t[k])){ return null; }
	const mark = (s)=>({ jd: s.getJulianDay(), at: localText(s, zone) });
	return {
		start: mark(t['大寒']),
		end: mark(t.DA_HAN),
		yun: [t['大寒'], t['春分'].next(13), t['芒种'].next(10), t['处暑'].next(7), t['立冬'].next(4)].map(mark),
		qi: [t['大寒'], t['春分'], t['小满'], t['大暑'], t['秋分'], t['小雪']].map(mark),
	};
}

// 落在第几步(starts 递增,jd 在 [starts[i], 下一步) 内)
function stepIndex(starts, jd){
	let k = -1;
	starts.forEach((s, i)=>{ if(jd >= s.jd){ k = i; } });
	return k;
}

/** 当地钟表 date('YYYY/MM/DD' 或 'YYYY-MM-DD')+ time('HH:mm[:ss]')+ zone → 北京时间儒略日;解析不了返回 null */
export function beijingJdOf(date, time, zone){
	const dm = parseDateParts(date);   // 带符号 1–5 位年;节气表覆盖不到的年份由 wuyunAt 判
	if(!dm){ return null; }
	const tm = `${time || ''}`.match(/^(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?/);
	const [h, mi, se] = tm ? [Number(tm[1]), Number(tm[2]), Number(tm[3] || 0)] : [12, 0, 0];
	let jd;
	try{ jd = Solar.fromYmdHms(dm.year, dm.month, dm.day, h, mi, se).getJulianDay(); }catch(e){ return null; }
	return jd + bjShiftMinutes(zone) / 1440;
}

/**
 * 某一时刻所在的运气年与运步、气步。jdBj:北京时间儒略日;civilYear:当地公历年(定先查哪一年)。
 * 返回 { year, gz, info(运气结构), timeline, yunIndex, qiIndex } 或 null。
 */
export function wuyunAt(jdBj, civilYear, zone){
	if(!Number.isFinite(jdBj)){ return null; }
	for(const y of [civilYear, civilYear - 1]){
		const tl = wuyunTimeline(y, zone);
		if(tl && jdBj >= tl.start.jd && jdBj < tl.end.jd){
			const gz = wuyunGanzhiOfYear(y);
			return { year: y, gz, info: wuyunOfGanzhi(gz), timeline: tl, yunIndex: stepIndex(tl.yun, jdBj), qiIndex: stepIndex(tl.qi, jdBj) };
		}
	}
	return null;
}

/** 公历 year 的运气年整表(流年用);nowJdBj 落在这一年里就标出当下所在步 */
export function wuyunYear(year, zone, nowJdBj){
	const tl = wuyunTimeline(year, zone);
	if(!tl){ return null; }
	const gz = wuyunGanzhiOfYear(year);
	const inside = Number.isFinite(nowJdBj) && nowJdBj >= tl.start.jd && nowJdBj < tl.end.jd;
	return {
		year: Number(year), gz, info: wuyunOfGanzhi(gz), timeline: tl,
		yunIndex: inside ? stepIndex(tl.yun, nowJdBj) : -1,
		qiIndex: inside ? stepIndex(tl.qi, nowJdBj) : -1,
	};
}

