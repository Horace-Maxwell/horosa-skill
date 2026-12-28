// tianxing 天星择日·征象搜索: compile the condition tree and format the AI snapshot.
//
// The *search* itself is NOT here — it is `POST /electionscan/scan` on the Python chart service, and per
// AGENTS §5 ("请求型 builder 一律归 Python") the month-splitting orchestration lives in the Python service layer. This
// module is the branch-3 half: a verbatim-vendored pure formatter whose 段头 must stay byte-identical to
// 星阙, plus the vendored condition-tree compiler so validation messages come from the same table the
// backend uses instead of a re-encoded copy that goes stale.
import { compileTree } from '../vendor/divination/zeri/conditionTypes.js';
import { buildTianxingSnapshot } from '../vendor/divination/zeri/tianxingSnapshot.js';
import { zeriRowOpts, withLeafKind, explainAtFromList } from './zeriSnapshotOpts.js';

export function runTianxing(payload) {
  const input = payload && typeof payload === 'object' ? payload : {};
  const action = `${input.action || 'snapshot'}`;

  if (action === 'compile') {
    try {
      return { tool: 'tianxing', action, data: { ok: true, compiled: compileTree(input.tree || null) }, snapshot_text: '' };
    } catch (error) {
      return {
        tool: 'tianxing',
        action,
        data: { ok: false, error: { code: 'invalid_conditions', message: `${(error && error.message) || error}` } },
        snapshot_text: '',
      };
    }
  }

  // --- snapshot ---
  const rawCtx = input.ctx && typeof input.ctx === 'object' ? input.ctx : {};
  // [Q-452/Q-453] 命中清单上限 + 前 N 行附判读树：判读是服务端的，Python 按上游 prefetchSnapshotExplains
  // 预取、按行序交来（input.explains），这里装成 builder 读的 ctx.explainAt（TianxingElectionMain.js:450）。
  const ctx = {
    ...rawCtx,
    tree: withLeafKind(rawCtx.tree || null),
    ...zeriRowOpts(input),
    explainAt: explainAtFromList(input.explains),
  };
  let snapshot_text = '';
  try {
    snapshot_text = buildTianxingSnapshot(input.chart || null, input.fields || null, input.extra || null, ctx) || '';
  } catch (error) {
    return {
      tool: 'tianxing',
      action: 'snapshot',
      data: { ok: false, error: { code: 'snapshot_failed', message: `${(error && error.message) || error}` } },
      snapshot_text: '',
    };
  }
  return { tool: 'tianxing', action: 'snapshot', data: { ok: !!snapshot_text }, snapshot_text };
}
