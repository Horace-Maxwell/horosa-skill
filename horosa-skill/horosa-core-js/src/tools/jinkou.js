import { formatDateLikeDateTime, formatTimeLikeDateTime } from '../shared/fields.js';
import { unwrapNamedObject, unwrapResultEnvelope } from '../shared/unpack.js';
import * as LRConst from '../vendor/liureng/LRConst.js';
import { resolveZhangShengKey } from '../vendor/liureng/LRZhangSheng.js';
import { buildJinKouData, normalizeKinjinkouData, sameFourPositions } from '../vendor/jinkou/JinKouCalc.js';
import { getYueJiang } from '../vendor/jinkou/calc/basics.js';
import { resolveJinKouDiFen } from '../vendor/jinkou/JinKouState.js';
import { buildJinKouSnapshotText } from '../vendor/jinkou/main/snapshot.js';
import { querentBornAfterCast, querentRunYearOf } from './liureng.js';

function normalizeTimeBranch(timeValue) {
  const text = `${timeValue || ''}`;
  const match = text.match(/[子丑寅卯辰巳午未申酉戌亥]/);
  return match ? match[0] : '';
}

function buildJinkouParams(payload) {
  return {
    // 上游 genGodsParams `flds.date.value.format('YYYY-MM-DD')`（JinKouMain.js:1333）：DateTime 的 ad × year 不补零
    // （公元前 '-500-03-21'）；此前原样回带 Python 归一后的补零串（[起盘信息]「日期」行公元前写成 '-0500-03-21'）。
    date: payload.date ? formatDateLikeDateTime(payload.date, payload.ad) : '',
    // 上游 genGodsParams 取 format('HH:mm:ss')（JinKouMain.js:1334，v3.14.0 起不再把时刻降到分钟；此前 'HH:mm'），
    // 快照「日期」行是时:分:秒。
    time: formatTimeLikeDateTime(payload.time),
    zone: payload.zone || '',
    lat: payload.lat || '',
    lon: payload.lon || '',
  };
}

// 上游 JinKouMain.schoolsAllDefault（JinKouMain.js:1288-1294）逐字：五项流派/盘法全缺省才采用 ken 盘。
function schoolsAllDefault(o) {
  return (o.schoolYueJiang || 'zhongqi') === 'zhongqi'
    && (o.schoolGuiTable || 'shiwu') === 'shiwu'
    && (o.schoolGuiPan || 'di') === 'di'
    && (o.panShi || 'yang') === 'yang'
    && (o.soilChangSheng || 'shen') === 'shen';
}

export function runJinkou(payload) {
  const liureng = unwrapNamedObject(payload.liureng, 'liureng');
  if (!liureng || typeof liureng !== 'object') {
    throw new Error('Jinkou requires a liureng calculation payload.');
  }
  const options = { ...(payload.options || {}) };
  // 问测人出生（v3.15.0）→ 行年：交给 [行年] 段与本地引擎的属相 / 虚岁（上游 regenerateJinkouSnapshot：benMing / birthGanZi / age
  // 取自 runyear，派生函数 = components/jinkou/main/runYear.js deriveBenMingFromRunYear / deriveXuSuiFromRunYear，逐字移植如下）。
  const querent = querentRunYearOf(payload.date, payload.zone, payload);
  const runyear = querent ? querent.runyear : (payload.runyear ?? null);
  if (runyear) {
    const gz = runyear.birthGanZi ? `${runyear.birthGanZi}` : '';
    const zhi = gz.length >= 2 ? gz.charAt(1) : '';
    const age = runyear.age !== undefined && runyear.age !== null ? Number(runyear.age) : NaN;
    if (options.benMing === undefined) options.benMing = LRConst.ZiList.indexOf(zhi) >= 0 ? zhi : '';
    if (options.birthGanZi === undefined) options.birthGanZi = gz;
    if (options.age === undefined) options.age = Number.isFinite(age) && age >= 0 ? age + 1 : '';
    if (options.gender === undefined && payload.gender !== undefined && payload.gender !== null) options.gender = payload.gender;
  }
  options.diFen = resolveJinKouDiFen(
    options.diFen || payload.diFen || '',
    options.diFenAuto === true,
    normalizeTimeBranch(liureng?.nongli?.time),
    false,
  );
  if (payload.guirengType !== undefined && payload.guirengType !== null && options.guirengType === undefined) {
    options.guirengType = payload.guirengType;
  }
  // 贵神体系恒 0（六壬法）——上游 JinKouMain.js:895 [B6·P2]；此前缺省 undefined → 本地盘贵人按 0 起、
  // [起盘信息]「贵人体系」却标「星占法贵人」（JinKouSnapshot 对 undefined 落第三档）。
  if (options.guirengType === undefined || options.guirengType === null) {
    options.guirengType = 0;
  }
  if (payload.isDiurnal !== undefined && options.isDiurnal === undefined) {
    options.isDiurnal = payload.isDiurnal;
  }
  // 十二长生五行：上游缺省随日干（JinKouMain.js:1597 wx = GanZiWuXing[dayGan]，wuxingAuto），同时喂本地引擎
  // （phaseTable）与快照；此前 skill 把「四位旺相五行」(wangElem) 当十二长生五行传给快照，两个概念混了。
  const dayGan = `${(liureng.nongli && liureng.nongli.dayGanZi) || ''}`.substr(0, 1);
  // 上游 v3.16.0：'auto' / 'auto_gan'（十干长生）/ 五行 / 天干，经 resolveZhangShengKey 单源解析（金口诀页请求层同式）。
  const wuxing = resolveZhangShengKey(options.wuxing, dayGan, LRConst.GanZiWuXing[dayGan]) || '土';
  options.wuxing = wuxing;
  // 上游 v3.16.0 金口诀页 / 挂载复算：起课时区随入参（castZone = 占时 DateTime 的 zone）——月将按节气时刻定时，
  // 课上已盖了时区（Python _stamp_lesson_zone）优先，这里是兜底。
  if (options.zone === undefined || options.zone === null) {
    options.zone = payload.zone || '';
  }
  const local = buildJinKouData(liureng, options);
  if (!local || local.ready !== true) {
    throw new Error('Jinkou calculation returned no result.');
  }
  // 路由（上游 JinKouMain.assembleJinKouData:1255-1270）：五项全缺省且两源日柱对齐 → ken(kinjinkou) 行叠本地脚手架；
  // 否则本地 buildJinKouData（ken 不认五项流派；/liureng/gods 不吃时间基准，跨日界时两源日柱会差一天）。
  const isDefault = schoolsAllDefault(options);
  const ken = unwrapResultEnvelope(payload.ken_response ?? payload.kenResponse);
  const hasKen = !!(ken && typeof ken === 'object' && Array.isArray(ken.rows));
  if (!isDefault && hasKen) {
    throw new Error('jinkou route drift: schools are non-default (local engine) but a ken_response was supplied');
  }
  let data = local;
  let reason = isDefault ? 'no_ken' : 'school';
  if (isDefault && hasKen) {
    const panDay = ken.ganzhi ? ken.ganzhi.day : '';
    const lrDay = liureng.nongli ? liureng.nongli.dayGanZi : '';
    const dayAligned = !panDay || !lrDay || `${panDay}` === `${lrDay}`;
    if (dayAligned && sameFourPositions(ken, local)) {
      data = normalizeKinjinkouData(ken, local);
      reason = 'ken';
    } else if (dayAligned) {
      // v3.18.0：ken 按钟点分昼夜、本地按太阳在不在地平线上分，清早 / 傍晚两边的贵神会不同 → 整张课用本地（题头的昼夜、四位、解读一致）。
      reason = 'four_positions_differ';
    } else {
      // v3.12.0 起与上游 JinKouMain.js 同文（旧文「课时跨日界…改「时间基准」…」已随上游改写）。
      data.daySourceNote = `课时恰在换日处：两种算法的日柱不同（「${panDay}」日 / 「${lrDay}」日），已统一取「${lrDay}」日推算。`;
      reason = 'day_misaligned';
    }
  }
  if (!isDefault && (!data.plates || !data.plates.length)) {
    data.platesNote = '月将或占时未定，还没有三盘环';
  }
  // 星阙 buildJinKouSnapshotText(params, liureng, runyear, jinkouData, wuxing, guirengType, gender)：
  // 20 段含解读层（用神强弱/四位生克/应期/地支关系/相关神煞/分类用神·求财）。runyear：问测人出生推出的行年（没给 = null，[行年] 段「无」）。
  const snapshot_text = buildJinKouSnapshotText(
    buildJinkouParams(payload),
    liureng,
    runyear,
    data,
    wuxing,
    options.guirengType,
    payload.gender,
  );
  return {
    tool: 'jinkou',
    technique: 'jinkou',
    input_normalized: { ...payload, options },
    data,
    route: { schoolsDefault: isDefault, source: data.source === 'kinjinkou' ? 'kinjinkou' : 'local', reason },
    querent_born_after_cast: querentBornAfterCast(payload.date, payload.zone, payload),
    runyear, // [行年] 段用的那一份：报告盘图右下的行年 / 年龄两格也印它
    snapshot_text,
  };
}

/**
 * 上游 v3.16.0 jinkou/calc/backend.js fetchJinKouPan：自动档也把本地算好的月将随 /jinkou/pan 请求带过去——后端只认 jiedelta
 * （只写「某节后第 N 天」、不认中气），中气后半个月会晚一宫；本地按起课时刻取含中气的当令节气，按所选换将流派查表。
 * 入参 { nongli, school, zone }（school = options.schoolYueJiang：jiaojie 交节即换，其余中气换将）→ { yueJiang }（取不到 = ''）。
 */
export function runJinkouAutoYueJiang(payload) {
  const p = payload && typeof payload === 'object' ? payload : {};
  const nongli = p.nongli && typeof p.nongli === 'object' ? p.nongli : null;
  const yueJiang = nongli ? getYueJiang({ nongli }, '', p.school === 'jiaojie' ? 'jiaojie' : 'zhongqi', `${p.zone || ''}`) : '';
  return { data: { ok: true, yueJiang: yueJiang || '' } };
}
