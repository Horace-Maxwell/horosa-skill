// 演禽流派体系:6 预设 + 互锁开关并存(照 gua/liuyaoSchools 模式)。
// 古籍「各流派起盘设置差异总表」:最易冲突开关 = 我/彼归属(各派恰好相反)。
// 默认 = 池本理《禽星易见》江西派宗本(四库著录、证据最高)。改单开关→school 标 custom。
//
// 互锁开关:
// - woBi 我/彼归属:'fan'池本理(翻禽=我/倒将=彼)|'shi'主流凤凰(时禽=我/翻禽=彼)|'daoWo'陈炳聿赖公(到将=我正将/番禽=彼正将/时禽=我副将/活曜=我本身)
// - xunOffset 时禽旬头位移:true(判位移强制·古籍主流)|false(部分算例口径) ⚠️文档自冲突
// - 年禽锚点:【已核·不设开关】A系(年+15)%28 本身即三元甲子承袭(1864氐/1924箕/1984虚全中);
// 坊间另称「值日宿承袭·2002=箕」经联网核实系单源内部矛盾(该源1918角/1924箕/1984虚皆=A系顺数、
// 独2002自相矛盾;主流亦作2002角木蛟)→不采纳、不落等价死开关(待纸本核)。
// - monthVerse 月禽口诀:'A'(角/室/马/牛/参/心/胃)|'B'(室/星/牛/参/心/胃/角,疑别系)
// - huoYaoVariant 活曜传本:'fanqin'番禽系(土→翼)|'fanqin2'翻禽系(土→箕)|'off' 不立活曜(池本理)
// - sansuo 占卜重心:'both'|'suobo' 广东派重三传锁泊 |'fanqin' 江西派重翻禽倒将
// - qinWuxing 二十八禽五行:'std'常规七政(默认)|'wangfu'汪绂双池重配(亢火/牛木坐实,余26宿待校回退七政)
// 【待校·不设开关】王肯堂积年起禽(积年公式/立春·初一起禽·待纸本《郁冈斋笔尘》);钟林晃分禽(17052局算法待纸本《钟氏分禽揭秘》)
//   ——两者算法未见逐字底本、联网取不全,不落等价死开关;拆字演禽/宿曜道另为独立子系统(chaiziEngine/xiuyaoEngine)。

export const DEFAULT_YANQIN_SETTINGS = {
	school: 'chibenli',
	woBi: 'fan',
	xunOffset: true,
	monthVerse: 'A',
	huoYaoVariant: 'off',  // 池本理不载活曜
	sansuo: 'both',
	qinWuxing: 'std',      // 二十八禽五行:常规七政(默认零回归)| 汪绂重配
};

// 7 预设(只列与 default 不同项;其余继承 default;参筹已并入江西派、hidden,选择器列 6 档)。note 为左栏悬浮说明。分组见 PRESET_GROUPS。
export const YANQIN_PRESETS = {
	chibenli:   { label: '池本理《禽星易见》', group: '主流', overrides: {}, note: '江西派宗本·四库著录；翻禽=我/倒将=彼，时日禽彼我公用，不载活曜' },
	// 参筹秘书与江西派在本软件已实现的开关范围内同口径(覆盖项逐项相同)→ 并入江西派;canchou 键保留(旧记录 / 快照 school=canchou 仍解析、结果与江西派逐字同)但不再单列(hidden)
	canchou:    { label: '参筹秘书(＝江西派)', group: '主流', hidden: true, overrides: { huoYaoVariant: 'fanqin', sansuo: 'fanqin' }, note: '与江西派同口径(活曜番禽、翻禽倒将)；已并入「江西派」' },
	guangdong:  { label: '广东派(邵义德)', group: '主流', overrides: { sansuo: 'suobo', huoYaoVariant: 'off' }, note: '重三传锁泊、略活曜番禽；占卜主流' },
	jiangxi:    { label: '江西派(翻禽倒将)', group: '主流', overrides: { huoYaoVariant: 'fanqin', sansuo: 'fanqin' }, note: '详活曜番禽、略三传锁泊；翻禽倒将判吉凶(参筹秘书 · 汪三益同此口径)' },
	fenghuang:  { label: '凤凰演禽(现代占课)', group: '主流', overrides: { woBi: 'shi', huoYaoVariant: 'fanqin', sansuo: 'both' }, note: '时禽=我/翻禽=彼(与池本理相反)；完整三传四课+锁泊，不立命宫' },
	chenbingyu: { label: '陈炳聿/赖公禽星术', group: '主流', overrides: { woBi: 'daoWo', huoYaoVariant: 'fanqin' }, note: '池本理一系翻禽倒将；番禽=彼正将、到将=我正将、时禽=我副将、活曜=我本身' },
	wangfu:     { label: '汪绂双池派(重配五行)', group: '变体', overrides: { qinWuxing: 'wangfu' }, note: '演宿翻禽：年月日时禽取池本理口诀，惟禽星五行重配(亢改火、牛改木，其余照七政)；占断生克按重配' },
};
// 左栏预设分组(主流派 / 变体流派)。王肯堂积年、钟林晃分禽算法待校未入预设;拆字/宿曜为独立子系统。
export const PRESET_GROUPS = [
	{ label: '主流派', keys: ['chibenli', 'guangdong', 'jiangxi', 'fenghuang', 'chenbingyu'] },
	{ label: '变体流派', keys: ['wangfu'] },
];

export const YANQIN_SCHOOL_OPTIONS = Object.keys(YANQIN_PRESETS).filter((k) => !YANQIN_PRESETS[k].hidden).map((k) => ({ value: k, label: YANQIN_PRESETS[k].label }));

// 套用预设:default 上盖 overrides
export function applyPreset(presetKey) {
	const p = YANQIN_PRESETS[presetKey] || YANQIN_PRESETS.chibenli;
	return { ...DEFAULT_YANQIN_SETTINGS, ...(p.overrides || {}), school: presetKey };
}

function sameAsPreset(settings, presetKey) {
	const target = applyPreset(presetKey);
	return Object.keys(DEFAULT_YANQIN_SETTINGS).every((k) => k === 'school' || settings[k] === target[k]);
}

// 改单开关:覆盖该项;若偏离当前预设 → school 标 custom
export function setOption(settings, key, value) {
	const next = { ...(settings || DEFAULT_YANQIN_SETTINGS), [key]: value };
	const presetKey = next.school === 'custom' ? null : next.school;
	if (presetKey && !sameAsPreset(next, presetKey)) { next.school = 'custom'; next.schoolBase = presetKey; }
	if (next.school === 'custom') { rematchPreset(next); }
	return next;
}

// 自定义态下改回到偏离前流派(schoolBase)的组合 → 归回该流派;此前 custom 只进不出,改一项再改回仍显示「自定义(已偏离预设)」。
// 凑成别的预设不改标(仍是自定义组合,齿轮 / 回放链同此语义)
function rematchPreset(next) {
	const hit = next.schoolBase && YANQIN_PRESETS[next.schoolBase] && sameAsPreset(next, next.schoolBase) ? next.schoolBase : null;
	if (hit) { next.school = hit; delete next.schoolBase; }
}

// 我/彼角色解析(供占卜/择日断语用):返回 { me, they } ∈ {'shi'时禽,'fan'翻禽,'dao'倒将主将}
export function resolveWoBi(settings) {
	const w = (settings || DEFAULT_YANQIN_SETTINGS).woBi;
	if (w === 'shi') { return { me: 'shi', they: 'fan', note: '时禽=我/翻禽=彼(主流·凤凰)' }; }
	if (w === 'daoWo') { return { me: 'dao', they: 'fan', note: '到将=我正将/番禽=彼正将(陈炳聿赖公)' }; }
	return { me: 'fan', they: 'dao', note: '翻禽=我/倒将=彼(池本理宗本)' };
}

// 开关元数据(供左栏渲染设置控件)
export const YANQIN_OPTION_META = [
	{ key: 'woBi', label: '我/彼归属', options: [
		{ value: 'fan', label: '翻禽=我(池本理)' }, { value: 'shi', label: '时禽=我(凤凰)' }, { value: 'daoWo', label: '到将=我(陈炳聿)' },
	] },
	{ key: 'xunOffset', label: '时禽旬头位移', options: [
		{ value: true, label: '加位移' }, { value: false, label: '不加(算例口径)' },
	] },
	{ key: 'monthVerse', label: '月禽口诀', options: [
		{ value: 'A', label: 'A版(主流)' }, { value: 'B', label: 'B版(别系)' },
	] },
	{ key: 'huoYaoVariant', label: '活曜传本', options: [
		{ value: 'off', label: '不立活曜' }, { value: 'fanqin', label: '番禽系(土→翼)' }, { value: 'fanqin2', label: '翻禽系(土→箕)' },
	] },
	{ key: 'sansuo', label: '占卜提示侧重', options: [   // 只改占卜页提示句与子页签初始选中,不改判语 → 标签如实
		{ value: 'both', label: '三传+翻禽并用' }, { value: 'suobo', label: '重三传锁泊(粤)' }, { value: 'fanqin', label: '重翻禽倒将(赣)' },
	] },
	{ key: 'qinWuxing', label: '二十八禽五行', options: [
		{ value: 'std', label: '常规七政' }, { value: 'wangfu', label: '汪绂重配(亢火、牛木，余照七政)' },
	] },
];

// 六个互锁开关的键与合法取值(齿轮 / 无头覆盖逐项校验用;与 YANQIN_OPTION_META 同一份)
export const YANQIN_SWITCH_KEYS = YANQIN_OPTION_META.map((o) => o.key);
export function yanqinSwitchValues(key) {
	const m = YANQIN_OPTION_META.find((o) => o.key === key);
	return m ? m.options.map((o) => o.value) : [];
}

// 占卜页「断法重心」提示句(页面与快照同一份;只改提示与子页签初始选中,不改判语)
export const SANSUO_NOTE = {
	both: '断法重心：三传四课 + 翻禽倒将 + 锁泊 并用。',
	suobo: '断法重心：广东派 —— 重三传锁泊(飞伏得地失位为主)。',
	fanqin: '断法重心：江西派 —— 重翻禽倒将(我彼禽胜负为主)。',
};

// 按一张盘临时指定的演法口径(挂载齿轮 / 无头覆盖):先套流派预设,再逐项盖开关 —— 与左栏「选流派 → 改开关」同一条路(setOption 判自定义)。
// override 里没给的项跟 base(页面当前设置);非法取值忽略。不写回页面设置。
export function resolveYanqinSettings(base, override) {
	const o = override && typeof override === 'object' ? override : {};
	let s = { ...DEFAULT_YANQIN_SETTINGS, ...(base || {}) };
	if (o.school && YANQIN_PRESETS[o.school]) { s = applyPreset(o.school); }
	YANQIN_SWITCH_KEYS.forEach((k) => {
		if (o[k] === undefined || o[k] === null || o[k] === '') { return; }
		if (yanqinSwitchValues(k).indexOf(o[k]) >= 0) { s = setOption(s, k, o[k]); }
	});
	return s;
}

// 流派显示名:自定义写明由哪一派改动而来
export function yanqinSchoolLabel(s) {
	const v = s || DEFAULT_YANQIN_SETTINGS;
	if (v.school === 'custom') {
		const b = YANQIN_PRESETS[v.schoolBase];
		return b ? `自定义(由${b.label}改动)` : '自定义';
	}
	return (YANQIN_PRESETS[v.school] || {}).label || v.school;
}

// 挂载齿轮里的键名(xianqin 齿轮与起盘请求同一张 record,加前缀免与入式 / 他技法键撞名)
export const YANQIN_GEAR_KEY = {
	woBi: 'yanqinWoBi', xunOffset: 'yanqinXunOffset', monthVerse: 'yanqinMonthVerse',
	huoYaoVariant: 'yanqinHuoYao', sansuo: 'yanqinSansuo', qinWuxing: 'yanqinQinWuxing',
};
export const YANQIN_GEAR_KEYS = ['yanqinSchool', ...Object.values(YANQIN_GEAR_KEY), 'yanqinXiuyaoMing', 'yanqinXiuyaoOther', 'yanqinChaiziNum', 'yanqinChaiziStrokes'];

// 齿轮值(record / 覆盖)→ buildYanqinYanfaSnapshot 的 override。留空的项不进(= 跟页面);布尔开关齿轮写 1 / 0,这里换回布尔。
export function yanqinOverrideFromGear(rec) {
	const r = rec && typeof rec === 'object' ? rec : {};
	const has = (v) => v !== undefined && v !== null && v !== '';
	const out = {};
	if (has(r.yanqinSchool)) { out.school = `${r.yanqinSchool}`; }
	Object.keys(YANQIN_GEAR_KEY).forEach((k) => {
		const v = r[YANQIN_GEAR_KEY[k]];
		if (!has(v)) { return; }
		out[k] = k === 'xunOffset' ? (v === 1 || v === '1' || v === true) : v;
	});
	if (has(r.yanqinXiuyaoMing)) { out.xiuyao = { ming: `${r.yanqinXiuyaoMing}`, other: has(r.yanqinXiuyaoOther) ? `${r.yanqinXiuyaoOther}` : '' }; }
	if (has(r.yanqinChaiziNum) && Number(r.yanqinChaiziNum) >= 1) { out.chaizi = { num: Number(r.yanqinChaiziNum), strokes: has(r.yanqinChaiziStrokes) ? `${r.yanqinChaiziStrokes}` : '' }; }
	return out;
}
