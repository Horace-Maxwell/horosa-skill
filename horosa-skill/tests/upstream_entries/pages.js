// 不走「AI 挂载」的几门：页面自己的出稿函数原样跑。{ jobs: { 名字: { page, … } }, proxy } → { 名字: 正文 | { error } }。
// relative = 双人挂载全文（五个子盘 + 关系量化 + 八重合）；dice = 喂后端回包；tool = 上游 AI 助手自己的取数工具（无头，与对应页面同一份计算与正文）。
import { buildRelativeSnapshotForRecords } from 'app/utils/aiAnalysisContext/pair.js';
import { buildDiceSnapshotText } from 'app/components/dice/DiceMain.js?expose=buildDiceSnapshotText';
import { buildMundaneSnapshotForRecord } from 'app/utils/aiAnalysisContext/regenMundane.js';
import { castAcgTool } from 'app/utils/aiTools/tools/castAcg.js';
import { castFengshuiTool } from 'app/utils/aiTools/tools/castFengshui.js';
import { rectifyIndiaTool } from 'app/utils/aiTools/tools/rectifyIndia.js';
import { skyAtTool } from 'app/utils/aiTools/tools/skyAt.js';
import getLunarMonth from 'app/utils/aiTools/tools/getLunarMonth.js';
import { searchRiziTool } from 'app/utils/aiTools/tools/searchRizi.js';
import scanElectionMoments from 'app/utils/aiTools/tools/scanElectionMoments.js';
import { listZeriConditionsTool, searchZeriTool, explainZeriTool } from 'app/utils/aiTools/tools/searchZeri.js';
import { searchXuanshiTool } from 'app/utils/aiTools/tools/searchXuanshi.js';
import { searchElectionTool, explainElectionTool } from 'app/utils/aiTools/tools/searchElection.js';

const TOOLS = {
  cast_acg: castAcgTool, cast_fengshui: castFengshuiTool, rectify_india: rectifyIndiaTool, sky_at: skyAtTool, get_lunar_month: getLunarMonth,
  search_rizi: searchRiziTool, scan_election_moments: scanElectionMoments,
  list_zeri_conditions: listZeriConditionsTool, search_zeri: searchZeriTool, explain_zeri: explainZeriTool, search_xuanshi: searchXuanshiTool, search_election: searchElectionTool, explain_election: explainElectionTool,
};
export const PAGES = {
  relative: ({ a, b, extra }) => buildRelativeSnapshotForRecords(a, b, extra),
  dice: ({ params, result, text }) => buildDiceSnapshotText(params, result, text),
  mundane: ({ record, payload }) => buildMundaneSnapshotForRecord(record, payload),
  tool: async ({ tool, args }) => {
    const got = await TOOLS[tool].run(args);
    if (!got || got.ok !== true) { throw new Error(JSON.stringify(got)); }
    return got.data;
  },
};

export default async function run({ jobs, proxy }) {
  globalThis.fetch = (url, init) => {   // 直接问星盘服务的那几家（同 mount.js）
    const { pathname } = new URL(`${url}`, 'http://x');
    return globalThis.__fetch(`${proxy}raw${pathname}`, { method: 'POST', body: (init && init.body) || '{}' });
  };
  globalThis.__request = async (url, body) => {
    const endpoint = url.replace(/^https?:\/\/[^/]+/, '');
    const answer = await globalThis.__fetch(proxy, { method: 'POST', body: JSON.stringify({ endpoint, body }) });
    const got = await answer.json();
    if (got.error) { throw new Error(`${endpoint}: ${got.error}`); }
    return got.data;
  };
  const out = {};
  for (const [name, job] of Object.entries(jobs)) {
    try { out[name] = await PAGES[job.page](job); } catch (error) { out[name] = { error: `${(error && error.stack) || error}`.slice(0, 1500) }; }
  }
  return out;
}
