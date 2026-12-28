import '../shared/lunarYearCache.js';

// 每个技法模块按需加载：cli.mjs 一次只跑一个工具，静态 import 全部约 50 个模块（连同它们的 vendored 引擎）每次 spawn 要多花
// 约 0.12 s——天星择日一次调用 spawn 7 次，光加载就占 1 s。懒加载只载用到的那个；副作用补丁（lunarYearCache）仍在最前面静态装上。
// 另一个好处：任何一个模块加载失败（缺依赖、上游删了导出）只挂它自己，不再让全部 JS 技法一起挂。
// 地名检索早就是懒加载的：它带进 npm `tz-lookup` 与 3.9 MB 城市库，缺 tz-lookup 的 node_modules（开发树没重跑 npm ci、
// 旧 runtime 只换了代码）由 Python 侧报成 place.runtime_outdated。全部模块能否加载由 test/loadcheck.mjs 逐个 import 把关。
function lazy(specifier, exportName) {
  return async () => {
    const runner = (await import(specifier))[exportName];
    if (typeof runner !== 'function') {
      throw new Error(`horosa-core-js: ${specifier} does not export ${exportName}`);
    }
    return runner;
  };
}

const TOOL_RUNNERS = {
  place_search: lazy('./placeSearch.js', 'runPlaceSearch'),
  zeri_conditions: lazy('./zeriConditions.js', 'runZeriConditions'),  // 择日条件词表 / 条件回显（skill 自有）
  tieban_framework: lazy('./tiebanFramework.js', 'runTiebanFramework'),
  yanqin_yanfa: lazy('./yanqinYanfa.js', 'runYanqinYanfa'),
  egypt_section: lazy('./egyptSection.js', 'runEgyptSection'),
  chart_details: lazy('./chartDetails.js', 'runChartDetails'),   // [盘面细节]（上游 v3.14.0 utils/chartDetails.js）
  huangli: lazy('./huangli.js', 'runHuangli'),
  tongshu: lazy('./tongshu.js', 'runTongshu'),
  calendar_extras: lazy('./calendarExtras.js', 'runCalendarExtras'),
  guolao_star_dignity: lazy('./guolaoStarDignity.js', 'runGuolaoStarDignity'),
  mundane_horary: lazy('./mundaneHorary.js', 'runMundaneHorary'),
  mundane_solunar: lazy('./mundaneSolunar.js', 'runMundaneSolunar'),
  mundane_navanayaka: lazy('./mundaneNavanayaka.js', 'runMundaneNavanayaka'),
  mundane_cards: lazy('./mundaneCards.js', 'runMundaneCards'),
  bazi_local: lazy('./baziLocal.js', 'runBaziLocal'),
  ziwei_extras: lazy('./ziweiExtras.js', 'runZiweiExtras'),
  ziwei_birth: lazy('./ziweiBirth.js', 'runZiweiBirth'),
  pair_chinese: lazy('./pairChinese.js', 'runPairChinese'),  // relative 的 modes = bazi / ziwei
  suzhan: lazy('./suzhan.js', 'runSuzhan'),
  sanshi_ziwei_sihua: lazy('./sanshiZiweiSihua.js', 'runSanshiZiweiSihua'),
  sanshiunited: lazy('./sanshiUnited.js', 'runSanshiUnited'),
  qimenzeri: lazy('./qimenzeri.js', 'runQimenZeri'),
  // 择日十技法（上游 v3.10.0）：六个本地扫描成员共用一个入口（technique 选路），
  // 七政/印度两个后端扫描成员共用另一个（只做 compile 校验 + 排版）。
  zeri_scan: lazy('./zeriScan.js', 'runZeriScan'),
  zeri_scan_remote: lazy('./zeriScan.js', 'runZeriScanRemote'),
  zeri_segments: lazy('./zeriSegments.js', 'runZeriSegments'),   // 后端扫描三家的分段与拼接（上游 scanOrchestrator.js）
  zeri_moment: lazy('./zeriMoment.js', 'runZeriMoment'),         // [单时判读]：十个择日技法同一写法
  tianxing: lazy('./tianxing.js', 'runTianxing'),
  qizhengelection: lazy('./qizhengElection.js', 'runQizhengElection'),
  india_jyotish: lazy('./indiaJyotish.js', 'runIndiaJyotish'),
  india_tables: lazy('./indiaJyotish.js', 'runIndiaTables'),  // 穿界表词表 / 八重合男方与正文（v3.14.0）
  acg_section: lazy('./acgSection.js', 'runAcgSection'),
  aux_labs: lazy('./auxLabs.js', 'runAuxLabs'),  // 辅盘变换盘 / 黄道制的专属段（上游 v3.14.0）
  qimen: lazy('./qimen.js', 'runQimen'),
  taiyi: lazy('./taiyi.js', 'runTaiyi'),
  taiyi_context: lazy('./taiyi.js', 'runTaiyiRequestContext'),   // 上游 v3.16.1 /taiyi/pan 的 pillars / clock / zone
  jinkou: lazy('./jinkou.js', 'runJinkou'),
  jinkou_yuejiang: lazy('./jinkou.js', 'runJinkouAutoYueJiang'),  // 上游 v3.16.0 fetchJinKouPan：自动月将本地算好随 ken 请求带过去
  liureng: lazy('./liureng.js', 'runLiureng'),
  liuyao: lazy('./liuyao.js', 'runLiuyao'),
  bazi_geju: lazy('./baziGeju.js', 'runBaziGeju'),
  classical_derived: lazy('./classicalDerived.js', 'runClassicalDerived'),
  lingqi: lazy('./lingqi.js', 'runLingqi'),
  lingqian: lazy('./lingqian.js', 'runLingqian'),
  xingming: lazy('./xingming.js', 'runXingming'),
  wuyun_year: lazy('./wuyunYear.js', 'runWuyunYear'),
  tarot: lazy('./tarot.js', 'runTarot'),
  tongshefa: lazy('./tongshefa.js', 'runTongSheFa'),
  fengshui: lazy('./fengshui.js', 'runFengshui'),   // 风水理气 18 派（上游 computeLiqi / buildSnapshot）
  canping: lazy('./canping.js', 'runCanping'),
  heluo: lazy('./heluo.js', 'runHeluo'),
  yizhangjing: lazy('./yizhangjing.js', 'runYizhangjing'),
  dongya: lazy('./dongya.js', 'runDongya'),
  zhufang: lazy('./zhufang.js', 'runZhufang'),
  xiaoliuren: lazy('./xiaoliuren.js', 'runXiaoLiuRen'),
  feigong: lazy('./feigong.js', 'runFeiGong'),
  xiaochengtu: lazy('./xiaochengtu.js', 'runXiaoChengTu'),
  guice: lazy('./guice.js', 'runGuice'),
  zhengchuan: lazy('./zhengchuan.js', 'runZhengChuan'),
  astroextra: lazy('./astroextra.js', 'runAstroExtra'),
  progextra: lazy('./progextra.js', 'runProgExtra'),
  horary: lazy('./horary.js', 'runHoraryTool'),
  election: lazy('./election.js', 'runElectionTool'),
  guolao_moira: lazy('./guolaoMoira.js', 'runGuolaoMoira'),
  guolao_election: lazy('./guolaoElection.js', 'runGuolaoElectionSection'),   // 七政 [天星择日双轮]（上游 v3.16.0）
};

export function listTools() {
  return Object.keys(TOOL_RUNNERS);
}

// 只加载模块、取出 runner，不跑：test/loadcheck.mjs 逐个解析，钉住「表里每一项都指向真实存在的导出」。
export async function resolveRunner(toolName) {
  const load = Object.prototype.hasOwnProperty.call(TOOL_RUNNERS, toolName) ? TOOL_RUNNERS[toolName] : undefined;
  if (!load) {
    throw new Error(`Unsupported horosa-core-js tool: ${toolName}`);
  }
  return load();
}

export async function runTool(toolName, payload) {
  const runner = await resolveRunner(toolName);
  return runner(payload);
}
