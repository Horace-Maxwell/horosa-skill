// 起卦时间三行（公历 + 时区 / 农历 / 四柱）：上游各卜类页与无头快照同一处拼法（utils/divinationTimeDraft.js buildQiKeTimeLines）。
// 这里只把 Python 给的一组平铺入参包成上游读的 fields 形状；农历与四柱由同一份本地历法算，不发 HTTP。
// 本地历法域外（公元 1–9999 年之外）只写公历那一行。没给日期 → 不写。
import { buildQiKeTimeLines, deriveLocalNongli } from '../vendor/utils/divinationTimeDraft.js';

const bit = (value, fallback) => (value === undefined || value === null || value === '' ? fallback : Number(value));

export function castTimeLines(at) {
  if (!at || typeof at !== 'object' || !at.date) { return []; }
  const date = `${at.date}`.replace(/\//g, '-');
  const time = /^\d{1,2}:\d{2}$/.test(`${at.time ?? ''}`) ? `${at.time}:00` : `${at.time || ''}`;
  const value = { format: (pattern) => (pattern === 'YYYY-MM-DD' ? date : time) };
  const fields = {
    date: { value }, zone: { value: at.zone || '' }, lon: { value: at.lon || '' }, lat: { value: at.lat || '' },
    ad: { value: date.startsWith('-') ? -1 : 1 }, timeAlg: { value: bit(at.timeAlg, 0) },
    after23NewDay: { value: bit(at.after23NewDay, 1) }, lateZiHourUseNextDay: { value: bit(at.lateZiHourUseNextDay, 1) },
  };
  if (time) { fields.time = { value }; }
  // 农历算不出（域外 / 没给时刻）时给一个空对象：上游函数就只写公历行，不去取后端
  return buildQiKeTimeLines(fields, (time && deriveLocalNongli(fields)) || {});
}
