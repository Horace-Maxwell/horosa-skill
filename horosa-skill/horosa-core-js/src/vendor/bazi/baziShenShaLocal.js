function dedupe(items){ return Array.from(new Set((items || []).filter(Boolean))); }
export const BAZI_DAY_YEAR_STEMS = {
    "甲丑": ["天乙贵人"],
    "甲未": ["天乙贵人"],
    "甲子": ["太极贵人"],
    "甲午": ["太极贵人"],
    "甲巳": ["文昌贵人"],
    "乙子": ["天乙贵人", "太极贵人"],
    "乙申": ["天乙贵人"],
    "乙午": ["太极贵人", "文昌贵人"],
    "丙亥": ["天乙贵人"],
    "丙酉": ["天乙贵人", "太极贵人"],
    "丙卯": ["太极贵人"],
    "丙申": ["文昌贵人"],
    "丁亥": ["天乙贵人"],
    "丁卯": ["太极贵人"],
    "丁酉": ["天乙贵人", "太极贵人", "文昌贵人"],
    "戊丑": ["天乙贵人", "太极贵人"],
    "戊未": ["天乙贵人", "太极贵人"],
    "戊辰": ["太极贵人"],
    "戊戌": ["太极贵人"],
    "戊申": ["文昌贵人"],
    "己子": ["天乙贵人"],
    "己申": ["天乙贵人"],
    "己辰": ["太极贵人"],
    "己戌": ["太极贵人"],
    "己丑": ["太极贵人"],
    "己未": ["太极贵人"],
    "己酉": ["文昌贵人"],
    "庚丑": ["天乙贵人"],
    "庚未": ["天乙贵人"],
    "庚寅": ["太极贵人"],
    "庚亥": ["太极贵人", "文昌贵人"],
    "辛午": ["天乙贵人"],
    "辛寅": ["天乙贵人", "太极贵人"],
    "辛亥": ["太极贵人"],
    "辛子": ["文昌贵人"],
    "壬卯": ["天乙贵人"],
    "壬巳": ["天乙贵人", "太极贵人"],
    "壬申": ["太极贵人"],
    "壬寅": ["文昌贵人"],
    "癸卯": ["天乙贵人", "文昌贵人"],
    "癸巳": ["天乙贵人", "太极贵人"],
    "癸申": ["太极贵人"],
};
export const BAZI_DAY_STEMS = {
    "甲亥": ["学堂", "暗禄"],
    "甲寅": ["词馆", "禄神", "八专"],
    "甲子": ["沐浴"],
    "甲卯": ["羊刃"],
    "甲午": ["红艳"],
    "甲酉": ["流霞"],
    "乙午": ["学堂"],
    "乙卯": ["词馆", "禄神", "八专"],
    "乙巳": ["沐浴"],
    "乙戌": ["暗禄", "流霞"],
    "乙辰": ["羊刃"],
    "乙申": ["红艳"],
    "丙寅": ["学堂", "红艳"],
    "丙巳": ["词馆", "禄神"],
    "丙卯": ["沐浴"],
    "丙申": ["暗禄"],
    "丙午": ["羊刃"],
    "丙未": ["流霞"],
    "丁酉": ["学堂"],
    "丁午": ["词馆", "禄神"],
    "丁申": ["沐浴", "流霞"],
    "丁未": ["暗禄", "羊刃", "红艳", "八专"],
    "戊寅": ["学堂"],
    "戊巳": ["词馆", "禄神", "流霞"],
    "戊卯": ["沐浴"],
    "戊申": ["暗禄"],
    "戊午": ["羊刃"],
    "戊辰": ["红艳"],
    "己酉": ["学堂"],
    "己午": ["词馆", "禄神", "流霞"],
    "己申": ["沐浴"],
    "己未": ["暗禄", "羊刃", "八专"],
    "己辰": ["红艳"],
    "庚巳": ["学堂", "暗禄"],
    "庚申": ["词馆", "八专", "禄神"],
    "庚午": ["沐浴"],
    "庚酉": ["羊刃"],
    "庚戌": ["红艳"],
    "庚辰": ["流霞"],
    // 🔴 辛/壬/癸 三行曾整体缺失(表止于庚)→ 三成日元的命盘八类日干系神煞恒不出。
    // 口径与甲-庚同源:学堂=长生、词馆=临官(与禄神同宫)、暗禄=禄之六合支、沐浴=长生次位
    // (阴干逆行)、羊刃=阳干帝旺/阴干按既有阴刃口径(乙辰/丁未/己未 同族)、红艳/禄按
    // Java 权威表 gods.json、流霞按通行口诀(甲酉乙戌丙未丁申戊巳己午庚辰辛卯壬亥癸寅)。
    // 八专不入本表新行(由独立 BAZI_BAZHUAN 按日柱判,避免扩大旧双登)。
    "辛子": ["学堂"],
    "辛酉": ["词馆", "禄神", "红艳"],
    "辛辰": ["暗禄"],
    "辛亥": ["沐浴"],
    "辛戌": ["羊刃"],
    "辛卯": ["流霞"],
    "壬申": ["学堂"],
    "壬亥": ["词馆", "禄神", "流霞"],
    "壬寅": ["暗禄"],
    "壬酉": ["沐浴"],
    "壬子": ["羊刃", "红艳"],
    "癸卯": ["学堂"],
    "癸子": ["词馆", "禄神"],
    "癸丑": ["暗禄", "羊刃"],
    "癸寅": ["沐浴", "流霞"],
    "癸申": ["红艳"],
};
export const BAZI_YEAR_DAY_BRANCH = {
    "子寅": ["驿马"],
    "子辰": ["华盖"],
    "子酉": ["桃花"],
    "子巳": ["劫煞"],
    "子亥": ["亡神"],
    "子子": ["将星"],
    "丑亥": ["驿马"],
    "丑丑": ["华盖"],
    "丑午": ["桃花"],
    "丑寅": ["劫煞"],
    "丑申": ["亡神"],
    "丑酉": ["将星"],
    "寅申": ["驿马"],
    "寅戌": ["华盖"],
    "寅卯": ["桃花"],
    "寅亥": ["劫煞"],
    "寅巳": ["亡神"],
    "寅午": ["将星"],
    "卯巳": ["驿马"],
    "卯未": ["华盖"],
    "卯子": ["桃花"],
    "卯申": ["劫煞"],
    "卯寅": ["亡神"],
    "卯卯": ["将星"],
    "辰寅": ["驿马"],
    "辰辰": ["华盖"],
    "辰酉": ["桃花"],
    "辰巳": ["劫煞"],
    "辰亥": ["亡神"],
    "辰子": ["将星"],
    "巳亥": ["驿马"],
    "巳丑": ["华盖"],
    "巳午": ["桃花"],
    "巳寅": ["劫煞"],
    "巳申": ["亡神"],
    "巳酉": ["将星"],
    "午申": ["驿马"],
    "午戌": ["华盖"],
    "午卯": ["桃花"],
    "午亥": ["劫煞"],
    "午巳": ["亡神"],
    "午午": ["将星"],
    "未巳": ["驿马"],
    "未未": ["华盖"],
    "未子": ["桃花"],
    "未申": ["劫煞"],
    "未寅": ["亡神"],
    "未卯": ["将星"],
    "申寅": ["驿马"],
    "申辰": ["华盖"],
    "申酉": ["桃花"],
    "申巳": ["劫煞"],
    "申亥": ["亡神"],
    "申子": ["将星"],
    "酉亥": ["驿马"],
    "酉丑": ["华盖"],
    "酉午": ["桃花"],
    "酉寅": ["劫煞"],
    "酉申": ["亡神"],
    "酉酉": ["将星"],
    "戌申": ["驿马"],
    "戌戌": ["华盖"],
    "戌卯": ["桃花"],
    "戌亥": ["劫煞"],
    "戌巳": ["亡神"],
    "戌午": ["将星"],
    "亥巳": ["驿马"],
    "亥未": ["华盖"],
    "亥子": ["桃花"],
    "亥申": ["劫煞"],
    "亥寅": ["亡神"],
    "亥卯": ["将星"],
};
export const BAZI_DAY_BRANCH = {
    "子巳": ["破碎"],
    "丑丑": ["破碎"],
    "寅酉": ["破碎"],
    "卯巳": ["破碎"],
    "辰丑": ["破碎"],
    "巳酉": ["破碎"],
    "午巳": ["破碎"],
    "未丑": ["破碎"],
    "申酉": ["破碎"],
    "酉巳": ["破碎"],
    "戌丑": ["破碎"],
    "亥酉": ["破碎"],
};
export const BAZI_YEAR_BRANCH = {
    "子卯": ["红鸾"],
    "子寅": ["孤辰", "丧门"],
    "子戌": ["寡宿", "吊客"],
    "子亥": ["病符"],
    "子子": ["太岁"],
    "子巳": ["小耗"],
    "子午": ["大耗"],
    "丑寅": ["红鸾", "孤辰"],
    "丑戌": ["寡宿"],
    "丑子": ["病符"],
    "丑丑": ["太岁"],
    "丑卯": ["丧门"],
    "丑亥": ["吊客"],
    "丑午": ["小耗"],
    "丑未": ["大耗"],
    "寅丑": ["红鸾", "寡宿", "病符"],
    "寅巳": ["孤辰"],
    "寅寅": ["太岁"],
    "寅辰": ["丧门"],
    "寅子": ["吊客"],
    "寅未": ["小耗"],
    "寅申": ["大耗"],
    "卯子": ["红鸾"],
    "卯巳": ["孤辰", "丧门"],
    "卯丑": ["寡宿", "吊客"],
    "卯寅": ["病符"],
    "卯卯": ["太岁"],
    "卯申": ["小耗"],
    "卯酉": ["大耗"],
    "辰亥": ["红鸾"],
    "辰巳": ["孤辰"],
    "辰丑": ["寡宿"],
    "辰卯": ["病符"],
    "辰辰": ["太岁"],
    "辰午": ["丧门"],
    "辰寅": ["吊客"],
    "辰酉": ["小耗"],
    "辰戌": ["大耗"],
    "巳戌": ["红鸾", "小耗"],
    "巳申": ["孤辰"],
    "巳辰": ["寡宿", "病符"],
    "巳巳": ["太岁"],
    "巳未": ["丧门"],
    "巳卯": ["吊客"],
    "巳亥": ["大耗"],
    "午酉": ["红鸾"],
    "午申": ["孤辰", "丧门"],
    "午辰": ["寡宿", "吊客"],
    "午巳": ["病符"],
    "午午": ["太岁"],
    "午亥": ["小耗"],
    "午子": ["大耗"],
    "未申": ["红鸾", "孤辰"],
    "未辰": ["寡宿"],
    "未午": ["病符"],
    "未未": ["太岁"],
    "未酉": ["丧门"],
    "未巳": ["吊客"],
    "未子": ["小耗"],
    "未丑": ["大耗"],
    "申未": ["红鸾", "寡宿", "病符"],
    "申亥": ["孤辰"],
    "申申": ["太岁"],
    "申戌": ["丧门"],
    "申午": ["吊客"],
    "申丑": ["小耗"],
    "申寅": ["大耗"],
    "酉午": ["红鸾"],
    "酉亥": ["孤辰", "丧门"],
    "酉未": ["寡宿", "吊客"],
    "酉申": ["病符"],
    "酉酉": ["太岁"],
    "酉寅": ["小耗"],
    "酉卯": ["大耗"],
    "戌巳": ["红鸾"],
    "戌亥": ["孤辰"],
    "戌未": ["寡宿"],
    "戌酉": ["病符"],
    "戌戌": ["太岁"],
    "戌子": ["丧门"],
    "戌申": ["吊客"],
    "戌卯": ["小耗"],
    "戌辰": ["大耗"],
    "亥辰": ["红鸾", "小耗"],
    "亥寅": ["孤辰"],
    "亥戌": ["寡宿", "病符"],
    "亥亥": ["太岁"],
    "亥丑": ["丧门"],
    "亥酉": ["吊客"],
    "亥巳": ["大耗"],
};
export const BAZI_MONTH_STEMS = {
    "子壬": ["月德贵人"],
    "丑庚": ["月德贵人"],
    "寅丙": ["月德贵人"],
    "卯甲": ["月德贵人"],   // 亥卯未月德在甲(此前误抄成天德的「卯申」→ 卯月月德恒不出;Java gods.json 同为甲)
    "辰壬": ["月德贵人"],
    "巳庚": ["月德贵人"],
    "午丙": ["月德贵人"],
    "未甲": ["月德贵人"],
    "申壬": ["月德贵人"],
    "酉庚": ["月德贵人"],
    "戌丙": ["月德贵人"],
    "亥甲": ["月德贵人"],
};
// 天德贵人一列混有天干(寅丁 / 辰壬 / 巳辛 / 未甲 / 申癸 / 戌丙 / 亥乙 / 丑庚)与地支(卯申 / 午亥 / 酉寅 / 子巳):
// 消费方须拿柱的干、支各查一次(干键只登天德,不会误中别的月令神煞)。
export const BAZI_MONTH_BRANCH = {
    "子巳": ["天德贵人"],
    "子寅": ["天马", "地医"],
    "子申": ["天医"],
    "子亥": ["血支"],
    "子子": ["月厌"],
    "子午": ["月破"],
    "丑庚": ["天德贵人"],
    "丑辰": ["天马"],
    "丑酉": ["天医"],
    "丑卯": ["地医"],
    "丑子": ["血支"],
    "丑亥": ["月厌"],
    "丑未": ["月破"],
    "寅丁": ["天德贵人"],
    "寅午": ["天马"],
    "寅戌": ["天医", "月厌"],
    "寅辰": ["地医"],
    "寅丑": ["血支"],
    "寅申": ["月破"],
    "卯申": ["天德贵人", "天马"],
    "卯亥": ["天医"],
    "卯巳": ["地医"],
    "卯寅": ["血支"],
    "卯酉": ["月厌", "月破"],
    "辰壬": ["天德贵人"],
    "辰戌": ["天马", "月破"],
    "辰子": ["天医"],
    "辰午": ["地医"],
    "辰卯": ["血支"],
    "辰申": ["月厌"],
    "巳辛": ["天德贵人"],
    "巳子": ["天马"],
    "巳丑": ["天医"],
    "巳未": ["地医", "月厌"],
    "巳辰": ["血支"],
    "巳亥": ["月破"],
    "午亥": ["天德贵人"],
    "午寅": ["天马", "天医"],
    "午申": ["地医"],
    "午巳": ["血支"],
    "午午": ["月厌"],
    "午子": ["月破"],
    "未甲": ["天德贵人"],
    "未辰": ["天马"],
    "未卯": ["天医"],
    "未酉": ["地医"],
    "未午": ["血支"],
    "未巳": ["月厌"],
    "未丑": ["月破"],
    "申癸": ["天德贵人"],
    "申午": ["天马"],
    "申辰": ["天医", "月厌"],
    "申戌": ["地医"],
    "申未": ["血支"],
    "申寅": ["月破"],
    "酉寅": ["天德贵人"],
    "酉申": ["天马", "血支"],
    "酉巳": ["天医"],
    "酉亥": ["地医"],
    "酉卯": ["月厌", "月破"],
    "戌丙": ["天德贵人"],
    "戌戌": ["天马"],
    "戌午": ["天医"],
    "戌子": ["地医"],
    "戌酉": ["血支"],
    "戌寅": ["月厌"],
    "戌辰": ["月破"],
    "亥乙": ["天德贵人"],
    "亥子": ["天马"],
    "亥未": ["天医"],
    "亥丑": ["地医", "月厌"],
    "亥戌": ["血支"],
    "亥巳": ["月破"],
};

// —— Web 侧扩充条目（八字大全 §5.10 通行版）：国印/福星（干系）、天喜（年支系）、德秀（月令系）。
//    与上方生成表分离书写（不混入生成映射，便于对照校验）；运行时纯追加合并——既有键的
//    既有神煞一个不删不改，只补新名（三条消费链 calcPillarShenSha/calcFourPillarShenSha/
//    calcFlowShenSha 全走同表，自动生效）。童子煞/元辰/勾绞等原书表不全者仍不臆造。
function mergeShenSha(table, ext){
  Object.keys(ext).forEach((k) => {
    if(table[k]){ ext[k].forEach((n) => { if(table[k].indexOf(n) < 0){ table[k].push(n); } }); }
    else { table[k] = ext[k].slice(); }
  });
}
// 国印贵人（干→禄后顺数三位支）+ 福星贵人（干→支，通行两支/一支版）；按年干/日干起（进干系表）。
mergeShenSha(BAZI_DAY_YEAR_STEMS, {
  甲戌: ['国印贵人'], 乙亥: ['国印贵人', '福星贵人'], 丙丑: ['国印贵人'], 丁寅: ['国印贵人'],
  戊丑: ['国印贵人'], 己寅: ['国印贵人'], 庚辰: ['国印贵人'], 辛巳: ['国印贵人', '福星贵人'],
  壬未: ['国印贵人'], 癸申: ['国印贵人'],
  甲寅: ['福星贵人'], 甲子: ['福星贵人'], 丙寅: ['福星贵人'], 丙子: ['福星贵人'],
  乙丑: ['福星贵人'], 癸丑: ['福星贵人'], 癸亥: ['福星贵人'],
  戊申: ['福星贵人'], 己未: ['福星贵人'], 丁亥: ['福星贵人'], 庚午: ['福星贵人'], 壬辰: ['福星贵人'],
});
// 天喜（年支→红鸾对宫支；红鸾=卯起子年逆行，本表与上方红鸾条目严格对宫）。
mergeShenSha(BAZI_YEAR_BRANCH, {
  子酉: ['天喜'], 丑申: ['天喜'], 寅未: ['天喜'], 卯午: ['天喜'], 辰巳: ['天喜'], 巳辰: ['天喜'],
  午卯: ['天喜'], 未寅: ['天喜'], 申丑: ['天喜'], 酉子: ['天喜'], 戌亥: ['天喜'], 亥戌: ['天喜'],
});
// 德秀贵人（月支三合局→配干，德/秀并取一名；月令系恒查）。
mergeShenSha(BAZI_MONTH_STEMS, (function(){
  const m = {};
  const put = (months, gans) => { months.forEach((mz) => { gans.forEach((g) => { m[mz + g] = ['德秀贵人']; }); }); };
  put(['寅', '午', '戌'], ['丙', '丁', '戊', '癸']);
  put(['申', '子', '辰'], ['壬', '癸', '戊', '己', '丙', '辛', '甲']);
  put(['巳', '酉', '丑'], ['庚', '辛', '乙']);
  put(['亥', '卯', '未'], ['甲', '乙', '丁', '壬']);
  return m;
}()));

function fromMap(map, key){ return map && map[key] ? map[key] : []; }

// —— 神煞分组标签（G8 显示过滤用；通行粗分，仅控显示、不改任何计算/输出数组本体）——
// 维度可叠：ji 吉神 / xiong 凶煞（全覆盖）；yue 月令系 / ri 日柱系（叠加维度）。
// 未入表的新名恒显示（漏网安全，宁多勿漏）。
export const SHENSHA_GROUP_TAGS = {
	天乙贵人: ['ji'], 太极贵人: ['ji'], 文昌贵人: ['ji'], 国印贵人: ['ji'], 福星贵人: ['ji'],
	天德贵人: ['ji', 'yue'], 月德贵人: ['ji', 'yue'], 天德合: ['ji', 'yue'], 月德合: ['ji', 'yue'],
	德秀贵人: ['ji', 'yue'], 天医: ['ji', 'yue'], 地医: ['ji', 'yue'], 天马: ['ji', 'yue'],
	天喜: ['ji'], 红鸾: ['ji'], 金舆: ['ji'], 三奇: ['ji'],
	学堂: ['ji', 'ri'], 词馆: ['ji', 'ri'], 禄神: ['ji', 'ri'], 暗禄: ['ji', 'ri'],
	驿马: ['ji'], 将星: ['ji'], 华盖: ['ji'],
	羊刃: ['xiong', 'ri'], 红艳: ['xiong', 'ri'], 流霞: ['xiong', 'ri'], 沐浴: ['xiong', 'ri'], 八专: ['xiong', 'ri'],
	劫煞: ['xiong'], 灾煞: ['xiong'], 亡神: ['xiong'], 桃花: ['xiong'],
	孤辰: ['xiong'], 寡宿: ['xiong'], 病符: ['xiong'], 小耗: ['xiong'], 大耗: ['xiong'],
	太岁: ['xiong'], 丧门: ['xiong'], 吊客: ['xiong'], 破碎: ['xiong'],
	血支: ['xiong', 'yue'], 月厌: ['xiong', 'yue'], 月破: ['xiong', 'yue'],
	阴差阳错: ['xiong', 'ri'], 十恶大败: ['xiong', 'ri'], 九丑: ['xiong', 'ri'], 四废: ['xiong', 'ri'],
};

// 按分组开关过滤神煞名（groups={ji,xiong,yue,ri}，缺省/全开=原数组引用直返=零开销零回归）。
// 语义：名字的标签集与「开着的组」有交集即显示；关组只隐藏「其全部标签都被关」的名字。
// 🔴 两个维度独立判定,不能一把 some 了事(2026-07-31 运行时死开关审计实证)。
//   四个分组其实是**两个正交维度**:性质(吉神/凶煞) 与 来源(月令系/日柱系)。
//   旧实现对全部标签做 tags.some(开),等于把两个维度并成一个「或」,后果是两头都失效:
//   ① 全表 49 条里没有任何一条是「仅月令系」或「仅日柱系」——yue/ri 恒与 ji/xiong 并存,
//      于是只要吉神或凶煞还开着,关掉月令系/日柱系**在任何盘、任何数据下都移除不了任何东西**,
//      这两个开关结构性恒真(实测点了盘面零变化)。
//   ② 反过来,关掉「吉神」时那 8 条 ji+yue 会被 yue「救活」而不消失,与用户预期相反。
//   正解:维度内取或(该维度任一所属组开着即通过),维度间取与(两个维度都要通过);
//   某维度无标签则该维度不设限。默认全开时提前返回,与改动前逐字节相同(零回归)。
const SHENSHA_NATURE_GROUPS = ['ji', 'xiong'];
const SHENSHA_SOURCE_GROUPS = ['yue', 'ri'];

export function filterShenShaByGroups(names, groups){
	if(!Array.isArray(names) || !names.length || !groups){ return names; }
	const off = ['ji', 'xiong', 'yue', 'ri'].filter((k) => groups[k] === false);
	if(!off.length){ return names; }
	const dimOk = (tags, dim) => {
		const own = tags.filter((t) => dim.indexOf(t) >= 0);
		if(!own.length){ return true; }              // 该维度无标签 → 不设限
		return own.some((t) => groups[t] !== false); // 维度内:任一所属组开着即通过
	};
	return names.filter((n) => {
		const tags = SHENSHA_GROUP_TAGS[n];
		if(!tags){ return true; }                     // 未入表者恒显(既有口径,不在本次改动范围)
		return dimOk(tags, SHENSHA_NATURE_GROUPS) && dimOk(tags, SHENSHA_SOURCE_GROUPS);
	});
}

// —— 补充神煞（全表见 八字大全 §5，仅收录原书给全对照表者，不臆造残表）——
// 金舆（§5.1 禄前二位，按日干/年干 → 支）：丙戊同未、丁己同申
const BAZI_JINYU = { 甲: '辰', 乙: '巳', 丙: '未', 戊: '未', 丁: '申', 己: '申', 庚: '戌', 辛: '亥', 壬: '丑', 癸: '寅' };
// 灾煞（§5.2 年/日支三合局 → 胎/旺前位）：申子辰→午、寅午戌→子、巳酉丑→卯、亥卯未→酉
const BAZI_ZAISHA = { 申: '午', 子: '午', 辰: '午', 寅: '子', 午: '子', 戌: '子', 巳: '卯', 酉: '卯', 丑: '卯', 亥: '酉', 卯: '酉', 未: '酉' };
// 三奇贵人（§5.6，年月日 或 日月时 三天干成一组，集合判定）
const BAZI_SANQI = [['甲', '戊', '庚'], ['乙', '丙', '丁'], ['辛', '壬', '癸']];   // 人中三奇按天干连珠「辛壬癸」(《三命通会》〈论三奇〉)
// 阴差阳错日（§5.8，特定日柱）
const BAZI_YINCHA = new Set(['丙子', '丁丑', '戊寅', '辛卯', '壬辰', '癸巳', '丙午', '丁未', '戊申', '辛酉', '壬戌', '癸亥']);
// 十恶大败日（§5.9，禄入空亡，特定日柱）
const BAZI_SHIE = new Set(['甲辰', '乙巳', '丙申', '丁亥', '戊戌', '己丑', '庚辰', '辛巳', '壬申', '癸亥']);
// 天医两家起法(只取其一,由「天医口径」tianyiSchool 定;缺省协纪):
//   协纪 xieji(缺省)= 月令表 BAZI_MONTH_BRANCH 那对:天医正月起戌顺行(月支 +8)、地医为其对冲(月支 +2)
//     ——《协纪辨方书》《六壬指南》;
//   子平 ziping = 月支退一位(正月见丑),只有天医、无地医(下表)。
// 曾两套并存:同一张盘两个地支都挂「天医」。
const BAZI_TIANYI_MED = { 寅: '丑', 卯: '寅', 辰: '卯', 巳: '辰', 午: '巳', 未: '午', 申: '未', 酉: '申', 戌: '酉', 亥: '戌', 子: '亥', 丑: '子' };
export const TIANYI_SCHOOLS = ['xieji', 'ziping'];
export function normalizeTianyiSchool(v){ return v === 'ziping' ? 'ziping' : 'xieji'; }
const XIEJI_ONLY = new Set(['天医', '地医']);
// 月令表命中:子平口径下去掉协纪那对(天医 / 地医),子平天医另由 BAZI_TIANYI_MED 给
function monthHits(key, school){
  const hits = fromMap(BAZI_MONTH_BRANCH, key);
  return school === 'ziping' ? hits.filter((n)=>!XIEJI_ONLY.has(n)) : hits;
}
// 月德合（§5.3 衍生，月支三合局 → 合月德之干）：寅午戌→辛、申子辰→丁、亥卯未→己、巳酉丑→乙
const BAZI_YUEDEHE = { 寅: '辛', 午: '辛', 戌: '辛', 申: '丁', 子: '丁', 辰: '丁', 亥: '己', 卯: '己', 未: '己', 巳: '乙', 酉: '乙', 丑: '乙' };
// 天德合（§5.3 衍生，合天德之干/支，按月支）
const BAZI_TIANDEHE = { 寅: '壬', 卯: '巳', 辰: '丁', 巳: '丙', 午: '寅', 未: '己', 申: '戊', 酉: '亥', 戌: '辛', 亥: '庚', 子: '申', 丑: '乙' };
// 八专日（§5.10，干支同气特定日柱）
const BAZI_BAZHUAN = new Set(['甲寅', '乙卯', '己未', '丁未', '庚申', '辛酉', '戊戌', '癸丑']);
// 九丑日（§5.10，特定日柱）:十日 ——《五行精纪》卷廿七歌「壬戊兩雙居子午，乙辛卯酉亦重逢，更將己上兔雞數」;
// 《钦定协纪辨方书》奏議「乙卯。己卯。辛卯。乙酉。己酉。辛酉。戊午。戊子。壬午。壬子十日」同。无癸卯 / 癸酉
const BAZI_JIUCHOU = new Set(['戊子', '戊午', '壬子', '壬午', '乙卯', '乙酉', '辛卯', '辛酉', '己卯', '己酉']);
// 四废日（§5.10，按季节衰绝之干支日）：春庚申辛酉、夏壬子癸亥、秋甲寅乙卯、冬丙午丁巳
const BAZI_SIFEI = { 春: new Set(['庚申', '辛酉']), 夏: new Set(['壬子', '癸亥']), 秋: new Set(['甲寅', '乙卯']), 冬: new Set(['丙午', '丁巳']) };
const SEASON_OF_MONTH = { 寅: '春', 卯: '春', 辰: '春', 巳: '夏', 午: '夏', 未: '夏', 申: '秋', 酉: '秋', 戌: '秋', 亥: '冬', 子: '冬', 丑: '冬' };

// 神煞主位（godKeyPos：'年' / '日' / '年日'）→ 允许的「主位基组」集合。
// 对齐 Java GodsHelper.findGods(fourCols, zhu)：rule.keyZhu 非空者（月令系：天德/月德/月破/天医/天马/
// 月厌/血支/地医 等）恒以月支为基、与主位无关恒查；rule.keyZhu 空者（主位系：天乙/桃花/华盖/驿马/红鸾…）
// 才按主位用「年柱」或「日柱」当查神煞的基（'年日' = 年基∪日基）。月柱基组（月令系）任何档恒含。
function allowedBases(godKeyPos){
  if(godKeyPos === '日'){ return { Y: false, D: true }; }
  if(godKeyPos === '年日'){ return { Y: true, D: true }; }
  return { Y: true, D: false }; // 默认 '年'：年主位基组 + 月令（恒）；不含日主位基组。
}

export function calcPillarShenSha(base, target, godKeyPos, opts){
  const tySchool = normalizeTianyiSchool(opts && opts.tianyiSchool);
  const yearGan = base && base.yearGan ? base.yearGan : '';
  const yearZhi = base && base.yearZhi ? base.yearZhi : '';
  const monthZhi = base && base.monthZhi ? base.monthZhi : '';
  const dayGan = base && base.dayGan ? base.dayGan : '';
  const dayZhi = base && base.dayZhi ? base.dayZhi : '';
  const gan = target && target.gan ? target.gan : '';
  const zhi = target && target.zhi ? target.zhi : '';
  const allow = allowedBases(godKeyPos);
  // 年主位基组（以年柱干/支为基）
  const yearBase = [
    ...fromMap(BAZI_DAY_YEAR_STEMS, yearGan + zhi),
    ...fromMap(BAZI_YEAR_DAY_BRANCH, yearZhi + zhi),
    ...fromMap(BAZI_YEAR_BRANCH, yearZhi + zhi),
    (zhi && BAZI_JINYU[yearGan] === zhi) ? '金舆' : null,
    (zhi && BAZI_ZAISHA[yearZhi] === zhi) ? '灾煞' : null,
  ];
  // 日主位基组（以日柱干/支为基）
  const dayBase = [
    ...fromMap(BAZI_DAY_YEAR_STEMS, dayGan + zhi),
    ...fromMap(BAZI_DAY_STEMS, dayGan + zhi),
    ...fromMap(BAZI_YEAR_DAY_BRANCH, dayZhi + zhi),
    ...fromMap(BAZI_DAY_BRANCH, dayZhi + zhi),
    (zhi && BAZI_JINYU[dayGan] === zhi) ? '金舆' : null,
    (zhi && BAZI_ZAISHA[dayZhi] === zhi) ? '灾煞' : null,
  ];
  // 月令基组（以月支为基，恒含）
  const monthBase = [
    ...monthHits(monthZhi + zhi, tySchool),
    ...monthHits(monthZhi + gan, tySchool),   // 天德落天干的八个月
    ...fromMap(BAZI_MONTH_STEMS, monthZhi + gan),
    (tySchool === 'ziping' && zhi && BAZI_TIANYI_MED[monthZhi] === zhi) ? '天医' : null,
  ];
  return dedupe([
    ...(allow.Y ? yearBase : []),
    ...(allow.D ? dayBase : []),
    ...monthBase,
  ]);
}

// 各组顺逆的说法(同篇):乙丙丁引《广录》「乙时丙日丁年是秀氣上達，反為貴。似又不论顺逆」;甲戊庚「以顺者為貴，逆者福慢亂者不壽」;
// 辛壬癸原书谓「人間三奇其說无據。但辛。壬癸天干連珠，謂之三台」
const SANQI_ORDER_NOTE = {
  乙丙丁: '《广录》：乙丙丁似不论顺逆（乙时丙日丁年反为贵）',
  甲戊庚: '甲戊庚以顺为贵，逆者福慢，乱者不寿',
  辛壬癸: '人间三奇，原书谓其说无据；辛壬癸连珠谓之三台',
};
// 三奇的排布:《三命通会》卷三〈论三奇〉「三奇要顺布，不欲倒亂，如乙。丙。丁。甲戊庚天干年月日时顺布為吉」。
// 神煞名照旧只记「三奇」(分组与筛选按名),顺逆另由这里给出:按柱序(年月日 / 日月时)与该组正序比,顺布 / 逆布 / 乱布。
export function sanqiArrangement(four){
  const g = (k)=>(four && four[k] && four[k].stem ? four[k].stem.cell || '' : '');
  const out = [];
  [[['year', 'month', 'day'], '年月日'], [['month', 'day', 'time'], '月日时']].forEach(([keys, label])=>{
    const stems = keys.map(g);
    if(stems.some((s)=>!s) || new Set(stems).size !== 3){ return; }
    const set = BAZI_SANQI.find((t)=>t.every((x)=>stems.indexOf(x) >= 0));
    if(!set){ return; }
    const order = stems.join('') === set.join('') ? '顺布' : (stems.join('') === set.slice().reverse().join('') ? '逆布' : '乱布');
    out.push({ pillars: label, stems: stems.join(''), set: set.join(''), order, note: SANQI_ORDER_NOTE[set.join('')] || '' });
  });
  return out;
}

const cellOfStem = (item)=>item && item.stem ? item.stem.cell || '' : '';
const cellOfBranch = (item)=>item && item.branch ? item.branch.cell || '' : '';
// 神煞只由四柱八个字与两项口径决定:同样的八个字只查一次(逐时辰扫描、三元各柱都要反复问);给出去的是副本,谁改都不影响下一次
const FOUR_SHENSHA = new Map();
export function calcFourPillarShenSha(four, godKeyPos, opts){
  const key = [...['year', 'month', 'day', 'time'].map((k)=>cellOfStem(four && four[k]) + '/' + cellOfBranch(four && four[k])), godKeyPos, opts && opts.tianyiSchool].join('|');
  let hit = FOUR_SHENSHA.get(key);
  if(!hit){
    if(FOUR_SHENSHA.size >= 512){ FOUR_SHENSHA.clear(); }
    hit = fourPillarShenShaOf(four, godKeyPos, opts);
    FOUR_SHENSHA.set(key, hit);
  }
  return Object.keys(hit).reduce((out, k)=>{ out[k] = Array.isArray(hit[k]) ? hit[k].slice() : hit[k]; return out; }, {});
}

function fourPillarShenShaOf(four, godKeyPos, opts){
  const tySchool = normalizeTianyiSchool(opts && opts.tianyiSchool);
  const getGan = cellOfStem;
  const getZhi = cellOfBranch;
  const Yg = getGan(four && four.year), Yz = getZhi(four && four.year);
  const Mg = getGan(four && four.month), Mz = getZhi(four && four.month);
  const Dg = getGan(four && four.day), Dz = getZhi(four && four.day);
  const Tg = getGan(four && four.time), Tz = getZhi(four && four.time);
  const fm = fromMap;
  const allow = allowedBases(godKeyPos);
  // 主位敏感的补充神煞（金舆/灾煞）按基柱拆：年基只看 Yg/Yz、日基只看 Dg/Dz；
  // 月令系补充神煞（天医/月德合/天德合，以月支 Mz 为基）恒含。
  const augJinyuYear = (zhi)=>(zhi && BAZI_JINYU[Yg] === zhi) ? '金舆' : null;
  const augZaishaYear = (zhi)=>(zhi && BAZI_ZAISHA[Yz] === zhi) ? '灾煞' : null;
  const augJinyuDay = (zhi)=>(zhi && BAZI_JINYU[Dg] === zhi) ? '金舆' : null;
  const augZaishaDay = (zhi)=>(zhi && BAZI_ZAISHA[Dz] === zhi) ? '灾煞' : null;
  const augTianyi = (zhi)=>(tySchool === 'ziping' && zhi && BAZI_TIANYI_MED[Mz] === zhi) ? '天医' : null;
  const augYuedehe = (gan)=>(gan && BAZI_YUEDEHE[Mz] === gan) ? '月德合' : null;
  const augTiandehe = (gan, zhi)=>(BAZI_TIANDEHE[Mz] && (BAZI_TIANDEHE[Mz] === gan || BAZI_TIANDEHE[Mz] === zhi)) ? '天德合' : null;

  // 逐柱查法（年/月/日/时 各自的干支组合，非统一查法）。
  // 每个 token 形如 [base, ...values]，base∈{'Y'年主位 / 'D'日主位 / 'M'月令}。token 顺序严格保留旧版，
  // 按 godKeyPos 过滤掉不允许的 base 后 flatten+dedupe：
  //   · godKeyPos='年日' → Y/D/M 全保留 → 与旧版逐字一致（旧默认即恒并年+日，是本地 bug）。
  //   · godKeyPos='年'（新默认）→ 仅 Y+M（剔除 D 段），与 Java GodsHelper(zhu='年') 一致。
  //   · godKeyPos='日' → 仅 D+M。
  // 旧版 aug(基,zhi) 整块（[金舆,灾煞,天医,月德合,天德合]）在每柱末尾，这里将其拆回各自 base 并保持「在该柱末」
  // 的相对位置（金舆/灾煞按年/日基拆，天医/月德合/天德合归月令），故 '年日' 档 token 序与旧版完全一致。
  // base 'A' = 日干恒查(BAZI_DAY_STEMS:羊刃 / 禄神 / 学堂 / 词馆 / 红艳 / 暗禄 / 八专):这一集在 Java
  //   GodsHelper 里恒按日干查(keyZhu=日 集),不随「神煞主位」档;此前挂在 'D' 下 → 缺省「按年柱查」的盘四柱永不出羊刃 / 禄神,
  //   与 Java 同名档不同构。'A' 不在 allowedBases 里 ⇒ allow['A'] === undefined ⇒ 恒保留。
  const flat = (tokens)=>dedupe(tokens.filter((t)=>allow[t[0]] !== false).reduce((arr, t)=>arr.concat(t.slice(1)), []));
  const acc = {
    year: flat([
      ['Y', ...fm(BAZI_DAY_YEAR_STEMS, Yg + Yz)],
      // 年柱此前漏「日干+年支」查 DAY_YEAR_STEMS(日干之天乙/太极/文昌/国印/福星不上年柱),与月/日柱不对称;补齐。
      ['D', ...fm(BAZI_DAY_YEAR_STEMS, Dg + Yz)],
      ['A', ...fm(BAZI_DAY_STEMS, Dg + Yz)],
      ['D', ...fm(BAZI_YEAR_DAY_BRANCH, Dz + Yz)],
      ['D', ...fm(BAZI_DAY_BRANCH, Dz + Yz)],   // 此前误写 Dz + Yg(拿年干查支表,恒不中)
      ['M', ...fm(BAZI_MONTH_STEMS, Mz + Yg)],
      ['M', ...monthHits(Mz + Yz, tySchool)], ['M', ...monthHits(Mz + Yg, tySchool)],
      ['Y', augJinyuYear(Yz)], ['D', augJinyuDay(Yz)],
      ['Y', augZaishaYear(Yz)], ['D', augZaishaDay(Yz)],
      ['M', augTianyi(Yz)], ['M', augYuedehe(Yg)], ['M', augTiandehe(Yg, Yz)],
    ]),
    month: flat([
      ['Y', ...fm(BAZI_DAY_YEAR_STEMS, Yg + Mz)],
      ['D', ...fm(BAZI_DAY_YEAR_STEMS, Dg + Mz)], ['A', ...fm(BAZI_DAY_STEMS, Dg + Mz)],
      ['Y', ...fm(BAZI_YEAR_DAY_BRANCH, Yz + Mz)], ['Y', ...fm(BAZI_YEAR_BRANCH, Yz + Mz)],
      ['D', ...fm(BAZI_YEAR_DAY_BRANCH, Dz + Mz)], ['D', ...fm(BAZI_DAY_BRANCH, Dz + Mz)],
      ['M', ...fm(BAZI_MONTH_STEMS, Mz + Mg)], ['M', ...monthHits(Mz + Mg, tySchool)],
      ['Y', augJinyuYear(Mz)], ['D', augJinyuDay(Mz)],
      ['Y', augZaishaYear(Mz)], ['D', augZaishaDay(Mz)],
      ['M', augTianyi(Mz)], ['M', augYuedehe(Mg)], ['M', augTiandehe(Mg, Mz)],
    ]),
    day: flat([
      ['Y', ...fm(BAZI_DAY_YEAR_STEMS, Yg + Dz)], ['Y', ...fm(BAZI_YEAR_BRANCH, Yg + Dz)],
      ['D', ...fm(BAZI_DAY_YEAR_STEMS, Dg + Dz)], ['A', ...fm(BAZI_DAY_STEMS, Dg + Dz)],
      ['Y', ...fm(BAZI_YEAR_DAY_BRANCH, Yz + Dz)], ['Y', ...fm(BAZI_YEAR_BRANCH, Yz + Dz)],
      ['M', ...fm(BAZI_MONTH_STEMS, Mz + Dg)], ['M', ...monthHits(Mz + Dz, tySchool)], ['M', ...monthHits(Mz + Dg, tySchool)],
      ['Y', augJinyuYear(Dz)], ['D', augJinyuDay(Dz)],
      ['Y', augZaishaYear(Dz)], ['D', augZaishaDay(Dz)],
      ['M', augTianyi(Dz)], ['M', augYuedehe(Dg)], ['M', augTiandehe(Dg, Dz)],
    ]),
    time: flat([
      ['Y', ...fm(BAZI_DAY_YEAR_STEMS, Yg + Tz)], ['D', ...fm(BAZI_DAY_YEAR_STEMS, Dg + Tz)],
      // 时柱此前漏「日干+时支」查 DAY_STEMS(禄神/羊刃/学堂/词馆/暗禄/沐浴/红艳/流霞在时柱永不出,「日禄归时」查不到);补齐。
      ['A', ...fm(BAZI_DAY_STEMS, Dg + Tz)],
      ['D', ...fm(BAZI_DAY_BRANCH, Dz + Tz)],
      ['Y', ...fm(BAZI_YEAR_DAY_BRANCH, Yz + Tz)], ['Y', ...fm(BAZI_YEAR_BRANCH, Yz + Tz)],
      ['D', ...fm(BAZI_YEAR_DAY_BRANCH, Dz + Tz)], ['D', ...fm(BAZI_DAY_BRANCH, Dz + Tz)],
      ['M', ...monthHits(Mz + Tz, tySchool)], ['M', ...monthHits(Mz + Tg, tySchool)], ['M', ...fm(BAZI_MONTH_STEMS, Mz + Tg)],
      ['Y', augJinyuYear(Tz)], ['D', augJinyuDay(Tz)],
      ['Y', augZaishaYear(Tz)], ['D', augZaishaDay(Tz)],
      ['M', augTianyi(Tz)], ['M', augYuedehe(Tg)], ['M', augTiandehe(Tg, Tz)],
    ]),
  };

  // —— 整盘级神煞（新增项，§5.6/§5.8/§5.9）——
  const gm = Mg;
  const gt = Tg;
  const trios = [
    [[Yg, gm, Dg], ['year','month','day']],
    [[Dg, gm, gt], ['day','month','time']],
  ];
  trios.forEach(([stems, keys])=>{
    const set = new Set(stems.filter(Boolean));
    if(set.size === 3 && BAZI_SANQI.some((t)=>t.every((g)=>set.has(g)))){
      keys.forEach((k)=>{ if(acc[k]){ acc[k] = dedupe([...acc[k], '三奇']); } });
    }
  });
  // 日柱专断（§5.8 / §5.9 / §5.10）
  const dayGz = (Dg || '') + (Dz || '');
  if(BAZI_YINCHA.has(dayGz) && acc.day){ acc.day = dedupe([...acc.day, '阴差阳错']); }
  if(BAZI_SHIE.has(dayGz) && acc.day){ acc.day = dedupe([...acc.day, '十恶大败']); }
  if(BAZI_BAZHUAN.has(dayGz) && acc.day){ acc.day = dedupe([...acc.day, '八专']); }
  if(BAZI_JIUCHOU.has(dayGz) && acc.day){ acc.day = dedupe([...acc.day, '九丑']); }
  const season = SEASON_OF_MONTH[Mz];
  if(season && BAZI_SIFEI[season] && BAZI_SIFEI[season].has(dayGz) && acc.day){ acc.day = dedupe([...acc.day, '四废']); }

  return acc;
}

// 流运（大运/流年/流月/流日）某柱神煞：以本命年/月/日干支为基，查流运柱干支。
export function calcFlowShenSha(four, gan, zhi, opts){
  const tySchool = normalizeTianyiSchool(opts && opts.tianyiSchool);
  if(!four || !zhi){ return []; }
  const getGan = (item)=>item && item.stem ? item.stem.cell || '' : '';
  const getZhi = (item)=>item && item.branch ? item.branch.cell || '' : '';
  const Yg = getGan(four.year), Yz = getZhi(four.year);
  const Mz = getZhi(four.month);
  const Dg = getGan(four.day), Dz = getZhi(four.day);
  const fm = fromMap;
  const aug = [];
  if(zhi && (BAZI_JINYU[Yg] === zhi || BAZI_JINYU[Dg] === zhi)){ aug.push('金舆'); }
  if(zhi && (BAZI_ZAISHA[Yz] === zhi || BAZI_ZAISHA[Dz] === zhi)){ aug.push('灾煞'); }
  if(tySchool === 'ziping' && zhi && BAZI_TIANYI_MED[Mz] === zhi){ aug.push('天医'); }
  if(gan && BAZI_YUEDEHE[Mz] === gan){ aug.push('月德合'); }
  if(BAZI_TIANDEHE[Mz] && (BAZI_TIANDEHE[Mz] === gan || BAZI_TIANDEHE[Mz] === zhi)){ aug.push('天德合'); }
  return dedupe([
    ...fm(BAZI_DAY_YEAR_STEMS, Yg + zhi),
    ...fm(BAZI_DAY_YEAR_STEMS, Dg + zhi),
    // 流运此前不查日干系 DAY_STEMS(流年逢刃逢禄不标);帮助文「恒并用年柱与日柱两基准」,补齐。
    ...fm(BAZI_DAY_STEMS, Dg + zhi),
    ...fm(BAZI_DAY_BRANCH, Dz + zhi),
    ...fm(BAZI_YEAR_DAY_BRANCH, Yz + zhi),
    ...fm(BAZI_YEAR_BRANCH, Yz + zhi),
    ...fm(BAZI_YEAR_DAY_BRANCH, Dz + zhi),
    ...fm(BAZI_DAY_BRANCH, Dz + zhi),
    ...monthHits(Mz + zhi, tySchool),
    ...monthHits(Mz + (gan || ''), tySchool),
    ...fm(BAZI_MONTH_STEMS, Mz + (gan || '')),
    ...aug,
  ]);
}
