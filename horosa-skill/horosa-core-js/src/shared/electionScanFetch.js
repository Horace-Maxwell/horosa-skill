// 上游 services/electionScan.js 的取数口：上游在这里发 POST /electionscan/scan；本仓的请求一律由 Python 发，
// JS 只算「分几段、怎么拼」（tools/zeriSegments.js 换上记录 / 回放两种取数）。没换就调用 = 用错了地方，直接报错。
let fetcher = null;

export async function withElectionScanFetcher(fn, run) {
  const before = fetcher;
  fetcher = fn;
  try { return await run(); } finally { fetcher = before; }
}

export async function fetchElectionScan(body, options) {
  if (!fetcher) { throw new Error('electionScanFetch: no fetcher installed'); }
  return fetcher(body, options);
}
