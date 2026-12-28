// 太乙流派覆盖层(§33/§44)。以 kintaiyi 后端 pan 为底,按用户所选流派开关「覆盖」受影响神煞 +
// 几何重算主客算(决策3:前端纯派生,零碰后端立成表 golden)。默认全 = kintaiyi → 覆盖为空操作 → 字节不变。
// 计神 / 文昌 / 几何数算的公式移植自文档「古法复原」引擎;三基与大游按《太乙局》书中实例。
// 存疑项(C-3)标【古法几何】来源。始击恒按《太乙局》「计神加和德,视天目所临」推(文昌或计神一动,始击跟着动),
// 落间神照用;此前的「始击坐标(九宫 / 十六神)」实验开关与原书相悖(九宫档把间神上的始击挪去正宫),已撤。
import { suanFrom } from './taiyiDuanfa.js';
import { buildPalaceMarks, deriveShiji } from './TaiYiCore.js';
import { computeGeju, generalsFa, situationText } from './taiyiGeju.js';
import { parseDateParts } from '../../bazi/dateStrSafe.js';

// 遁向单一判据:值在 kook.text(形如「陰遁六十局」)且用**繁体**陰/陽;
// kook.year 的值域是 理天/理地/理人,拿它判「阴」恒不命中 —— 阴遁盘会被当成阳遁,
// 既让概览的「阴阳遁」一行恒显阳遁,也让按遁向排文昌的流派覆盖排错。
export function dunOfKook(pan){
	const t = pan && pan.kook ? `${pan.kook.text || ''}` : '';
	if(/[阴陰]/.test(t)){ return '阴'; }
	if(/[阳陽]/.test(t)){ return '阳'; }
	return '';
}

const DIZHI = '子丑寅卯辰巳午未申酉戌亥'.split('');
const RING16 = '子丑艮寅卯辰巽巳午未坤申酉戌乾亥'.split(''); // 十六神环落点序(=POS2INDEX)
// 将数→落宫(含中五,与 TaiYiCore num2gong 同口径)
const NUM_TO_PALACE = { 1: '乾', 2: '午', 3: '艮', 4: '卯', 5: '中', 6: '酉', 7: '坤', 8: '子', 9: '巽' };
// 定目:合神加太岁,顺十六神看文昌所临(同 TaiYiCore getSe / 后端 kintaiyi se)
function seFrom(skyeyes, hegod, taishui){
	const h = RING16.indexOf(hegod), t = RING16.indexOf(taishui), w = RING16.indexOf(skyeyes);
	if(h < 0 || t < 0 || w < 0){ return ''; }
	return RING16[(w + ((t - h) % 16 + 16) % 16) % 16];
}
// 默认流派选项(全 = kintaiyi 现行,覆盖为空操作)
export const DEFAULT_TAIYI_SCHOOL = { jishen: 'default', wenchang: 'default', keJianChen: 'default', sanji: 'default', youshen: 'default' };

// 底盘分段行(计算服务 sourceKey)← 覆盖键;落宫写法与计算服务同(「卯宫（4）」)
const palaceText = (p, n)=>(p && n !== undefined && n !== null ? `${p}宫（${n}）` : '');
const SECTION_FROM_PAN = [
	['skyeyes', '文昌', (p)=>p.skyeyes],
	['sf', '始擊', (p)=>p.sf],
	['jigod', '計神', (p)=>p.jigod],
	['se', '定目', (p)=>p.se],
	['kingbase', '君基', (p)=>p.kingbase],
	['officerbase', '臣基', (p)=>p.officerbase],
	['pplbase', '民基', (p)=>p.pplbase],
	['bigyoNum', '大游', (p)=>palaceText(p.bigyoPalace, p.bigyoNum)],
	['homeGeneral', '主將', (p)=>palaceText(p.homeGeneralPalace, p.homeGeneral)],
	['homeGeneral', '主參', (p)=>palaceText(p.homeVGenPalace, p.homeVGen)],
	['awayGeneral', '客將', (p)=>palaceText(p.awayGeneralPalace, p.awayGeneral)],
	['awayGeneral', '客參', (p)=>palaceText(p.awayVGenPalace, p.awayVGen)],
];
// 三算:计算服务那一行带底盘之数的数理评语,覆盖后只写新数(数理另由前端按新数判)
const SECTION_CALS = [['homeCal', '主算'], ['awayCal', '客算'], ['setCal', '定算']];
// 计算服务按底盘推出、依赖流派可能改动之量的各行(依赖照 kintaiyi 各函数实际读的量逐条核过);
// 覆盖层不重推这些条,依赖的量真动了就注明动了哪几样 —— 同一份内容里不出两套数而不说明。'*' = 整盘综合(博弈)。
// 处境(囚 / 掩 / 迫 / 击 / 对 / 格 / 关 / 提挟)与五将发不发:按文昌、始击、主客大小将相对太乙的落点判,
// 前端与计算服务同一判法(taiyiGeju),落点动了就同源重写这两行,不再注明「未重推」
const SITUATION_DEPS = ['skyeyes', 'sf', 'homeGeneral', 'awayGeneral'];
const YOU = ['bigyoNum'];
const SECTION_DEPS = {
	始擊二十八宿: ['sf'], 始擊值宿斷事: ['sf'], 十天干歲始擊落宮預測: ['sf'],
	推主客相闗法: ['homeGeneral', 'sf', 'skyeyes'],
	推陰陽以占厄會: ['homeCal', 'awayCal'],
	明天子巡狩之期術: ['skyeyes'],
	// 「明…太乙所主術」一族各比各的:五福 / 天乙 / 地乙 / 值符 / 四神不受流派影响,只列会动的
	明君基太乙所主術: ['kingbase', 'officerbase', 'pplbase', ...YOU], 明臣基太乙所主術: ['officerbase', 'pplbase', ...YOU], 明民基太乙所主術: ['pplbase', ...YOU],
	明五福太乙所主術: ['kingbase', 'officerbase', 'pplbase', ...YOU], 明天乙太乙所主術: YOU, 明地乙太乙所主術: YOU, 明值符太乙所主術: YOU,
	明五福吉算所主術: ['homeCal'],
	推多少以占勝負: ['homeCal', 'awayCal', 'homeGeneral', 'awayGeneral'],
	推太乙風雲飛鳥助戰法: ['sf', 'skyeyes'],
	推孤單以占成敗: ['homeCal', 'awayCal'],
	推白雲捲空: ['homeGeneral'], 推回軍無言: ['awayGeneral'],
	運籌博弈分析: '*',
};
const DEP_LABEL = { skyeyes: '文昌', sf: '始击', jigod: '计神', se: '定目', kingbase: '君基', officerbase: '臣基', pplbase: '民基', bigyoNum: '大游',
	homeCal: '主算', awayCal: '客算', setCal: '定算', homeGeneral: '主将', awayGeneral: '客将', setGeneral: '定将' };
const MING_KEYS = Object.keys(SECTION_DEPS).filter((k)=>/^明.+太乙所主術$/.test(k));
const movedText = (keys)=>keys.map((k)=>DEP_LABEL[k] || k).join('、');
export function patchSchoolSections(sections, pan, overrides){
	// 动了的依赖,按 DEP_LABEL 的固定次序列(各条注明写法一致)
	const movedOf = (deps)=>Object.keys(DEP_LABEL).filter((k)=>(deps === '*' || deps.indexOf(k) >= 0) && overrides.has(k));
	return sections.map((sec)=>{
		const rows = (sec.rows || []).map((row)=>{
			const key = row.sourceKey;
			const situMoved = movedOf(SITUATION_DEPS).length > 0;
			// 处境 / 五将发不发:同一判法按覆盖后的落点重写
			if(key === '處境' && situMoved){ return { ...row, value: situationText(computeGeju(pan)) || '无', schoolOverride: true }; }
			if(key === '推五將發不發' && situMoved){ return { ...row, value: generalsFa(pan).text, schoolOverride: true }; }
			// 旧存案的文昌一行是「落点、处境」(那时处境还没单列):落点与处境一并换成覆盖后的
			if(key === '文昌' && String(row.value || '').indexOf('、') > 0 && situMoved){
				return { ...row, value: [pan.skyeyes, situationText(computeGeju(pan))].filter(Boolean).join('、'), schoolOverride: true };
			}
			const hit = SECTION_FROM_PAN.find(([ok, sk])=>sk === key && overrides.has(ok));
			if(hit){
				const v = hit[2](pan);
				return v ? { ...row, value: v, schoolOverride: true } : row;
			}
			const cal = SECTION_CALS.find(([ok, sk])=>sk === key && overrides.has(ok));
			if(cal){
				return { ...row, value: `${pan[cal[0]]}（按所选流派重算）`, schoolOverride: true };
			}
			const moved = SECTION_DEPS[key] ? movedOf(SECTION_DEPS[key]) : [];
			if(moved.length){
				return { ...row, value: `${row.value}〔按底盘推出；所选流派改了${movedText(moved)}，此条未重推〕`, schoolOverride: true };
			}
			return row;
		});
		// 「明…太乙所主術」底盘没有断语的条不出行;只看底盘缺了、且它自己依赖的量真动了的那几条,照实说一句
		const missing = sec.title === '断法' ? MING_KEYS.filter((k)=>!rows.some((r)=>r.sourceKey === k) && movedOf(SECTION_DEPS[k]).length) : [];
		if(missing.length){
			const moved = movedOf([...new Set(missing.flatMap((k)=>SECTION_DEPS[k]))]);
			const names = missing.map((k)=>k.replace(/太乙所主術$/, '')).join('、');
			rows.push({ label: '流派说明', value: `所选流派改了${movedText(moved)}；底盘「${names}」各条没有断语，换宫后可能应有，此处未补推`, sourceKey: '流派说明', schoolOverride: true });
		}
		return { ...sec, rows };
	});
}

export const TAIYI_SCHOOL_OPTIONS = {
	jishen: [{ value: 'default', label: '默认(从盘)' }, { value: '逆', label: '逆行·古法' }, { value: '顺', label: '顺行·今本' }],
	wenchang: [{ value: 'default', label: '默认(从盘)' }, { value: '重留', label: '乾坤/艮巽重留' }, { value: '无重留', label: '不重留' }],
	keJianChen: [{ value: 'default', label: '默认(从盘)' }, { value: '加一', label: '间辰加一' }, { value: '无加一', label: '间辰不加' }],
	// 三基:默认 = 甲寅元(统宗);甲子元 = 《太乙局》君臣起午、民起戌;三基皆戌 = 君臣民都从戌起,用本盘积数。
	// 大游:默认即顺行(统宗);金镜顺行同向,大游、小游都照顺行重排;《太乙局》逆行
	sanji: [{ value: 'default', label: '默认(从盘)' }, { value: '淘金歌', label: '甲子元（《太乙局》）' }, { value: '金镜', label: '金镜（三基皆戌）' }],
	youshen: [{ value: 'default', label: '默认(从盘)' }, { value: '顺', label: '金镜顺行' }, { value: '逆', label: '逆行（《太乙局》）' }],
};

// 只认现行各轴、且值在该轴选项里的;旧存案里已撤的轴(始击坐标)或认不出的值一律回默认
export function normalizeTaiyiSchool(s){
	const src = s || {};
	const out = { ...DEFAULT_TAIYI_SCHOOL };
	Object.keys(DEFAULT_TAIYI_SCHOOL).forEach((k)=>{
		if(TAIYI_SCHOOL_OPTIONS[k].some((o)=>o.value === src[k])){ out[k] = src[k]; }
	});
	return out;
}
export function isDefaultSchool(s){
	const n = normalizeTaiyiSchool(s);
	return Object.keys(DEFAULT_TAIYI_SCHOOL).every((k) => n[k] === 'default');
}

// —— 移植 taiyi.py 公式 ——
// 计神覆盖「沿用底盘计式基准只改方向」:底盘按计式取太岁支(年計=年支 / 月計=月支 / 日計=日支 /
// 時計(缺省)=时支 / 分計=分支),阳遁起寅、阴遁起申;此前覆盖层恒以年支起寅 → 选「逆行·古法」同时换了基准与起点。
// start=寅(阳)|申(阴);顺:start+支序;逆:start-支序。
function jishenZhi(baseZhi, dir, dun){
	const z = DIZHI.indexOf(baseZhi); if(z < 0){ return null; }
	const start = dun === '阴' ? 8 : 2;
	const idx = dir === '顺' ? (start + z) % 12 : ((start - z) % 12 + 12) % 12;
	return DIZHI[idx];
}
// 底盘计式对应的太岁支:pan.options.style(0 年 / 1 月 / 2 日 / 3 时 / 4 分;缺省时计);该柱缺失时回落年支(旧行为)。
export function jishenBaseZhi(pan){
	const gz = (pan && pan.ganzhi) || {};
	const st = pan && pan.options && pan.options.style !== undefined && pan.options.style !== null ? Number(pan.options.style) : 3;
	const pillar = st === 0 ? gz.year : st === 1 ? gz.month : st === 2 ? gz.day : st === 4 ? (gz.minute || gz.time) : gz.time;
	const pick = pillar ? String(pillar).charAt(1) : '';
	return (pick && DIZHI.indexOf(pick) >= 0) ? pick : (gz.year ? String(gz.year).charAt(1) : '');
}
function wenchangIndex(ju, dun, withDouble){
	let r = ju % 18; if(r === 0){ r = 18; }
	let start, dbl;
	if(dun === '阳'){ start = RING16.indexOf('申'); dbl = withDouble ? [RING16.indexOf('乾'), RING16.indexOf('坤')] : []; }
	else { start = RING16.indexOf('寅'); dbl = withDouble ? [RING16.indexOf('艮'), RING16.indexOf('巽')] : []; }
	const seq = []; let i = start;
	while(seq.length < 18){ seq.push(i); if(dbl.indexOf(i) >= 0){ seq.push(i); } i = (i + 1) % 16; }
	return seq[r - 1];
}
// 盘上的太乙年:年柱立春换年,立春前的日子属上一年(史家纪年无 0 年)
const GAN = '甲乙丙丁戊己庚辛壬癸';
function taiyiYearOfPan(pan){
	// 🔴 BC 安全:日期串带符号、1~5 位年,走 parseDateParts
	const y = pan && pan.dateStr ? parseDateParts(String(pan.dateStr)).year : NaN;
	if(y === null || y === undefined || isNaN(y)){ return null; }
	const gz = pan.ganzhi && pan.ganzhi.year ? String(pan.ganzhi.year) : '';
	const g = GAN.indexOf(gz.charAt(0)), z = DIZHI.indexOf(gz.charAt(1));
	const astro = y < 0 ? y + 1 : y;
	if(g < 0 || z < 0 || (((astro - 4) % 10 + 10) % 10 === g && ((astro - 4) % 12 + 12) % 12 === z)){ return y; }
	return y === 1 ? -1 : y - 1;
}
const mod = (v, m)=>((v % m) + m) % m;
// 三基甲子元:君、臣起午,民起戌;君三十算一宫、臣三算、民一算。《太乙局》「天启甲子,君基入辰宫、臣基入戌宫……丁卯入亥;民基卯年在丑」
export function sanjiJiazi(accNum){
	const at = (start, step)=>DIZHI[(DIZHI.indexOf(start) + Math.floor(mod(accNum - 1, 360) / step)) % 12];
	return { kingbase: at('午', 30), officerbase: at('午', 3), pplbase: at('戌', 1) };
}
// 三基皆戌:君三十算一宫、臣三算、民一算,都从戌起
export function sanjiAllXu(accNum){
	const at = (step)=>DIZHI[(DIZHI.indexOf('戌') + Math.floor(mod(accNum - 1, 360) / step)) % 12];
	return { kingbase: at(30), officerbase: at(3), pplbase: at(1) };
}
// 大游逆行:《太乙局》「隋大业元年乙丑大游入三宫」、序七六四三二一九八,三十六年一宫(天启甲子在八宫第十二年)
export function dayouReverse(year){
	const astro = year < 0 ? year + 1 : year;
	return [7, 6, 4, 3, 2, 1, 9, 8][Math.floor(mod(astro - 605 + 108, 288) / 36)];
}

// 主体:据 school 覆盖 base pan。返回 { pan, overrides:Set<string>, geoSuan:boolean }。
export function applyTaiyiSchool(basePan, school){
	const s = normalizeTaiyiSchool(school);
	if(!basePan || isDefaultSchool(s)){ return { pan: basePan, overrides: new Set(), geoSuan: false }; }
	const pan = { ...basePan };
	const overrides = new Set();
	const dun = dunOfKook(pan) || '阳';
	const ju = pan.kook ? Number(pan.kook.num) : 0;
	const yearZhi = pan.ganzhi && pan.ganzhi.year ? String(pan.ganzhi.year).charAt(1) : '';
	const taiyiPos = pan.taiyiPalace;

	// 1) 文昌重留 → 文昌落点
	if(s.wenchang !== 'default' && ju){
		const wcIdx = wenchangIndex(ju, dun, s.wenchang === '重留');
		if(wcIdx >= 0){ pan.skyeyes = RING16[wcIdx]; overrides.add('skyeyes'); }
		// 定目随文昌:合神加太岁,看文昌所临(同 TaiYiCore getSe / 后端 se),文昌一动定目跟着动
		const se = seFrom(pan.skyeyes, pan.hegod, pan.taishui);
		if(se && se !== pan.se){ pan.se = se; overrides.add('se'); }
	}
	// 2) 计神方向 → 计神
	const jishenBase = jishenBaseZhi(pan);   // 按底盘计式取基准支(缺柱回落年支)
	if(s.jishen !== 'default' && jishenBase){
		const js = jishenZhi(jishenBase, s.jishen, dun);
		if(js){ pan.jigod = js; overrides.add('jigod'); }
	}
	// 2.5) 始击随文昌、计神:计神加和德,视天目所临(与计算服务 / 本地引擎同一推法)
	if(s.wenchang !== 'default' || s.jishen !== 'default'){
		const sf = deriveShiji(pan.skyeyes, pan.jigod);
		if(sf){ pan.sf = sf; overrides.add('sf'); }
	}
	// 3) 主客算几何重算(文昌 / 计神 / 客算间辰 任一非默认 → 改用几何 _suan_from,标【古法几何】)
	const geoSuan = (s.wenchang !== 'default' || s.jishen !== 'default' || s.keJianChen !== 'default');
	if(geoSuan && taiyiPos){
		const jc = s.keJianChen === '无加一' ? false : true;
		const home = suanFrom(pan.skyeyes, taiyiPos, true);
		const away = suanFrom(pan.sf, taiyiPos, jc);
		if(home != null){ pan.homeCal = home; overrides.add('homeCal'); }
		if(away != null){ pan.awayCal = away; overrides.add('awayCal'); }
		// 定算与主算同一数法(《太乙秘书》「计算与主客算同」),从(可能已随文昌移动的)定目起数
		const setv = pan.se ? suanFrom(pan.se, taiyiPos, true) : null;
		if(setv != null && setv !== pan.setCal){ pan.setCal = setv; overrides.add('setCal'); }
	}
	// 4) 三基换起宫:随本盘积数(年 / 月 / 日 / 时计各用各的,与底盘三基同一个数)
	if(s.sanji !== 'default' && Number.isFinite(Number(pan.accNum))){
		Object.assign(pan, (s.sanji === '金镜' ? sanjiAllXu : sanjiJiazi)(Number(pan.accNum)));
		['kingbase', 'officerbase', 'pplbase'].forEach((k)=>overrides.add(k));
	}
	// 5) 大游逆行(小游就是太乙本身,各家同顺行,不动)。顺行即底盘的走法,不用重算
	if(s.youshen === '逆'){
		const y = taiyiYearOfPan(pan);
		if(y !== null){ pan.bigyoNum = dayouReverse(y); pan.bigyoPalace = gongName(pan.bigyoNum) || pan.bigyoPalace; overrides.add('bigyoNum'); }
	}
	// 值没变的不算覆盖(重算得同值、或流派与底盘同口径):不改标、不改写分段、不加「流派改了」的注明。
	// 三将之前先筛一遍(三算真动了才换三将),换完再筛一遍。
	const FIELDS = { homeGeneral: ['homeGeneral', 'homeVGen'], awayGeneral: ['awayGeneral', 'awayVGen'], setGeneral: ['setGeneral', 'setVGen'],
		bigyoNum: ['bigyoNum', 'bigyoPalace'] };
	const pruneUnchanged = ()=>Array.from(overrides).forEach((k)=>{
		if((FIELDS[k] || [k]).every((f)=>String(pan[f]) === String(basePan[f]))){ overrides.delete(k); }
	});
	pruneUnchanged();
	// 6) 三将随三算(与 TaiYiCore / 后端同口径:主大将取主算尾数、零作一;客 / 定大将取尾数、零作五;参将取大将三倍的尾数、零作五)
	const tail = (v, zero)=>{ const t = Number(v) % 10; return t === 0 ? zero : t; };
	const vgen = (g)=>(g * 3) % 10 || 5;
	[['homeCal', 'home', 1], ['awayCal', 'away', 5], ['setCal', 'set', 5]].forEach(([calKey, k, zero])=>{
		if(!overrides.has(calKey) || !Number.isFinite(Number(pan[calKey]))){ return; }
		const g = tail(pan[calKey], zero);
		pan[`${k}General`] = g;
		pan[`${k}VGen`] = vgen(g);
		pan[`${k}GeneralPalace`] = NUM_TO_PALACE[g] || pan[`${k}GeneralPalace`];
		pan[`${k}VGenPalace`] = NUM_TO_PALACE[vgen(g)] || pan[`${k}VGenPalace`];
		overrides.add(`${k}General`);
	});
	pruneUnchanged();   // 三将换过之后再筛一遍:三将与参将都没动的不算覆盖
	// 7) 有覆盖就同源重建布神表(宫内诸神、地支诸神、盘面驻神环),不然动过的神仍标在旧宫
	if(overrides.size){
		const mk = buildPalaceMarks(pan);
		pan.palaceMarks = mk.marks;
		pan.palace16 = mk.palace16;
		pan.branch12 = mk.branch12;
		if(Array.isArray(basePan.palaces)){
			const byPalace = {};
			mk.palace16.forEach((it)=>{ byPalace[it.palace] = it.items || []; });
			pan.palaces = basePan.palaces.map((p)=>({ ...p, items: (byPalace[p.palace] || []).slice(0) }));
		}
	}
	// 8) 底盘分段(计算服务给的「太乙诸神 / 风游 / 主客定算 / 断法」各行,右栏断法页签与 AI 快照照抄)同步改写:
	//    动过的神与数换成覆盖后的值;断法各条依底盘三算三将推出、这里不重推,注明按底盘 —— 同一份内容里不出两套数而不说明
	if(overrides.size && Array.isArray(basePan.sections)){
		pan.sections = patchSchoolSections(basePan.sections, pan, overrides);
	}
	// 附流派注记:_schoolNotes 供右栏逐项显示,_schoolNote 是同一份的一行字(供 AI 快照),都写档位的名字而不是内部键值
	const LB = { jishen: '计神方向', wenchang: '文昌重留', keJianChen: '客算间辰', sanji: '三基', youshen: '大游' };
	const notes = Object.keys(LB).filter((k)=>s[k] !== 'default').map((k)=>[LB[k], TAIYI_SCHOOL_OPTIONS[k].find((o)=>o.value === s[k]).label]);
	if(notes.length){
		pan._schoolNotes = notes;
		pan._schoolNote = notes.map((x)=>x.join('：')).join('；') + (geoSuan ? '；主客定算按古法重数' : '');
		pan._geoSuan = geoSuan;
	}
	return { pan, overrides, geoSuan };
}

// 太乙宫数→落点名(显示用)。与盘面/TaiYiCore.num2gong 同口径(2/4/6/8=午/卯/酉/子,非纯卦离/震/兑/坎),
// 否则大游换流派后落点名与盘面其余八正宫标注不一致(纯派生覆盖层,零碰后端 golden)。
function gongName(num){
	const M = { 1: '乾', 2: '午', 3: '艮', 4: '卯', 6: '酉', 7: '坤', 8: '子', 9: '巽' };
	return M[num] || '';
}
