// 姓名学（上游 v3.17.0 之后的公开主线 82233ce2）：康熙笔画 → 五格 → 八十一数理 → 三才，另可比较几个候选名、按笔画选名。
// 算法与正文全在 vendored 上游（xingmingEngine / xingmingSnapshot，口径出自熊崎健翁原书，逐句带页码）；本层只校验入参、把选名结果排成一段。
//
// [起名参考] 是上游页面「起名」页签的内容（searchStrokeCombos + charsWithStrokes），它不进上游的导出快照，这里给了 pickLen 才出：
// 列出使人 / 地 / 外 / 总四格全吉的笔画组合，以及每个笔画数下的国标一级常用字。
import {
  GENDER_LABEL, XINGMING_PAGE_SETTINGS, buildXingmingSnapshotText, genderOf, normalizeXingmingCasePayload, splitName, xingmingInputFromCase,
} from '../vendor/xingming/xingmingSnapshot.js';
import { GE_KEYS, GE_LABEL, GRADE_LABEL, analyzeName, charsWithStrokes, searchStrokeCombos } from '../vendor/xingming/core/xingmingEngine.js';

// 上游页面「起名」页签的每字笔画上限（XingMingMain.PICK_MAX_STROKE）
export const PICK_MAX_STROKE = 30;
const COMBOS_SHOWN = 24;
const CHARS_SHOWN = 24;
const given = (value) => value !== undefined && value !== null && value !== '';

function fail(reason, error) {
  return { data: { ok: false, reason, error }, snapshot_text: '' };
}

function pickSection(result, pickLen, pickSancai, only) {
  const strokes = result.surnameChars.map((c) => c.strokes);
  const all = searchStrokeCombos(strokes, { givenLen: pickLen, maxStroke: PICK_MAX_STROKE, sancai: pickSancai, gender: result.gender });
  // 三才也不落凶的在前，其次笔画少的在前
  const sorted = all.slice().sort((a, b) => Number(b.sancaiOk) - Number(a.sancaiOk) || a.given.reduce((x, y) => x + y, 0) - b.given.reduce((x, y) => x + y, 0) || a.given[0] - b.given[0]);
  const usable = sorted.filter((item) => item.given.every((n) => charsWithStrokes(n, only).length > 0));
  const shown = usable.slice(0, COMBOS_SHOWN);
  const lines = [
    '[起名参考]',
    `姓「${result.surname}」（${strokes.join(' + ')} 画）、名 ${pickLen} 字：人 / 地 / 外 / 总四格全吉${pickSancai === 'noXiong' ? '、三才不落凶' : ''}的笔画组合 ${usable.length} 种${usable.length > shown.length ? `，列前 ${shown.length} 种（三才也不落凶的在前，其次笔画少的在前）` : ''}`,
  ];
  if (!shown.length) {
    lines.push(strokes.length === 1 && pickLen === 1
      ? '单姓单名的外格两头都是假数、恒为 2，原书判凶，所以四格不可能全吉；要四格全吉请起两个字的名（pickLen=2）。'
      : (only ? '你给的字里凑不出这样的组合。' : '没有这样的组合。'));
  }
  shown.forEach((item) => {
    const four = ['ren', 'di', 'wai', 'zong'].map((key) => `${GE_LABEL[key].slice(0, 1)} ${item.wuge[key]}`).join(' · ');
    lines.push(`${item.given.join(' + ')} 画：${four}；三才 ${item.sancai.upper.name} / ${item.sancai.lower.name}${item.sancaiOk ? '' : '（有凶配置）'}`);
  });
  const counts = [...new Set(shown.flatMap((item) => item.given))].sort((a, b) => a - b);
  counts.forEach((n) => {
    const chars = charsWithStrokes(n, only);
    lines.push(`${n} 画的字：${chars.slice(0, CHARS_SHOWN).join(' ')}${chars.length > CHARS_SHOWN ? ` …（共 ${chars.length} 字）` : ''}`);
  });
  if (shown.length) lines.push(`说明：笔画按康熙字典、简体先换繁体；字取自${only ? '你给的字' : '国标一级常用字，按国标次序，不代表字义好坏'}。选定后把名字再传一次可看完整五格与数理。`);
  return { text: lines.join('\n'), combos: usable.length, shown: shown.map((item) => ({ strokes: item.given, wuge: item.wuge, sancai_ok: item.sancaiOk })) };
}

export function runXingming(payload) {
  const p = payload && typeof payload === 'object' ? payload : {};
  const schema = XINGMING_PAGE_SETTINGS.schema;
  for (const key of ['surnameMode', 'detail', 'pickSancai']) {
    if (given(p[key]) && !schema[key].oneOf.includes(p[key])) { return fail('invalid_input', { field: key, value: p[key], allowed: schema[key].oneOf }); }
  }
  const options = { surnameMode: p.surnameMode || schema.surnameMode.def, detail: p.detail || schema.detail.def };
  const record = normalizeXingmingCasePayload({
    name: p.name, split: p.split, gender: genderOf(p.gender), trad: p.trad, overrides: p.overrides, candidates: p.candidates, options,
  });
  const wantsPick = p.pickLen === 1 || p.pickLen === 2;
  // 起名时只有姓：借一个占位的名去取姓的笔画，正文只出 [起名参考]
  const surnameOnly = wantsPick && given(p.surname) && !given(p.name);
  // 候选名写成了全名（「张子涵、张宇轩」）：每个都以这个姓开头、后面还有字，就把姓去掉（上游的候选只收名）
  const raw = Array.isArray(p.candidates) ? p.candidates.map((item) => `${item}`.trim()) : [];
  const family = surnameOnly ? '' : splitName(record.name, { split: record.split, surnameMode: options.surnameMode }).surname;
  const full = family && raw.length > 0 && raw.every((item) => item.startsWith(family) && Array.from(item).length > Array.from(family).length);
  const candidates = full ? raw.map((item) => item.slice(family.length)) : raw;
  record.candidates = normalizeXingmingCasePayload({ candidates }).candidates;
  const input = surnameOnly
    ? { surname: `${p.surname}`.trim(), given: '一', gender: genderOf(p.gender), trad: record.trad, overrides: record.overrides }
    : xingmingInputFromCase(record, options);
  const result = analyzeName(input);
  if (!result.ok) {
    return fail(result.reason, { field: 'name', value: surnameOnly ? p.surname : p.name, unknown: result.unknown || [], foreign: input.foreign || [] });
  }
  const dropped = {
    candidates: candidates.filter((item) => !record.candidates.includes(item)),
    trad: Object.keys(p.trad || {}).filter((key) => !(key in record.trad)),
    overrides: Object.keys(p.overrides || {}).filter((key) => !(key in record.overrides)),
  };
  const blocks = surnameOnly ? [] : [buildXingmingSnapshotText(input, options)];
  const pick = wantsPick ? pickSection(result, p.pickLen, p.pickSancai || schema.pickSancai.def, given(p.pickFrom) ? `${p.pickFrom}` : undefined) : null;
  if (pick) { blocks.push(pick.text); }
  return {
    data: {
      ok: true, surname: result.surname, given: surnameOnly ? null : result.given, gender: result.gender || null, gender_label: GENDER_LABEL[result.gender || ''],
      settings: options, dropped,
      ...(surnameOnly ? {} : {
        strokes: [...result.surnameChars, ...result.givenChars].map((c) => ({ char: c.ch, counted_as: c.trad, strokes: c.strokes, ambiguous: Boolean(c.ambiguous) })),
        wuge: Object.fromEntries(GE_KEYS.map((key) => [key, { value: result.ge[key].value, element: result.ge[key].wx, grade: key === 'tian' ? null : GRADE_LABEL[result.ge[key].grade] || result.ge[key].grade }])),
        all_four_good: result.summary.allFourJi,
      }),
      ...(pick ? { pick: { count: pick.combos, shown: pick.shown } } : {}),
    },
    snapshot_text: blocks.join('\n'),
  };
}

export default runXingming;
