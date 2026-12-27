// 上游「AI 挂载」的无头出稿：{ jobs: { 名字: { key, record, payload? } }, proxy } → { 名字: 正文 | { error } }。
// 发请求交给 proxy（调用方起的本机转发，背后是测试实例）；payload 给了就走事盘那条路。
import { regenerateChartTechniqueSnapshot } from 'app/utils/aiAnalysisContext/regenChart.js';
import { regenerateAstroChartSnapshot } from 'app/utils/aiAnalysisContext/techniqueContext.js?expose=regenerateAstroChartSnapshot';
import { regenerateCaseTechniqueSnapshot } from 'app/utils/aiAnalysisContext/regenCase.js';
import { buildDerivedLabHeadless, DERIVED_LAB_HEADLESS_KEYS } from 'app/utils/aiAnalysisContext/derivedLabsHeadless.js';

export default async function run({ jobs, proxy, trace }) {
  const sent = [];
  // 太乙与神数一族不走 utils/request，直接问星盘服务。
  globalThis.fetch = (url, init) => {
    const { pathname } = new URL(url);
    if (trace) { sent.push([pathname, init && init.body, null]); }
    return globalThis.__fetch(`${proxy}raw${pathname}`, { method: 'POST', body: (init && init.body) || '{}' });
  };
  globalThis.__request = async (url, body) => {
    const endpoint = url.replace(/^https?:\/\/[^/]+/, '');
    const answer = await globalThis.__fetch(proxy, { method: 'POST', body: JSON.stringify({ endpoint, body }) });
    const got = await answer.json();
    if (trace) { sent.push([endpoint, body, got.error || null]); }
    if (got.error) { throw new Error(`${endpoint}: ${got.error}`); }
    return got.data;
  };
  const out = {};
  for (const [name, { key, record, payload }] of Object.entries(jobs)) {   // 逐条跑：上游用模块级缓存，并发会互相覆盖
    try {
      if (payload) { out[name] = await regenerateCaseTechniqueSnapshot(record, key, payload); }
      else if (key === 'astrochart') { out[name] = await regenerateAstroChartSnapshot(record); }
      else if (DERIVED_LAB_HEADLESS_KEYS.includes(key)) { out[name] = await buildDerivedLabHeadless(record, key); }
      else { out[name] = await regenerateChartTechniqueSnapshot(record, key); }
    } catch (error) { out[name] = { error: `${(error && error.stack) || error}`.slice(0, 1500) }; }
  }
  return trace ? { out, sent } : out;
}
