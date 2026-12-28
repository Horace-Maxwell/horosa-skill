// 简 → 繁：上游的转换结果。{ text: [...], mode } → 逐条转换。判据表不走这里（见 tests/upstream_hant_tables.mjs：CI 上也读得到）。
import { toHant, toHantClassic, toHantUi } from 'app/utils/scriptConvert/hantConverter.js';

export default async function run({ text, mode }) {
  return text.map({ glyph: toHant, ui: toHantUi, classic: toHantClassic }[mode]);
}
