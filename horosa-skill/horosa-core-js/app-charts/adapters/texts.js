// Snapshot text the 星阙 app builds with code that cannot be vendored on its own (its module drags in the page / React tree):
// the bundle already carries that closure (antd / dva / request stubbed, React real), so these entries call the app's own
// functions on data the Python side fetched — the same data the app feeds them. Nothing here re-implements app logic.
//
//   germany_snapshot  — AstroMidpoint.buildGermanySnapshotForFields(fields, disp): the whole 量化盘 text, headless, as the app mounts it
//                       (requests are answered by the host, see `hosted` below)
//   babylon_snapshot  — babylonAiSnapshot.buildBabylonSnapshotForFields(fields, opts): the whole 巴比伦 text (chart, full moon / new moon /
//                       eclipses, NA / KUR, sky tables: up to five requests), plus the jdn / opts its board is drawn with
//   chart_detail_full — chartDetailTablesText.buildChartDetailFullTables(result, tables, settings) → ■ 全表·… blocks
//   geomancy_snapshot — geomancy/main/snapshot.js buildGeomancySnapshotText(result): the whole 天文地占 text for a /geomancy/reading answer
//   sky_state         — utils/aiTools/tools/skyAt.js skyStateText(state, opts) → ■ 观测 / ■ 日月行星 / 恒星 / 亮星（/planetarium/state 的结果；opts.stars 指名查星）
//   sky_center / sky_find / sky_meta — 同文件 centerStateText / findResultText / SKY_CENTERS·SKY_FIND_KINDS（上游 v3.16.0 两种新模式）
import { buildGermanySnapshotForFields } from '@horosa-app/components/germany/AstroMidpoint.js';
import { presetForSchool } from '@horosa-app/components/germany/UranianSchools.js';
import { buildGeomancySnapshotText } from '@horosa-app/components/geomancy/main/snapshot.js';
import { buildBabylonSnapshotForFields, babylonBirthJdn } from '@horosa-app/utils/babylonAiSnapshot.js';
import { BABYLON_PARAM_SPEC, SCHEME_ORDER, judgeOpts, schemeOf } from '@horosa-app/divination/babylon/babylonSchools.js';
import DateTime from '@horosa-app/components/comp/DateTime.js';
import { ServerRoot, ResultKey } from '@horosa-app/utils/constants.js';
import { buildChartDetailFullTables, CHART_DETAIL_TABLE_KEYS } from '@horosa-app/components/astro/chartDetailTablesText.js';
import { skyStateText, SKY_BODIES, SKY_CENTERS, SKY_FIND_KINDS, centerStateText, findResultText, resolveNamedStars } from '@horosa-app/utils/aiTools/tools/skyAt.js';

// Request params (what the skill sends to /chart) → the page's `fields` object ({ key: { value } }, date / time as the app's DateTime).
// Keys the app's form always has get the form's blank; everything else the caller set rides along under its own name, so the
// app's conditional params (classical overrides, orbs…) are built from the same values.
function fieldsOf(params) {
  const p = params || {};
  const [, y, mo, d] = /^(-?\d+)[-/](\d{1,2})[-/](\d{1,2})/.exec(`${p.date || ''}`) || [];
  if (!y) throw new Error(`no date in the request params: ${p.date}`);
  const [h = 0, mi = 0, s = 0] = `${p.time || ''}`.split(':').map(Number);
  const moment = () => new DateTime({
    ad: Number(y) < 0 || Number(p.ad) === -1 ? -1 : 1, year: Math.abs(Number(y)), month: Number(mo), date: Number(d), hour: h, minute: mi, second: s, zone: p.zone || '+08:00',
  });
  const blank = {
    lat: '', lon: '', gpsLat: 0, gpsLon: 0, hsys: 1, zodiacal: 0, siderealAyanamsa: '', tradition: 0, strongRecption: 0, simpleAsp: 0,
    virtualPointReceiveAsp: 0, name: '', pos: '',
  };
  const fields = {};
  for (const [key, value] of Object.entries({ ...blank, ...p })) fields[key] = { value: value === null || value === undefined ? blank[key] : value };
  return { ...fields, zone: { value: p.zone || '+08:00' }, date: { value: moment().startOf('date') }, time: { value: moment() } };
}

/**
 * Run one of the app's own async builders: its backend requests go to `request(path, body)` (bin/cli.mjs asks the Python side and
 * waits), a rejected one is a request that failed — the app then leaves that section out. `args.people` = the saved-chart library.
 */
async function hosted(args, host, run) {
  globalThis.__horosaHost = {
    people: args.people || [],
    request: async (url, options = {}) => ({ [ResultKey]: await host.request(`${url}`.replace(ServerRoot, ''), options.body ? JSON.parse(options.body) : {}) }),
  };
  try {
    return await run();
  } finally {
    delete globalThis.__horosaHost;
  }
}

// 巴比伦派系口径 → buildHoroscope / 正文 opts，与挂载（regenChart 的 babylon 分支）同一套：派系档给底，用户另给的键覆盖。
// 值不在上游词表里 → invalid（由 Python 报错，不静默当缺省）。
function babylonOpts(settings) {
  const s = settings || {};
  const given = (k) => s[k] !== undefined && s[k] !== null && s[k] !== '';
  const words = [...BABYLON_PARAM_SPEC, { key: 'scheme', options: SCHEME_ORDER.map((value) => ({ value })) }];
  const invalid = words.filter((p) => given(p.key) && Array.isArray(p.options) && !p.options.some((o) => o.value === s[p.key]))
    .map((p) => ({ key: p.key, value: s[p.key], allowed: p.options.map((o) => o.value) }));
  if (!['scheme', ...BABYLON_PARAM_SPEC.map((p) => p.key)].some(given)) return { opts: undefined, invalid };
  const sid = given('scheme') ? `${s.scheme}` : 'swissA10';
  const own = Object.fromEntries(BABYLON_PARAM_SPEC.map((p) => p.key).filter(given).map((k) => [k, s[k]]));
  const scheme = schemeOf(sid);
  return {
    invalid,
    opts: { ...judgeOpts(sid, own), ephemerisSource: own.ephemerisSource || scheme.backend.ephemerisSource, solstice: own.solstice || scheme.backend.solstice, schemeCn: scheme.cn },
  };
}

// 选流派 = 套该派的四项（挂载齿轮 onDraftChange 的 germanySchoolPresetDraft：两个容许度 / 六宫框 / 严格因子集），用户给了的键再覆盖。
function schoolDisp(school) {
  if (!school) return {};
  const p = presetForSchool(school);
  return { orb: p.orbMidpoint, orbPersonal: p.orbPersonal, strictFactors: p.strictFactors, showHouseFrames: p.showHouseFrames };
}

export const TEXTS = {
  germany_snapshot: (a, host) => hosted(a, host, async () => {
    const disp = a.disp || {};
    return { text: await buildGermanySnapshotForFields(fieldsOf(a.params), { ...schoolDisp(disp.school), ...disp }) };
  }),
  babylon_snapshot: (a, host) => {
    const { opts, invalid } = babylonOpts(a.settings);
    if (invalid.length) return { text: '', invalid };
    const fields = fieldsOf(a.params);
    return hosted(a, host, async () => ({ text: await buildBabylonSnapshotForFields(fields, opts), board: { jdn: babylonBirthJdn(fields), opts: opts || {} } }));
  },
  geomancy_snapshot: (a) => ({ text: buildGeomancySnapshotText(a.result) }),
  chart_detail_full: (a) => buildChartDetailFullTables(a.result || null, a.tables || [], a.settings || {}),
  chart_detail_table_keys: () => CHART_DETAIL_TABLE_KEYS.slice(),
  // 天文馆取数（上游 v3.15.0 AI 工具 sky_at 的回包正文）：Python 取 /planetarium/state（与工具 run() 同一请求体），这里只排版。
  sky_state: (a) => {
    // 上游 v3.16.0 sky_at stars：按名在星表里找星（中文星名 / 英文专名 / HR 编号）。转换器不在 bundle 里 → 与上游「转换器没载入」
    // 同一退路：按原文比（繁简互认要靠调用方用星表原文写法）。
    const opts = { ...(a.opts || {}) };
    if (Array.isArray(opts.stars) && opts.stars.length) {
      opts.namedStars = resolveNamedStars(((a.data || {}).stars || {}).catalog || [], opts.stars);
    }
    delete opts.stars;
    return skyStateText(a.data || {}, opts);
  },
  sky_bodies: () => SKY_BODIES.slice(),
  // 上游 v3.16.0 sky_at 的两种新模式：center（/chart3d/state 以某天体为中心）与 find（方位到达 / 日食 / 月食搜索），只排版
  sky_center: (a) => centerStateText(a.data || {}, a.center, a.divTime),
  sky_find: (a) => findResultText(a.kind, a.rows || [], a.opts || {}),
  sky_meta: () => ({ centers: SKY_CENTERS.slice(), findKinds: SKY_FIND_KINDS.slice() }),
};

/**
 * Run a batch of text calls: [{ name, args }] → [{ ok, value } | { ok: false, error }]; one bad call never sinks the rest.
 * `host.request(path, body)` answers the backend requests of the entries that make any (`*_snapshot`).
 */
export async function runTexts(calls, host = { request: () => Promise.reject(new Error('no host to answer requests')) }) {
  const out = [];
  for (const call of Array.isArray(calls) ? calls : []) {
    const run = TEXTS[call && call.name];
    if (!run) { out.push({ ok: false, error: `unknown text: ${call && call.name}` }); continue; }
    try {
      out.push({ ok: true, value: await run(call.args || {}, host) });
    } catch (error) {
      out.push({ ok: false, error: error instanceof Error ? error.message : String(error) });
    }
  }
  return out;
}

export function listTexts() {
  return Object.keys(TEXTS);
}
