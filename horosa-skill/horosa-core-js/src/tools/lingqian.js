// 灵签（上游 v3.17.0 之后的公开主线 82233ce2）：摇签筒落一支签 → 掷筊请示 → 按签号查签文，出七段快照。纯本地，无后端。
// 签谱四部：关帝 guandi（100 签，缺省）/ 江东王 jiangdong（100）/ 洪恩真君 hongen（53）/ 注生堂 zhusheng（64，专占生育）。
//
// 求签三档与上游 resolveLingqianSeed 同名同义：random（缺省）= 当场取系统随机记录 tr1-…；time_seed = 占时种子（同一分钟同签）；
// seed 显式 = 手动档（回传的 tr1- 记录或任意串，原样重开）。
// 🔴 签是冻结值：给了 no（庙里已求得的签号，或上次的结果）就照它查签文，绝不重求。
import { castTimeLines } from '../shared/castTime.js';
import { LINGQIAN_SETS } from '../vendor/lingqian/data/lingqianSets.js';
import { JIAO_MODES, drawLingqian, resolveLingqianSeed } from '../vendor/lingqian/core/lingqianCast.js';
import {
  DEFAULT_LINGQIAN_SET, DEFAULT_LINGQIAN_VISIBLE, LINGQIAN_CATEGORY_OPTIONS, LINGQIAN_SET_KEYS, buildLingqianSnapshotText, findLingqianSet, findLingqianSign,
  lingqianOrdinal, lingqianSetLabel,
} from '../vendor/lingqian/lingqianSnapshot.js';

const JIAO_KEYS = JIAO_MODES.map((item) => item.value);
const CATEGORY_KEYS = LINGQIAN_CATEGORY_OPTIONS.map((item) => item.value);
const given = (value) => value !== undefined && value !== null && `${value}`.trim() !== '';

// 上游 computeTimeSeed 读 `{ value: { format(fmt) } }`；headless 用等价 shim，种子算法留在 vendored 文件里。
function fieldsFor(when) {
  const pad = (n, width) => `${n}`.padStart(width, '0');
  const table = { YYYY: pad(when.year, 4), MM: pad(when.month, 2), DD: pad(when.day, 2), HH: pad(when.hour, 2), mm: pad(when.minute, 2) };
  const value = { format: (pattern) => table[pattern] || '' };
  return { date: { value }, time: { value } };
}

function invalid(field, value, allowed) {
  return { data: { ok: false, reason: 'invalid_input', error: { field, value, allowed } }, snapshot_text: '' };
}

export function runLingqian(payload) {
  const p = payload && typeof payload === 'object' ? payload : {};
  const setKey = given(p.set) ? p.set : DEFAULT_LINGQIAN_SET;
  const set = findLingqianSet(setKey);
  if (!set) { return invalid('set', p.set, LINGQIAN_SET_KEYS); }
  const jiao = given(p.jiao) ? p.jiao : 'one';
  if (!JIAO_KEYS.includes(jiao)) { return invalid('jiao', p.jiao, JIAO_KEYS); }
  const category = given(p.category) ? p.category : 'general';
  if (!CATEGORY_KEYS.includes(category)) { return invalid('category', p.category, CATEGORY_KEYS); }

  let no; let rounds = []; let seed = null; let seedMode = 'number';
  if (given(p.no)) {
    no = Number(p.no);
    if (!Number.isInteger(no) || no < 1 || no > set.count) { return invalid('no', p.no, [1, set.count]); }
  } else {
    seedMode = given(p.seed) ? 'manual' : (p.seedMode === 'time_seed' ? 'time_seed' : 'random');
    if (seedMode === 'time_seed' && !p.when) { return invalid('seedMode', p.seedMode, ['random']); }
    seed = resolveLingqianSeed(seedMode, given(p.seed) ? `${p.seed}`.trim() : null, seedMode === 'time_seed' ? fieldsFor(p.when) : null);
    ({ no, rounds } = drawLingqian(seed, { count: set.count, jiao }));
  }
  const visible = { ...DEFAULT_LINGQIAN_VISIBLE };
  Object.keys(visible).forEach((key) => { if (p.visible && typeof p.visible[key] === 'boolean') { visible[key] = p.visible[key]; } });
  const sign = findLingqianSign(set.key, no);
  return {
    data: {
      ok: true, set: set.key, set_label: lingqianSetLabel(set.key), no, ordinal: lingqianOrdinal(no), grade: sign.grade || null,
      jiao: seedMode === 'number' ? null : jiao, category, rounds, seed, seed_mode: seedMode, source: set.source,
    },
    snapshot_text: buildLingqianSnapshotText({
      set: set.key, no, rounds, jiao, manualPick: seedMode === 'number', question: p.question || '', category, visible,
      timeLines: castTimeLines(p.castAt),
    }),
  };
}

export const LINGQIAN_SET_COUNTS = Object.fromEntries(LINGQIAN_SETS.map((item) => [item.key, item.count]));
export default runLingqian;
