// 某公历年的五运六气（大寒换年）：不需要出生资料，给年份与时区即可。节气年盘（jieqi_year 的 wuyun）用；
// 出生时刻那一份在东亚诸术的 [五运六气]（vendor/dongya/eastAsiaSnapshot.js）。
// 干支、主客运、六气、客主加临、交运交气时刻全部取自上游 wuyunLiuqi.js，概要句与东亚诸术同一个函数；这里只把一年逐步列开。
import { LIUQI, QI_STEP_NAMES, YUN_STEP_NAMES, wuyunYear } from '../vendor/dongya/wuyunLiuqi.js';
import { wuyunYearSummary } from '../vendor/dongya/eastAsiaSnapshot.js';

export function runWuyunYear(payload) {
  const p = payload && typeof payload === 'object' ? payload : {};
  const year = Number(p.year);
  const nowMs = Number(p.now_ms);
  const nowBj = Number.isFinite(nowMs) && nowMs > 0 ? nowMs / 86400000 + 2440587.5 + 8 / 24 : NaN;
  const row = Number.isInteger(year) ? wuyunYear(year, p.zone, nowBj) : null;
  if (!row) { return { data: { ok: false, reason: 'out_of_range' }, snapshot_text: '' }; }
  const { info, timeline } = row;
  const lines = [
    '[五运六气]',
    `${year} 年（${row.gz}）：${timeline.start.at} 大寒起，至 ${timeline.end.at} 大寒止`,
    wuyunYearSummary(info),
    `五步运（主运 / 客运）：${YUN_STEP_NAMES.map((name, i) => `${name}（${timeline.yun[i].at} 起）${info.zhuyun[i].label} / ${info.keyun[i].label}`).join('；')}`,
    `六步气（主气 / 客气 · 客主加临）：${QI_STEP_NAMES.map((name, i) => `${name}（${timeline.qi[i].at} 起）${LIUQI[info.zhuqi[i]].full} / ${LIUQI[info.keqi[i]].full} · ${info.jialin[i].label}`).join('；')}`,
  ];
  if (row.yunIndex >= 0 && row.qiIndex >= 0) {
    lines.push(`今日所在：${YUN_STEP_NAMES[row.yunIndex]}（客运 ${info.keyun[row.yunIndex].label}）· ${QI_STEP_NAMES[row.qiIndex]}（客气 ${LIUQI[info.keqi[row.qiIndex]].full}，${info.jialin[row.qiIndex].label}）`);
  }
  return { data: { ok: true, year, ganzhi: row.gz, info, timeline, yun_index: row.yunIndex, qi_index: row.qiIndex }, snapshot_text: lines.join('\n') };
}

export default runWuyunYear;
