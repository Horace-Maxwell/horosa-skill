// 上游简繁判据表（hantRules.js / hantUiWords.js），由上游代码自己求值出来，JSON 写到 stdout。
//
//   node tests/upstream_hant_tables.mjs <Horosa-Web/astrostudyui/src/utils/scriptConvert>
//
// 这两份文件不依赖任何包，所以不走 upstream_run.mjs：那条路要上游装好 node_modules，CI 的上游检出没有，用例会整条跳过。
// 没导出的表靠在副本末尾补一句 export 取到；上游哪天给它们加了 import，这里当场报错，不会悄悄少比。
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import process from 'node:process';
import { pathToFileURL } from 'node:url';

const TABLES = {
  'hantRules.js': ['RULES', 'WORD_GUARDS', 'EDGE_GUARDS', 'TAIL_GUARDS', 'KE_CONTEXT', 'ZHI_CONTEXT', 'PLACE_KEEP', 'PLACE_LABEL_RE', 'CLASSIC_RULES', 'CLASSIC_INDEX', 'CLASSIC_NOT_RIGHT'],
  'hantUiWords.js': ['WORDS', 'WHOLE', 'KEEP_IN'],
};
const plain = (key, value) => {
  if (value instanceof Set) { const all = [...value]; return all.every((x) => [...x].length === 1) ? all.join('') : all; }
  return value instanceof RegExp ? value.source : value;
};

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'horosa-hant-tables-'));
try {
  const out = {};
  for (const [file, names] of Object.entries(TABLES)) {
    const copy = path.join(tmp, file.replace(/\.js$/, '.mjs'));
    fs.writeFileSync(copy, `${fs.readFileSync(path.join(process.argv[2], file), 'utf8')}\nexport { ${names.map((n) => `${n} as __${n}`)} };\n`);
    const mod = await import(pathToFileURL(copy).href);
    for (const name of names) { out[name] = mod[`__${name}`]; }
  }
  out.CLASSIC_TO = Object.fromEntries(Object.entries(out.CLASSIC_INDEX).map(([key, one]) => [key, one.to]));
  delete out.CLASSIC_INDEX;
  process.stdout.write(JSON.stringify(out, plain));
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
