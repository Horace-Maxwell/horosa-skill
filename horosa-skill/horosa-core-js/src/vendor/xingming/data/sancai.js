// 三才配置(天格 · 人格 · 地格之数的五行生克)。
// 依据:熊崎健翁《熊崎式姓名学大奥義》人之卷(1931,国立国会图书馆数字藏品 1104872)「大运神の灵变」第 142–155 页,
// 原书按(イ)…(ル)分条:先论人格对天格的四种关系与对地格的四种关系,再论天地相生 / 相克而人格夹在其间、同性相重。
// 原书的立场(同卷第 130–132 页):真正起决定作用的是数本身,三才配置是在数之上再看上中下是否得宜;所以本页以数理为主、三才为辅。
// 每条的 text / notes 都是我们自己的概括,不是原文;mark 是原书条目记号,page 是原书页码。
// grade:ji 吉 / ping 平 / xiong 凶 / daxiong 大凶 —— 按原书该条的断语归纳。
// 关系键:人格对天格 —— renShengTian 人生天 / tianShengRen 天生人 / tianKeRen 天克人 / renKeTian 人克天 / same 同性;
//         人格对地格 —— diShengRen 地生人 / renShengDi 人生地 / renKeDi 人克地 / diKeRen 地克人 / same 同性。
// notes 的键:天人关系用「天人」两字(如「火木」= 天火人木),人地关系用「人地」两字(如「金土」= 人金地土),整体用「天人地」三字。

export const SANCAI_SOURCE = { book: '熊崎式姓名学大奥義', volume: '人之卷', author: '熊崎健翁', year: 1931, ndl: '1104872', pages: '142–155' };

export const TIAN_REN = {
	renShengTian: { mark: 'イ', page: '142–143', grade: 'ji', text: '人格所生者在上,目的与希望顺调成就,实得相当乃至过之',
		caveat: '地格若克人格,则会失去这份成功',
		notes: { '火木': '成功较为迅速', '土火': '成功较为迅速', '金土': '成功稍迟,而最为坚实' } },
	tianShengRen: { mark: 'ハ', page: '144', grade: 'ji', text: '生我者在上,得上长提携,能伸展与实力相当之力;成功偏于消极',
		notes: { '水木': '成功率最高' } },
	tianKeRen: { mark: 'ホ', page: '146–147', grade: 'xiong', text: '克我者在上,运命受压,成功难,希望难达',
		notes: { '金木': '压抑与迫害最重,努力也难破金', '水火': '烦闷劳苦最甚,猜疑嫉妒之心愈强',
			'木土': '尚能承受压抑', '火金': '尚能承受压抑', '土水': '或被彻底压屈,或从根本上冲破压抑,如决堤爆发般猛烈' } },
	renKeTian: { mark: 'ヘ', page: '147–148', grade: 'xiong', text: '我所克者在上,成功遥远,不成则渐至,且难挽回',
		notes: { '水土': '迟早多能成功', '木金': '迟早多能成功' } },
	same: { mark: 'ル', page: '152', grade: 'ji', text: '上有同性,个性得以发达,主大成' },
};

export const REN_DI = {
	diShengRen: { mark: 'ロ', page: '143', grade: 'ji', text: '生我者在下,常得有力后援,基础安全',
		caveat: '天格与地格若成水火相克,难免多少动摇',
		notes: { '金土': '最为安全', '木水': '最为安全', '水金': '安固,但多受数之凶的牵制' } },
	renShengDi: { mark: 'ニ', page: '144–145', grade: 'ping', text: '我所生者在下,不是积极的安全,须自制方能保持安全',
		notes: { '火土': '近乎完全的安康', '土金': '近乎完全的安康', '金水': '最不安全,一遇急变则基础覆没' } },
	renKeDi: { mark: 'ト', page: '148–149', grade: 'xiong', text: '我所克者在下,或许后来得安,多则屡屡迁动、难以安住,甚者不安没落',
		notes: { '木土': '合于天地自然之律,得完全的安定', '土水': '比较安全', '水火': '最为危险,急变覆灭之势甚',
			'金木': '危险仅次于水火', '火金': '虽长期可保,不安日深' } },
	diKeRen: { mark: 'チ', page: '149–150', grade: 'daxiong', text: '克我者在下,终不得安,屡迁屡不安,急祸灾殃频出',
		notes: { '木金': '最不安全,难免急变覆灭', '火水': '最不安全,难免急变覆灭', '金火': '最不安全,难免急变覆灭',
			'水土': '仅次于上三者', '土木': '土德不易受侵,不安稍轻' } },
	same: { mark: 'ル', page: '152', grade: 'ping', text: '下有同性,虽无大的坚固,可保平安' },
};

// 整体格局:人格夹在天地之间的几种情形 + 同性相重
export const WHOLE = {
	// 天地相生,而人格与天、地都是相克
	isolated: { mark: 'リ', page: '150–151', grade: 'xiong', text: '天地虽相生,人格与上下皆相克,得不到天惠地援,孤立无援,成败只凭奋斗',
		notes: { '金火水': '根底最危,多激祸急变', '木土水': '根底最危,多激祸急变', '土水火': '根底最危,多激祸急变' } },
	// 天地相克,人格与其中一方相克
	tossed: { mark: 'ヌ', page: '151–152', grade: 'xiong', text: '天地相克,人格又与其一相克,运命数奇,转变多',
		byRen: { '金': '人格为金,较能承受天地相克的影响', '土': '人格为土,较能承受天地相克的影响',
			'水': '人格为水,最为薄弱,变转甚剧', '火': '人格为火,最为薄弱,变转甚剧', '木': '人格为木,薄弱仅次于水火' },
		// 天地相克之力本身的轻重(键 = 天地两行按「木火土金水」序排)
		byTianDi: { '火水': '天地水火相克,其力最为惨烈', '木土': '天地木土相克,其力比较微弱' },
		notes: { '火木水': '浮动变转甚剧', '水木火': '浮动变转甚剧', '土金水': '多遇急变' } },
	// 天人地三格同性
	allSame: { mark: 'ル', page: '153–155', grade: 'xiong', text: '三格同性,个性走向极端,弊害多;伟人或能相合,常人大抵不宜',
		notes: { '木木木': '温厚平静而互相比援,有繁荣不屈的吉兆', '火火火': '活气与急躁都到极端,智谋机敏者也易因任性而失败',
			'土土土': '刚过而失气力,阴郁,离合无常', '金金金': '虚荣刚情到极点,同化力全无,易招遭难',
			'水水水': '活动力旺盛,如洪河泛滥,或成大功,也易荒亡丧失' } },
	// 天地同性而人格不同
	tianDiSame: { mark: 'ル', page: '153', grade: 'xiong', text: '天地同性时不得比和,反易天地相轧;人格上下皆相生则无妨' },
};

// 原书逐一点名的三格组合(第 154 页)
export const TRIPLE_NOTES = {
	'金金土': { grade: 'ji', text: '最安全的配置之一,但也带遭难之意' },
	'水水金': { grade: 'ji', text: '最安全的配置之一' },
	'水金金': { grade: 'ji', text: '最安全的配置之一' },
	'金金水': { grade: 'xiong', text: '有基础覆没之忧' },
	'火火土': { grade: 'daxiong', text: '火的个性发达过速,忽归于土,有夭折之虞,最凶的配置' },
};

export const WX_ORDER = ['木', '火', '土', '金', '水'];
// 各条的称呼(页面与快照共用)
export const UPPER_NAME = { renShengTian: '人生天', tianShengRen: '天生人', tianKeRen: '天克人', renKeTian: '人克天', same: '天人同性' };
export const LOWER_NAME = { diShengRen: '地生人', renShengDi: '人生地', renKeDi: '人克地', diKeRen: '地克人', same: '人地同性' };
export const WHOLE_NAME = { isolated: '天地相生而人格孤立', tossed: '天地相克而人格夹在其间', allSame: '三格同性', tianDiSame: '天地同性' };
const GEN = { 木: '火', 火: '土', 土: '金', 金: '水', 水: '木' };   // 相生:木生火 …
const KE = { 木: '土', 火: '金', 土: '水', 金: '木', 水: '火' };    // 相克:木克土 …

export function relationOf(a, b){
	if(!a || !b){ return null; }
	if(a === b){ return 'same'; }
	if(GEN[a] === b){ return 'aShengB'; }
	if(GEN[b] === a){ return 'bShengA'; }
	if(KE[a] === b){ return 'aKeB'; }
	return 'bKeA';
}

// 天 / 人 / 地三格的五行 → 命中的各条
export function judgeSancai(tian, ren, di){
	if(!tian || !ren || !di){ return null; }
	const trRel = relationOf(tian, ren);
	const trKey = { same: 'same', aShengB: 'tianShengRen', bShengA: 'renShengTian', aKeB: 'tianKeRen', bKeA: 'renKeTian' }[trRel];
	const rdRel = relationOf(ren, di);
	const rdKey = { same: 'same', aShengB: 'renShengDi', bShengA: 'diShengRen', aKeB: 'renKeDi', bKeA: 'diKeRen' }[rdRel];
	const tdRel = relationOf(tian, di);
	const isGen = (r)=>r === 'aShengB' || r === 'bShengA';
	const isKe = (r)=>r === 'aKeB' || r === 'bKeA';
	const pick = (rule, noteKey)=>({ ...rule, note: rule.notes ? rule.notes[noteKey] || '' : '' });
	const upper = { key: trKey, name: UPPER_NAME[trKey], ...pick(TIAN_REN[trKey], tian + ren) };
	const lower = { key: rdKey, name: LOWER_NAME[rdKey], ...pick(REN_DI[rdKey], ren + di) };
	const whole = [];
	if(trRel === 'same' && rdRel === 'same'){
		whole.push({ key: 'allSame', name: WHOLE_NAME.allSame, ...pick(WHOLE.allSame, tian + ren + di) });
	}else if(tdRel === 'same' && trRel !== 'same'){
		// 天地同性:人格对上下都是相生时原书说无妨
		if(!(isGen(trRel) && isGen(rdRel))){ whole.push({ key: 'tianDiSame', name: WHOLE_NAME.tianDiSame, ...pick(WHOLE.tianDiSame, '') }); }
	}else if(isGen(tdRel) && isKe(trRel) && isKe(rdRel)){
		whole.push({ key: 'isolated', name: WHOLE_NAME.isolated, ...pick(WHOLE.isolated, tian + ren + di) });
	}else if(isKe(tdRel) && (isKe(trRel) !== isKe(rdRel))){
		const w = WHOLE.tossed;
		const tdKey = [tian, di].sort((a, b)=>WX_ORDER.indexOf(a) - WX_ORDER.indexOf(b)).join('');
		whole.push({ key: 'tossed', name: WHOLE_NAME.tossed, ...pick(w, tian + ren + di), byRen: w.byRen[ren] || '', byTianDi: w.byTianDi[tdKey] || '' });
	}
	// 上配置的附带条件:人生天而地克人 → 失其成功;下配置的附带条件:地生人而天地水火 → 动摇
	const caveats = [];
	if(trKey === 'renShengTian' && rdKey === 'diKeRen'){ caveats.push({ mark: 'イ', page: TIAN_REN.renShengTian.page, text: TIAN_REN.renShengTian.caveat }); }
	if(rdKey === 'diShengRen' && ((tian === '水' && di === '火') || (tian === '火' && di === '水'))){ caveats.push({ mark: 'ロ', page: REN_DI.diShengRen.page, text: REN_DI.diShengRen.caveat }); }
	const triple = TRIPLE_NOTES[tian + ren + di] ? { key: tian + ren + di, ...TRIPLE_NOTES[tian + ren + di] } : null;
	return { tian, ren, di, upper, lower, whole, caveats, triple };
}
