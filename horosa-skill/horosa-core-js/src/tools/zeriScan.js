// zeriScan — 上游 v3.10.0「择日十技法」里六个 **本地扫描** 成员的统一入口：
// 黄历择吉 / 八字择时 / 太乙择时 / 紫微择时 / 六壬择时 / 三式合一择时。
//
// 为什么一个文件而不是六个：这六个引擎的 API 是逐字同形的 —— `scanX(args)` /
// `compileXTree(tree)` / `explainXAt({geoParams, options, tree, t})` / `X_MAX_TOTAL_HITS` /
// `X_MAX_SPAN_DAYS_TOTAL` / `buildXZeriSnapshotExtra({cfg, geo, natal, tree, results, truncated})`，
// 因为它们共享同一个 `makeHourlyScanEngine`。复制六份近似代码 = 复制六份同样的坑：
// 尤其是下面那条「编译树 vs UI 树」——qimenzeri 上踩过一次，传错的后果不是报错而是
// **一个看起来合理的零命中结果**。一份实现，一处修好，六个技法同时受益。
//
// 零 HTTP：与 qimenzeri 同一条 AGENTS §4 分工 —— 展示盘仍由 Python 侧走各自后端铸，
// 只有区间**搜索**在本地跑（后端没有范围扫描端点，一个月窗口是数万次单点往返）。
import {
  scanHuangli, explainHuangliAt, HUANGLI_MAX_TOTAL_HITS, HUANGLI_MAX_SPAN_DAYS_TOTAL,
} from '../vendor/divination/zeri/huangliZeriScanEngine.js';
import { compileHuangliTree, HUANGLI_CONDITION_TYPES } from '../vendor/divination/zeri/huangliZeriConditionTypes.js';
import { buildHuangliZeriSnapshotExtra } from '../vendor/divination/zeri/huangliZeriSnapshot.js';

import {
  scanBazi, explainBaziAt, BAZI_MAX_TOTAL_HITS, BAZI_MAX_SPAN_DAYS_TOTAL,
} from '../vendor/divination/zeri/baziZeriScanEngine.js';
import { compileBaziTree, BAZI_CONDITION_TYPES } from '../vendor/divination/zeri/baziZeriConditionTypes.js';
import { buildBaziZeriSnapshotExtra } from '../vendor/divination/zeri/baziZeriSnapshot.js';

import {
  scanTaiyi, explainTaiyiAt, TAIYI_MAX_TOTAL_HITS, TAIYI_MAX_SPAN_DAYS_TOTAL,
} from '../vendor/divination/zeri/taiyiZeriScanEngine.js';
import { compileTaiyiTree, TAIYI_CONDITION_TYPES } from '../vendor/divination/zeri/taiyiZeriConditionTypes.js';
import { buildTaiyiZeriSnapshotExtra } from '../vendor/divination/zeri/taiyiZeriSnapshot.js';

import {
  scanZiwei, explainZiweiAt, ZIWEI_MAX_TOTAL_HITS, ZIWEI_MAX_SPAN_DAYS_TOTAL,
} from '../vendor/divination/zeri/ziweiZeriScanEngine.js';
import { compileZiweiTree, ZIWEI_CONDITION_TYPES } from '../vendor/divination/zeri/ziweiZeriConditionTypes.js';
import { buildZiweiZeriSnapshotExtra } from '../vendor/divination/zeri/ziweiZeriSnapshot.js';

import {
  scanLiureng, explainLiurengAt, LIURENG_MAX_TOTAL_HITS, LIURENG_MAX_SPAN_DAYS_TOTAL,
} from '../vendor/divination/zeri/liurengZeriScanEngine.js';
import { compileLiurengTree, LIURENG_CONDITION_TYPES } from '../vendor/divination/zeri/liurengZeriConditionTypes.js';
import { buildLiurengZeriSnapshotExtra } from '../vendor/divination/zeri/liurengZeriSnapshot.js';

import {
  scanSanshi, explainSanshiAt, SANSHI_MAX_TOTAL_HITS, SANSHI_MAX_SPAN_DAYS_TOTAL,
} from '../vendor/divination/zeri/sanshiZeriScanEngine.js';
import { compileSanshiTree, SANSHI_CONDITION_TYPES } from '../vendor/divination/zeri/sanshiZeriConditionTypes.js';
import { buildSanshiZeriSnapshotExtra } from '../vendor/divination/zeri/sanshiZeriSnapshot.js';
import { splitSanshiOptions } from '../vendor/divination/zeri/sanshiOptionSplit.js';
import {
  BAZI_PAGE_SCAN_KEYS, BAZI_PAGE_FACTORY, ZIWEI_PAGE_SCAN_KEYS, LIURENG_PAGE_SCAN_KEYS, TAIYI_PAGE_SCAN_KEYS, pickKeys,
} from '../vendor/divination/zeri/zeriPageCalibre.js';

const PAGE_SCAN_KEYS = { ziweizeri: ZIWEI_PAGE_SCAN_KEYS, liurengzeri: LIURENG_PAGE_SCAN_KEYS, taiyizeri: TAIYI_PAGE_SCAN_KEYS };

// 晚子时「双盘」是本命人工比对用的，紫微扫描按跟随全局起盘（ziweiZeriScanEngine ziweiScanCalcArgs）→ 展示盘也写成跟随全局。
function pageOptionsOf(technique, options) {
  const out = pickKeys(options, PAGE_SCAN_KEYS[technique]);
  if (technique === 'ziweizeri' && out.lateZi === 'dual') { out.lateZi = 'global'; }
  return out;
}

// 八字择时扫描实际吃的内嵌八字页键值：给了用给的、没给 = 出厂值（baziScanParams / computeBaziScanPan 同缺省）。
function baziPageOptions(options) {
  const out = {};
  BAZI_PAGE_SCAN_KEYS.forEach((key) => {
    const value = options && options[key];
    out[key] = value !== undefined && value !== null && value !== '' ? value : BAZI_PAGE_FACTORY[key];
  });
  return out;
}

// 七政 / 印度择时：判定与区间搜索都在 astropy 后端（swisseph 直连分钟粒度），JS 侧只剩排版。
// 所以它们只有 ConditionTypes（供 compile 校验，与后端求值器同源词表）+ Snapshot，没有 ScanEngine。
import { compileQizhengTree, QIZHENG_CONDITION_TYPES } from '../vendor/divination/zeri/qizhengZeriConditionTypes.js';
import { buildQizhengZeriSnapshotExtra } from '../vendor/divination/zeri/qizhengZeriSnapshot.js';
import { compileIndiaTree, INDIA_CONDITION_TYPES } from '../vendor/divination/zeri/indiaZeriConditionTypes.js';
import { buildIndiaZeriSnapshotExtra } from '../vendor/divination/zeri/indiaZeriSnapshot.js';
import { zeriRowOpts, explainAtFromList } from './zeriSnapshotOpts.js';
import { checkConditionValues, invalidValuesMessage, structuralMessage } from './zeriParamCheck.js';
import { readConditionTree } from './zeriTree.js';
import { invalidOptionsMessage, readZeriOptions } from './zeriOptions.js';
import { natalConditionLabels, resolveIndiaNatal, resolveZeriNatal } from './zeriNatal.js';

// 每个技法把它自己的四件套（编译 / 扫描 / 单点判读 / 快照）报到这里。`hourly` 标记区分
// 黄历（日粒度，`scanHuangli({cfg, tree, …})`，不吃 geo/options）与其余五个（时辰粒度，
// 共享 `makeHourlyScanEngine`，吃 `{cfg, geoParams, options, tree, limits}`）。
export const ZERI_TECHNIQUES = {
  huanglizeri: {
    label: '黄历择吉',
    hourly: false,
    compile: compileHuangliTree, registry: HUANGLI_CONDITION_TYPES,
    scan: scanHuangli,
    explainAt: explainHuangliAt,
    snapshot: buildHuangliZeriSnapshotExtra,
    limits: { max_hits: HUANGLI_MAX_TOTAL_HITS, max_span_days: HUANGLI_MAX_SPAN_DAYS_TOTAL },
  },
  bazizeri: {
    label: '八字择时',
    hourly: true,
    compile: compileBaziTree, registry: BAZI_CONDITION_TYPES,
    scan: scanBazi,
    explainAt: explainBaziAt,
    snapshot: buildBaziZeriSnapshotExtra,
    limits: { max_hits: BAZI_MAX_TOTAL_HITS, max_span_days: BAZI_MAX_SPAN_DAYS_TOTAL },
  },
  taiyizeri: {
    label: '太乙择时',
    hourly: true,
    compile: compileTaiyiTree, registry: TAIYI_CONDITION_TYPES,
    scan: scanTaiyi,
    explainAt: explainTaiyiAt,
    snapshot: buildTaiyiZeriSnapshotExtra,
    limits: { max_hits: TAIYI_MAX_TOTAL_HITS, max_span_days: TAIYI_MAX_SPAN_DAYS_TOTAL },
  },
  ziweizeri: {
    label: '紫微择时',
    hourly: true,
    compile: compileZiweiTree, registry: ZIWEI_CONDITION_TYPES,
    scan: scanZiwei,
    explainAt: explainZiweiAt,
    snapshot: buildZiweiZeriSnapshotExtra,
    limits: { max_hits: ZIWEI_MAX_TOTAL_HITS, max_span_days: ZIWEI_MAX_SPAN_DAYS_TOTAL },
  },
  liurengzeri: {
    label: '六壬择时',
    hourly: true,
    compile: compileLiurengTree, registry: LIURENG_CONDITION_TYPES,
    scan: scanLiureng,
    explainAt: explainLiurengAt,
    snapshot: buildLiurengZeriSnapshotExtra,
    limits: { max_hits: LIURENG_MAX_TOTAL_HITS, max_span_days: LIURENG_MAX_SPAN_DAYS_TOTAL },
  },
  sanshizeri: {
    label: '三式合一择时',
    hourly: true,
    compile: compileSanshiTree, registry: SANSHI_CONDITION_TYPES,
    scan: scanSanshi,
    explainAt: explainSanshiAt,
    snapshot: buildSanshiZeriSnapshotExtra,
    limits: { max_hits: SANSHI_MAX_TOTAL_HITS, max_span_days: SANSHI_MAX_SPAN_DAYS_TOTAL },
  },
};

// 后端扫描的两个成员：只暴露 compile（本地先校验，错在 skill 侧就报掉，不浪费一次远端往返）
// 与 snapshot（排版）。scan 由 Python 直接打 /qizhengelectionscan|/indiaelectionscan。
export const ZERI_REMOTE_TECHNIQUES = {
  qizhengzeri: { label: '七政择时', compile: compileQizhengTree, registry: QIZHENG_CONDITION_TYPES, snapshot: buildQizhengZeriSnapshotExtra },
  indiazeri: { label: '印度择时（Muhurta）', compile: compileIndiaTree, registry: INDIA_CONDITION_TYPES, snapshot: buildIndiaZeriSnapshotExtra },
};

export async function runZeriScanRemote(payload) {
  const input = payload && typeof payload === 'object' ? payload : {};
  const technique = `${input.technique || ''}`;
  const spec = ZERI_REMOTE_TECHNIQUES[technique];
  if (!spec) {
    return fail(technique, `${input.action || 'snapshot'}`, 'unknown_technique',
      `未知后端择日技法 ${technique || '(空)'}；可用：${Object.keys(ZERI_REMOTE_TECHNIQUES).join(' / ')}。`);
  }
  const action = `${input.action || 'snapshot'}`;
  if (action === 'compile') {
    const tree = input.tree && typeof input.tree === 'object' ? input.tree : null;
    if (!tree) { return fail(technique, action, 'missing_conditions', '未提供择时条件树（conditions）。'); }
    // 后端求值器对界外值同样落缺省分支：取值预检在本地先做（审计 S-01）。
    const checked = checkConditionValues(spec.registry, tree);
    if (checked.structural.length) {
      return fail(technique, action, 'invalid_conditions', structuralMessage(checked.structural), { structural: checked.structural, example: checked.example });
    }
    if (checked.invalid.length) {
      return fail(technique, action, 'invalid_conditions', invalidValuesMessage(checked.invalid), { invalid: checked.invalid });
    }
    const setting = readZeriOptions(technique, input.options || {}, input.given_options, input.also_options);
    if (setting.invalid.length) { return fail(technique, action, 'invalid_options', invalidOptionsMessage(setting.invalid), { invalid: setting.invalid }); }
    const person = technique === 'indiazeri' ? resolveIndiaNatal(input.natal, natalConditionLabels(spec.registry, checked.tree)) : {};
    if (person.error) { return fail(technique, action, 'invalid_natal', person.error); }
    try {
      return {
        tool: 'zeri_scan_remote', technique, action, snapshot_text: '',
        data: {
          ok: true, compiled: spec.compile(checked.tree), ...(setting.notes.length ? { option_notes: setting.notes } : {}), ...(person.natal ? { natal: person.natal } : {}),
          ...(checked.notes.length ? { condition_notes: checked.notes } : {}),
        },
      };
    } catch (error) {
      return fail(technique, action, 'invalid_conditions', `${(error && error.message) || error}`);
    }
  }
  const snapshot_text = spec.snapshot({
    cfg: input.cfg && typeof input.cfg === 'object' ? input.cfg : {},
    geo: input.geo && typeof input.geo === 'object' ? input.geo : {},
    tree: readConditionTree(spec.registry, input.tree).tree,
    results: input.results || null,
    truncated: !!input.truncated,
    // [Q-452/Q-453] 清单上限 + 前 N 行判读树（判读由 Python 按上游 prefetchSnapshotExplains 预取、按行序交来）。
    ...zeriRowOpts(input),
    explainAt: explainAtFromList(input.explains),
  }) || '';
  return { tool: 'zeri_scan_remote', technique, action, data: { ok: !!snapshot_text }, snapshot_text };
}

function fail(technique, action, code, message, details) {
  return {
    tool: 'zeri_scan',
    technique,
    action,
    data: { ok: false, error: { code, message, ...(details ? { details } : {}) } },
    snapshot_text: '',
  };
}

export async function runZeriScan(payload) {
  const input = payload && typeof payload === 'object' ? payload : {};
  const technique = `${input.technique || ''}`;
  const spec = ZERI_TECHNIQUES[technique];
  if (!spec) {
    return fail(technique, `${input.action || 'scan'}`, 'unknown_technique',
      `未知择日技法 ${technique || '(空)'}；可用：${Object.keys(ZERI_TECHNIQUES).join(' / ')}。`);
  }
  const action = `${input.action || 'scan'}`;
  const cfg = input.cfg && typeof input.cfg === 'object' ? input.cfg : {};
  const geo = input.geo && typeof input.geo === 'object' ? input.geo : {};
  let options = input.options && typeof input.options === 'object' ? input.options : {};   // snapshot 收的是 scan 已读好的那一份
  let natal = input.natal && typeof input.natal === 'object' ? input.natal : null;   // snapshot 收的是 scan 已解析好的那一份
  let tree = input.tree && typeof input.tree === 'object' ? input.tree : null;

  if (action === 'snapshot') {
    // 逐字上游 builder —— 段头与 aiExport.js 四方同锁，skill 侧不重排版。
    // [Q-452/Q-453] 清单上限 + 前 N 行附判读树：与上游各宿主 explainRowSync 同式同步直算——编译树 +
    // 扫描同一份 geo/options(+_natal)，t = row.pick（黄历 row.pick||row.start；时辰族 row.pick||start+':00'）。
    const rows = zeriRowOpts(input);
    tree = readConditionTree(spec.registry, tree).tree;
    const results = input.results || null;
    let explainAt;
    let explainError = null;
    if (rows.explainRows > 0 && tree && Array.isArray(results) && results.length) {
      let compiledForExplain = null;
      try {
        compiledForExplain = spec.compile(tree);
      } catch (error) {
        explainError = `invalid_conditions: ${(error && error.message) || error}`;
      }
      if (compiledForExplain) {
        const explainOptions = natal ? { ...options, _natal: natal } : options;
        explainAt = (row) => (spec.hourly
          ? spec.explainAt({ geoParams: geo, options: explainOptions, tree: compiledForExplain, t: row.pick || `${row.start}:00` })
          : spec.explainAt({ tree: compiledForExplain, t: row.pick || row.start }));
      }
    }
    const snapshot_text = spec.snapshot({
      cfg, geo, natal, tree,
      results,
      truncated: !!input.truncated,
      ...rows,
      explainAt,
    }) || '';
    return {
      tool: 'zeri_scan', technique, action,
      data: { ok: !!snapshot_text, ...(explainError ? { explain_error: explainError } : {}) },
      snapshot_text,
    };
  }

  if (!tree) {
    return fail(technique, action, 'missing_conditions', '未提供择日条件树（conditions）。');
  }
  // 取值预检（审计 S-01）：下拉 / 多选的值必须在注册表选项里；标签唯一对得上的读成规范值并回说明，其余按字段报错。
  const checked = checkConditionValues(spec.registry, tree);
  if (checked.structural.length) {
    return fail(technique, action, 'invalid_conditions', structuralMessage(checked.structural), { structural: checked.structural, example: checked.example });
  }
  if (checked.invalid.length) {
    return fail(technique, action, 'invalid_conditions', invalidValuesMessage(checked.invalid), { invalid: checked.invalid });
  }
  tree = checked.tree;
  let compiled = null;
  try {
    // 让 vendored 条件表跑它自己的 `validate`，抛出本地化的「<label>」条件：<msg>。
    // skill 侧不重编三百余个条件类的 schema —— 那样上游一加条件就烂。
    compiled = spec.compile(tree);
  } catch (error) {
    return fail(technique, action, 'invalid_conditions', `${(error && error.message) || error}`);
  }

  const setting = readZeriOptions(technique, options, input.given_options);
  if (setting.invalid.length) { return fail(technique, action, 'invalid_options', invalidOptionsMessage(setting.invalid), { invalid: setting.invalid }); }
  options = setting.options;
  const person = resolveZeriNatal(technique, natal, options, natalConditionLabels(spec.registry, tree), geo.zone);
  if (person.error) { return fail(technique, action, 'invalid_natal', person.error); }
  natal = person.natal;

  // ⚠ 两种树形状不可互换（qimenzeri 上踩过）：
  //   UI 树       {kind:'group', joiner:'all', children:[…]}  → 快照 builder 渲染的那份
  //   编译树      {type:'all',   conditions:[…]}              → evaluateXTree 走的那份
  // scan 把 tree 直接交给 evaluateXTree，所以必须给**编译树**。传 UI 树不会报错，
  // 它会静默地什么都匹配不上，报出一个看起来合理的零命中结果。
  try {
    const limits = input.limits && typeof input.limits === 'object' ? input.limits : undefined;
    const args = spec.hourly
      ? { cfg, geoParams: geo, options: natal ? { ...options, _natal: natal } : options, tree: compiled, limits }
      : { cfg, tree: compiled, limits };
    const result = await spec.scan(args);
    const intervals = (result && result.intervals) || [];
    return {
      tool: 'zeri_scan', technique, action: 'scan',
      data: {
        ok: true,
        intervals,
        truncated: !!(result && result.truncated),
        stats: (result && result.stats) || null,
        hit_count: intervals.length,
        compiled_tree: compiled,
        ...(natal ? { natal } : {}),
        options,
        ...(setting.notes.length ? { option_notes: setting.notes } : {}),
        ...(checked.notes.length ? { condition_notes: checked.notes } : {}),
        limits: spec.limits,
        // 三式择时：扫描实际吃的三家口径（vendored splitSanshiOptions 单源拆分，六壬 / 奇门 / 太乙各一份）。
        // Python 据此把展示盘写成扫描判定的那一盘（上游 SanshiZeriMain.applyWorkbenchCalibre「所见行=所判口径」），
        // 不在 Python 侧手抄键表。六壬那一家的页面键（分昼夜 / 涉害 / 始入课）不在拆分表里，另放 page_options。
        ...(technique === 'sanshizeri' ? { option_split: splitSanshiOptions(options), page_options: pickKeys(options, LIURENG_PAGE_SCAN_KEYS) } : {}),
        // 八字择时：内嵌八字页键（vendored zeriPageCalibre.BAZI_PAGE_SCAN_KEYS = 南半球月令 / 命宫起法 / 天医口径）
        // 扫描实际所用之值（缺 = BAZI_PAGE_FACTORY 出厂值）。上游 BaziZeriMain 点结果行按冻结值回写内嵌八字页 →
        // Python 据此把展示盘写成同口径（「所见行=所判口径」），键表单源不在 Python 手抄。
        ...(technique === 'bazizeri' ? { page_options: baziPageOptions(options) } : {}),
        // 紫微 / 六壬 / 太乙择时同理：只回传调用方给过的页面键（没给 = 出厂值，展示盘的基底技法缺省就是同一个值）。
        ...(PAGE_SCAN_KEYS[technique] ? { page_options: pageOptionsOf(technique, options) } : {}),
      },
      snapshot_text: '',
    };
  } catch (error) {
    // 绝不把范围/校验失败降级成「零命中」—— 那读起来是一个有效的空结果。
    return fail(technique, 'scan', `${(error && error.code) || 'scan_failed'}`,
      `${(error && error.message) || error}`);
  }
}

export default runZeriScan;
