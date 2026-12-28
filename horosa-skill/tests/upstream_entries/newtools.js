// 星运四键的金标：上游页面模块原样跑，回包取夹具里录好的那几份，时钟冻结在 golden_now（本机钟面）。
import { buildEphemerisSnapshotText } from 'app/components/astro/AstroEphemeris.js';
import { buildPrenatalSyzygySnapshotText } from 'app/components/astro/AstroPrenatalSyzygy.js';
import { buildReturnTimelineSnapshotText } from 'app/components/astro/AstroReturnTimeline.js';
import { buildTropicalProgSnapshotText } from 'app/components/astro/astroProgSnapshot.js';

export default async function run(fix) {
  const RealDate = Date;
  const now = new RealDate(fix.golden_now).getTime();
  globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [now])); } static now() { return now; } };
  const out = {};
  for (const [name, sc] of Object.entries(fix.scenarios)) {
    let chart = null;   // 先跑「盘取不到」的那一份：fetchChart 有缓存，反过来就拿到上一次的盘
    globalThis.__request = async (url) => {
      const pick = { '/astroextra/ephemeris': sc.ephemeris, '/astroextra/returns': sc.returns, '/astroextra/prenatal_syzygy': sc.prenatal_syzygy,
        '/astroextra/progressions': sc.progressions, '/chart': chart };
      const key = Object.keys(pick).find((k) => url.endsWith(k));
      if (!key) throw new Error(`unexpected request ${url}`);
      return pick[key] ? { Result: pick[key], ResultCode: 0 } : undefined;
    };
    const { ephemerisOpts, returnsOpts, progOpts } = sc.request;
    const nochart = await buildPrenatalSyzygySnapshotText(sc.natal_chart);
    chart = sc.syzygy_chart;
    out[name] = {
      ephemeris: await buildEphemerisSnapshotText(sc.natal_chart, ephemerisOpts),
      returntimeline: await buildReturnTimelineSnapshotText(sc.natal_chart, returnsOpts),
      prenatalsyzygy: await buildPrenatalSyzygySnapshotText(sc.natal_chart),
      prenatalsyzygy_nochart: nochart,
      prog: await buildTropicalProgSnapshotText(sc.natal_chart, progOpts),
    };
  }
  return out;
}
