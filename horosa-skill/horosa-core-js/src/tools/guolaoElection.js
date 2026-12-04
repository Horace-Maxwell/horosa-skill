import { guolaoElectionRows, buildGuolaoElectionSnapshotText } from '../vendor/guolao/electionRows.js';
import { getMagneticDeclination } from '../vendor/guolao/electionGeomag.js';
import { parseDateParts } from '../vendor/bazi/dateStrSafe.js';

/**
 * 七政四余 [天星择日双轮]（上游 v3.16.0 guolao/main/snapshot.js buildGuolaoElectionSectionHeadless 的无头同形）。
 *
 * 择时时刻 = 流年时刻（页面同一个时刻驱动双轮）。Python 已按上游同一份请求取好 /qizhengelection/pan（electionData）、
 * 流年盘（transitChartObj）与 Moira 规则（moiraRules），并把双轮口径落成完整的 election 对象（缺省 = 上游七政页出厂值）。
 * 这里只做上游那两步：磁偏（子正=磁北时：自行修正 = WMM 按择时年月；手动 = 输入值）→ 行（guolaoElectionRows）→ 正文。
 *
 * payload: { electionData, transitChartObj, moiraRules, election, transitDate, gpsLat, gpsLon, at, lifeMode }
 * return : { text, data: { declination, rows } }   // 没有行（端点不可达 / 空）→ text 为空串，与上游同
 */
export function runGuolaoElectionSection(payload) {
  const p = payload && typeof payload === 'object' ? payload : {};
  const election = p.election && typeof p.election === 'object' ? p.election : {};
  let declination = 0;
  if (election.adjNorth === false) {
    declination = Number(election.magShiftManual) || 0;
  } else {
    const dp = parseDateParts(`${p.transitDate || ''}`);
    const year = (dp ? dp.year : NaN) + (Math.max(1, (dp && dp.month) || 1) - 1) / 12;
    const res = getMagneticDeclination(year, Number(p.gpsLon), Number(p.gpsLat));
    declination = res && Number.isFinite(Number(res.declination)) ? Number(res.declination) : 0;
  }
  const rows = guolaoElectionRows({
    electionData: p.electionData, transitChartObj: p.transitChartObj, moiraRules: p.moiraRules, election, declination,
  });
  const text = buildGuolaoElectionSnapshotText({ rows, election, declination, at: p.at, lifeMode: p.lifeMode }) || '';
  return { text, data: { declination, rows } };
}

export default runGuolaoElectionSection;
