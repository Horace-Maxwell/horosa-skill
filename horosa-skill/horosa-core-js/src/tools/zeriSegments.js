// 后端扫描家族（天星 / 七政 / 印度择日）的扫描编排：分几段、每段发什么、回来怎么拼，全部跑上游
// divination/zeri/scanOrchestrator.js（runScan / runSegmentedRemoteScan / remoteIntervalRows）；请求由 Python 发。
//   plan   = 换上「记录」取数口跑一遍，得到上游要发的每一段（含 23:59 → 次日 0 点、precision: 'second'）
//   finish = 换上「回放」取数口再跑一遍，得到拼好、标好「顶到范围两头」、算好时长的结果行
// v3.17.0 以前这一层是 Python 手写的（按分钟）；上游 v3.18.0 起止精确到秒，手写的那份就悄悄落后了。
import { MAX_TOTAL_HITS, remoteIntervalRows, runScan, runSegmentedRemoteScan } from '../vendor/divination/zeri/scanOrchestrator.js';
import { scanEndTime } from '../vendor/divination/zeri/hourlyScanEngine.js';
import { withElectionScanFetcher } from '../shared/electionScanFetch.js';

const SEGMENT_KEYS = ['startDate', 'startTime', 'endDate', 'endTime', 'precision', '_v'];
const withSeconds = (t) => (/^\d{1,2}:\d{2}$/.test(`${t}`) ? `${t}:00` : `${t}`);

// 上游两条路：天星 runScan（按儒略日拼接），七政 / 印度 runSegmentedRemoteScan（按墙钟拼接，再补行时长）
async function orchestrate(technique, cfg, fetchFn) {
  const window = {
    startDate: cfg.startDate, startTime: withSeconds(cfg.startTime || '00:00'),
    endDate: cfg.endDate, endTime: scanEndTime(cfg.endTime),
  };
  if (technique === 'tianxing') {
    return withElectionScanFetcher(fetchFn, () => runScan({ base: window, tree: null }));
  }
  const out = await runSegmentedRemoteScan({ payload: window, fetchFn });
  return { ...out, intervals: remoteIntervalRows(out.intervals) };
}

export async function runZeriSegments(payload) {
  const input = payload && typeof payload === 'object' ? payload : {};
  const action = `${input.action || 'plan'}`;
  const technique = `${input.technique || 'tianxing'}`;
  const cfg = input.cfg && typeof input.cfg === 'object' ? input.cfg : {};
  const answers = action === 'finish' ? (Array.isArray(input.answers) ? input.answers : []) : null;
  const segments = [];
  try {
    const out = await orchestrate(technique, cfg, async (body) => {
      const i = segments.push(Object.fromEntries(SEGMENT_KEYS.map((key) => [key, body[key]]))) - 1;
      if (!answers) { return { intervals: [] }; }
      // 命中已满上限时 Python 不再往下发；上游这时也已停手，走不到缺的那一段。
      if (!answers[i]) { throw new Error(`第 ${i + 1} 段没有后端回包`); }
      return answers[i];
    });
    return { tool: 'zeri_segments', action, snapshot_text: '',
      data: answers ? { ok: true, ...out } : { ok: true, segments, max_hits: MAX_TOTAL_HITS } };
  } catch (error) {
    return { tool: 'zeri_segments', action, snapshot_text: '',
      data: { ok: false, error: { code: answers ? 'finish_failed' : 'invalid_range', message: `${(error && error.message) || error}` } } };
  }
}
