// 英文界面:盘图以外(右栏信息行、表格、说明)的单字术语与它们的连写 ——「未 / 寅 / 未」「子丑 / 金」「强、正宫 · 戌 · 白羊」「00酉00」。
// 盘面字形(svg 里的干支 / 星曜)照旧留原字;盘图以外的同一批字是在「说」这个字,要译出来。
// 只有每一段都认得才整串换,认不出一段就整串留原文(古文句子、诗诀不会被拆成半中半英)。
// 只由 enConverter 在别的对照全都落空、且该节点带 GLYPH_SCOPE 时调用;单字表见下,两字以上先查全站对照。
export const GLYPH_SCOPE = 'glyphtext';
// 择日页里嵌的六壬 / 太乙等盘:盘面(svg 里)的单字带这个标记,与单独开那一页一样留原字,不按择日条件拆译
export const BOARD_SCOPE = 'boardface';

const STEMS = { 甲: 'Jia', 乙: 'Yi', 丙: 'Bing', 丁: 'Ding', 戊: 'Wu', 己: 'Ji', 庚: 'Geng', 辛: 'Xin', 壬: 'Ren', 癸: 'Gui' };
const BRANCHES = { 子: 'Zi', 丑: 'Chou', 寅: 'Yin', 卯: 'Mao', 辰: 'Chen', 巳: 'Si', 午: 'Wu', 未: 'Wei', 申: 'Shen', 酉: 'You', 戌: 'Xu', 亥: 'Hai' };
const TRIGRAMS = { 乾: 'Qian', 坎: 'Kan', 艮: 'Gen', 震: 'Zhen', 巽: 'Xun', 离: 'Li', 離: 'Li', 坤: 'Kun', 兑: 'Dui', 兌: 'Dui' };
const ELEMENTS = { 金: 'Metal', 木: 'Wood', 水: 'Water', 火: 'Fire', 土: 'Earth' };
const STRENGTH = { 旺: 'Prosperous', 王: 'Prosperous', 相: 'Strong', 休: 'Resting', 囚: 'Confined', 死: 'Dead', 胎: 'Conception', 没: 'Sunk', 沒: 'Sunk', 废: 'Abandoned', 廢: 'Abandoned' };
const MISC = {
	无: 'None', 無: 'None', 吉: 'Auspicious', 凶: 'Inauspicious', 平: 'Neutral', 忌: 'Avoid',
	命: 'Life', 身: 'Body', 宫: 'Palace', 宮: 'Palace', 度: 'Degree', 用: 'Use', 孤: 'Solitary', 虚: 'Empty', 关: 'Guan', 關: 'Guan', 害: 'Harm',
	年: 'Year', 月: 'Month', 日: 'Day', 时: 'Hour', 時: 'Hour', 东: 'East', 南: 'South', 西: 'West', 北: 'North', 中: 'Middle', 今: 'Now',
	春: 'Spring', 夏: 'Summer', 秋: 'Autumn', 冬: 'Winter', 庙: 'Temple', 陷: 'Fallen', 男: 'Male', 女: 'Female', 强: 'Strong', 強: 'Strong', 弱: 'Weak', 至: 'to',
};
const COMMON = { ...STEMS, ...BRANCHES, ...TRIGRAMS, ...ELEMENTS, ...STRENGTH, ...MISC };

// 单字卦名(六爻与易占诸页)
const HEXAGRAMS = {
	屯: 'Zhun', 蒙: 'Meng', 需: 'Xu', 讼: 'Song', 訟: 'Song', 师: 'Shi', 師: 'Shi', 比: 'Bi', 履: 'Lü', 泰: 'Tai', 否: 'Pi', 谦: 'Qian', 謙: 'Qian', 豫: 'Yu', 随: 'Sui', 隨: 'Sui', 蛊: 'Gu', 蠱: 'Gu',
	临: 'Lin', 臨: 'Lin', 观: 'Guan', 觀: 'Guan', 贲: 'Bi', 賁: 'Bi', 剥: 'Bo', 剝: 'Bo', 复: 'Fu', 復: 'Fu', 颐: 'Yi', 頤: 'Yi', 咸: 'Xian', 恒: 'Heng', 恆: 'Heng', 遁: 'Dun', 晋: 'Jin', 晉: 'Jin', 睽: 'Kui', 蹇: 'Jian',
	解: 'Xie', 损: 'Sun', 損: 'Sun', 益: 'Yi', 夬: 'Guai', 姤: 'Gou', 萃: 'Cui', 升: 'Sheng', 困: 'Kun', 井: 'Jing', 革: 'Ge', 鼎: 'Ding', 渐: 'Jian', 漸: 'Jian', 丰: 'Feng', 豐: 'Feng', 旅: 'Lü', 涣: 'Huan', 渙: 'Huan', 节: 'Jie', 節: 'Jie',
};

// 生肖(一掌经、东亚八卦、数算的「生肖」一格)
const ANIMALS = { 鼠: 'Rat', 牛: 'Ox', 虎: 'Tiger', 兔: 'Rabbit', 龙: 'Dragon', 龍: 'Dragon', 蛇: 'Snake', 马: 'Horse', 馬: 'Horse', 羊: 'Goat', 猴: 'Monkey', 鸡: 'Rooster', 雞: 'Rooster', 狗: 'Dog', 猪: 'Pig', 豬: 'Pig' };

// 同一个字在这一页另有所指
const BY_PAGE = {
	guolao: {
		日: 'Sun', 月: 'Moon', 金: 'Venus', 木: 'Jupiter', 水: 'Mercury', 火: 'Mars', 土: 'Saturn', 罗: 'Luo Hou', 计: 'Ji Du', 炁: 'Zi Qi', 孛: 'Yue Bei',
		天: 'Uranus', 海: 'Neptune', 冥: 'Pluto', 升: 'Asc', 顶: 'MC', 岁: 'Year', 忌: 'Adverse', 喜: 'Favorable', 顺: 'Direct', 逆: 'Retrograde', 留: 'Stationary', 伏: 'Combust', 速: 'Fast', 迟: 'Slow',
		// 星曜庙旺(「垣·乐」)
		殿: 'Dian', 垣: 'Domicile', 乐: 'Joyful', 怒: 'Angry',
	},
	taiyi: {
		// 八门(值事 / 分布)与日宿
		休: 'Rest', 生: 'Life', 傷: 'Harm', 伤: 'Harm', 杜: 'Block', 景: 'Scenery', 死: 'Death', 驚: 'Fear', 惊: 'Fear', 開: 'Open', 开: 'Open',
		角: 'Jiao', 亢: 'Kang', 氐: 'Di', 房: 'Fang', 心: 'Xin', 尾: 'Wei', 箕: 'Ji', 斗: 'Dou', 牛: 'Niu', 女: 'Nü', 虛: 'Xu', 虚: 'Xu', 危: 'Wei', 室: 'Shi', 壁: 'Bi',
		奎: 'Kui', 婁: 'Lou', 娄: 'Lou', 胃: 'Wei', 昴: 'Mao', 畢: 'Bi', 毕: 'Bi', 觜: 'Zi', 參: 'Shen', 参: 'Shen', 井: 'Jing', 鬼: 'Gui', 柳: 'Liu', 星: 'Xing', 張: 'Zhang', 张: 'Zhang', 翼: 'Yi', 軫: 'Zhen', 轸: 'Zhen',
	},
	guazhan: { ...HEXAGRAMS, 牛: 'Ox', 马: 'Horse', 羊: 'Sheep', 鸡: 'Rooster', 犬: 'Dog', 猪: 'Pig', 初: '1st', 二: '2nd', 三: '3rd', 四: '4th', 五: '5th', 上: 'Top', 宅: 'House', 本: 'Original',
		合: 'Combination', 刑: 'Punishment', 冲: 'Clash', 克: 'Control', 生: 'Generation', 破: 'Break', 德: 'Virtue', 墓: 'Tomb', 空: 'Void', 病: 'Illness', 绝: 'Severance', 衰: 'Decline', 养: 'Nurture', 雨: 'Rain', 晴: 'Clear', 风: 'Wind', 雷: 'Thunder', 阴: 'Overcast', 动: 'moving' },
	cnyibu: { ...HEXAGRAMS, 合: 'Combination', 刑: 'Punishment', 冲: 'Clash', 破: 'Break', 衰: 'Decline', 病: 'Illness', 墓: 'Tomb', 绝: 'Severance', 养: 'Nurture', 上: 'Upper', 下: 'Lower', 天: 'Heaven', 人: 'Human', 地: 'Earth', 民: 'People', 风: 'Wind', 雷: 'Thunder', 山: 'Mountain', 泽: 'Lake', 首: 'Head', 表: 'Table', 会: 'Hui', 算: 'Count', 余: 'Remainder', 行: 'Moving', 籥: 'Yue' },
	shusuan: ANIMALS,
	mingother: { ...ANIMALS, 祿: 'Lu', 暗: 'An', 福: 'Fu', 耗: 'Hao', 蔭: 'Yin', 貴: 'Gui', 氣: 'Qi', 刑: 'Xing', 計: 'Ji Du', 印: 'Yin', 羅: 'Luo Hou', 權: 'Quan', 孛: 'Yue Bei', 囚: 'Qiu',
		齊: 'Qi', 吳: 'Wu', 燕: 'Yan', 宋: 'Song', 鄭: 'Zheng', 楚: 'Chu', 周: 'Zhou', 秦: 'Qin', 晉: 'Jin', 趙: 'Zhao', 魯: 'Lu', 衛: 'Wei' },
	sanshiunited: { 禄: 'Lu', 权: 'Quan', 科: 'Ke', 忌: 'Ji' },
	ziwei: { 禄: 'Lu', 权: 'Quan', 科: 'Ke', 忌: 'Ji' },
	calendar: { 分: 'min' },
};
// 只在这一页这样叫的多字名(金函玉镜的门、星逐宫连写:「乾休」「巽軒轅」)
const WORDS_BY_PAGE = {
	taiyi: { 門: 'Gates', 星: 'Stars', 太乙: 'Tai Yi', 攝提: 'She Ti', 軒轅: 'Xuan Yuan', 招搖: 'Zhao Yao', 天符: 'Tian Fu', 青龍: 'Qing Long', 咸池: 'Xian Chi', 太陰: 'Tai Yin', 天乙: 'Tian Yi' },
	cnyibu: { 無妄: 'Wu Wang', 大過: 'Da Guo', 二十八宿: '28 Mansions', 曜: 'stars' },
	mingother: { 曜: 'stars', 官星: 'Officer Star' },
};
// 用得上这套规则的页面(西洋占星页的单字星名另有整节点规则,不进这里)
export const GLYPH_PAGES = ['guolao', 'liureng', 'dunjia', 'taiyi', 'guazhan', 'sanshiunited', 'jieqichart', 'cnyibu', 'mingother', 'calendar', 'bazi', 'ziwei', 'zeri', 'cntradition', 'shusuan', 'fengshui'];

const CJK_RE = /[㐀-鿿]/;
// 两个单字能不能连写:只认同类术语的固定搭配(干支卦行互配、门配干宫、卦行配旺衰、星配星、四化)。
// 普通词(今年 / 上午 / 合金 / 人名)不许逐字硬拼 —— 拼出来是错的意思
const DOORS = '休生傷伤杜景死驚惊開开';
const BODIES = '日月金木水火土罗计炁孛天海冥升顶';
const HUA = '禄权科忌';
const inSet = (set, c)=>set.indexOf(c) >= 0;
const isBase = (c)=>has(STEMS, c) || has(BRANCHES, c) || has(TRIGRAMS, c) || has(ELEMENTS, c) || c === '中';
function pairable(a, b, page){
	if(isBase(a) && isBase(b)){ return true; }
	if((has(BRANCHES, a) && a !== '子') || has(TRIGRAMS, a) || has(ELEMENTS, a) || inSet('春夏秋冬', a)){
		if(inSet('旺相休囚死', b)){ return true; }
	}
	if(page === 'taiyi'){
		const seat = (c)=>has(STEMS, c) || has(TRIGRAMS, c) || c === '中';
		return (inSet(DOORS, a) && (inSet(DOORS, b) || seat(b))) || (seat(a) && inSet(DOORS, b));
	}
	if(page === 'guolao'){ return inSet(BODIES, a) && inSet(BODIES, b); }
	if(page === 'ziwei' || page === 'sanshiunited'){ return inSet(HUA, b) && (inSet(HUA, a) || inSet('命身', a)); }
	return false;
}
const SEP_RE = /(\s*[、，,；;：:（(）)〔〕／/·—–\-|+→]\s*|\s+)/;
const SEP_EN = { '、': ', ', '，': ', ', ',': ', ', '；': '; ', ';': '; ', '：': ': ', ':': ': ', '（': ' (', '(': ' (', '）': ')', ')': ')', '〔': ' (', '〕': ')', '／': ' / ', '/': ' / ', '·': ' · ' };
const DIGIT_SPLIT = /(\d+(?:\.\d+)?)/;
const has = (o, k)=>Object.prototype.hasOwnProperty.call(o, k);

function glyph(c, page){
	const own = page && has(BY_PAGE, page) ? BY_PAGE[page] : undefined;
	if(own && has(own, c)){ return own[c]; }
	return has(COMMON, c) ? COMMON[c] : undefined;
}

// word:两字以上先交给全站对照(不许落回逐段切词)
function token(t, page, word){
	if(!CJK_RE.test(t)){ return t; }
	const words = page && has(WORDS_BY_PAGE, page) ? WORDS_BY_PAGE[page] : undefined;
	if(t.length > 1 && words && has(words, t)){ return words[t]; }
	if(t.length === 1){ return glyph(t, page) || (words && has(words, t) ? words[t] : undefined); }
	const gong = t.match(/^(\d{1,2})[宫宮]$/);
	if(gong){ return `Palace ${gong[1]}`; }
	const w = word(t);
	if(w !== undefined && w !== null && !CJK_RE.test(w)){ return w; }
	if(/\d/.test(t)){
		const parts = t.split(DIGIT_SPLIT).filter((x)=>x !== '').map((x)=>(/^\d/.test(x) ? x : token(x, page, word)));
		return parts.some((x)=>x === undefined) ? undefined : parts.join(' ');
	}
	const chars = [...t];
	// 地支带生肖(「午马」)
	if(chars.length === 2 && has(BRANCHES, chars[0]) && has(ANIMALS, chars[1])){ return `${BRANCHES[chars[0]]} ${ANIMALS[chars[1]]}`; }
	// 纯干支连写不限长(寅辰丑丑);别的单字只拼到两个(乾休 = 乾宫休门),且要是同类术语的固定搭配
	if(chars.every((c)=>has(STEMS, c) || has(BRANCHES, c)) || (chars.length === 2 && pairable(chars[0], chars[1], page))){
		const out = chars.map((c)=>glyph(c, page));
		return out.some((x)=>x === undefined) ? undefined : out.join(' ');
	}
	// 「巽軒轅」「中攝提」= 宫 + 该宫的星
	if(chars.length === 3 && words && has(words, t.slice(1)) && (has(TRIGRAMS, chars[0]) || chars[0] === '中')){ return `${glyph(chars[0], page)} ${words[t.slice(1)]}`; }
	return undefined;
}

export function glyphTextEn(core, page, word){
	if(!core || core.length > 80){ return undefined; }
	// 择日页内嵌的太乙八门盘:「門：…；星：…」「9驚、2開…」写法与太乙页相同
	if(page === 'zeri' && (/^門：.+；星：/.test(core) || /^\d[休生傷伤杜景死驚惊開开](?:、\d[休生傷伤杜景死驚惊開开])+$/.test(core))){ return glyphTextEn(core, 'taiyi', word); }
	// 「門：…；星：…」里的「星」是标题,不是星宿
	if(page === 'taiyi' && /^門：.+；星：/.test(core)){
		const seg = core.split('；').map((x)=>x.split('：'));
		const body = seg.map((x)=>glyphTextEn(x[1], page, word));
		return body.some((x)=>x === undefined) ? undefined : seg.map((x, i)=>`${WORDS_BY_PAGE.taiyi[x[0]]}: ${body[i]}`).join('; ');
	}
	const parts = core.split(SEP_RE).filter((x)=>x !== '' && x !== undefined);
	let out = '';
	for(let i = 0; i < parts.length; i += 1){
		const p = parts[i];
		const sep = p.trim();
		if(SEP_RE.test(p) && sep.length <= 1 && !CJK_RE.test(p)){
			out += has(SEP_EN, sep) ? (sep === '/' && p === '/' ? '/' : SEP_EN[sep]) : p;
			continue;
		}
		const tr = token(p, page, word);
		if(tr === undefined){ return undefined; }
		out += tr;
	}
	out = out.replace(/ {2,}/g, ' ').trim();
	return CJK_RE.test(out) ? undefined : out;
}
