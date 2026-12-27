// 简 → 繁：上游的判据表与转换结果。{ tables: true } → 各表（Set 展成字串）；{ text: [...], mode } → 逐条转换。
import * as rules from 'app/utils/scriptConvert/hantRules.js?expose=RULES,WORD_GUARDS,EDGE_GUARDS,TAIL_GUARDS,KE_CONTEXT,ZHI_CONTEXT,PLACE_KEEP,PLACE_LABEL_RE,CLASSIC_RULES,CLASSIC_INDEX,CLASSIC_NOT_RIGHT';
import * as words from 'app/utils/scriptConvert/hantUiWords.js?expose=WORDS,WHOLE,KEEP_IN';
import { toHant, toHantClassic, toHantUi } from 'app/utils/scriptConvert/hantConverter.js';

const plain = (key, value) => {
  if (value instanceof Set) { const all = [...value]; return all.every((x) => [...x].length === 1) ? all.join('') : all; }
  return value instanceof RegExp ? value.source : value;
};

export default async function run({ tables, text, mode }) {
  if (!tables) { return text.map({ glyph: toHant, ui: toHantUi, classic: toHantClassic }[mode]); }
  const { RULES, WORD_GUARDS, EDGE_GUARDS, TAIL_GUARDS, KE_CONTEXT, ZHI_CONTEXT, PLACE_KEEP, PLACE_LABEL_RE, CLASSIC_RULES, CLASSIC_INDEX, CLASSIC_NOT_RIGHT } = rules;
  const { WORDS, WHOLE, KEEP_IN } = words;
  return JSON.parse(JSON.stringify({ RULES, WORD_GUARDS, EDGE_GUARDS, TAIL_GUARDS, KE_CONTEXT, ZHI_CONTEXT, PLACE_KEEP, PLACE_LABEL_RE,
    CLASSIC_RULES, CLASSIC_NOT_RIGHT, CLASSIC_TO: Object.fromEntries(Object.entries(CLASSIC_INDEX).map(([key, one]) => [key, one.to])), WORDS, WHOLE, KEEP_IN }, plain));
}
