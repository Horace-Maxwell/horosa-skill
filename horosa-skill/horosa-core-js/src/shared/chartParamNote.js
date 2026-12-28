// 卜卦 / 择日：显式给了宫制 / 黄道 / 岁差时，首段下补一行写明本次实际口径——流派说明里写的宫制等此时不适用。
// 上游 utils/aiAnalysisContext/regenHoraryElection.js explicitDivinationChartParams + withChartParamNote（v3.18.0）。
import { HOUSE_SYSTEM_OPTIONS } from '../constants/AstroConst.js';
import { INDIA_AYANAMSA_OPTIONS } from '../vendor/india/indiaConst.js';

export const isHouseSystem = (value) => HOUSE_SYSTEM_OPTIONS.some((o) => `${o.value}` === `${value}`);
export const HOUSE_SYSTEM_VALUES = HOUSE_SYSTEM_OPTIONS.map((o) => o.value);

export function withChartParamNote(text, params) {
  const p = params && typeof params === 'object' ? params : {};
  const given = (key) => p[key] !== undefined && p[key] !== null && p[key] !== '';
  const label = (options, value) => { const hit = options.find((o) => `${o.value}` === `${value}`); return hit ? hit.label : `${value}`; };
  const parts = [];
  if (given('hsys')) { parts.push(`宫制=${label(HOUSE_SYSTEM_OPTIONS, p.hsys)}`); }
  if (given('zodiacal')) { parts.push(`黄道=${Number(p.zodiacal) === 1 ? '恒星黄道' : '回归黄道'}`); }
  if (given('siderealAyanamsa')) { parts.push(`岁差制=${label(INDIA_AYANAMSA_OPTIONS, p.siderealAyanamsa)}`); }
  if (!text || !parts.length) { return text; }
  const lines = `${text}`.split('\n');
  lines.splice(/^\[.+\]$/.test(lines[0]) ? 1 : 0, 0, `盘面参数(本次指定,以此为准;流派说明里的宫制 / 黄道不适用):${parts.join(' · ')}`);
  return lines.join('\n');
}
