import { Solar } from 'lunar-javascript';
import { buildFlowDays, buildFlowHours, buildFlowMonthsByYear } from '../vendor/bazi/baziLunarLocal.js';
import { buildBaziPeriodLines, gzText } from '../vendor/bazi/baziSnapshotLines.js';
import { buildZiweiPeriodLines } from '../vendor/ziwei/ziweiSnapshotLayers.js';

/**
 * 运限按公历日期选（八字 [多运限·指定时段] / 紫微 [运限]）。
 *
 * 上游两支都由界面勾选驱动，选的是序号：八字 流月 = 节气月序、流日 = 锚定月里的几号；紫微 流月 / 流日 = 农历月、日。
 * 会话里用户说的是「今天」「这周」「3 月 15 日」，换成序号要查节气表 / 农历——那是引擎的活，不该让调用方算。
 * period 因此多认三个写法，序号写法照旧原样交给上游 builder：
 *   liuri: ['2027-03-15', …]            公历日期
 *   from / to: '2027-03-01', '2027-03-31'  起止（含两端，Python 侧限 62 天）；7 天以内逐日，更长只列到流月
 * 干支、十神、四化全部取自上游同一批函数，这里只做「哪一天落在哪一月」的查找与拼段。
 */
const ISO = /^(\d{1,4})-(\d{1,2})-(\d{1,2})$/;
const DAY_LIST_LIMIT = 7;
const FLOW_MONTH_TERMS = ['立春', '惊蛰', '清明', '立夏', '芒种', '小暑', '立秋', '白露', '寒露', '立冬', '大雪', '小寒'];
const SHICHEN_LABEL = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
const LUNAR_MONTH = ['正月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '冬月', '腊月'];

const list = (value) => (Array.isArray(value) ? value : []);
const solarOf = (text) => {
  const hit = ISO.exec(`${text}`.trim());
  return hit ? Solar.fromYmd(Number(hit[1]), Number(hit[2]), Number(hit[3])) : null;
};

/** period → { solars: 选到的公历日, daily: 要不要逐日, rest: 仍按序号选的部分 }；没有日期写法 → null（整份原样走上游）。 */
export function readPeriodDates(period) {
  if (!period || typeof period !== 'object') { return null; }
  const named = list(period.liuri).filter((day) => ISO.test(`${day}`.trim())).map(solarOf);
  const from = solarOf(period.from);
  const to = solarOf(period.to);
  if (!named.length && !(from && to)) { return null; }
  const solars = [...named];
  let daily = true;
  if (from && to) {
    const span = [];
    for (let day = from; span.length < 400 && day.toYmd() <= to.toYmd(); day = day.next(1)) { span.push(day); }
    daily = span.length <= DAY_LIST_LIMIT;
    solars.push(...span);
  }
  const { from: _from, to: _to, ...rest } = period;
  rest.liuri = list(period.liuri).filter((day) => !ISO.test(`${day}`.trim()));
  return { solars, daily, named: named.map((day) => day.toYmd()), rest };
}

/** 把快照里 [title] 那一段的正文换成 lines（段头与前后段不动）。 */
export function replaceSection(text, title, lines) {
  const all = `${text}`.split('\n');
  const start = all.findIndex((line) => line.trim() === `[${title}]`);
  if (start < 0) { return text; }
  let end = all.findIndex((line, index) => index > start && /^\[[^\]]+\]$/.test(line.trim()));
  if (end < 0) { end = all.length; }
  const tail = all.slice(end);
  return [...all.slice(0, start + 1), ...lines, ...(tail.length ? ['', ...tail] : [])].join('\n');
}

const body = (lines, title) => list(lines).filter((line) => line !== '' && line !== `[${title}]`);
const unique = (items) => [...new Set(items)];

/** 八字：某公历日所在的节气月（{ flowYear, ord, fm }）；可靠年份之外 → null。 */
function flowMonthOf(solar, dayGan) {
  const ymd = solar.toYmd();
  const year = solar.getYear();
  let hit = null;
  [year - 1, year].forEach((flowYear) => {
    buildFlowMonthsByYear(flowYear, null, dayGan).forEach((fm) => {
      if (fm.date <= ymd) { hit = { flowYear, ord: FLOW_MONTH_TERMS.indexOf(fm.term) + 1, fm }; }
    });
  });
  return hit;
}

export function baziPeriodBody(bazi, period, params) {
  const picked = readPeriodDates(period);
  if (!picked) { return null; }
  const day = ((bazi && bazi.fourColumns) || {}).day || {};
  const dayGan = `${day.ganzi || day.ganZhi || gzText(day)}`.charAt(0);
  const title = '多运限·指定时段';
  const found = { year: [], month: [], day: [], hour: [], note: [] };
  const seen = new Set();
  picked.solars.forEach((solar) => {
    const ymd = solar.toYmd();
    const at = flowMonthOf(solar, dayGan);
    if (!at) { found.note.push(`（${ymd} 在本地历法的可靠年份之外，未列）`); return; }
    found.year.push(...body(buildBaziPeriodLines(bazi, { liunian: [at.flowYear] }, params), title));
    found.month.push(`流月：${at.flowYear}年 第${at.ord}月（${at.fm.term}，${at.fm.date}${at.ord === 12 ? '（跨次年初）' : ''}）${gzText(at.fm)}`);
    if (seen.has(ymd) || !(picked.daily || picked.named.includes(ymd))) { return; }
    seen.add(ymd);
    const flowDay = buildFlowDays(solar.getYear(), solar.getMonth(), dayGan).find((item) => item.day === solar.getDay());
    if (flowDay) {
      found.day.push(`流日：${flowDay.date || ymd} ${gzText(flowDay)}${at.fm.date === ymd ? `（当日交${at.fm.term}，交节时刻之前仍属上一个节气月）` : ''}`);
    }
  });
  if (seen.size === 1) {
    const solar = picked.solars[0];
    const hours = buildFlowHours(solar.getYear(), solar.getMonth(), solar.getDay(), dayGan);
    list(period.liushi).forEach((index) => {
      const hour = hours.find((item) => item.hourIdx === index);
      if (hour) { found.hour.push(`流时：${solar.toYmd()} ${SHICHEN_LABEL[index]}时 ${gzText(hour)}`); }
    });
  } else if (list(period.liushi).length) {
    found.note.push('（流时只在选了单独一天时列）');
  }
  const { liushi: _liushi, ...byOrder } = picked.rest;
  const ordered = ['liunian', 'liuyue', 'liuri'].some((key) => list(byOrder[key]).length) ? body(buildBaziPeriodLines(bazi, byOrder, params), title) : [];
  return unique([...ordered, ...found.year, ...found.month, ...found.day, ...found.hour, ...found.note]);
}

/** 紫微：同一批日期按农历月分组，每组交给上游 builder，段按 ◆ 头去重。 */
export function ziweiPeriodBody(chart, period) {
  const picked = readPeriodDates(period);
  if (!picked) { return null; }
  const title = '运限';
  const groups = new Map();
  const legend = [];
  const notes = [];
  const seen = new Set();
  picked.solars.forEach((solar) => {
    const ymd = solar.toYmd();
    if (seen.has(ymd)) { return; }
    seen.add(ymd);
    const lunar = solar.getLunar();
    const month = lunar.getMonth();
    const daily = picked.daily || picked.named.includes(ymd);
    if (month < 0) {
      notes.push(`（${ymd} 在农历闰${LUNAR_MONTH[-month - 1]}：流月表只有十二个平月，未列）`);
      return;
    }
    const key = `${lunar.getYear()}-${month}`;
    if (!groups.has(key)) { groups.set(key, { liunian: [lunar.getYear()], liuyue: [month], liuri: [] }); }
    if (daily) {
      groups.get(key).liuri.push(lunar.getDay());
      legend.push(`${ymd} = 农历${lunar.getYear()}年${LUNAR_MONTH[month - 1]}${lunar.getDayInChinese()}`);
    }
  });
  if (seen.size === 1 && groups.size === 1) { [...groups.values()][0].liushi = list(period.liushi); }
  else if (list(period.liushi).length) { notes.push('（流时只在选了单独一天时列）'); }
  const { liushi: _liushi, ...byOrder } = picked.rest;
  const selections = [...groups.values()];
  if (['daxian', 'daxianOrd', 'liunian', 'liuyue', 'liuri'].some((key) => list(byOrder[key]).length)) { selections.unshift(byOrder); }
  const blocks = [];
  selections.forEach((selection) => {
    body(buildZiweiPeriodLines(chart, selection), title).forEach((line) => {
      if (line.startsWith('◆')) { blocks.push([line]); } else if (blocks.length) { blocks[blocks.length - 1].push(line); }
    });
  });
  const level = (block) => ['大限', '流年', '流月', '流日', '流时'].findIndex((name) => block.startsWith(`◆ ${name}`));
  const merged = unique(blocks.map((block) => block.join('\n'))).map((text, index) => ({ text, index }))
    .sort((a, b) => level(a.text) - level(b.text) || a.index - b.index).map((item) => item.text);
  return [...(legend.length ? [`公历对照：${unique(legend).join('；')}`] : []), ...unique(notes), ...merged.join('\n').split('\n').filter(Boolean)];
}
