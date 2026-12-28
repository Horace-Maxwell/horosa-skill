// zeriNatal — 择日「用事人本命」：出生日期时间 → 扫描引擎认的本命上下文。
//
// 解析走上游各择日页自己的 resolveNatal（vendored，与上游 AI 择日工具 search_zeri 同一个函数）；这里只管入口：
// 认两种给法（出生日期时间 / 早先存下的已解析本命），条件要本命而没给就说清，而不是照搜一遍全不成立。
import { resolveNatal as resolveBazi } from '../vendor/zeri/BaziZeriMain.js';
import { resolveNatal as resolveZiwei } from '../vendor/zeri/ZiweiZeriMain.js';
import { resolveNatal as resolveLiureng } from '../vendor/zeri/LiurengZeriMain.js';
import { resolveNatal as resolveSanshi } from '../vendor/zeri/SanshiZeriMain.js';
import { indiaNatalPayload } from '../vendor/divination/zeri/indiaZeriNatal.js';
import { ziweiPageScanOptions } from '../vendor/divination/zeri/ziweiZeriScanEngine.js';

// 本命与扫描同一份口径（上游 zeriSchools.js ziwei.resolveNatal）：给了安星农历就本命也照它
function resolveZiweiNatal(birth, options) {
  const page = ziweiPageScanOptions(options);
  if (options.ziweiLunarBasis) { page.ziweiLunarBasis = options.ziweiLunarBasis; }
  return resolveZiwei(birth, page);
}

const RESOLVERS = { bazizeri: resolveBazi, ziweizeri: resolveZiweiNatal, liurengzeri: resolveLiureng, sanshizeri: resolveSanshi };
// 已解析的本命各家认的键（上游存案 / 方案里就是这种形状）
const RESOLVED_KEYS = ['yearZhi', 'dayGan', 'dayZhi', 'mingZhi', 'bornYear', 'xingnianZhi'];
const EXAMPLE = '{"date":"1990-05-04","time":"12:30","zone":"+08:00","gender":1}';

/** 条件树里要用到本命的条件类（注册表「本命」一类）的名字。 */
export function natalConditionLabels(registry, node) {
  if (!node || typeof node !== 'object') { return []; }
  const children = node.children || node.conditions;
  if (Array.isArray(children)) { return [...new Set(children.flatMap((child) => natalConditionLabels(registry, child)))]; }
  const spec = registry[node.type];
  return spec && /本命$/.test(`${spec.category || ''}`) ? [spec.label] : [];
}

/** { natal } | { error }；natal = null 表示没给。`needed` = 条件树里要本命的条件名；没给出生地时区按搜索地的算（上游同）。 */
export function resolveZeriNatal(technique, given, options, needed, zone) {
  const resolve = RESOLVERS[technique];
  if (!resolve) { return { natal: null }; }
  const input = given && typeof given === 'object' && Object.keys(given).length ? given : null;
  if (!input) {
    return needed.length
      ? { error: `条件「${needed.join('」「')}」要用事人的出生日期时间：给 natal，例如 ${EXAMPLE}；没有就去掉这几条。` }
      : { natal: null };
  }
  if (!input.date) {
    return RESOLVED_KEYS.some((key) => input[key])
      ? { natal: input }
      : { error: `natal 要给用事人的出生日期时间，例如 ${EXAMPLE}。` };
  }
  const gender = input.gender === undefined || input.gender === null || input.gender === '' ? null : Number(input.gender);
  if (gender === null && needed.length && /^(liureng|sanshi)zeri$/.test(technique)) {
    return { error: '本命 / 行年的条件要用事人的性别（男顺女逆，差得很远）：natal.gender 给 1（男）或 0（女）。' };
  }
  const time = `${input.time || '12:00:00'}`;
  const natal = resolve({ date: `${input.date}`, time: time.length === 5 ? `${time}:00` : time, zone: input.zone || zone || '+08:00', gender: gender === 0 ? 0 : 1 }, options);
  return natal ? { natal } : { error: `用事人的出生「${input.date} ${time}」排不出本命，请核对日期时间。` };
}

/** 印度择日：本命只要月宿（1-27）/ 月座（1-12）→ 后端请求体的 natal。给了出生日期时间的，Python 先起一张盘换成这两项。 */
export function resolveIndiaNatal(given, needed) {
  const input = given && typeof given === 'object' ? given : {};
  const natal = indiaNatalPayload(input.moonNak, input.moonSign);
  if (natal || !(needed.length || Object.keys(input).length)) { return { natal }; }
  return { error: `${needed.length ? `条件「${needed.join('」「')}」要用事人的本命月宿 / 月座：` : ''}给 natal 出生日期时间，例如 ${EXAMPLE}，或直接给 {"moonNak":1-27,"moonSign":1-12}${needed.length ? '；没有就去掉这几条' : ''}。` };
}
