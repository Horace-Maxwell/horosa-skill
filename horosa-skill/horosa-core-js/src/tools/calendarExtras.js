import { buildNongliSnapshotText } from '../vendor/calendar/NongLiMain.js';
import { buildHuangliSnapshotText } from '../vendor/calendar/huangliSnapshot.js';
import { buildHuangliDay } from '../vendor/calendar/huangliDay.js';
import { buildTongshuSnapshotText } from '../vendor/calendar/tongshuSnapshot.js';
import { DEFAULT_TONGSHU_SETTINGS } from '../vendor/calendar/tongshuSchools.js';
import { tongshuSchoolCheck } from './tongshu.js';
import { buildRiziSnapshotText } from '../vendor/calendar/riziSnapshot.js';
import { personBazi, buildPersonalizedDates } from '../vendor/calendar/riziEngine.js';
import { buildYearAuspicious } from '../vendor/calendar/yearAuspicious.js';
import { datePartOf } from '../vendor/bazi/dateStrSafe.js';
import { defaultAfter23NewDay, defaultLateZiHourUseNextDay } from '../vendor/bazi/dayBoundary.js';

/** 一段正文 → [方法说明] 的内容行（没有就空）。 */
const methodOf = (raw) => ((raw.split(/\n(?=\[)/).find((block) => block.startsWith('[方法说明]')) || '').split('\n').slice(1).map((l) => l.trim()).filter(Boolean));

/**
 * 黄历页四个「子模块」的正文，供 `calendar` 聚合键使用。
 *
 * 上游 `calendar` 是**页面聚合快照**：NongLi（走后端 /calendar/month）+ HuangLi + Tongshu + Rizi 四子并出。
 * NongLi 的正文由上游 buildNongliSnapshotText 拿 Python 给的月历回包（month）排；后三子是纯前端推演。Python 把后三子插在
 * NongLi 的 [方法说明] 之前。
 *
 * 段的取舍（避免与 NongLi 段重复）：
 * - huangli：只取中间 8 段，丢掉它自带的 [起盘信息]（calendar 已由 NongLi 提供），[方法说明] 进 methods；
 * - tongshu：取 [通书择日] 与 [本月逐日表]（v58 候选段，只有董公/天元乌兔两派产），[方法说明] 进 methods；
 * - rizi：[日子馆·个性化择日] + [当事人八字] + [个性化吉日榜 …] + [所选吉日·完整日课]，**只有传了 persons 才产**；
 *   不给 persons（上游 v3.16.0 search_rizi）→ [年度黄道吉日榜]：这一年这件事的通书吉日榜，不看任何人的八字（黄历页同一函数）
 *   （无当事人就没有个性化可言）；[方法说明] 进 methods。
 *
 * payload: {
 *   year, month, day, hour?,                       // 选中日
 *   calendar: {days, prevDays, zone, lon, queryMonth, dateSelected?, yearGua?: {guaName, desc}},   // /calendar/month 回包 + 查询口径
 *   tongshu?: {school, event, liexiuUse, mingYear},
 *   rizi?: {event, year, topN?, persons:[{name, date, time, gender, role}]}
 * }
 * return : { nongli, text, methods, errors? }   // text = 后三子已按上游段序拼好；methods = 三子各自的 [方法说明] 行（段名重复，
 *                                                // 由 Python 冠上来源并进唯一的那一段）；errors = 显式入参认不出（如通书流派键）
 */
export function runCalendarExtras(payload) {
  const source = payload && typeof payload === 'object' ? payload : {};
  const year = Number(source.year);
  const month = Number(source.month);
  const day = Number(source.day);
  if (!Number.isFinite(year) || !Number.isFinite(month) || !Number.isFinite(day)) {
    return { nongli: '', text: '', methods: [] };
  }
  const blocks = [];
  const errors = [];
  const methods = [];
  const note = (label, raw) => { methods.push(...methodOf(raw).map((line) => `${label}：${line}`)); };

  // —— 农历（查询月份 / 时区写法、上弦望下弦、选中日详情全随上游）
  const cal = source.calendar && typeof source.calendar === 'object' ? source.calendar : {};
  const nongli = buildNongliSnapshotText({
    days: cal.days, prevDays: cal.prevDays, date: { format: () => cal.queryMonth, zone: cal.zone }, lon: cal.lon, dateSelected: cal.dateSelected, yearGua: cal.yearGua,
  });

  // —— 老黄历八段（去掉首尾两段，它们与 NongLi 的同名段重复）
  try {
    const hour = Number.isFinite(Number(source.hour)) ? Number(source.hour) : 12;
    const raw = buildHuangliSnapshotText(buildHuangliDay(year, month, day, hour)) || '';
    const kept = raw
      .split(/\n(?=\[)/)
      .filter((block) => !block.startsWith('[起盘信息]') && !block.startsWith('[方法说明]'));
    if (kept.length) {
      blocks.push(kept.join('\n').trim());
      note('老黄历', raw);
    }
  } catch (error) {
    /* 单子模块失败不带崩其余段 —— 与上游「取不到就不出该段」同口径 */
  }

  // —— 通书择日一段
  try {
    const ts = source.tongshu && typeof source.tongshu === 'object' ? source.tongshu : {};
    const ymd = `${year}-${`${month}`.padStart(2, '0')}-${`${day}`.padStart(2, '0')}`;
    const settings = { ...DEFAULT_TONGSHU_SETTINGS, ...ts, date: ymd };
    // 显式给了认不出的流派键 → 回报（Python 抛结构化错误），不印「（该流派待实现）」冒充结论。
    const bad = tongshuSchoolCheck(ts.school);
    if (bad) {
      errors.push({ section: '通书择日', ...bad });
    } else {
      const raw = buildTongshuSnapshotText(settings, ymd) || '';
      const kept = raw.split(/\n(?=\[)/).filter((block) => block.startsWith('[通书择日]') || block.startsWith('[本月逐日表]'));
      if (kept.length) {
        blocks.push(kept.join('\n').trim());
        note('通书择日', raw);
      }
    }
  } catch (error) {
    /* 同上 */
  }

  // —— 日子馆两段（仅在给了当事人时产出）
  try {
    const rz = source.rizi && typeof source.rizi === 'object' ? source.rizi : null;
    const people = rz && Array.isArray(rz.persons) ? rz.persons : [];
    if (rz && !people.length) {
      // 上游 v3.16.0 utils/aiTools/tools/searchRizi.js：不给当事人 = 年度黄道吉日榜（buildYearAuspicious，与黄历页那张榜同一函数）。
      // 表头 / 列 / 依据串逐字同上游；段头独占一行（skill 导出解析器要求段头单列一行；上游写成「[年度黄道吉日榜] 年份 · 事项」同一行）。
      const event = rz.event || 'marriage';
      const rzYear = Number(rz.year) || year;
      const topN = Number(rz.topN) || 15;
      const bucket = (buildYearAuspicious(rzYear, { events: [event], topN }) || {})[event];
      const list = ((bucket && bucket.list) || []).filter((d) => !rz.strongOnly || d.score >= 8);
      const label = (bucket && bucket.label) || event;
      const lines = ['[年度黄道吉日榜]', `${rzYear} 年 · ${label}(不结合个人八字)`,
        '| 公历 | 星期 | 农历 | 日干支 | 建除 | 值宿 | 黄黑道 | 评分 | 依据 |', '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
        .concat(list.map((d) => `| ${d.ymd} | ${d.week || ''} | ${d.lunar || ''} | ${d.ganzhi || ''} | ${d.jianchu || ''} | ${d.xiu || ''} | ${d.huangdao || ''} | ${d.score} | ${(d.reasons || []).map((r) => (r && typeof r === 'object' ? `${r.text || ''}` : `${r || ''}`)).filter(Boolean).join(';')} |`));
      if (!list.length) { lines.push('(这一年这件事没有评上榜的日子)'); }
      blocks.push(lines.join('\n'));
    }
    if (people.length) {
      // 上游 RiziMain.baziOf：person 本身保留，八字挂在它的 `bazi` 字段上（riziSnapshot 用
      // `persons.filter(p => p && p.bazi)` 决定 [当事人八字] 段出不出）。
      // 🔴 `time` 必须是**纯时刻**。下游 parseDateTime（baziLunarLocal.js:247）做
      // `time.split(':')` 后 Number()，传完整日期时间串时首段 '2020-01-01 14' → NaN → hour 恒 0，
      // 于是每个当事人都按 00:30 起盘、时柱恒子时、23 点日界永不触发；而这些喜忌又喂
      // scoreDayForPerson，整个 [日子馆·个性化择日] 排名都建立在错盘上。
      const persons = people.map((p) => {
        let bazi = null;
        try {
          // 上游 RiziMain.baziOf（v3.13.0 RiziMain.js:76-92）：日界 / 晚子时随全局（出厂 1/1）显式下发——
          // （vendored v3.13.0 buildLocalBaziResult 缺键也取全局；显式下发与上游同形，不靠引擎缺省。）
          // 日期段走 datePartOf（公元前 '-0300-03-10' 不被 slice(0, 10) 截成 '-0300-03-1'）。
          // v3.13.1 RiziMain.js:86-90：时区随当事人生辰下发（交节按绝对时刻判；不传 = 引擎按东八区，
          // 节气前后出生者换时区年 / 月柱不变）。skill 的当事人只在给了 zone 时下发（缺省 = 旧行为东八区，零回归）。
          bazi = personBazi({
            date: datePartOf(`${p.date || ''}`),
            time: `${p.time || '12:00:00'}`.slice(0, 8),
            ...(p.zone !== undefined && p.zone !== null && `${p.zone}` !== '' ? { zone: `${p.zone}` } : {}),
            gender: p.gender,
            after23NewDay: defaultAfter23NewDay() ? 1 : 0,
            lateZiHourUseNextDay: defaultLateZiHourUseNextDay() ? 1 : 0,
          });
        } catch (error) {
          bazi = null;
        }
        return { ...p, bazi };
      });
      const event = rz.event || 'marriage';
      const rzYear = Number(rz.year) || year;
      const result = buildPersonalizedDates({
        event,
        persons,
        year: rzYear,
        topN: Number(rz.topN) || 15,
      });
      const raw = buildRiziSnapshotText({ event, year: rzYear, persons, result }) || '';
      if (raw.trim()) {
          // `[个性化吉日榜 Top N／全年候选 M]` 是动态段头：上游 v58 把它登记成 calendar 的独立段并在
        // mapLegacySectionTitle 里折叠成静态名 [Q-271/ZC-17]——skill 的 map_legacy_section_title 同式折叠，
        // 段头原样保留（此前是删掉段头、把榜单并进上一段）。
        const cleaned = raw
          .split(/\n(?=\[)/)
          .filter((block) => !block.startsWith('[方法说明]'))
          .join('\n');
        if (cleaned.trim()) {
          blocks.push(cleaned.trim());
          note('日子馆', raw);
        }
      }
    }
  } catch (error) {
    /* 同上 */
  }

  return { nongli, text: blocks.join('\n\n'), methods, ...(errors.length ? { errors } : {}) };
}

export default runCalendarExtras;
