import { buildBaziHehunText, buildZiweiPairText } from '../vendor/utils/pairChineseData.js';
import { ZWEngineOptions, collectEngineOpts } from '../vendor/ziwei/ziweiOptions.js';
import { canonicalZiweiSettings } from './ziweiBirth.js';

/**
 * 双人中式合参：八字合婚 / 紫微合盘（上游 utils/pairChineseData.js；调用方 aiAnalysisContext/pair.js getPairChineseTexts、
 * AI 助手 cast_relative 的 modes = bazi / ziwei）。只列对照事实，不打分。
 *
 * 上游从命盘记录装配两人的参数（buildChartBaziParams / chartZiweiBirthOf）；这里由 Python 用单人盘的同一条装配路
 * （runners/mingli `_bazi_params` / `_ziwei_params`）给，紫微再照 chartZiweiBirthOf 拆成 {birth, opts, sihua, sanPan}。
 * 年份超出本地历法可靠范围等 → 该门回 error，由 Python 说明，不静默少一段。
 *
 * payload: { selfName, otherName, bazi?: {self, other}, baziClock?: 同形（按钟表时再排一遍，只为比对四柱）, ziwei?: {self, other} }
 *          （没给的那一门不算）
 * return : { data: { bazi?: {text, error}, baziClock?, ziwei?: {text, error} }, warnings: [{who, key, value, valid}] }
 */
function ziweiPerson(params, who, warnings) {
  const settings = canonicalZiweiSettings(params);
  settings.warnings.forEach((item) => warnings.push({ who, ...item }));
  const eff = { ...ZWEngineOptions, ...settings.engine };
  const person = {
    birth: { date: params.date, time: params.time, zone: params.zone, lon: params.lon, lat: params.lat, gpsLon: params.gpsLon, gpsLat: params.gpsLat, ad: 1, gender: params.gender },
    opts: {
      timeAlg: params.timeAlg, after23NewDay: params.after23NewDay, lateZiHourUseNextDay: params.lateZiHourUseNextDay,
      lateZi: eff.lateZi, yearBoundary: eff.yearBoundary, ...collectEngineOpts(eff), lifeMasterBy: eff.lifeMasterBy || 'ming_branch',
    },
  };
  if (settings.school) {
    const table = params.sihuaCustomTable;
    person.sihua = { school: settings.school, customTable: table && typeof table === 'object' ? JSON.stringify(table) : table, source: 'mount' };
  }
  if (eff.sanPan && eff.sanPan !== 'tian') { person.sanPan = eff.sanPan; }
  if (eff.sanPanLifeMaster === 'follow') { person.sanPanLifeMaster = 'follow'; }
  return person;
}

export function runPairChinese(payload) {
  const source = payload && typeof payload === 'object' ? payload : {};
  const names = { selfName: source.selfName || '本人', otherName: source.otherName || '对方' };
  const warnings = [];
  const attempt = (build) => {
    try {
      const text = `${build() || ''}`.trim();
      return text ? { text, error: null } : { text: '', error: 'empty' };
    } catch (error) {
      return { text: '', error: `${(error && error.message) || error}` };
    }
  };
  const data = {};
  ['bazi', 'baziClock'].filter((key) => source[key]).forEach((key) => {
    data[key] = attempt(() => buildBaziHehunText(source[key].self, source[key].other, names));
  });
  if (source.ziwei) {
    data.ziwei = attempt(() => buildZiweiPairText(
      ziweiPerson(source.ziwei.self, 'inner', warnings), ziweiPerson(source.ziwei.other, 'outer', warnings), names,
    ));
  }
  return { data, warnings };
}

export default runPairChinese;
