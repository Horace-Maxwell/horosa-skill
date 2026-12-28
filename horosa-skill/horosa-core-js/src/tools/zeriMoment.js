// [单时判读]：任一时刻对着同一棵条件树逐条看「设定 / 实际 ✓✗」（上游择日十家盘下面那一段，v3.18.0）。
// 文字用上游命中清单里附判读的那个 builder（zeriExplainText.buildZeriRowExplainLines），十个择日技法同一写法。
//   local  = 本地引擎七家（黄历 / 八字 / 太乙 / 紫微 / 六壬 / 三式 / 奇门）：编译 → 直算 → 出段
//   probes = 后端三家（天星 / 七政 / 印度）：哪几条后端只答合不合，要逐值补问（上游 components/zeri/zeriProbes.js）
//   remote = 后端三家：判读回包（+ 补问回包）→ 出段
import { buildZeriRowExplainLines } from '../vendor/divination/zeri/zeriExplainText.js';
import { CONDITION_TYPES } from '../vendor/divination/zeri/conditionTypes.js';
import { conditionSummaryText } from '../vendor/divination/zeri/conditionGlyph.js';
import { baziLeafSummary } from '../vendor/divination/zeri/baziZeriConditionTypes.js';
import { huangliLeafSummary } from '../vendor/divination/zeri/huangliZeriConditionTypes.js';
import { INDIA_CONDITION_TYPES, indiaLeafSummary } from '../vendor/divination/zeri/indiaZeriConditionTypes.js';
import { indiaActualText } from '../vendor/divination/zeri/indiaZeriSnapshot.js';
import { liurengLeafSummary } from '../vendor/divination/zeri/liurengZeriConditionTypes.js';
import { compileQimenTree, qimenLeafSummary } from '../vendor/divination/zeri/qimenConditionTypes.js';
import { explainQimenAt } from '../vendor/divination/zeri/qimenScanEngine.js';
import { QIZHENG_CONDITION_TYPES, qizhengLeafSummary } from '../vendor/divination/zeri/qizhengZeriConditionTypes.js';
import { sanshiLeafSummary } from '../vendor/divination/zeri/sanshiZeriConditionTypes.js';
import { taiyiLeafSummary } from '../vendor/divination/zeri/taiyiZeriConditionTypes.js';
import { ziweiLeafSummary } from '../vendor/divination/zeri/ziweiZeriConditionTypes.js';
import { explainWithProbes, probePlan } from '../vendor/zeri/zeriProbes.js';
import { ZERI_TECHNIQUES } from './zeriScan.js';
import { ZERI_REGISTRIES } from './zeriConditions.js';
import { readConditionTree } from './zeriTree.js';

const SUMMARY = {
  tianxing: conditionSummaryText, qizhengzeri: qizhengLeafSummary, indiazeri: indiaLeafSummary, qimenzeri: qimenLeafSummary,
  huanglizeri: huangliLeafSummary, bazizeri: baziLeafSummary, taiyizeri: taiyiLeafSummary, ziweizeri: ziweiLeafSummary,
  liurengzeri: liurengLeafSummary, sanshizeri: sanshiLeafSummary,
};
const SCHOOL = { tianxing: 'tianxing', qizhengzeri: 'qizheng', indiazeri: 'india' };
// 引擎的原因码 → 用户话（上游 components/zeri/zeriExplainView.js EXPLAIN_ERR_TEXT）
const EXPLAIN_ERR = {
  no_pan: '这一刻排不出盘(日期超出引擎支持的范围，或参数组合不成立)，无法逐条判读',
  no_day: '这一天的黄历日课取不到(日期超出历表范围)，无法逐条判读',
  invalid_time: '判读时刻无效(日期或时刻的格式不对)',
};

const done = (action, data, snapshot_text = '') => ({ tool: 'zeri_moment', action, data: { ok: true, ...data }, snapshot_text });
const fail = (action, code, message) => ({ tool: 'zeri_moment', action, data: { ok: false, error: { code, message } }, snapshot_text: '' });

// 逐值问出来的（seen）写进「实际」：那条条件自己的话，去掉前面的条件名（「昼占/夜占·昼占」→「昼占」）
const LABELS = { tianxing: CONDITION_TYPES, qizhengzeri: QIZHENG_CONDITION_TYPES, indiazeri: INDIA_CONDITION_TYPES };
function seenText(technique, seen) {
  if (seen.text) { return seen.text; }
  const said = SUMMARY[technique]({ kind: 'leaf', type: seen.type, params: seen.params });
  const label = `${LABELS[technique][seen.type].label}·`;
  return said.startsWith(label) ? said.slice(label.length) : said;
}
function withSeen(node, technique) {
  if (node.children) { return { ...node, children: node.children.map((child) => withSeen(child, technique)) }; }
  if (!node.seen) { return node; }
  return { ...node, actual: seenText(technique, node.seen) };
}

function section(technique, t, tree, explain) {
  const read = technique === 'indiazeri' ? indiaActualText : undefined;
  const lines = buildZeriRowExplainLines({ tree: withSeen(explain, technique) }, tree, SUMMARY[technique], '   ', read);
  return ['[单时判读]', `判读时刻：${t}`, ...lines.slice(1).map((line) => line.slice(5))].join('\n');
}

const probeTree = (technique, sent) => {
  const conditions = probePlan(SCHOOL[technique], sent).flatMap((item) => item.asks.map((ask) => ({ type: item.type, params: ask.params })));
  return conditions.length ? { type: 'any', conditions } : null;
};

export async function runZeriMoment(payload) {
  const input = payload && typeof payload === 'object' ? payload : {};
  const { technique, t } = input;
  const action = `${input.action || 'local'}`;
  if (!SUMMARY[technique]) { return fail(action, 'unknown_technique', `未知择日技法 ${technique || '(空)'}`); }

  const tree = readConditionTree(ZERI_REGISTRIES[technique], input.tree).tree;

  if (action === 'probes') { return done(action, { conditions: probeTree(technique, input.sent) }); }

  if (action === 'remote') {
    const answers = [{ tree: input.explain }, { tree: input.probed }];
    const read = input.probed && probeTree(technique, input.sent)
      ? await explainWithProbes(SCHOOL[technique], input.sent, async () => answers.shift())
      : answers[0];
    return done(action, { tree: read.tree }, section(technique, t, tree, read.tree));
  }

  const spec = technique === 'qimenzeri' ? { compile: compileQimenTree, explainAt: explainQimenAt, hourly: true } : ZERI_TECHNIQUES[technique];
  const compiled = spec.compile(tree);
  const options = input.natal ? { ...input.options, _natal: input.natal } : (input.options || {});
  const got = spec.hourly ? spec.explainAt({ geoParams: input.geo || {}, options, tree: compiled, t }) : spec.explainAt({ tree: compiled, t });
  if (!got || !got.tree) { return fail(action, (got && got.err) || 'explain_failed', EXPLAIN_ERR[got && got.err] || '判读失败：没有返回结果'); }
  return done(action, { t: got.t, tree: got.tree }, section(technique, got.t, tree, got.tree));
}
