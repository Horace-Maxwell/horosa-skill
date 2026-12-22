import { buildYanqinYanfaSnapshot } from '../vendor/yanqin/yanqinSnapshot.js';
import { YANQIN_PRESETS, YANQIN_OPTION_META } from '../vendor/yanqin/yanqinSchools.js';
import { getYanqinSettings, setYanqinSchool, setYanqinSwitch } from '../vendor/yanqin/yanqinStore.js';
import { STROKE_TO_YAO } from '../vendor/yanqin/chaiziEngine.js';
import { XIUYAO_IDX } from '../vendor/yanqin/xiuyaoEngine.js';

/**
 * 演禽「演法」五段（流派 / 起禽 / 择日 / 占卜 / 投胎）。
 *
 * 后端 `/xianqin/pan` 不产这些段——它们是上游前端 `yanqin/yanqinSnapshot.js` 按出生四数
 * （年月日时）本地推演出来的，与 kinastro 盘面互补。故走 JS 层，Python 只传拆分后的时间。
 *
 * payload: { year, month, day, hour, lunarMonth?, school?, woBi?, xunOffset?, monthVerse?,
 *            huoYaoVariant?, sansuo?, qinWuxing?, yanqinXiuyaoMing?, yanqinXiuyaoOther?,
 *            yanqinChaiziNum?, yanqinChaiziStrokes? }（hour 为 0-23 整点小时）
 *   后四键 = 上游挂载齿轮同名键：宿曜（本命宿 / 对方本命宿）与拆字（报数 / 笔顺），给了才多出 [演法·宿曜] / [演法·拆字]。
 * return : { text: '<[演法·流派] … 多段拼接文本>', data: { ok, settings } }
 *
 * 流派/开关：上游经 yanqinStore 模块级单例（localStorage 持久）读「当前流派」；headless 没有持久化，
 * 此前恒为池本理默认、六开关不可设（sync311 F7）。这里每次调用先按 school 套预设（applyPreset 覆盖全部
 * 开关——同一进程多次调用也不串味），再逐开关 setOption（偏离预设 → school 标 custom，上游同律）。
 * 取值一律锚到引擎自带词表（YANQIN_PRESETS / YANQIN_OPTION_META），不在词表里的值结构化报错、不回落。
 */
function applyYanqinSettings(payload) {
  const rawSchool = payload.school;
  const school = rawSchool === undefined || rawSchool === null || rawSchool === '' ? 'chibenli' : `${rawSchool}`;
  if (!YANQIN_PRESETS[school]) {
    return { error: { code: 'invalid_setting', message: `演法流派 ${school} 不存在`, details: { key: 'school', value: school, allowed: Object.keys(YANQIN_PRESETS) } } };
  }
  setYanqinSchool(school);
  for (const meta of YANQIN_OPTION_META) {
    let value = payload[meta.key];
    if (value === undefined || value === null || value === '') { continue; }
    const allowed = meta.options.map((o) => o.value);
    if (typeof allowed[0] === 'boolean') {
      if (value === 1 || value === '1' || value === 'true') { value = true; }
      if (value === 0 || value === '0' || value === 'false') { value = false; }
    }
    if (!allowed.includes(value)) {
      return { error: { code: 'invalid_setting', message: `演法开关 ${meta.key}=${value} 不在词表内`, details: { key: meta.key, value, allowed } } };
    }
    setYanqinSwitch(meta.key, value);
  }
  return { settings: { ...getYanqinSettings() } };
}

/** 宿曜 / 拆字两个子系统的输入 → buildYanqinYanfaSnapshot 的 override。缺一半或写错的报错，不让那一段悄悄不出。 */
function readSubsystems(payload) {
  const given = (key) => (payload[key] === undefined || payload[key] === null ? '' : `${payload[key]}`.trim());
  const fail = (key, value, message, allowed) => ({ error: { code: 'invalid_setting', message, details: { key, value, ...(allowed ? { allowed } : {}) } } });
  const override = {};
  const ming = given('yanqinXiuyaoMing');
  const other = given('yanqinXiuyaoOther');
  for (const [key, value] of [['yanqinXiuyaoMing', ming], ['yanqinXiuyaoOther', other]]) {
    if (value && XIUYAO_IDX[value] === undefined) { return fail(key, value, `${value} 不是宿曜二十七宿之一`, Object.keys(XIUYAO_IDX)); }
  }
  if (other && !ming) { return fail('yanqinXiuyaoOther', other, '只给了对方本命宿：两人相性还要 yanqinXiuyaoMing（自己的本命宿）'); }
  if (ming) { override.xiuyao = { ming, other }; }
  const num = given('yanqinChaiziNum');
  const strokes = given('yanqinChaiziStrokes').split(/[,，、\s]+/).filter(Boolean);
  const unknown = strokes.find((stroke) => !STROKE_TO_YAO[stroke]);
  if (unknown) { return fail('yanqinChaiziStrokes', unknown, `笔画「${unknown}」认不得`, Object.keys(STROKE_TO_YAO)); }
  if (strokes.length && !num) { return fail('yanqinChaiziStrokes', strokes.join(','), '只给了笔顺：拆字还要 yanqinChaiziNum（求测者报的数）'); }
  if (num) { override.chaizi = { num: Number(num), strokes: strokes.join(',') }; }
  return { override };
}

export function runYanqinYanfa(payload) {
  const input = payload && typeof payload === 'object' ? payload : {};
  const year = Number(input.year);
  const month = Number(input.month);
  const day = Number(input.day);
  const hour = Number(input.hour);
  if (!Number.isFinite(year) || !Number.isFinite(month) || !Number.isFinite(day)) {
    return { text: '', data: { ok: false, error: { code: 'invalid_datetime', message: 'yanqin_yanfa 需要可解析的 year/month/day。' } } };
  }
  const applied = applyYanqinSettings(input);
  if (applied.error) {
    return { text: '', data: { ok: false, error: applied.error } };
  }
  const subsystems = readSubsystems(input);
  if (subsystems.error) {
    return { text: '', data: { ok: false, error: subsystems.error } };
  }
  // 🔴 lunarMonth 必须透传：月禽与投胎都按**农历月**起（yanqinEngine monthQin/toutaiDu），
  // 引擎在域外（公元前 / 万年后，lunar-js 静默算错）只认调用方注入的 payload.lunarMonth，
  // 否则退公历月兜底 —— 而快照照常自信打出月禽与投胎度，不作任何标注。
  const lunarMonth = Number(input.lunarMonth);
  const raw = buildYanqinYanfaSnapshot({
    year,
    month,
    day,
    hour: Number.isFinite(hour) ? hour : 0,
    ...(Number.isFinite(lunarMonth) && lunarMonth > 0 ? { lunarMonth } : {}),
  }, subsystems.override) || '';
  // 上游这支写成行内 `[段名] 正文`（面板里一行一条），而 skill 的导出解析器要求段头**独占一行**
  // ——同行写法会被整体误解析成一个空标题段，段虽在文本里却全部报 missing。这里只在段头后断行，
  // 正文逐字不动，快照仍与上游同源。
  const text = raw.replace(/^(\[[^\]]+\])[ \t]+/gm, '$1\n');
  return { text, data: { ok: true, settings: applied.settings } };
}
