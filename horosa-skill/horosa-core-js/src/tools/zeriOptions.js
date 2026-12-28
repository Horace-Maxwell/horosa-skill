// zeriOptions — 择日 options 的参数表与取值校验。参数表 = 上游各家工作台自己的那一份（vendored）。
//
// 引擎对不认识的键和值一声不吭（读不到就按缺省扫）：写错一个字，搜出来的是另一套口径的结果，看不出来。
// 上游的 AI 择日工具（zeriSchools.js applyZeriOptions）逐项校验、把没用上的说清楚；这里同一规则：
// 值不在可选值里 → 报错并列出可选值；键不认识、或在这一组合下不起作用 → 说明。
import { baziWorkbenchParamFields } from '../vendor/zeri/BaziZeriWorkbench.js';
import { liurengWorkbenchParamFields } from '../vendor/zeri/LiurengZeriWorkbench.js';
import { taiyiWorkbenchParamFields } from '../vendor/zeri/TaiyiZeriWorkbench.js';
import { sanshiWorkbenchParamFields } from '../vendor/zeri/SanshiZeriWorkbench.js';
import { qizhengWorkbenchParamFields } from '../vendor/zeri/QizhengZeriWorkbench.js';
import { indiaWorkbenchParamFields } from '../vendor/zeri/IndiaZeriWorkbench.js';
import { ZIWEI_ZERI_SCAN_FIELDS, ZERI_EXTRA_CALIBRE_FIELDS } from '../vendor/ziwei/ziweiOptions.js';
import {
  BAZI_PAGE_SCAN_KEYS, LIURENG_PAGE_SCAN_KEYS, SANSHI_LR_PAGE_SCAN_KEYS, SANSHI_TY_PAGE_SCAN_KEYS, TAIYI_PAGE_SCAN_KEYS, ZIWEI_PAGE_SCAN_KEYS,
} from '../vendor/divination/zeri/zeriPageCalibre.js';
import { QM_SEED_KEYS } from '../vendor/divination/zeri/sanshiOptionSplit.js';

const FIELDS = {
  huanglizeri: () => [],
  bazizeri: baziWorkbenchParamFields,
  ziweizeri: () => [...ZIWEI_ZERI_SCAN_FIELDS, ...ZERI_EXTRA_CALIBRE_FIELDS],
  liurengzeri: liurengWorkbenchParamFields,
  taiyizeri: taiyiWorkbenchParamFields,
  sanshizeri: sanshiWorkbenchParamFields,
  qizhengzeri: qizhengWorkbenchParamFields,
  // 本命月宿 / 月座走 natal（zeriNatal.js）
  indiazeri: () => indiaWorkbenchParamFields().filter((field) => !field.key.startsWith('natalMoon')),
};
// 扫描另外还读各技法页自己的键（取值词表同那一技法）
const PAGE_KEYS = {
  bazizeri: BAZI_PAGE_SCAN_KEYS, ziweizeri: ZIWEI_PAGE_SCAN_KEYS, liurengzeri: LIURENG_PAGE_SCAN_KEYS, taiyizeri: TAIYI_PAGE_SCAN_KEYS,
  sanshizeri: [...SANSHI_LR_PAGE_SCAN_KEYS, ...SANSHI_TY_PAGE_SCAN_KEYS, ...QM_SEED_KEYS],
};
const PAGE_OF = { bazizeri: 'bazi_birth', ziweizeri: 'ziwei_birth', liurengzeri: 'liureng_gods', taiyizeri: 'taiyi', sanshizeri: 'sanshiunited' };

const choicesOf = (field, options) => {
  if (field.kind === 'input') { return null; }
  return (typeof field.optionsFor === 'function' ? field.optionsFor(options) : field.options).map(({ value, label }) => ({ value, label: `${label}` }));
};

/** { 技法: { fields: [{key, label, options?}], page_keys, page_tool } }，指引里的参数说明由它生成。 */
export function zeriOptionCatalog() {
  return Object.fromEntries(Object.entries(FIELDS).map(([technique, fields]) => [technique, {
    fields: fields().map((field) => {
      const choices = choicesOf(field, {});
      return { key: field.key, label: field.label, ...(choices ? { options: choices } : {}) };
    }),
    page_keys: (PAGE_KEYS[technique] || []).filter((key) => !fields().some((field) => field.key === key)),
    ...(PAGE_OF[technique] ? { page_tool: PAGE_OF[technique] } : {}),
  }]));
}

/** 校验调用方给的那几项（`given` = 键名；`also` = 这个工具另外认得的键）→ { options, invalid, notes }。 */
export function readZeriOptions(technique, options, given, also = []) {
  const fields = Object.fromEntries((FIELDS[technique] ? FIELDS[technique]() : []).map((field) => [field.key, field]));
  const known = [...Object.keys(fields), ...(PAGE_KEYS[technique] || []), ...also];
  const out = { ...options };
  const invalid = [];
  const notes = [];
  const keys = (given || []).filter((key) => options[key] !== undefined && options[key] !== null && options[key] !== '');
  const unknown = keys.filter((key) => !known.includes(key));
  if (unknown.length) {
    const listed = Object.keys(fields);
    notes.push(`没有参数 ${unknown.map((key) => `「${key}」`).join('')}，没有用上${listed.length ? `；可用的参数：${listed.join(' / ')}` : '；这个工具没有可调的参数'}`);
  }
  // 先读静态的，再读随别的项变的（它们的可选值看前者）
  const mine = keys.filter((key) => fields[key]).sort((a, b) => Number(!!fields[a].optionsFor) - Number(!!fields[b].optionsFor));
  for (const key of mine) {
    const choices = choicesOf(fields[key], out);
    if (!choices) { continue; }
    const text = `${options[key]}`.trim();
    if (technique === 'ziweizeri' && key === 'lateZi' && text === 'dual') {   // 本命盘的「双盘」：上游扫描引擎也归到跟随全局
      out[key] = 'global'; notes.push('晚子时「双盘」只用于本命盘，搜索按「跟随全局」'); continue;
    }
    const hit = choices.find((choice) => `${choice.value}` === text) || choices.find((choice) => choice.label === text)
      || choices.find((choice) => `${choice.value}`.toLowerCase() === text.toLowerCase());   // TRUE / JSON 里的 true
    if (hit) { out[key] = hit.value; } else { invalid.push({ key, label: fields[key].label, given: options[key], allowed: choices }); }
  }
  for (const key of mine) {
    const { when, disabled, label } = fields[key];
    if ((when && !when(out)) || (disabled && disabled(out))) { notes.push(`「${label}」（${key}）在这一组合下不起作用`); }
  }
  return { options: out, invalid, notes };
}

export function invalidOptionsMessage(invalid) {
  return invalid.map((row) => `「${row.label}」（options.${row.key}）没有「${row.given}」这一档，可选：${row.allowed.map((c) => `${c.value}=${c.label}`).join(' / ')}`).join('；');
}
