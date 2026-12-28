// 风水 · 理气（上游风水页「理气工作台」18 派）。计算与正文都是上游自己的同一份：computeLiqi / buildSnapshot，
// 与星阙 AI 工具 cast_fengshui 逐字相同；户型图画布、纳气盘 / 八卦阳宅两套图上法不在内（要在图上点位置）。
//
// 本文件只做两件事：
//   1. 把「坐向 / 度数 / 元运或建成年 / 流年 / 命主」这几样日常说法，换成各派左栏各自的键（xkDeep.deg、ml.zhaiZuoGua、lp.deg …）；
//   2. 该派非有不可而没给的，报出来让调用方去问（missing），不拿页面初值顶上——页面初值是「子山午向 · 9 运 · 水口戌」，
//      照算会得到一份看着完整、说的却是别人家的盘。
// 方位词 → 山、度数 → 山、年 → 运都取自引擎自己的表（SHAN_24 / POS_NAME / shanAtDeg / YUN_YEARS），这里不另抄。
import { computeLiqi } from '../vendor/fengshui/liqiWorkspace/compute.js';
import { buildSnapshot, SCHOOL_CN } from '../vendor/fengshui/liqiWorkspace/snapshot.js';
import {
  liqiDefaultState, oppositeShan, GUA8, GANZHI60, SK_OPTS, XIANGFA_OPTS, SAND_WATER, COME_GO, ZHAI_TYPE_OPTS, QK_POS9, FROM_OPTS,
  XK_SCHOOL_OPTS, JIANB_OPTS, WUHUANG_OPTS, TIVAR_OPTS, BOSHA_OPTS, YINYANG_OPTS,
} from '../vendor/fengshui/liqiWorkspace/options.js';
import { implOf } from '../vendor/fengshui/liqi/registry.js';
import { FENGSHUI_SCHOOLS, LIQI_SCHOOL_KEYS, mergeLiqiState } from '../vendor/fengshui/castFengshui.js';
import {
  SHAN_24, SHAN_ORDER, SHAN_CENTER_DEG, POS_NAME, GONG_GUA, YUN_YEARS, XUANKONG_SCHOOLS,
  XINGSHI_9STAR, XUE_4TYPE, DINGXUE_9, ZHENGXUE_10, DAOZHANG_12, SHA_NAMES, SHUICHENG_5,
} from '../vendor/fengshui/fengshuiData.js';
import {
  DIXING_5, SHUILONG_4JI, SHUI_8JI_ZI, SHUI_8XIONG_ZI, SHUILONG_XUE_6, SHUILONG_3GE, XIDAO_LOUDAO, XIU_CHI_LONG, ZHAOSHEN,
  SHUILONG_JIGE, SHUILONG_XIONGGE,
} from '../vendor/fengshui/fengshuiShuilongData.js';
import { XINGSHA_20, QISHA_TRIGGER, LINGXING_SHA } from '../vendor/fengshui/fengshuiHuashaData.js';
import { HUASHA_XUANXING } from '../vendor/fengshui/fengshuiZeriDeepData.js';
import { LUOPAN_TYPES } from '../vendor/fengshui/fengshuiLuopanData.js';
import { XIONGGE_10, NEI_JU_5, NEIJU_XINGXING_10, NEIJU_LIQI_2 } from '../vendor/fengshui/fengshuiZhaiduanData.js';
import { YONGSHI_ALL } from '../vendor/fengshui/zeriDeep.js';
import { shanAtDeg, jianXiangByDeg } from '../vendor/fengshui/liqiCore.js';
import { liChunYearOfDate } from '../vendor/fengshui/zeri.js';

const isPlain = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
const given = (v) => v !== undefined && v !== null && v !== '';
const values = (opts) => opts.map((o) => o.value);

// 流派叫法：上游中文名（SCHOOL_CN）+ 去掉后缀的常用简称。
const SCHOOL_ALIASES = {
  xuankong: ['玄空', '飞星', '玄空飞星', 'flying star', 'flying stars', 'xuan kong'],
  bazhai: ['八宅', '大游年', 'eight mansions', 'ba zhai'],
  sanhe: ['三合', '水法', 'san he'],
  zibai: ['紫白', '紫白九星', 'annual flying stars'],
  dagua: ['大卦', '玄空大卦', 'xuan kong da gua'],
  liufa: ['六法'],
  mingli: ['命理', '以命配宅'],
  luopan: ['罗经', '罗盘', 'luopan', 'compass'],
  xingshi: ['形势', '峦头', '形峦', 'form school'],
  zeri: ['择日', '年神', '动土'],
  shuilong: ['水龙', '平洋'],
  huasha: ['化煞'],
  zhaiduan: ['阳宅', '阳宅判断'],
};

function schoolKey(raw) {
  const text = `${raw ?? ''}`.trim();
  const lower = text.toLowerCase();
  if (FENGSHUI_SCHOOLS.includes(lower)) return lower;
  return FENGSHUI_SCHOOLS.find((key) => SCHOOL_CN[key] === text || (SCHOOL_ALIASES[key] || []).includes(lower)) || null;
}

// 八方 → 该方正中那一山（天元龙）：北 → 子、东北 → 艮 …；由 POS_NAME「坎(北)」与 SHAN_24 的元龙列推出。
const DIRECTION_SHAN = Object.fromEntries(Object.entries(POS_NAME).map(([gong, label]) => {
  const direction = /\((.+)\)/.exec(label)[1];
  return [direction, SHAN_ORDER.find((shan) => SHAN_24[shan][0] === Number(gong) && SHAN_24[shan][1] === '天')];
}));
const ENGLISH_DIRECTIONS = {
  north: '北', northeast: '东北', east: '东', southeast: '东南', south: '南', southwest: '西南', west: '西', northwest: '西北',
  n: '北', ne: '东北', e: '东', se: '东南', s: '南', sw: '西南', w: '西', nw: '西北',
};

class InputIssue extends Error {
  constructor(field, value, message, allowed) {
    super(message);
    this.issue = { field, value: value ?? null, message, ...(allowed ? { allowed } : {}) };
  }
}

function degreeOf(raw, field) {
  const text = `${raw}`.trim().replace(/[°度]$/, '').trim();
  const n = Number(text);
  if (text === '' || !Number.isFinite(n) || n < 0 || n > 360) {
    throw new InputIssue(field, raw, `${field} 要 0–360 之间的罗盘度数（正北 0、正东 90、正南 180、正西 270）`);
  }
  return n % 360;
}

// 一个方位说法 → { shan, precision: 'shan' | 'direction' | 'degree', deg? }
function readPosition(raw, field) {
  const text = `${raw}`.trim();
  if (/^\d+(\.\d+)?\s*[°度]?$/.test(text)) {
    const deg = degreeOf(text, field);
    return { shan: shanAtDeg(deg), precision: 'degree', deg };
  }
  const bare = text.toLowerCase().replace(/[\s坐向朝面方位山正]/g, '').replace(/-/g, '').replace(/^facing|^sitting/, '');
  if (SHAN_ORDER.includes(bare)) return { shan: bare, precision: 'shan' };
  const direction = DIRECTION_SHAN[bare] ? bare : ENGLISH_DIRECTIONS[bare];
  if (direction) return { shan: DIRECTION_SHAN[direction], precision: 'direction' };
  throw new InputIssue(field, raw, `${field} 读不出方位：请给二十四山之一（如 午 / 子 / 乾）、八方（南 / 东南 …）或罗盘度数`, SHAN_ORDER);
}

// 坐向：facing / sitting / degree 任给其一即可；都给了就要互相对得上。「坐北朝南」「坐子向午」写在任一项里都行。
function readOrientation(input) {
  let { facing, sitting } = input;
  for (const text of [facing, sitting]) {
    const pair = typeof text === 'string' && /坐\s*(\S{1,3}?)\s*[向朝]\s*(\S{1,3})/.exec(text);
    if (pair) { [, sitting, facing] = pair; break; }
  }
  const face = given(facing) ? readPosition(facing, 'facing') : null;
  const sit = given(sitting) ? readPosition(sitting, 'sitting') : null;
  let result = face;
  if (sit) {
    const fromSit = { shan: oppositeShan(sit.shan), precision: sit.precision, ...(sit.deg === undefined ? {} : { deg: (sit.deg + 180) % 360 }) };
    if (result && result.shan !== fromSit.shan) {
      throw new InputIssue('sitting', sitting, `坐与向对不上：坐${sit.shan}应向${fromSit.shan}，给的向是${result.shan}`);
    }
    if (!result || result.precision === 'direction') result = fromSit;
  }
  if (given(input.degree)) {
    const deg = degreeOf(input.degree, 'degree');
    const shan = shanAtDeg(deg);
    const sameGong = result && SHAN_24[result.shan][0] === SHAN_24[shan][0];
    if (result && (result.precision === 'direction' ? !sameGong : result.shan !== shan)) {
      throw new InputIssue('degree', input.degree, `向首度数与坐向对不上：${deg}° 落在${shan}山，给的向是${result.shan}`);
    }
    result = { shan, precision: 'degree', deg };
  }
  if (!result) return null;
  const zuoShan = oppositeShan(result.shan);
  return {
    xiangShan: result.shan, zuoShan, precision: result.precision, deg: result.deg,
    zuoGua: GONG_GUA[SHAN_24[zuoShan][0]], xiangGua: GONG_GUA[SHAN_24[result.shan][0]],
  };
}

function readInteger(raw, field, min, max, message) {
  if (!given(raw)) return null;
  const n = Number(raw);
  if (!Number.isInteger(n) || n < min || n > max) throw new InputIssue(field, raw, message);
  return n;
}

// 公历年 → 三元九运（引擎的 YUN_YEARS，1864–2043）；表外 → null
function periodOf(year) {
  const key = Object.keys(YUN_YEARS).find((k) => year >= YUN_YEARS[k][0] && year <= YUN_YEARS[k][1]);
  return key ? Number(key) : null;
}

// 建成年给完整日期时按立春换年（2024-01-20 建成仍是 8 运）；只给年份又恰是换运那年时，结果里带 boundary 让调用方提醒。
function readPeriod(input) {
  const chineseDigit = '一二三四五六七八九'.indexOf(`${input.yun ?? ''}`.trim().replace(/运$/, '') || ' ');
  const yun = readInteger(chineseDigit >= 0 ? chineseDigit + 1 : (typeof input.yun === 'string' ? input.yun.trim().replace(/运$/, '') : input.yun), 'yun', 1, 9, 'yun 要 1–9 的整数（三元九运；2024–2043 是 9 运）');
  const first = YUN_YEARS[1][0]; const last = YUN_YEARS[9][1];
  const builtOn = given(input.builtYear) ? dateParts(input.builtYear) : null;
  const builtYear = readInteger(builtOn ? liChunYearOfDate(builtOn.y, builtOn.m, builtOn.d) : input.builtYear, 'builtYear', first, last, `builtYear 要 ${first}–${last} 之间的公历年（引擎的三元九运表只到这里）；更早的宅子请直接给 yun`);
  if (builtYear === null) return { yun, builtYear };
  const fromYear = periodOf(builtYear);
  if (yun !== null && yun !== fromYear) {
    throw new InputIssue('yun', input.yun, `yun 与 builtYear 对不上：${builtYear} 年属 ${fromYear} 运。大修换运的请只给 yun`);
  }
  return { yun: fromYear, builtYear, boundary: !builtOn && YUN_YEARS[fromYear][0] === builtYear };
}

function dateParts(raw) {
  const match = /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$/.exec(`${raw}`.trim());
  if (!match) return null;
  const [y, m, d] = [Number(match[1]), Number(match[2]), Number(match[3])];
  const check = new Date(Date.UTC(y, m - 1, d));
  return check.getUTCMonth() === m - 1 && check.getUTCDate() === d ? { y, m, d } : null;
}

function readTargetDate(raw) {
  if (!given(raw)) return null;
  const parts = dateParts(raw);
  if (!parts) throw new InputIssue('targetDate', raw, 'targetDate 要写成 YYYY-MM-DD（拟动土 / 入宅的公历日期）');
  return parts;
}

// 命卦的年以立春换：给了完整生日就用引擎自己的 liChunYearOfDate 折算（上游页面让用户自己退一年）；只给年份照用。
function readOwner(input) {
  let year = null; let shiftedFrom = null; let yearOnly = false;
  if (given(input.ownerBirth)) {
    const parts = dateParts(input.ownerBirth);
    year = parts ? liChunYearOfDate(parts.y, parts.m, parts.d)
      : readInteger(input.ownerBirth, 'ownerBirth', 1, 9999, 'ownerBirth 要命主的公历生日（YYYY-MM-DD）或出生年');
    yearOnly = !parts;
    if (parts && year !== parts.y) shiftedFrom = parts.y;
  }
  const raw = input.ownerGender;
  if (!given(raw)) return { year, isMale: null, shiftedFrom, yearOnly };
  const text = `${raw}`.trim().toLowerCase();
  if (['1', 'true', '男', 'male', 'm'].includes(text)) return { year, isMale: true, shiftedFrom, yearOnly };
  if (['0', 'false', '女', 'female', 'f'].includes(text)) return { year, isMale: false, shiftedFrom, yearOnly };
  throw new InputIssue('ownerGender', raw, 'ownerGender 要 男 / 女（或 1 / 0）', ['男', '女']);
}

// 每一派：facts = 日常入参换成该派的键；needs = 少了就不该起的东西（判的是合并后的状态，用 options 给也算给了）。
const has = (ctx, name) => ctx[name] !== null && ctx[name] !== undefined;
const some = (obj) => isPlain(obj) && Object.values(obj).some((v) => given(v) && v !== 'flat' && v !== 'off');
const NEED = {
  facing: { field: 'facing', ask: '房子的坐向是什么？最好用罗盘在大门或阳台量出向首度数（0–360），或给二十四山；只知道八方（坐北朝南）也可以先起。' },
  yun: { field: 'builtYear', ask: '房子哪一年建成或入住（大修过的给大修年）？玄空诸法按它定元运。实在不知道可以只看八宅（school=bazhai），它只要坐向。' },
  owner: { field: 'ownerBirth/ownerGender', ask: '命主的公历生日（或出生年）、男还是女？（命卦由出生年与性别定）' },
  shuiKou: { field: 'options.shuiKou', ask: '水口（去水方）在哪一山？三合水法以它定局。', allowed: values(SK_OPTS) },
  sectors: { field: 'options.sectors', ask: '房子八方各是砂（山 / 高楼）还是水（路 / 河 / 低处）？金锁玉关只论这个。', allowed: values(SAND_WATER) },
  jingyin: { field: 'options.jy', ask: '来龙与水各在哪一山？净阴净阳要龙、向、水三样（{ long, water }，向取 facing）。', allowed: SHAN_ORDER },
  dagua: { field: 'degree', ask: '向首的精确度数是多少？玄空大卦差一爻就换卦（或用 options.dg 直接给向首上下卦）。' },
  form: { field: 'options', ask: '这一派看的是实地形势（来龙、砂、水、穴形…），没有实况就没有盘；要填哪些项见 horosa_agent_guidance(tool_name="fengshui") 的 options_keys。' },
};
// options 里哪些键就是坐向（[左栏键, 里面的键…]）：只给了 zr.yongShi 不算给了坐向，否则照页面初值「子山」排
const FACING_KEYS = [['xiangShan'], ['zuoShan'], ['zuoGua'], ['lf', 'zuoShan', 'xiangShan'], ['ml', 'zhaiZuoGua'], ['lp', 'deg', 'zuoShan', 'xiangShan'], ['zr', 'zuoShan'], ['fx', 'benGua'], ['jy', 'xiang']];
const ADAPTERS = {
  xuankong: {
    needs: ['facing', 'yun'],
    // 选门派会带出该派自己的口径（XUANKONG_SCHOOLS.auto，如中州派五黄两元八运），上游页面在下拉里联动
    facts: (c, supplied) => ({
      xiangShan: c.o?.xiangShan, yun: c.yun, year: c.year, month: c.month,
      xkDeep: { deg: c.o?.deg, ...(XUANKONG_SCHOOLS.find((s) => s.key === supplied.xkDeep?.school)?.auto || {}) },
    }),
  },
  bazhai: {
    needs: ['facing', (s, supplied, c) => (s.bazhaiDeep.faMai === 'sanyuan' && !has(c, 'yun') && !('yun' in supplied) ? NEED.yun : null)],
    facts: (c) => ({ zuoGua: c.o?.zuoGua, yun: c.yun, ming: { year: c.owner.isMale === null ? null : c.owner.year, isMale: c.owner.isMale } }),
  },
  sanhe: {
    needs: [(s, supplied) => (supplied.shuiKou ? null : NEED.shuiKou)],
    facts: (c) => ({ sanheDeep: { zuoShanForBosha: c.o?.zuoShan, zuoDeg: c.o?.deg === undefined ? undefined : (c.o.deg + 180) % 360 } }),
  },
  // 应期看的是流年当下的元运（「逢当运」），不是宅子建成时的运；二十四山细式要 gran 开关。
  jinsuo: {
    needs: [(s) => (some(s.sectors) || some(s.jsShans) ? null : NEED.sectors)],
    facts: (c, supplied) => ({ jsDeep: { yun: periodOf(c.year) ?? '', year: c.year, gran: some(supplied.jsShans) ? 'shan24' : undefined } }),
  },
  qiankun: { needs: ['facing'], facts: (c) => ({ zuoGua: c.o?.zuoGua }) },
  // 日紫白要公历日期，年紫白与它共用一个 year 键（上游页面同）：立春前的日子年盘会按公历年排，Python 侧出提示。
  zibai: {
    needs: [],
    facts: (c) => ({ year: c.target ? c.target.y : c.year, month: c.month, zbDate: c.target ? { m: c.target.m, d: c.target.d } : {} }),
  },
  fuxing: { needs: ['facing'], facts: (c) => ({ fx: { benGua: c.o?.xiangGua } }) },
  jingyin: {
    needs: ['facing', (s, supplied) => (supplied.jy && supplied.jy.long && supplied.jy.water ? null : NEED.jingyin)],
    facts: (c) => ({ jy: { xiang: c.o?.xiangShan } }),
  },
  dagua: {
    needs: ['yun', (s, supplied) => (given(s.dg.deg) || (supplied.dg && supplied.dg.lower && supplied.dg.upper) ? null : NEED.dagua)],
    facts: (c, supplied) => ({ yun: c.yun, year: c.year, dg: { deg: c.o?.deg, showDeep: given(supplied.dg?.longLower) || given(supplied.dg?.chouYao) || undefined } }),
  },
  xingshi: { needs: [(s, supplied) => (isPlain(supplied.xs) && Object.keys(supplied.xs).length ? null : NEED.form)], facts: () => ({}) },
  zeri: {
    needs: ['facing'],
    // 深一层的几项（用事 / 时柱 / 紫白加临 …）要 showDeep 才算：给了任何一项就打开
    facts: (c, supplied) => ({
      zr: {
        showDeep: ['yongShi', 'hourGanZhi', 'zibaiA', 'zibaiB', 'chongFuStar', 'chongFuGong', 'dongCombo'].some((key) => given(supplied.zr?.[key])) || undefined,
        zuoShan: c.o?.zuoShan, yun: periodOf(c.year), year: c.target ? c.target.y : c.year, m: c.target?.m, d: c.target?.d,
        ...(c.owner.year !== null && c.owner.isMale !== null ? { zhuYear: c.owner.year, zhuMale: c.owner.isMale } : {}),
      },
    }),
  },
  liufa: { needs: ['facing', 'yun'], facts: (c) => ({ lf: { yun: c.yun, zuoShan: c.o?.zuoShan, xiangShan: c.o?.xiangShan, year: c.year } }) },
  mingli: {
    needs: ['facing', 'owner'],
    facts: (c) => ({ ml: { mingYear: c.owner.year, isMale: c.owner.isMale, zhaiZuoGua: c.o?.zuoGua } }),
  },
  // 罗经的度数游标缺省停在坐山（页面初值 0° = 子山），故取向首度数的对面；没给度数用坐山正中。
  luopan: {
    needs: ['facing'],
    facts: (c) => ({ lp: c.o ? { zuoShan: c.o.zuoShan, xiangShan: c.o.xiangShan, deg: c.o.deg === undefined ? SHAN_CENTER_DEG[c.o.zuoShan] : (c.o.deg + 180) % 360 } : {} }),
  },
  daxuankong: { needs: ['facing', 'yun'], facts: (c) => ({ zuoShan: c.o?.zuoShan, yun: c.yun, year: c.year }) },
  shuilong: { needs: [(s, supplied) => (Object.keys(supplied).length ? null : NEED.form)], facts: () => ({}) },
  huasha: { needs: ['facing', 'yun'], facts: (c) => ({ xiangShan: c.o?.xiangShan, zuoShanForRike: c.o?.zuoShan, yun: c.yun, year: c.year }) },
  zhaiduan: { needs: ['facing', 'yun'], facts: (c) => ({ xiangShan: c.o?.xiangShan, yun: c.yun, year: c.year }) },
};

// 取值有限的设置：词表就是引擎自己的表 / 页面下拉。引擎对认不得的值多半静默按缺省算（形势派更甚：任何非空字串都加分），
// 所以在这里先拦。`keys` = 按方位给值的对象，键可写卦名 / 八方 / 宫号，统一折成引擎用的那一种；`list` = 数组。
const names = (table) => table.map((row) => (typeof row === 'string' ? row : row.name));
const keysOf = (table) => table.map((row) => row.key);
const SHA_LIST = (...groups) => groups.flatMap((group) => [group, ...SHA_NAMES[group].replace(/（[^）]*）/g, '').split('·').map((s) => s.replace(/\(.*\)/, ''))]);
const NEI_XIONG = [...NEIJU_XINGXING_10, ...NEIJU_LIQI_2];
const upTo = (last) => Array.from({ length: last + 1 }, (_, n) => n);
const OPTION_RULES = {
  'zbDate.hour': upTo(23), 'dg.chouYao': upTo(6), 'zr.zibaiA': upTo(9), 'zr.zibaiB': upTo(9), 'zr.chongFuStar': upTo(9), 'zr.chongFuGong': upTo(9),
  'zr.dongCombo': HUASHA_XUANXING.flatMap((row) => row.combos), 'dg.xiangYun': upTo(9).slice(1), 'dg.zuoYun': upTo(9).slice(1),
  'lp.panType': keysOf(LUOPAN_TYPES), 'lp.decSource': ['book', 'wmm'],
  xiangShan: SHAN_ORDER, zuoShan: SHAN_ORDER, zuoGua: GUA8, tiVariant: values(TIVAR_OPTS), zhaiMode: ['zhai', 'ming'], jian: [true, false],
  shuiKou: values(SK_OPTS), waterFlow: ['leftToRight', 'rightToLeft'],
  sands: { keys: 'gua', of: values(SAND_WATER) }, sectors: { keys: 'gua', of: values(SAND_WATER) }, jsShans: { keys: 'shan', of: values(SAND_WATER) },
  waters: { keys: QK_POS9.map((o) => o.key), of: values(COME_GO) }, fxWaters: { keys: 'gua', of: values(COME_GO) },
  'xkDeep.school': values(XK_SCHOOL_OPTS), 'xkDeep.jianBoundary': values(JIANB_OPTS).map(Number), 'xkDeep.wuHuangSplit': values(WUHUANG_OPTS),
  'xkDeep.yinYangZhai': values(YINYANG_OPTS), 'xkDeep.shousha': { keys: 'gong', of: ['shan', 'shui', 'kong', 'gao'] },
  'sanheDeep.boshaVariant': values(BOSHA_OPTS), 'sanheDeep.xiangFaType': values(XIANGFA_OPTS),
  'sanheDeep.zuoShanForBosha': SHAN_ORDER, 'sanheDeep.laiLong': SHAN_ORDER,
  'bazhaiDeep.doorGua': GUA8, 'bazhaiDeep.mainGua': GUA8, 'bazhaiDeep.stoveGua': GUA8, 'bazhaiDeep.zhaiType': values(ZHAI_TYPE_OPTS),
  'bazhaiDeep.faMai': ['zuoshan', 'menshang', 'sanyuan'], 'fx.qiFrom': values(FROM_OPTS), 'fx.benGua': GUA8, 'jsDeep.gran': ['gong8', 'shan24'],
  'jy.long': SHAN_ORDER, 'jy.xiang': SHAN_ORDER, 'jy.water': SHAN_ORDER, 'dg.lower': GUA8, 'dg.upper': GUA8, 'dg.yunScheme': ['struct', 'input'],
  'dg.longLower': GUA8, 'dg.longUpper': GUA8,
  'xs.longStar': names(XINGSHI_9STAR), 'xs.xueType': names(XUE_4TYPE), 'xs.dingXue': names(DINGXUE_9), 'xs.zhengXue': { list: names(ZHENGXUE_10) },
  'xs.daoZhang': names(DAOZHANG_12), 'xs.shuiCheng': names(SHUICHENG_5), 'xs.guiSha': { list: SHA_LIST('贵砂', '富砂', '水口砂') }, 'xs.xiongSha': { list: SHA_LIST('凶砂') },
  'zr.zuoShan': SHAN_ORDER, 'zr.laiLong': SHAN_ORDER, 'zr.yongShi': keysOf(YONGSHI_ALL), 'zr.hourGanZhi': GANZHI60,
  'lf.zuoShan': SHAN_ORDER, 'lf.xiangShan': SHAN_ORDER, 'ml.zhaiZuoGua': GUA8,
  'lp.zuoShan': SHAN_ORDER, 'lp.xiangShan': SHAN_ORDER, 'lp.jianShan': SHAN_ORDER, 'lp.jianSchool': ['xuankong', 'sanhe'],
};
// 登记派（大玄空 / 水龙 / 化煞 / 阳宅判断）的键与上面同名不同义（zhaiType、waters …），各自一张。
const REGISTERED_RULES = {
  daxuankong: { zuoShan: SHAN_ORDER, wuYunHalf: ['first', 'second'], zhaiType: values(YINYANG_OPTS), envs: { keys: 'gong', of: ['man', 'kong', 'lai', 'qu'] } },
  shuilong: {
    dixing: DIXING_5, ji: names(SHUILONG_4JI), xuanwu: ['rao', 'ge'], jiZi: { list: SHUI_8JI_ZI.map((x) => x.zi) }, xiongZi: { list: SHUI_8XIONG_ZI.map((x) => x.zi) },
    xueXing: names(SHUILONG_XUE_6), geKey: keysOf(SHUILONG_3GE), xidao: names(XIDAO_LOUDAO), xiuchi: names(XIU_CHI_LONG), zhaoshen: ZHAOSHEN.map((x) => x.when),
    jiGe: keysOf(SHUILONG_JIGE), xiongGe: keysOf(SHUILONG_XIONGGE), wuxing: ['金', '水', '土', '木', '火'],
  },
  huasha: {
    zhaiType: values(YINYANG_OPTS), xiangShan: SHAN_ORDER, zuoShanForRike: SHAN_ORDER, env: { keys: 'gong', of: keysOf(QISHA_TRIGGER) },
    xingSha: { rows: keysOf(XINGSHA_20) }, lingXingUse: keysOf(LINGXING_SHA.yangUses), lishiGong: 'gong', duTianGong: 'gong', anJianGong: 'gong',
  },
  zhaiduan: {
    xiangShan: SHAN_ORDER, waiJu: { keys: 'gong', of: ['shan', 'shui'] }, qiaoGong: 'gong', neiJu: { keys: keysOf(NEI_JU_5), of: 'gong' },
    xiongGe: { list: keysOf(XIONGGE_10) }, neiXiong: { keys: keysOf(NEI_XIONG), of: null },
  },
};

// 自检用：每张取值表都得是真词（引擎改了表的形状时，校验表会悄悄变成一串 undefined）。
export const FENGSHUI_OPTION_TABLES = { common: OPTION_RULES, ...REGISTERED_RULES };

const GONGS = Object.keys(GONG_GUA).map(Number).filter((gong) => GONG_GUA[gong] && gong !== 5);
// 卦名 / 八方 / 英文 / 宫号 → 宫号；读不出 → null
function gongOf(raw) {
  const text = `${raw}`.trim().toLowerCase();
  if (/^[1-9]$/.test(text)) return Number(text) === 5 ? null : Number(text);
  const direction = DIRECTION_SHAN[text] ? text : ENGLISH_DIRECTIONS[text];
  if (direction) return SHAN_24[DIRECTION_SHAN[direction]][0];
  return GONGS.find((gong) => GONG_GUA[gong] === text) ?? null;
}

function checkedKey(kind, key, path) {
  if (Array.isArray(kind)) {
    if (kind.includes(key)) return key;
    throw new InputIssue(path, key, `${path} 的键不认识：${key}`, kind);
  }
  if (kind === 'shan') {
    if (SHAN_ORDER.includes(key)) return key;
    throw new InputIssue(path, key, `${path} 的键要二十四山：${key}`, SHAN_ORDER);
  }
  const gong = gongOf(key);
  if (gong === null) throw new InputIssue(path, key, `${path} 的键要八方之一（卦名 / 东南西北 / 宫号）：${key}`, GONGS.map((g) => POS_NAME[g]));
  return kind === 'gua' ? GONG_GUA[gong] : gong;
}

function checkedValue(rule, value, path) {
  if (rule === null || !given(value)) return value;
  if (rule === 'gong') {
    const gong = gongOf(value);
    if (gong === null && Number(value) !== 0) throw new InputIssue(path, value, `${path} 要八方之一（卦名 / 东南西北 / 宫号）：${value}`, GONGS.map((g) => POS_NAME[g]));
    return gong ?? 0;
  }
  if (Array.isArray(rule)) {
    const hit = rule.find((v) => v === value || `${v}` === `${value}`);
    if (hit !== undefined) return hit;
    throw new InputIssue(path, value, `${path} 取值不认识：${value}`, rule.filter((v) => v !== ''));
  }
  if (rule.keys) {
    if (!isPlain(value)) throw new InputIssue(path, value, `${path} 要写成 { 键: 取值 } 的对象`, Array.isArray(rule.of) ? rule.of.filter((v) => v !== '') : undefined);
    return Object.fromEntries(Object.entries(value).map(([key, inner]) => [checkedKey(rule.keys, key, path), checkedValue(rule.of, inner, `${path}.${key}`)]));
  }
  const items = Array.isArray(value) ? value : [value];
  if (rule.list) return items.map((item, index) => checkedValue(rule.list, item, `${path}[${index}]`));
  // rows：[{ key, gong }]，只写 key 也收
  return items.map((item, index) => {
    const row = isPlain(item) ? item : { key: item };
    return { ...row, key: checkedValue(rule.rows, row.key, `${path}[${index}].key`), gong: checkedValue('gong', row.gong ?? 0, `${path}[${index}].gong`) };
  });
}

function checkedOptions(school, options) {
  const rules = REGISTERED_RULES[school] || OPTION_RULES;
  const out = {};
  for (const [key, value] of Object.entries(options)) {
    if (key in rules) { out[key] = checkedValue(rules[key], value, `options.${key}`); continue; }
    out[key] = isPlain(value)
      ? Object.fromEntries(Object.entries(value).map(([inner, v]) => [inner, `${key}.${inner}` in rules ? checkedValue(rules[`${key}.${inner}`], v, `options.${key}.${inner}`) : v]))
      : value;
  }
  return out;
}

// 去掉没给的键（undefined / null），嵌套一层同样处理：mergeLiqiState 按「键在不在」覆盖，留着 undefined 会把初值抹掉。
function compact(obj) {
  const out = {};
  for (const [key, value] of Object.entries(obj)) {
    if (value === undefined || value === null) continue;
    out[key] = isPlain(value) ? compact(value) : value;
  }
  return out;
}

function overlay(base, extra) {
  const out = { ...base };
  for (const [key, value] of Object.entries(extra)) out[key] = isPlain(out[key]) && isPlain(value) ? { ...out[key], ...value } : value;
  return out;
}

function defaultsOf(school) {
  const impl = implOf(school);
  if (impl) return { ...impl.defaults };
  const base = liqiDefaultState();
  return Object.fromEntries((LIQI_SCHOOL_KEYS[school] || []).map((key) => [key, base[key]]));
}

// 与上游 castFengshuiTool.run 同一条路：合并状态 → computeLiqi；登记派的键放进 regStates。
function compute(school, params) {
  const own = defaultsOf(school);
  const { state, unknown } = mergeLiqiState(own, params);
  const full = implOf(school) ? { ...liqiDefaultState(), regStates: { [school]: state } } : { ...liqiDefaultState(), ...state };
  return { state, unknown, result: computeLiqi(school, full, { geo: null }) };
}

// 给了却没有改变结果的 options（逐项撤回重算比较）：多半是值写错了、或这盘用不上，回给调用方看，不静默。
// 结果里照抄入参的同名键不算「改变」（下卦盘也会回显 tiVariant）。
function withoutEffect(school, facts, params, baseline) {
  const unchanged = [];
  const probe = (path, reduced) => {
    const name = path.split('.').pop();
    const comparable = (result) => JSON.stringify(result, (key, value) => (key === name ? undefined : value));
    if (comparable(compute(school, overlay(facts, reduced)).result) === comparable(baseline)) unchanged.push(path);
  };
  const defaults = defaultsOf(school);
  for (const [key, value] of Object.entries(params)) {
    if (!(key in defaults)) continue;
    if (isPlain(value) && isPlain(defaults[key]) && Object.keys(defaults[key]).length) {
      for (const inner of Object.keys(value)) {
        const { [inner]: dropped, ...rest } = value;
        if (JSON.stringify(dropped) === JSON.stringify(defaults[key][inner])) continue;
        probe(`${key}.${inner}`, { ...params, [key]: rest });
      }
    } else if (JSON.stringify(value) !== JSON.stringify(defaults[key])) {
      const { [key]: dropped, ...rest } = params;
      probe(key, rest);
    }
  }
  return unchanged;
}

// 综合罗经 / 化煞 / 阳宅判断的结果里带着整张条文表（与本盘无关）；回包只留随盘而变的部分，正文不受影响。
const STATIC_RESULT_KEYS = {
  luopan: ['panTypeNote', 'parts', 'lixiang', 'xiaLuopan', 'yipan', 'yao384Note', 'useRules', 'dimu9', 'huangquanNote', 'jieqiNote', 'paiNeedle', 'cityCount'],
  huasha: ['wupinAll', 'buPian'],
  zhaiduan: ['neiXiongAll', 'waiJuKinds'],
  sanhe: ['table'],
};
function trimmed(school, result) {
  const drop = STATIC_RESULT_KEYS[school] || [];
  return Object.fromEntries(Object.entries(result).filter(([key]) => !drop.includes(key)));
}

function optionsBySchool(raw, schools) {
  if (!given(raw)) return Object.fromEntries(schools.map((key) => [key, {}]));
  if (!isPlain(raw)) throw new InputIssue('options', raw, 'options 要一个对象');
  const keyed = Object.keys(raw).length > 0 && Object.keys(raw).every((key) => schoolKey(key) && isPlain(raw[key]));
  if (keyed) {
    const out = Object.fromEntries(schools.map((key) => [key, {}]));
    for (const [name, value] of Object.entries(raw)) {
      const key = schoolKey(name);
      if (!(key in out)) throw new InputIssue(`options.${name}`, null, `options 给了 ${SCHOOL_CN[key]} 的设置，但这次没有选这一派`, schools);
      out[key] = value;
    }
    return out;
  }
  if (schools.length > 1) throw new InputIssue('options', null, `一次起多派时 options 要按派分开写，如 { "${schools[0]}": { … } }`, schools);
  return { [schools[0]]: raw };
}

function headLines(ctx) {
  const lines = ['【起盘信息】'];
  if (ctx.o) {
    const how = ctx.o.precision === 'degree' ? ` · 向首 ${Number(ctx.o.deg.toFixed(2))}°` : (ctx.o.precision === 'direction' ? '（只给了八方，取该方正中一山）' : '');
    lines.push(`坐向：坐${ctx.o.zuoShan}向${ctx.o.xiangShan}（宫位：坐${ctx.o.zuoGua}向${ctx.o.xiangGua}）${how}`);
  }
  if (ctx.yun !== null) lines.push(`元运：${ctx.yun}运（${YUN_YEARS[ctx.yun].join('–')}）${ctx.builtYear !== null ? ` · 按 ${ctx.builtYear} 年建成 / 入住` : ''}`);
  lines.push(`流年：${ctx.year}${ctx.month ? ` · 流月 ${ctx.month}` : ''}`);
  if (ctx.target) lines.push(`拟用日期：${ctx.target.y}-${ctx.target.m}-${ctx.target.d}${ctx.target.y === ctx.year ? '' : `（立春前，仍属 ${ctx.year} 年）`}`);
  if (ctx.owner.year !== null) {
    const sex = ctx.owner.isMale === null ? '' : (ctx.owner.isMale ? '男' : '女');
    lines.push(ctx.owner.shiftedFrom ? `命主：${ctx.owner.shiftedFrom} 年立春前生，按 ${ctx.owner.year} 年${sex}` : `命主：${ctx.owner.year} 年${sex}`);
  }
  return lines;
}

export function runFengshui(payload) {
  const input = isPlain(payload) ? payload : {};
  const fail = (reason, message, extra) => ({ tool: 'fengshui', technique: 'fengshui', data: { ok: false, reason, message, ...extra }, snapshot_text: '' });
  try {
    const asked = (Array.isArray(input.school) ? input.school : `${input.school ?? ''}`.split(/[,，、+]/)).filter((item) => given(item) && `${item}`.trim());
    const named = asked.map((raw) => {
      const key = schoolKey(raw);
      if (!key) throw new InputIssue('school', raw, `没有这一派：${raw}`, FENGSHUI_SCHOOLS.map((k) => `${k} ${SCHOOL_CN[k]}`));
      return key;
    });
    const owner = readOwner(input);
    // 没点名流派：八宅 + 玄空飞星（最通行的两路），给了命主再加以命配宅。
    const schools = [...new Set(named.length ? named : ['bazhai', 'xuankong', ...(owner.year !== null && owner.isMale !== null ? ['mingli'] : [])])];
    const target = readTargetDate(input.targetDate);
    const askedYear = readInteger(input.year, 'year', 1, 9999, 'year 要公历年（整数）');
    const targetYear = target ? liChunYearOfDate(target.y, target.m, target.d) : null;   // 立春前仍属上一年
    if (askedYear !== null && target && askedYear !== target.y && askedYear !== targetYear) {
      throw new InputIssue('year', input.year, `year 与 targetDate 不是同一年（${askedYear} / ${target.y}）：只给其中一个`);
    }
    // 流年：明说的 → 拟用日期那年 → 今天所在的年（today 由调用方给，以立春换年；引擎页面初值取的是本机时钟，这里不用它）。
    const today = given(input.today) ? dateParts(input.today) : null;
    const year = targetYear ?? askedYear ?? (today ? liChunYearOfDate(today.y, today.m, today.d) : null);
    if (year === null) throw new InputIssue('year', null, 'year 缺失：不知道流年');
    const ctx = {
      o: readOrientation(input), ...readPeriod(input), year, target, owner,
      month: readInteger(input.month, 'month', 0, 12, 'month 要 1–12（正月 = 1，寅月起）'),
    };
    const perSchool = optionsBySchool(input.options, schools);
    const missing = []; const rows = []; const texts = []; const ignored = []; const noEffect = [];
    for (const school of schools) {
      const adapter = ADAPTERS[school];
      const supplied = checkedOptions(school, compact(perSchool[school]));
      const facts = compact(adapter.facts(ctx, supplied));
      const params = overlay(facts, supplied);
      const { state, unknown, result } = compute(school, params);
      const supplies = { facing: has(ctx, 'o') || FACING_KEYS.some(([key, ...inner]) => given(supplied[key]) && (!inner.length || inner.some((name) => given(supplied[key][name])))),
        yun: has(ctx, 'yun') || 'yun' in supplied || (isPlain(supplied.lf) && 'yun' in supplied.lf),
        owner: (owner.year !== null && owner.isMale !== null) || (isPlain(supplied.ml) && given(supplied.ml.mingYear) && 'isMale' in supplied.ml) };
      const lacks = adapter.needs.map((need) => (typeof need === 'function' ? need(state, supplied, ctx) : (supplies[need] ? null : NEED[need]))).filter(Boolean);
      if (lacks.length) { missing.push(...lacks.map((need) => ({ school, label: SCHOOL_CN[school], ...need }))); continue; }
      if (!result || result.available === false) {
        return fail('unavailable', `${SCHOOL_CN[school]}排不出盘：参数不合这一派的取值`, { school, settings: state });
      }
      ignored.push(...unknown.map((key) => `${school}.${key}`));
      noEffect.push(...withoutEffect(school, facts, supplied, result).map((path) => `${school}.${path}`));
      texts.push(`${buildSnapshot(school, result) || ''}`.trim());
      rows.push({ school, label: SCHOOL_CN[school], settings: state, result: trimmed(school, result) });
    }
    if (missing.length) {
      return fail('missing_facts', missing.map((item) => `${item.label}：${item.ask}`).join(' '), { missing });
    }
    const jian = ctx.o && ctx.o.deg !== undefined ? jianXiangByDeg(ctx.o.deg) : null;
    return {
      tool: 'fengshui', technique: 'fengshui',
      data: {
        ok: true, orientation: ctx.o, period: { yun: ctx.yun, builtYear: ctx.builtYear, boundary: Boolean(ctx.boundary), range: ctx.yun === null ? null : YUN_YEARS[ctx.yun] },
        schools_defaulted: named.length === 0,
        year: ctx.year, year_source: target ? 'targetDate' : (askedYear !== null ? 'given' : 'today'), month: ctx.month || null, target_date: ctx.target, owner: ctx.owner, jian_by_degree: jian, schools: rows,
        params_ignored: ignored, options_without_effect: noEffect,
      },
      snapshot_text: [headLines(ctx).join('\n'), ...texts].join('\n\n'),
    };
  } catch (error) {
    if (error instanceof InputIssue) return fail('invalid_input', error.message, { error: error.issue });
    throw error;
  }
}
