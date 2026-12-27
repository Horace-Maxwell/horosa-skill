// 西洋盘一族的正文金标：{ jobs: { 名字: { kind, … } } } → { 名字: 正文 }。盘面回包、fields 都由调用方给，这里只叫上游的函数。
import { buildAstroSnapshotContent } from 'app/utils/astroAiSnapshot/store.js';
import { buildClassicalSection } from 'app/utils/astroAiSnapshot/classical.js';
import { buildRelativeSnapshotText } from 'app/components/astro/AstroRelative.js';
import { DEFAULT_OBJECTS } from 'app/constants/AstroConst.js';
import { buildJieQiSuSection } from 'app/components/jieqi/main/snapshot.js?expose=buildJieQiSuSection';

const wrap = (fields) => Object.fromEntries(Object.entries(fields || {}).map(([key, value]) => [key, { value }]));
const KINDS = {
  content: (j) => buildAstroSnapshotContent(j.chart, wrap(j.fields), j.options || {}),
  classical: (j) => buildClassicalSection(j.chart).join('\n'),
  jieqiSu: (j) => buildJieQiSuSection(j.chart, wrap(j.fields), DEFAULT_OBJECTS),
  relative: (j) => buildRelativeSnapshotText(j.comp),
};

export default async function run({ jobs }) {
  return Object.fromEntries(Object.entries(jobs).map(([name, job]) => [name, KINDS[job.kind](job)]));
}
