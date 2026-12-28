// zeriTree — 择日条件树的入口读法：调用方写的树 → 上游工作台的树（编译、快照、判读、回显全都吃这一种）。
//
// 上游工作台的树里，每一行自己的 joiner 是「本行与上面结果怎么连」，组没有「组内怎么连」这一项。调用方不会这么写：
// 要「A 或 B」，自然写成一个「或」组。直接交给编译就悄悄变成「A 且 B」——搜出来的少，看着却很正常。
// 上游自己的 AI 择日工具（searchElection.js toUiTree）也先转一遍，这里照它：组内连法抄到每一行、参数没写全的补这一类的缺省、
// 根是单个条件或带取反的套一层。
//
// 认三种写法：
//   ① { op:'any', conditions:[…] }                     上游 AI 工具的写法，不含糊，推荐
//   ② { kind:'group', joiner:'any', children:[…] }     每一行都没写 joiner：joiner = 组内怎么连
//   ③ 工作台存下来的树（叶子自己带 joiner）            joiner = 与上一行怎么连，原样用
const JOINERS = ['all', 'any', 'xor'];
const MAX_DEPTH = 24;

const childrenOf = (node) => (Array.isArray(node.conditions) ? node.conditions : node.children);
const isGroup = (node) => node.kind === 'group' || Array.isArray(childrenOf(node));
const isNode = (node) => !!node && typeof node === 'object';

function leafWithJoiner(node) {
  if (!isNode(node)) { return false; }
  return isGroup(node) ? (childrenOf(node) || []).some(leafWithJoiner) : JOINERS.includes(node.joiner);
}

/** { tree, problems }：problems 与 zeriParamCheck 的 structural 同形；读不懂的节点原样留着，由那边点名。 */
export function readConditionTree(registry, given) {
  const problems = [];
  if (!isNode(given) || Array.isArray(given)) { return { tree: given || null, problems }; }
  const byRow = leafWithJoiner(given);

  const read = (node, joiner, path, depth) => {
    if (!isNode(node) || depth > MAX_DEPTH) {
      if (depth > MAX_DEPTH) { problems.push({ path, problem: 'too_deep', message: `条件树嵌套过深（最多 ${MAX_DEPTH} 层）` }); }
      return node;
    }
    if (!isGroup(node)) {
      const spec = registry[node.type];
      return { ...node, kind: 'leaf', negate: !!node.negate, joiner, params: { ...JSON.parse(JSON.stringify((spec && spec.defaults) || {})), ...(node.params || {}) } };
    }
    const rows = childrenOf(node) || [];
    const own = node.op || node.joiner;
    if (own !== undefined && own !== null && !JOINERS.includes(own)) {
      problems.push({ path, problem: 'unknown_joiner', given: own, message: `${path} 的连法「${own}」不认识：all（且）/ any（或）/ xor（异或）` });
    }
    const perRow = byRow && !node.op;
    const inside = JOINERS.includes(own) ? own : 'all';
    const later = rows.slice(1).map((row) => (isNode(row) ? row.joiner : undefined));
    // 工作台的树里，内层组的 joiner 是它与上一行的连法，合法；每一行都写明了自己的 joiner 就不含糊
    const clear = later.every((mark) => mark === inside) || (depth > 0 && later.every((mark) => JOINERS.includes(mark)));
    if (perRow && inside !== 'all' && !clear) {
      problems.push({ path, problem: 'ambiguous_joiner',
        message: `${path} 整组写的是 ${inside}，里面的条件又各写各的 joiner，说不清怎么连；请写成 {"op":"${inside}","conditions":[…]}，条件上不写 joiner` });
    }
    const link = (row) => (perRow ? (isNode(row) && JOINERS.includes(row.joiner) ? row.joiner : 'all') : inside);
    return {
      kind: 'group', negate: !!node.negate, joiner,
      children: rows.map((row, i) => read(row, link(row), `${path}[${i}]`, depth + 1)),
    };
  };

  const root = isGroup(given) && !given.negate ? given : { op: 'all', conditions: [given] };   // 根组没有「非」：带「非」的套一层
  return { tree: read(root, 'all', 'conditions', 0), problems };
}
