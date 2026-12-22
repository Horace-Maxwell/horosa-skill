// 灵签 · 轻量口径表(零数据依赖):签谱名 / 解签各段 / 显示项 / 问类。
// 挂载齿轮(techniqueMountSettings)与页面、快照同读这一份;不 import 签谱数据,免把整套签文拖进首包。
// 签谱键与数据 LINGQIAN_SETS 的键集一致由 lingqianData.test 看守。

export const LINGQIAN_SET_KEYS = Object.freeze(['guandi', 'jiangdong', 'hongen', 'zhusheng']);
export const DEFAULT_LINGQIAN_SET = 'guandi';

// 签谱短名(界面与快照用;全名在数据 name 里,出处在 source)
export const LINGQIAN_SET_META = Object.freeze({
	guandi: { label: '关帝灵签', note: '关圣帝君灵签 · 一百签 · 带典故、圣意、东坡解、碧仙注、解曰、释义' },
	jiangdong: { label: '江东王灵签', note: '护国嘉济江东王灵签(正统道藏本)· 一百签 · 带解曰、圣意' },
	hongen: { label: '洪恩真君灵签', note: '洪恩灵济真君灵签(正统道藏本)· 五十三签 · 签诗' },
	zhusheng: { label: '注生堂灵签', note: '灵济真君注生堂灵签(正统道藏本)· 专占生育 · 签诗' },
});

// 解签各段(数据键 → 段名);签谱有哪几段看数据 fields
export const LINGQIAN_JIE_META = Object.freeze([
	{ key: 'shengyi', label: '圣意' },
	{ key: 'dongpo', label: '东坡解' },
	{ key: 'bixian', label: '碧仙注' },
	{ key: 'jieyue', label: '解曰' },
	{ key: 'shiyi', label: '释义' },
	{ key: 'zhanyan', label: '占验' },
]);
// 显示项(页面左栏勾选 = 挂载齿轮 show_<键> 三态 = 快照段内行)
export const LINGQIAN_VISIBLE_LABELS = Object.freeze({
	shengyi: '圣意', dongpo: '东坡解', bixian: '碧仙注', jieyue: '解曰', shiyi: '释义', zhanyan: '占验', fenlei: '分类断', gushi: '典故',
});
export const DEFAULT_LINGQIAN_VISIBLE = Object.freeze(Object.keys(LINGQIAN_VISIBLE_LABELS).reduce((acc, k)=>{ acc[k] = true; return acc; }, {}));

// 问类:fenlei = 关帝签录本「分类断」里对应的类(繁体键);kw = 签文里要高亮的词(原文字形,简繁两写都收)
export const LINGQIAN_CATEGORY_OPTIONS = Object.freeze([
	{ value: 'general', label: '通用', fenlei: [], kw: [] },
	{ value: 'career', label: '功名', fenlei: ['功名'], kw: ['功名', '求名', '名利', '求官', '官職', '官职', '仕', '科第'] },
	{ value: 'wealth', label: '求财', fenlei: ['求財', '生意'], kw: ['求財', '求财', '財', '财', '生意', '買賣', '买卖', '交易'] },
	{ value: 'marriage', label: '婚姻', fenlei: ['婚姻'], kw: ['婚姻', '婚', '姻', '嫁', '娶'] },
	{ value: 'child', label: '六甲', fenlei: ['六甲'], kw: ['六甲', '孕', '生男', '生女', '產', '产', '嗣', '子息'] },
	{ value: 'health', label: '疾病', fenlei: ['疾病'], kw: ['疾病', '病', '疾', '醫', '医', '藥', '药', '痊', '瘥'] },
	{ value: 'lawsuit', label: '官司', fenlei: ['官司'], kw: ['官司', '訟', '讼', '官事', '獄', '狱'] },
	{ value: 'travel', label: '出行', fenlei: ['出行'], kw: ['出行', '行人', '遠行', '远行', '遠信', '远信'] },
	{ value: 'lost', label: '失物', fenlei: ['失物'], kw: ['失物', '走失', '尋', '寻'] },
	{ value: 'home', label: '家宅', fenlei: ['丁口'], kw: ['家宅', '宅', '丁口', '移徙', '風水', '风水'] },
	{ value: 'farm', label: '农牧', fenlei: ['農牧'], kw: ['農牧', '农牧', '桑麻', '田蠶', '田蚕', '六畜'] },
	{ value: 'fortune', label: '时运', fenlei: ['時運'], kw: ['時運', '时运'] },
]);
// 分类断的类名(录本繁体)→ 简体显示名
export const LINGQIAN_FENLEI_LABEL = Object.freeze({
	功名: '功名', 六甲: '六甲', 求財: '求财', 婚姻: '婚姻', 農牧: '农牧', 失物: '失物',
	生意: '生意', 丁口: '丁口', 出行: '出行', 疾病: '疾病', 官司: '官司', 時運: '时运',
});
