// 大六壬 headless 工具 —— 起课核（天地盘 / 四课 / 三传）与 AI 快照全部走 vendored 上游
// vendor/liureng/LiuRengMain.js（buildLiuRengCastOverride / buildLiuRengLayout / buildKeData /
// buildSanChuanData / buildLiuRengSnapshotText），与主六壬页、六壬择时扫描（liurengZeriScanEngine）
// 同一函数族：主排盘一修，这里自动跟，零第二实现。
//
// v3.11.x 同步（sanshi chunk F5）之前，本文件自带一份手写起课核（SanChuanBuilder）+ 手写快照 builder：
// 行格式停在老版（上游早已 GFM 表化）、[十二长生]/[大格]/[小局]/[参考]/[概览] 恒为占位，
// 起课法 26 法 / 换将 / 分昼夜 / 涉害取舍 / 阴阳系 / 十二长生五行 / 贵人 3·4 统统无入口；
// 断卦层 refCtx 曾走另一份手抄的参考上下文（三参 buildSanChuanData，不认涉害口径；v3.18.0 同步时已删）——
// 同一张课两套三传。现在一律交给上游：口径参数只在这里做**词表校验**（锚到上游自带的
// LIURENG_PAGE_SETTINGS / QI_METHODS，不手抄），认不出的值报结构化错误而不静默回落缺省。
import * as LRConst from '../vendor/liureng/LRConst.js';
import { resolveZhangShengKey, ZHANGSHENG_GANS } from '../vendor/liureng/LRZhangSheng.js';
import {
  QI_METHODS,
  LIURENG_PAGE_SETTINGS,
  buildLiuRengCastOverride,
  computeQiXY,
  buildLiuRengLayout,
  buildKeData,
  buildSanChuanData,
  buildLiuRengSnapshotText,
} from '../vendor/liureng/LiuRengMain.js';
// 上游 v3.12.0 把 LiuRengMain 的纯逻辑拆进 main/*.js；这两个没在 LiuRengMain 重导出，直接从子模块取。
import { liurengBenmingXingnian } from '../vendor/liureng/main/panData.js';
import { birthAfterCast, getSolarYearFromField, resolveDisplayRunYear } from '../vendor/liureng/main/birthRunYear.js';
import { parseDateParts } from '../vendor/bazi/dateStrSafe.js';
import { buildLocalBaziResult } from '../vendor/bazi/baziLunarLocal.js';
import { validateSettingValue } from '../vendor/utils/pageSettingsStore.js';
import { formatTimeLikeDateTime } from '../shared/fields.js';

// 贵人体系显示名：与上游 buildLiuRengSnapshotText 的 [起盘信息]「贵人体系」行同序同字
// （LiuRengMain.js:4391，GuiRengs 下标 0–4）。只用于 data.layout 的回显字段，快照行由上游 builder 自产。
const GUIREN_LABELS = ['六壬法贵人', '遁甲法贵人', '星占法贵人', '甲戊兼牛羊', '干合阳阴贵'];
// 十二长生五行合法值 = vendored LRConst.WuXing 的五行（不手抄，test/handcopy.mjs 守）。
const WUXING = LRConst.WuXing.map((w) => w.elem);
// 上游 v3.16.0 十二长生取法：'auto'（随日干五行，缺省）/ 'auto_gan'（随日干本身 · 十干长生，阳顺阴逆，《三命通会》卷二）/
// 手选五行 / 手选天干（LRZhangSheng.resolveZhangShengKey 单源）。
const ZHANGSHENG_CHOICES = ['auto', 'auto_gan', ...WUXING, ...ZHANGSHENG_GANS];
// 需逐课输入的三法（上游 LiuRengMain.js:3900 QI_METHODS_NEEDING_INPUT）：缺输入时上游 computeQiXY 静默回落正时，
// headless 没有「先选法再填数」的交互，缺输入即报错。
const NEEDS_ZHI = ['xuanshi'];
const NEEDS_NUM = ['yanshu', 'baoshu'];
// 起课口径键：上游 LIURENG_PAGE_SETTINGS 的 schema 键（castMethod 另按 QI_METHODS 全 26 法校验——
// 页面设置只存不需逐课输入的 23 法，选时/演数/报数同样合法）。
const CAST_KEYS = ['castMethod', 'yueJiangMethod', 'fenZhouYe', 'seHaiMethod', 'seHaiBoundary', 'shiRuKe',
  'yearShenShaSort', 'yinyangSystem', 'tuWangShuai'];
// timeAlg 由 Python 侧校验并随 /liureng/gods 请求下发（起课时柱）；此处只放行，不参与 JS 计算。
const INPUT_KEYS = ['xuanShiZhi', 'yanShuNum', 'wuxing', 'timeAlg'];

function branchOf(value) {
  const match = `${value || ''}`.match(/[子丑寅卯辰巳午未申酉戌亥]/);
  return match ? match[0] : '';
}

function stemOf(value) {
  const match = `${value || ''}`.match(/[甲乙丙丁戊己庚辛壬癸]/);
  return match ? match[0] : '';
}

function valueText(value) {
  if (value === undefined || value === null || value === '') {
    return '';
  }
  if (typeof value === 'object') {
    return `${value.ganzi || value.cell || ''}`;
  }
  return `${value}`;
}

export function normalizeChart(payload) {
  const chart = payload.chart && payload.chart.chart ? payload.chart.chart : payload.chart;
  const liureng = payload.liureng || {};
  const chartObj = chart && typeof chart === 'object' ? { ...chart } : {};
  chartObj.nongli = {
    ...(liureng.nongli || {}),
    ...(chartObj.nongli || {}),
  };
  if (!chartObj.nongli.dayGanZi && liureng.fourColumns && liureng.fourColumns.day) {
    chartObj.nongli.dayGanZi = valueText(liureng.fourColumns.day.ganzi || liureng.fourColumns.day);
  }
  if (!chartObj.nongli.time && liureng.fourColumns && liureng.fourColumns.time) {
    chartObj.nongli.time = valueText(liureng.fourColumns.time.ganzi || liureng.fourColumns.time);
  }
  if (chartObj.isDiurnal === undefined || chartObj.isDiurnal === null) {
    chartObj.isDiurnal = payload.isDiurnal !== undefined && payload.isDiurnal !== null ? !!payload.isDiurnal : true;
  }
  return chartObj;
}

function invalid(field, value, allowed, message) {
  return {
    ok: false,
    error: {
      code: 'invalid_option',
      field,
      value,
      allowed,
      message: message || `大六壬 ${field} 取值无效：${JSON.stringify(value)}（可选：${(allowed || []).join(' / ')}）`,
    },
  };
}

function toBool(value) {
  if (value === true || value === 1 || value === '1' || value === 'true') return true;
  if (value === false || value === 0 || value === '0' || value === 'false') return false;
  return undefined;
}

// 起课口径：payload.options（MCP 声明入口）与顶层同名键（三式合一子盘 / 历史调用）双读，options 优先。
// 返回 {ok, castOpts, guirengType, wuxing}；认不出的值 → {ok:false, error}（Python 侧转 ToolValidationError）。
export function resolveLiurengOptions(payload) {
  const src = payload && typeof payload === 'object' ? payload : {};
  const opts = src.options && typeof src.options === 'object' ? src.options : {};
  const pick = (key) => (opts[key] !== undefined && opts[key] !== null && opts[key] !== '' ? opts[key]
    : (src[key] !== undefined && src[key] !== null && src[key] !== '' ? src[key] : undefined));
  const schema = LIURENG_PAGE_SETTINGS.schema;
  const castOpts = {};
  for (const key of CAST_KEYS) {
    let value = pick(key);
    if (value === undefined) continue;
    if (key === 'castMethod') {
      const allowed = QI_METHODS.map((m) => m.key);
      if (allowed.indexOf(value) < 0) return invalid(key, value, allowed);
    } else if (key === 'shiRuKe') {
      const b = toBool(value);
      if (b === undefined) return invalid(key, value, ['true', 'false']);
      value = b;
    } else if (!validateSettingValue(schema[key], value).ok) {
      return invalid(key, value, schema[key].oneOf);
    }
    castOpts[key] = value;
  }
  const method = castOpts.castMethod || 'zheng';
  if (NEEDS_ZHI.indexOf(method) >= 0) {
    const zhi = pick('xuanShiZhi');
    if (LRConst.ZiList.indexOf(zhi) < 0) {
      return invalid('xuanShiZhi', zhi, LRConst.ZiList, '起课法「选时·事发之时」需要 xuanShiZhi（事发之时地支，子…亥）。');
    }
    castOpts.xuanShiZhi = zhi;
  }
  if (NEEDS_NUM.indexOf(method) >= 0) {
    const num = pick('yanShuNum');
    if (!/^-?\d+$/.test(`${num === undefined ? '' : num}`.trim())) {
      return invalid('yanShuNum', num, ['整数'], `起课法「${method === 'baoshu' ? '报数/端法' : '演数'}」需要 yanShuNum（整数）。`);
    }
    castOpts.yanShuNum = `${num}`.trim();
  }
  const guirengRaw = pick('guirengType');
  const guirengType = guirengRaw === undefined ? schema.guireng.def : Number(guirengRaw);
  if (!validateSettingValue(schema.guireng, guirengType).ok) {
    return invalid('guirengType', guirengRaw, schema.guireng.oneOf);
  }
  const wuxing = pick('wuxing');
  if (wuxing !== undefined && ZHANGSHENG_CHOICES.indexOf(wuxing) < 0) {
    return invalid('wuxing', wuxing, ZHANGSHENG_CHOICES);
  }
  for (const key of Object.keys(opts)) {
    if (CAST_KEYS.indexOf(key) < 0 && INPUT_KEYS.indexOf(key) < 0 && key !== 'guirengType' && key !== 'zhanCategory') {
      return invalid(key, opts[key], [...CAST_KEYS, ...INPUT_KEYS, 'guirengType', 'zhanCategory'], `大六壬 options 含未知键「${key}」（可用键：${[...CAST_KEYS, ...INPUT_KEYS, 'guirengType', 'zhanCategory'].join(' / ')}）。`);
    }
  }
  return { ok: true, castOpts, guirengType, wuxing };
}

function parseYearAd(dateText, adValue) {
  const m = `${dateText || ''}`.trim().match(/^(-?\d{1,6})-(\d{1,2})-(\d{1,2})/);
  if (!m) return null;
  const raw = parseInt(m[1], 10);
  const ad = Number(adValue) === -1 || raw < 0 ? -1 : 1;
  return { year: Math.abs(raw), ad, month: parseInt(m[2], 10), date: parseInt(m[3], 10) };
}

// 上游行年 / 本命（utils/runYear，v3.18.0 起立春换年）要看到日与时刻：立春前出生归上一个干支年。
function castFieldsOf(dateText, timeText, zone, adValue, lon) {
  const day = parseYearAd(dateText, adValue);
  if (!day) return null;
  const clock = `${timeText || ''}`.trim();
  return {
    date: { value: { ...day, zone: zone || '+08:00' } },
    ...(clock ? { time: { value: { format: () => formatTimeLikeDateTime(clock) } } } : {}),
    ...(lon ? { lon: { value: lon } } : {}),
  };
}

function genderValue(value) {
  if (value === true || value === 1 || value === '1' || value === '男') return 1;
  if (value === false || value === 0 || value === '0' || value === '女') return 0;
  return undefined;
}

// skill 扩展（上游无此入口：LiuRengMain.js 里 `params.yue = yue` 早已注释掉）：显式 yue = 月将，替代星历月将；
// 起课法照常作用于它（X/Y 同 computeQiXY），其余覆盖口径（分昼夜 / 涉害 / 阴阳系）沿用 castOverride。
function applyExplicitYue(chartObj, castOpts, castOverride, explicitYue) {
  const castMethod = castOpts.castMethod || 'zheng';
  const xy = computeQiXY(castMethod, chartObj, explicitYue, castOpts);
  const tFallback = chartObj.nongli && chartObj.nongli.time ? chartObj.nongli.time.substr(1) : '';
  const base = castOverride || {};
  return {
    yue: LRConst.ZiList.indexOf(xy.X) >= 0 ? xy.X : explicitYue,
    timeZhi: LRConst.ZiList.indexOf(xy.Y) >= 0 ? xy.Y : tFallback,
    isDiurnal: base.isDiurnal,
    actualYue: explicitYue,
    seHaiOpts: base.seHaiOpts || {
      method: castOpts.seHaiMethod || 'app',
      boundary: castOpts.seHaiBoundary || 'app',
      shiRuKe: !!castOpts.shiRuKe,
    },
    yinyangSystem: base.yinyangSystem || (castOpts.yinyangSystem === 'yinyang' ? 'yinyang' : 'danmu'),
  };
}

// 问测人出生（星阙 v3.15.0 挂载设置 querentBirth / querentGender，六壬 / 金口诀）：没有存档行年时，行年与本命支
// 都走上游 utils/runYear 那一份（v3.18.0 起按干支年数、立春换年；出生晚于起课 = 没有行年）、出生年柱按本地八字引擎（正午）——
// 交给起课法「本命 / 行年」各档、[行年] 段与金口诀属相 / 虚岁。逐行移植上游 utils/aiAnalysisContext/regenCase.js
// querentRunYearOf（该文件拖着整个无头重算树，不 vendor）；guaDateText = 起课日期（上游 record.divTime || record.birth）。
// 已有行年（行年盘 / 调用方给了 runyear）或没给出生 → null（上游同）。
const dayField = (d, zone) => ({ value: { year: Math.abs(d.year), ad: d.year < 0 ? -1 : 1, month: d.month, date: d.day, zone: zone || '+08:00' } });

/** 问测人出生晚于起课：没有行年（上游在那一格写「出生晚于起课」）——回给 Python 说明，不许一声不吭少一段。 */
export function querentBornAfterCast(guaDateText, zone, p) {
  const bp = parseDateParts(p && p.querentBirth);
  const gp = parseDateParts(`${guaDateText || ''}`);
  return !!bp && !!gp && birthAfterCast({ date: dayField(bp, zone) }, { date: dayField(gp, zone) });
}

export function querentRunYearOf(guaDateText, zone, p) {
  const bp = parseDateParts(p && p.querentBirth);
  if (!bp || bp.year < 1 || (p && p.runyear)) return null;
  const gp = parseDateParts(`${guaDateText || ''}`);
  if (!gp) return null;
  const g = p.querentGender === 'female' || `${p.querentGender}` === '0' ? 0 : 1;
  const birthF = { date: dayField(bp, zone), gender: { value: g } };
  const guaF = { date: dayField(gp, zone) };
  const runyear = resolveDisplayRunYear(null, birthF, guaF);
  if (!runyear) return null;
  let birthGanZi = '';
  try {
    const r = buildLocalBaziResult({ date: `${bp.year}-${`${bp.month}`.padStart(2, '0')}-${`${bp.day}`.padStart(2, '0')}`, time: '12:00:00', zone: zone || '+08:00', gender: g });
    birthGanZi = (r && r.bazi && r.bazi.fourColumns && r.bazi.fourColumns.year && r.bazi.fourColumns.year.ganZhi) || '';
  } catch (e) { birthGanZi = ''; }
  const bx = liurengBenmingXingnian(birthF, runyear);
  return { runyear: { ...runyear, birthGanZi }, benmingZhi: bx.benmingZhi, xingnianZhi: bx.xingnianZhi };
}

export function runLiureng(payload) {
  const resolved = resolveLiurengOptions(payload);
  if (!resolved.ok) {
    return { data: { ok: false, error: resolved.error }, snapshot_text: '' };
  }
  const { castOpts, guirengType } = resolved;
  const liureng = payload.liureng || {};
  const chartObj = normalizeChart(payload);
  // 起课时刻（行年盘 = guaDate/guaTime；正盘 = date/time）：月将换将的岁差年与快照 [起盘信息] 的「日期」行都按它取。
  const keDate = payload.guaDate || payload.date || '';
  const querent = querentRunYearOf(keDate, payload.guaZone || payload.zone, payload);
  const runyear = querent ? querent.runyear : (payload.runyear || null);
  // 上游 genGodsParams / genRunYearParams 取 format('HH:mm:ss')（LiuRengMain.js:643 / :629，v3.14.0 起不再把时刻降到分钟）。
  const keTime = formatTimeLikeDateTime(payload.guaTime || payload.time || '');
  const keYear = parseYearAd(keDate, payload.guaAd ?? payload.ad);
  const solarYear = keYear ? getSolarYearFromField({ value: keYear }) : NaN;
  // 本命支 / 行年支（第九~十二客、本命 / 行年加时）：上游 liurengBenmingXingnian 按问测人出生公历年 + 行年干支取。
  // 正盘无单独出生档时同上游缺省「问测人 = 起课档」（buildBirthFields(this.props.fields)：年月日时与经度一起带，立春换年要用）。
  // 给了问测人出生：本命 / 行年支取它推出的那一对（上游 p.benmingZhi || qr.benmingZhi —— skill 不收调用方直给的两支）。
  const birthFields = castFieldsOf(payload.date, payload.time, payload.zone, payload.ad, payload.lon);
  // 行年盘（guaDate = 起课、date = 出生）：出生晚于起课就没有行年（上游不排、写明缘由）。后端照样回一个，不许当真。
  const castFields = payload.guaDate ? castFieldsOf(payload.guaDate, payload.guaTime, payload.guaZone || payload.zone, payload.guaAd, payload.guaLon || payload.lon) : null;
  if (castFields && birthFields && payload.runyear && birthAfterCast(birthFields, castFields)) {
    return { data: { ok: false, error: { field: 'guaDate', value: payload.guaDate, allowed: `on or after the birth date ${payload.date}`,
      message: `出生（${payload.date}）晚于起课（${payload.guaDate}）：没有行年可排。请核对两个日期——date 是出生，guaDate 是起课。` } }, snapshot_text: '' };
  }
  const bx = querent
    ? { benmingZhi: querent.benmingZhi, xingnianZhi: querent.xingnianZhi }
    : liurengBenmingXingnian(birthFields, runyear);
  const fullCastOpts = {
    ...castOpts,
    ...(Number.isFinite(solarYear) ? { solarYear } : {}),
    benmingZhi: bx.benmingZhi,
    xingnianZhi: bx.xingnianZhi,
    zhanCategory: payload.zhanCategory || (payload.options && payload.options.zhanCategory) || undefined,
  };
  // 调用方已算好的 castOverride（三式合一六壬层同款 P0 入口，上游 buildLiuRengSnapshotText 第 8 参）直接用。
  let castOverride = payload.castOverride && typeof payload.castOverride === 'object'
    ? payload.castOverride
    : buildLiuRengCastOverride(chartObj, fullCastOpts);
  const explicitYue = branchOf(payload.yue);
  if (explicitYue && chartObj.nongli) {
    castOverride = applyExplicitYue(chartObj, fullCastOpts, castOverride, explicitYue);
  }
  const layout = buildLiuRengLayout(chartObj, guirengType, castOverride);
  const ke = buildKeData(layout, chartObj);
  const sanChuan = buildSanChuanData(layout, ke.raw, chartObj, castOverride);
  // 十二长生五行：上游缺省 = 日干五行（LiuRengMain 起课回包按日干重置，wuxingUserSet 才保留手选）。
  const dayGan = stemOf(chartObj.nongli && chartObj.nongli.dayGanZi);
  const wuxing = resolveZhangShengKey(resolved.wuxing, dayGan, LRConst.GanZiWuXing[dayGan]) || '';
  // timeAlg 随起课参数进 builder（上游 v3.13.0 main/snapshot.js:20-26：=1 时 [起盘信息] 出「时间算法：直接时间」
  // 与 nongli.clockTime「钟表时」两行；页面 genGodsParams / 无头 requestLiurengGods 都带它）。键缺省 = 0 真太阳时。
  const optTimeAlg = payload.options && typeof payload.options === 'object' ? payload.options.timeAlg : undefined;
  const rawTimeAlg = optTimeAlg !== undefined && optTimeAlg !== null && optTimeAlg !== '' ? optTimeAlg : payload.timeAlg;
  const params = {
    date: keDate,
    time: keTime,
    zone: payload.guaZone || payload.zone || '',
    lon: payload.guaLon || payload.lon || '',
    lat: payload.guaLat || payload.lat || '',
    timeAlg: rawTimeAlg === 1 || rawTimeAlg === '1' ? 1 : 0,
  };
  const snapshot_text = buildLiuRengSnapshotText(
    params,
    liureng,
    runyear,
    chartObj,
    guirengType,
    wuxing,
    genderValue(payload.gender),
    { ...fullCastOpts, castOverride: castOverride || undefined },
  );
  const data = {
    layout: layout ? { ...layout, guirengType, guirengLabel: GUIREN_LABELS[guirengType] || '' } : null,
    ke,
    sanChuan,
    panStyleName: layout ? `${layout.yue}将加${layout.timezi}时` : '',
    castOptions: fullCastOpts,
    castOverride: castOverride || null,
    zhangshengElem: wuxing,
    runtime_note: 'local_headless_liureng',
    querent_born_after_cast: querentBornAfterCast(keDate, payload.guaZone || payload.zone, payload),
  };
  return { data, snapshot_text };
}
