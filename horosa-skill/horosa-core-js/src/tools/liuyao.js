// 六爻 headless 层：镜像上游 AI 挂载无头路径（Horosa-Public utils/aiAnalysisContext.js
// regenerateSixyaoSnapshot :1739-1760；已存卦分支 :1509-1516）。起卦与**整份**快照都出自 vendored 上游函数，
// 本文件只做入参装配、不自写一行快照：
//   ① 未手动摇卦（lines 空）→ buildTimeGua(nongli, opts)（guazhan/main/gua.js 以时起卦 = 梅花「年月日时」：年支序（v3.18.0 起缺省立春换年）+ 农历月数
//      monthInt + 农历日数 dayInt + 时柱支序，时柱随 timeAlg）；
//   ② 扁平齿轮 liuyaoSettings → mergeLiuyaoGearSettings（v3.13.0 aiAnalysisContext/regenCase.js:447-491），仅在给了键时注入；
//   ③ 进 builder 前先 await 断语库（ensureLiuyaoDoctrineLoaded :1735-1737，[Q-391/T-373]：不载则 [占类断语]
//      的《断易天机》摘要行整段静默缺失）；
//   ④ 快照 = buildGuaSnapshotText(buildCaseSnapshotFields(record), st)（GuaZhanMain.js:225-415，
//      regenerateSixyaoSnapshot:1756 同一调用）：[起盘信息]（含 旬空 行与起卦时间「X时」后缀）/ [卦象]（本/互/之/
//      错/综卦）/ [六爻与动爻]（本卦逐爻 + 之/互/伏神/综/错卦逐爻装卦）/ [断卦结构] / [卦辞与断语] /
//      [判语库·参考诀表] / [断诀命中] / [占类断语]，段序、行式逐字节即上游。
//   ⑤ 卦辞（v3.15.0「六爻后台起卦补卦辞」）：上游无头路径改为 buildGuaSnapshotText(fields, await withGuaDesc(st))——
//      withGuaDesc 按 guaDescIdsOf(st) 的 本卦 / 变卦 / 互卦 三码请求 /gua/desc，回包按码取进 st.guaDesc。JS 层不发 HTTP：
//      本工具每次回 data.gua_desc_ids（三码），Python 照上游请求体取回后把整包作 guaDescResult 再交回本工具出快照；
//      取不到（后端不可用 / 回包空）就不带卦辞（= 上游「取不到原样返回」）。
//   无头卦亦不带 god（页面 fillYaoGods 渲染期才写，GuaZhanMain.js:1666-1677）→ 逐爻行无「六神:」后缀，
//   六神在 [断卦结构] 表内（同上游无头路径）。
import { buildTimeGua } from '../vendor/guazhan/main/gua.js';
import { buildGuaSnapshotText, guaDescIdsOf } from '../vendor/guazhan/main/snapshot.js';
import { loadDoctrine } from '../vendor/gua/data/liuyaoDoctrineCache.js';
import { getGua64, Gua64, randYao } from '../vendor/gua/GuaConst.js';
import { yarrowYao } from '../vendor/gua/LiuYaoConst.js';
import { littleEndian } from '../vendor/gua/littleEndian.js';
import { normalizeLiuyaoSettings, applyPreset, setOption, LIUYAO_PRESETS } from '../vendor/gua/liuyaoSchools.js';
import { YONGSHEN_CATEGORIES } from '../vendor/gua/liuyaoYongShen.js';
import { buildLocalBaziResult } from '../vendor/bazi/baziLunarLocal.js';
import { castByMeihua, castInfo } from '../vendor/gua/meihua/castBy.js';
import { YEAR_BOUNDARIES, LEAP_MODES, DAY_ROLLS, castHourZhi } from '../vendor/gua/meihua/castNumbers.js';
import { YING_KINDS, MAX_YING } from '../vendor/gua/meihua/facade.js';
import { GUA_ELEM, zhiNum } from '../vendor/gua/meihua/bagua.js';
import { POSTURES } from '../vendor/gua/meihua/yingqi.js';
import { SHIBAZHAN_KEYS } from '../vendor/gua/meihua/data/shibazhan.js';
import { MULTI_DONG_MODES } from '../vendor/gua/meihua/dong.js';
import { MEIHUA_GEAR_KEYS, TI_RULES, normalizeMeihuaSettings } from '../vendor/gua/meihua/settings.js';
import { BOARD_MODES, normalizeMeihuaState } from '../vendor/gua/meihua/state.js';
import { ziOf, ziZhanWay } from '../vendor/gua/meihua/qigua.js';
import { strokesOfText } from '../vendor/gua/meihua/strokes.js';
import { FANGWEI, fangweiToGua, numsToGua, singleNumberGua } from '../vendor/guazhan/LiuYaoCastPad.js';
import { PAD_STEPS } from '../vendor/guazhan/main/castSteps.js';
import { analyzeMeihuaState } from '../vendor/guazhan/meihua/meihuaSnapshot.js';

// ── 六爻判读口径（liuyaoSettings）────────────────────────────────────────────────────
// 键表 = 上游 AI 挂载齿轮 SIXYAO_FIELDS 的 24 个 name 与控件类型（techniqueMountSettings.js:696-764，
// 上游 HEAD 9b74714b），逐键移植。上游 mergeLiuyaoGearSettings 就是按这张 schema 机械求白名单的；
// skill 不 vendor 那份 2798 行的 schema 文件（它 import 了半棵 UI 常量树），故只移植「键名 + 是否开关」——
// 值域与缺省仍由 vendored liuyaoSchools / 各判读引擎自己的词表决定。键表漂移由
// tests/test_sync311_divination.py 在有上游 checkout 时对拍上游源看守。
export const LIUYAO_GEAR_FIELDS = Object.freeze({
  school: 'select', askType: 'select', yongOverride: 'select', benming: 'select',
  tuChangsheng: 'select', bianyaoScope: 'select', fushen: 'select', yuepoMode: 'select',
  shishen: 'select', jinTuiTu: 'select', tianshiSchool: 'select', yearBoundary: 'select',
  guashen: 'switch', sixGods: 'switch', yuqi: 'switch', yingqi: 'switch', doctrine: 'switch',
  gufa: 'switch', yueLiushen: 'switch', guirenFa: 'select',
  shenshaOn: 'switch', shenshaBase: 'select', shenshaSet: 'multiselect', shenshaExOn: 'switch',
});
const LY_STRUCTURAL = ['shenshaOn', 'shenshaBase', 'shenshaSet', 'shenshaExOn'];
const lyBool = (v) => v === true || v === 1 || v === '1';

// 上游 splitMeihuaGear / mergeMeihuaGear（v3.18.0 regenCase.js:526-536）：齿轮里「梅花」两键（multiDong / tiRule）落 gua.meihua.settings，
// 不进断卦设置 —— 混进去会把流派标成「自定义」。
function splitMeihuaGear(flat) {
  const liuyao = {}; const meihua = {};
  Object.keys(flat && typeof flat === 'object' ? flat : {}).forEach((k) => {
    if (MEIHUA_GEAR_KEYS.includes(k)) { if (flat[k] !== undefined) { meihua[k] = flat[k]; } } else { liuyao[k] = flat[k]; }
  });
  return { liuyao, meihua };
}

// 随卦的梅花那一份：{ board 看哪种盘, topic 看成哪一占, posture 坐站走, pick 手选动爻, ying 当时看见听见, multiDong / tiRule / ziShi 取法 }。
// 取值不认识就报出来，不照上游 normalize 悄悄回缺省。
const MEIHUA_FIELDS = {
  board: BOARD_MODES, topic: SHIBAZHAN_KEYS, posture: POSTURES, pick: [1, 2, 3, 4, 5, 6], multiDong: MULTI_DONG_MODES, tiRule: TI_RULES, ziShi: [true, false],
};
function meihuaStateOf(raw, gear) {
  const m = raw && typeof raw === 'object' ? raw : {};
  const invalid = [];
  Object.keys(m).forEach((k) => {
    if (m[k] === undefined || m[k] === null) { return; }
    if (k === 'ying') {
      const list = Array.isArray(m.ying) ? m.ying : [];
      if (!Array.isArray(m.ying) || list.length > MAX_YING) { invalid.push({ field: 'meihua.ying', value: list.length, allowed: [`至多 ${MAX_YING} 条 {kind, gua, note}`] }); }
      list.forEach((y, i) => {
        if (!y || !YING_KINDS.includes(y.kind)) { invalid.push({ field: `meihua.ying[${i}].kind`, value: y && y.kind, allowed: YING_KINDS }); }
        if (!y || !GUA_ELEM[y.gua]) { invalid.push({ field: `meihua.ying[${i}].gua`, value: y && y.gua, allowed: Object.keys(GUA_ELEM) }); }
      });
    } else if (!MEIHUA_FIELDS[k]) {
      invalid.push({ field: `meihua.${k}`, value: null, allowed: [...Object.keys(MEIHUA_FIELDS), 'ying'] });
    } else if (!MEIHUA_FIELDS[k].includes(m[k])) {
      invalid.push({ field: `meihua.${k}`, value: m[k], allowed: MEIHUA_FIELDS[k] });
    }
  });
  if (m.multiDong === 'pick' && !m.pick) { invalid.push({ field: 'meihua.pick', value: null, allowed: MEIHUA_FIELDS.pick }); }
  const settings = normalizeMeihuaSettings({ multiDong: m.multiDong, tiRule: m.tiRule, ziShi: m.ziShi, ...gear });
  return { state: normalizeMeihuaState({ ...m, settings }), invalid };
}

// 要填东西的起法（v3.18.0）。梅花各法 = 上游 castByMeihua；六爻页「其他起卦法」= 上游 LiuYaoCastPad 的成卦函数 + PAD_STEPS 演算，
// 入参换算同上游 AI 起卦 utils/aiTools/divinationCast.js 的 liuyao.build。成了 { lines, moving, cast }，不成 { error }。
export const MEIHUA_CAST_METHODS = ['time', 'jiashu', 'baoshu', 'wushu', 'shengyin', 'zizhan', 'zhangchi', 'chicun', 'duanfa', 'dongwu', 'jingwu', 'weiren', 'ziji'];
export const PAD_CAST_METHODS = ['mi', 'dice', 'cezi', 'sound', 'fangwei', 'number'];
const posInts = (list, count, max) => Array.isArray(list) && list.length === count && list.every((n) => Number.isInteger(n) && n > 0 && n <= max);
function castFromInput(method, raw, nongli, opts) {
  const i = raw && typeof raw === 'object' ? raw : {};
  if (MEIHUA_CAST_METHODS.includes(method)) {
    const auto = method === 'zizhan' && !(Array.isArray(i.strokes) && i.strokes.length) && ziZhanWay(ziOf(i.text).length) === 'bihua';
    return castByMeihua(method, auto ? { ...i, strokes: strokesOfText(i.text) } : i, nongli, opts);
  }
  const hour = zhiNum(castHourZhi(nongli));
  const done = (g, steps) => ({ lines: g.lines, moving: g.moving, cast: castInfo(method, nongli, { steps, input: i }) });
  const n = i.nums;
  if (method === 'mi') {
    if (!posInts(n, 3, 999999)) { return { error: '三数起卦要三个正整数：上卦数、下卦数、动爻数' }; }
    const g = numsToGua(n[0], n[1], n[2]);
    return done(g, PAD_STEPS.mi(n[0], n[1], n[2], g.moving[0]));
  }
  if (method === 'dice') {
    if (!posInts(n, 3, 8) || n[2] > 6) { return { error: '掷骰要三个点数：前两个 1–8，第三个 1–6' }; }
    const g = numsToGua(n[0], n[1], n[0] + n[1] + n[2]);
    return done(g, PAD_STEPS.dice(n[0], n[1], n[2], g.moving[0]));
  }
  if (method === 'cezi' || method === 'sound') {
    if (!posInts(n, 2, 999)) { return { error: method === 'cezi' ? '测字要两个字各自的画数' : '两次声音要先后听见的两个声数' }; }
    const g = numsToGua(n[0], n[1], n[0] + n[1]);
    return done(g, PAD_STEPS[method](n[0], n[1], g.moving[0]));
  }
  if (method === 'fangwei') {
    const at = FANGWEI.findIndex((f) => f.k === `${i.fang ?? ''}`);
    if (at < 0) { return { error: `方位要是 ${FANGWEI.map((f) => f.k).join('、')} 之一` }; }
    const h = i.hourNum === undefined || i.hourNum === null ? hour : i.hourNum;
    if (!Number.isInteger(h) || h < 1 || h > 12) { return { error: '时辰数要在 1–12（子 1 … 亥 12）' }; }
    const g = fangweiToGua(at, h);
    return done(g, PAD_STEPS.fangwei(FANGWEI[at].k, FANGWEI[at].g + 1, h, g.moving[0]));
  }
  const text = `${i.number ?? ''}`.trim();
  if (!/^\d{1,30}$/.test(text)) { return { error: '数字起卦要一串 1–30 位的数字' }; }
  if (!hour) { return { error: '这一时刻的时辰没有取到，起不出卦' }; }
  const g = singleNumberGua(text, hour);
  return done(g, PAD_STEPS.number({ up: g.upSum, down: g.downSum, addend: hour, addWhat: '时', dong: g.moving[0] }));
}
const CAST_TIME_OPTIONS = { timeYear: YEAR_BOUNDARIES, timeLeap: LEAP_MODES, timeDayRoll: DAY_ROLLS };

// 上游 mergeLiuyaoGearSettings（v3.13.0 utils/aiAnalysisContext/regenCase.js:447-491）逐行同构。saved = 存档卦的
// liuyaoSettings；skill 每次现起卦、无存档层，恒传 {}（上游无头路径传 buildTimeGua 的 gua.liuyaoSettings||{}，同为 {}）。
// v3.13.0 起：① 无一键有值 → 原样回 saved；② 底 = normalizeLiuyaoSettings(saved)；③ 换派时 askType/yongOverride/benming
// 这三项「本卦事实」不随预设改；未知流派原样落 school；④ 其余键逐项经 vendored setOption 落 —— 偏离所选预设即标
// school='custom'（自定义）；⑤ 神煞以合并后的值为底。
export function mergeLiuyaoGearSettings(saved, flat) {
  const f = splitMeihuaGear(flat).liuyao;
  if (!Object.keys(f).some((k) => f[k] !== undefined)) {
    return saved && typeof saved === 'object' ? { ...saved } : {};
  }
  let base = normalizeLiuyaoSettings(saved && typeof saved === 'object' ? saved : null);
  if (f.school !== undefined && f.school !== base.school) {
    if (LIUYAO_PRESETS[f.school]) {
      const caseInputs = {};
      ['askType', 'yongOverride', 'benming'].forEach((k) => { if (base[k] !== undefined) { caseInputs[k] = base[k]; } });
      base = { ...applyPreset(f.school, base), ...caseInputs };
    } else {
      base = { ...base, school: f.school };
    }
  }
  Object.keys(LIUYAO_GEAR_FIELDS).forEach((k) => {
    if (k === 'school' || LY_STRUCTURAL.indexOf(k) >= 0 || f[k] === undefined) {
      return;
    }
    const v = LIUYAO_GEAR_FIELDS[k] === 'switch' ? lyBool(f[k]) : f[k];
    base = setOption(base, k, v);
  });
  if (f.shenshaOn !== undefined || f.shenshaBase !== undefined || f.shenshaSet !== undefined) {
    base = setOption(base, 'shensha', {
      ...(f.shenshaOn !== undefined ? { on: lyBool(f.shenshaOn) } : {}),
      ...(f.shenshaBase !== undefined ? { base: f.shenshaBase } : {}),
      ...(f.shenshaSet !== undefined && Array.isArray(f.shenshaSet) ? { set: f.shenshaSet.slice() } : {}),
    });
  }
  if (f.shenshaExOn !== undefined) {
    base = setOption(base, 'shenshaEx', { on: lyBool(f.shenshaExOn) });
  }
  return base;
}

// 回执：认不出的键 / 值不在 vendored 词表里的键，两类各自如实列出。
// （旧版另有第三类「只改 skill 尚不产之段」—— shishen/tianshiSchool/yuqi/gufa/yueLiushen/shenshaExOn 六键
//   只影响 [断诀命中]/[占类断语]；两段现由 vendored liuyaoSnapshotEx 产出，六键全部生效，该类作废。）
function liuyaoSettingsReport(flat) {
  const f = flat && typeof flat === 'object' ? flat : {};
  const ignored = Object.keys(f).filter((k) => !Object.prototype.hasOwnProperty.call(LIUYAO_GEAR_FIELDS, k)
    && !MEIHUA_GEAR_KEYS.includes(k)).sort();
  const invalid = [];
  MEIHUA_GEAR_KEYS.forEach((k) => {
    if (f[k] !== undefined && !(k === 'tiRule' ? TI_RULES : MULTI_DONG_MODES).includes(f[k])) { invalid.push(`${k}=${f[k]}`); }
  });
  if (f.school !== undefined && !LIUYAO_PRESETS[f.school] && f.school !== 'custom') {
    invalid.push(`school=${f.school}`);
  }
  if (f.askType !== undefined && !YONGSHEN_CATEGORIES.some((c) => c.key === f.askType)) {
    invalid.push(`askType=${f.askType}`);
  }
  return { ignored, invalid };
}

// 上游 fetchPreciseNongli 的 ensureYearGZByLunar（preciseCalcBridge.js:323-336）：后端 /nongli/time 不产
// yearGZByLunar，缺键时按同一份本地历法（buildLocalNongliFallback → buildLocalBaziResult(...).bazi.nongli，
// :173-177）补上，其余字段一字不动 —— 不补则六爻「定年界线=正月初一」（yearBoundary='lunar'）恒回落立春。
// 入参 = skill 发给 /nongli/time 的同一份请求；日界两开关缺席时取上游挂载路径实发值 1/1
// （buildCaseSnapshotParams:819-820 恒带 defaultAfter23NewDay()/defaultLateZiHourUseNextDay() = 出厂 1/1，
// 与后端缺省同值）。
function withYearGzByLunar(nongli, params, warnings) {
  if (!nongli || typeof nongli !== 'object' || (nongli.yearGZByLunar && nongli.dayBoundaryLunar) || !params || typeof params !== 'object') {
    return nongli;
  }
  const bit = (v, def) => (v === undefined || v === null || v === '' ? def : (Number(v) === 1 ? 1 : 0));
  try {
    const local = buildLocalBaziResult({
      date: params.date, time: params.time, zone: params.zone, lon: params.lon,
      timeAlg: bit(params.timeAlg, 0),
      after23NewDay: bit(params.after23NewDay, 1),
      lateZiHourUseNextDay: bit(params.lateZiHourUseNextDay, 1),
    });
    const nl = (local && local.bazi && local.bazi.nongli) || {};
    const lunarYear = nongli.yearGZByLunar || nl.yearGZByLunar || null;
    if (lunarYear) {
      // 上游同一处（ensureYearGZByLunar）顺带补 dayBoundaryLunar：随日界进位后的农历年月日，「时间起卦 23 点后跟随换日设置」要读
      const rolled = nl.ziweiDayNum !== undefined && nl.ziweiDayNum !== null
        ? { dayBoundaryLunar: { monthNum: nl.ziweiMonthNum, dayNum: nl.ziweiDayNum, leap: !!nl.ziweiLeap, yearGZ: nl.ziweiYearGZByLunar || lunarYear } } : {};
      return { ...nongli, yearGZByLunar: lunarYear, ...rolled };
    }
    warnings.push('正月初一口径年干支（yearGZByLunar）本地历法补不出：定年界线=正月初一 将回落立春年干支。');
  } catch (e) {
    warnings.push(`正月初一口径年干支（yearGZByLunar）本地补算失败（${e instanceof Error ? e.message : e}）：定年界线=正月初一 将回落立春年干支。`);
  }
  return nongli;
}

function manualLines(lines) {
  return Array.isArray(lines) && lines.length === 6 && lines.every((y) => y && (y.value === 0 || y.value === 1));
}

// 上游 buildCaseSnapshotFields(record)（aiAnalysisContext.js:780-797）的同形薄适配：buildGuaSnapshotText 只读
// date/time（.value.format）、zone、lon/lat（两者皆为对象即出「经纬度」行）、gender 五项。缺省逐项照上游：
// zone 缺省 '+08:00'、lon/lat 缺省 ''、gender = record.gender ?? 1（:791；起课时间合成源 timepointDraft.gender
// 亦缺省 1，AIAnalysisMain.js:340；页面全局 fields.gender 出厂 1，models/astro.js:415）→ 缺省即「求测人性别：男」。
// record 缺 date/time（直调 JS、无占时）→ 不建 date/time 字段，builder 即不出「日期」行（fieldTime 为空）。
// date/time 是同一 DateTime 的两种格式化（:784-785）：这里直接回 Python 已归一的 'YYYY-MM-DD' / 'HH:mm:ss' 串，
// 不做二次校验（公元前等非常规日期照印，不因格式化炸掉整份快照）。
function caseSnapshotFields(record) {
  if (!record || typeof record !== 'object') {
    return null;
  }
  const fields = {};
  if (record.date && record.time) {
    const date = `${record.date}`.replace(/\//g, '-');
    const time = /^\d{1,2}:\d{2}$/.test(`${record.time}`) ? `${record.time}:00` : `${record.time}`;
    const dt = { format: (pattern) => (pattern === 'YYYY-MM-DD' ? date : time) };
    fields.date = { value: dt };
    fields.time = { value: dt };
  }
  fields.zone = { value: record.zone ? record.zone : '+08:00' };
  fields.lon = { value: record.lon ? record.lon : '' };
  fields.lat = { value: record.lat ? record.lat : '' };
  fields.gender = { value: record.gender !== undefined && record.gender !== null ? record.gender : 1 };
  return fields;
}

// 手动摇卦 = 页面一次性成卦后的 state（GuaZhanMain.getCurrentGua + setupYao，:1106-1138）：currentGua = Gua64 序，
// 爻名缺省取该卦 yaoname（setupYao 就地写 name）；调用方自带的 name/god 原样保留（旧接口字段，逐爻行照印）。
function manualGua(lines, nongli) {
  const g = getGua64(littleEndian(lines.map((y) => y.value)));
  if (!g) {
    return null;
  }
  const names = Gua64[g.index].yaoname;
  return {
    yao: lines.map((y, i) => ({ ...y, change: !!y.change, name: y.name || names[i] })),
    currentGua: g.index,
    nongli,
  };
}

// 卦名 / 六位码 → 卦（v0.50.0）：本卦 / 之卦可用卦名（全名「火天大有」或简名「大有」；八纯卦简名为首字「乾」，也认「乾卦」）。
// Python 侧已把繁体折成简体；查的就是 vendored 上游 Gua64 表本身，不另立卦名表。
function guaByName(name) {
  if (Array.isArray(name)) {
    // Python 送 [原文, 繁→简折叠后]：折叠会把「乾」折成「干」，所以原文先试。
    for (const candidate of name) {
      const hit = guaByName(candidate);
      if (hit) {
        return hit;
      }
    }
    return null;
  }
  const key = `${name ?? ''}`.trim().replace(/卦$/, '');
  if (!key) {
    return null;
  }
  if (/^[01]{6}$/.test(key)) {
    return Gua64.find((g) => g.value.join('') === key) || null;  // 六位码（初→上，1 阳）
  }
  for (let i = 0; i < Gua64.length; i++) {
    const full = Gua64[i].name;
    const short = full.includes('为') ? full[0] : full.slice(2);
    if (key === full || key === short) {
      return Gua64[i];
    }
  }
  return null;
}

function namedLines(input) {
  const base = guaByName(input.gua_name);
  if (!base) {
    return { invalid: 'gua_name' };
  }
  let moving = [false, false, false, false, false, false];
  if (input.changed_name) {
    const changed = guaByName(input.changed_name);
    if (!changed) {
      return { invalid: 'changed_name' };
    }
    moving = base.value.map((v, i) => v !== changed.value[i]);
  } else if (Array.isArray(input.changed_bits) && input.changed_bits.length === 6) {
    moving = base.value.map((v, i) => v !== input.changed_bits[i]);
  }
  return { lines: base.value.map((v, i) => ({ value: v, change: moving[i], god: null, name: null })) };
}

export async function runLiuyao(payload) {
  const input = payload && typeof payload === 'object' ? payload : {};
  const warnings = [];
  const gear = input.liuyaoSettings && typeof input.liuyaoSettings === 'object' ? input.liuyaoSettings : null;
  const report = liuyaoSettingsReport(gear);
  const nongli = withYearGzByLunar(input.nongli && typeof input.nongli === 'object' ? input.nongli : {}, input.nongliParams, warnings);
  if (input.gua_name) {
    const named = namedLines(input);
    if (named.invalid) {
      return { lines: [], time_cast: false, current_gua: null, snapshot_text: '',
        data: { gua_name_invalid: named.invalid, settings_ignored: report.ignored, settings_invalid: report.invalid, warnings } };
    }
    input.lines = named.lines;
  }

  // 软件代摇（v3.15.0「随机起卦一律真随机」，上游 castRandomCase.randomInputsOf）：castMethod=yarrow 大衍蓍草（逐爻
  // yarrowYao：老阳 3/16 · 少阳 5/16 · 少阴 7/16 · 老阴 1/16）/ coins 三钱（逐爻 randYao：老阳老阴各 1/8），随机数取 vendored
  // trueRandom（系统随机源，取不到就报错）。起出的六爻按手动卦同形装卦、随结果回传——作 lines 传回即原样重开。
  const givenLines = Array.isArray(input.lines) && input.lines.length > 0;
  const randomCast = !givenLines && (input.castMethod === 'yarrow' || input.castMethod === 'coins');
  if (randomCast) {
    const draw = input.castMethod === 'yarrow' ? yarrowYao : randYao;
    input.lines = Array.from({ length: 6 }, () => { const y = draw(); return { value: y.value, change: !!y.change }; });
  }
  // 梅花那一份与时间起卦三项（v3.18.0）：取值不认识就连同候选报出来
  const mh = meihuaStateOf(input.meihua, splitMeihuaGear(gear).meihua);
  const invalidFields = [...mh.invalid];
  Object.keys(CAST_TIME_OPTIONS).forEach((k) => {
    if (input[k] !== undefined && input[k] !== null && !CAST_TIME_OPTIONS[k].includes(input[k])) { invalidFields.push({ field: k, value: input[k], allowed: CAST_TIME_OPTIONS[k] }); }
  });
  if (invalidFields.length) {
    return { lines: [], time_cast: false, current_gua: null, snapshot_text: '', data: { invalid_fields: invalidFields, warnings } };
  }
  const timeOpts = {
    yearBoundary: input.timeYear || 'lichun', leapMonth: input.timeLeap || 'same', dayRoll: input.timeDayRoll || 'none', ziShi: mh.state.settings.ziShi,
  };
  // 要填东西的起法：先成卦，再按手动卦同形装卦（castMethod 随卦记下，[梅花体用]「起法」行与应期都读它）
  let inputCast = null;
  if (!givenLines && !randomCast && [...MEIHUA_CAST_METHODS, ...PAD_CAST_METHODS].includes(input.castMethod) && input.castMethod !== 'time') {
    inputCast = castFromInput(input.castMethod, input.castInput, nongli, timeOpts);
    if (inputCast.error) {
      return { lines: [], time_cast: false, current_gua: null, snapshot_text: '', data: { cast_error: inputCast.error, warnings } };
    }
    input.lines = inputCast.lines.map((v, i) => ({ value: v, change: inputCast.moving.includes(i + 1) }));
  }
  // 卦：手动摇卦（lines 六爻俱全）按页面 state 同形（currentGua = Gua64 序、yao 自下而上、爻名取卦 yaoname）；
  // 否则以时起卦 = 上游无头路径 buildTimeGua(nongli)。
  const hasLines = Array.isArray(input.lines) && input.lines.length > 0;
  let gua = null;
  if (hasLines) {
    if (manualLines(input.lines)) {
      gua = manualGua(input.lines, nongli);
    }
  } else {
    gua = buildTimeGua(nongli, timeOpts);
  }
  if (gua && !gua.cast) {
    // 怎么起的随卦记（上游 buildSixyaoCaseFromLines 的 castInfo）：摇卦 / 蓍草记本法，直接给六爻的按给法记
    const label = ['coins', 'yarrow', 'toss', 'four'].includes(input.castMethod) ? input.castMethod : 'pick';
    gua.cast = inputCast ? inputCast.cast : castInfo(label, nongli, {});
  }
  const lines = gua ? gua.yao.map((y) => ({ value: y.value, change: !!y.change, god: y.god ?? null, name: y.name ?? null })) : [];
  const castOut = {
    lines,
    time_cast: !hasLines,
    cast_method: randomCast || inputCast ? input.castMethod : (input.gua_name ? 'gua_name' : (hasLines ? 'manual' : 'time')),
    current_gua: gua && Gua64[gua.currentGua] ? { index: gua.currentGua, name: Gua64[gua.currentGua].name } : null,
  };
  if (!gua) {
    return {
      ...castOut,
      snapshot_text: '',
      data: { settings_ignored: report.ignored, settings_invalid: report.invalid, warnings,
        time_cast_failed: !hasLines, lines_invalid: hasLines },
    };
  }

  // 齿轮判读设置注入：与上游同 —— 只在给了键时才叠 liuyaoSettings（regenerateSixyaoSnapshot:1753-1755）。
  const withMeihua = { ...gua, meihua: mh.state };
  const geared = gear && Object.keys(splitMeihuaGear(gear).liuyao).length ? { ...withMeihua, liuyaoSettings: mergeLiuyaoGearSettings({}, gear) } : withMeihua;
  // withGuaDesc（上游 main/snapshot.js）的取数在 Python：这里只做「回包 → st.guaDesc」的同一映射（fetchGuaDescByIds）。
  const guaDescIds = guaDescIdsOf(geared);
  const descResult = input.guaDescResult && typeof input.guaDescResult === 'object' ? input.guaDescResult : null;
  const st = descResult && guaDescIds
    ? { ...geared, guaDesc: { guaOrg: descResult[guaDescIds.guaOrg], guaRes: descResult[guaDescIds.guaRes], guaMiddle: descResult[guaDescIds.guaMiddle] } }
    : geared;
  const doctrine = await loadDoctrine();   // ensureLiuyaoDoctrineLoaded（:1735-1737）
  if (!doctrine) {
    warnings.push('六爻《断易天机》断语库未能载入：[占类断语] 缺「断语·占类门」摘要行（上游同样不阻断快照）。');
  }
  const settings = normalizeLiuyaoSettings(st.liuyaoSettings);
  const mhRead = analyzeMeihuaState(st);
  return {
    ...castOut,
    // 整份快照 = 上游 buildGuaSnapshotText(fields, st)（regenerateSixyaoSnapshot:1756），不再拼接、不裁段。
    snapshot_text: buildGuaSnapshotText(caseSnapshotFields(input.record), st),
    data: {
      gua_desc_ids: guaDescIds,
      gua_desc_applied: !!(st.guaDesc && Object.keys(st.guaDesc).some((k) => st.guaDesc[k])),
      // 实际生效的判读口径（归一后），供 Python 如实回执。
      settings: {
        school: settings.school, askType: settings.askType, yongOverride: settings.yongOverride,
        benming: settings.benming, tuChangsheng: settings.tuChangsheng, bianyaoScope: settings.bianyaoScope,
        fushen: settings.fushen, yuepoMode: settings.yuepoMode, shishen: settings.shishen, jinTuiTu: settings.jinTuiTu,
        tianshiSchool: settings.tianshiSchool, yearBoundary: settings.yearBoundary, guashen: settings.guashen,
        sixGods: settings.sixGods, yuqi: settings.yuqi, yingqi: settings.yingqi, doctrine: settings.doctrine,
        gufa: settings.gufa, yueLiushen: settings.yueLiushen, guirenFa: settings.guirenFa,
        shensha: settings.shensha, shenshaEx: settings.shenshaEx,
      },
      doctrine_loaded: !!doctrine,
      // 梅花的结论与起法演算（[梅花体用] / [梅花断语] / [梅花应期] 三段同一份分析），供结构化读取
      meihua: mhRead && !mhRead.pending ? {
        ben: mhRead.ben.name, bian: mhRead.bian.name, hu: { up: mhRead.hu.up, lo: mhRead.hu.lo },
        ti: { gua: mhRead.ti.gua, elem: mhRead.ti.elem, qi: mhRead.ti.qi }, yong: { gua: mhRead.rows[0].gua, elem: mhRead.rows[0].elem, rel: mhRead.rows[0].rel },
        verdict: mhRead.verdict.title, topic: { key: mhRead.topic.key, name: mhRead.topic.name }, settings: mh.state.settings, steps: mhRead.steps,
      } : null,
      settings_ignored: report.ignored,
      settings_invalid: report.invalid,
      warnings,
    },
  };
}
