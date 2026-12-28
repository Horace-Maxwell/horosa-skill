// Entry of the app-chart bundle (dist/app-charts.cjs). `./dom.js` must be imported first: the app's modules read
// `window` / `navigator` while they load.
import { reseed } from './dom.js';
import { renderBiWheel, renderNatalWheel } from './adapters/astro.js';
import { renderDeclinationLadder } from './adapters/declination.js';
import { renderZiwei } from './adapters/ziwei.js';
import { renderGuolao } from './adapters/guolao.js';
import { renderGuolaoMoira } from './adapters/guolao_moira.js';
import { renderTaiyi } from './adapters/taiyi.js';
import { renderLiureng } from './adapters/liureng.js';
import { renderLiuyao } from './adapters/liuyao.js';
import { renderUranianDial } from './adapters/uranian.js';
import { renderJinkou } from './adapters/jinkou.js';
import { renderSuzhan } from './adapters/suzhan.js';
import { renderBabylon } from './adapters/babylon.js';
import { renderFeigong } from './adapters/feigong.js';
import { renderMichon } from './adapters/michon.js';
import { renderQizhengKin } from './adapters/qizhengkin.js';
import { makeKinZiwei } from './adapters/kinziwei.js';
import { renderQimen } from './adapters/qimen.js';
import { renderIndiaSouth } from './adapters/india.js';
import { renderBazi } from './adapters/bazi.js';
import { renderGeomancy } from './adapters/geomancy.js';
import { renderXiaoliuren } from './adapters/xiaoliuren.js';
import { renderXiaochengtu } from './adapters/xiaochengtu.js';
import { renderGuice } from './adapters/guice.js';
import { renderLingqi } from './adapters/lingqi.js';
import { renderWuzhao } from './adapters/wuzhao.js';
import { renderYizhangjing } from './adapters/yizhangjing.js';
import { renderTongshefa } from './adapters/tongshefa.js';
import { renderAcg } from './adapters/acg.js';
export { runTexts, listTexts } from './adapters/texts.js';
import { renderSanshi } from './adapters/sanshi.js';
import { renderHeluo } from './adapters/heluo.js';
import { renderTarot } from './adapters/tarot.js';
import { RARE_CHARS } from '@horosa-app/utils/rareChars.js';
import THEME from 'horosa-theme-tokens';
import SCOPES from 'horosa-theme-scopes';

/** Runs inside one line (`0` `°` `00` `′` on the 90° dial's hub): svglib anchors every <tspan> on its own, so they print on top of
 * each other. A <text> whose tspans carry no position of their own becomes plain text; positioned ones (multi-line) stay. */
export function mergeInlineSpans(svg) {
  return svg.replace(/(<text\b[^>]*>)((?:<tspan\b[^>]*>[^<]*<\/tspan>)+)(<\/text>)/g, (whole, open, spans, close) => (
    /<tspan\b[^>]*\s(?:x|y|dx|dy)=/.test(spans) ? whole : `${open}${spans.replace(/<\/?tspan\b[^>]*>/g, '')}${close}`));
}

const VAR = /var\(\s*(--[\w-]+)\s*(?:,\s*((?:[^()]|\([^()]*\))*))?\)/g;

/** Resolve `var(--x, fallback)` the way the app's light theme does (tokens from its own stylesheets, see theme.mjs). */
export function resolveThemeVars(svg, scope) {
  // a page scope (theme.mjs: `.horosa-workspace-shell .<scope>`) overrides the global tokens for that page's boards. A page root
  // can wear several scope classes at once (the 卜 pages: `horosa-astro-redesign horosa-huangji-redesign` — the first re-points
  // --horosa-text-secondary at the astro muted tone): pass them space-separated, later ones win.
  const scopes = `${scope || ''}`.split(/\s+/).filter((name) => SCOPES[name]);
  const tokens = scopes.length ? Object.assign({}, THEME, ...scopes.map((name) => SCOPES[name])) : THEME;
  let out = svg;
  for (let round = 0; round < 6; round += 1) {
    // a name nobody defines and no fallback: an empty paint prints solid black (the 巴比伦 ring did when its page moved its colours
    // into a component stylesheet) — no figure is better than a wrong one, and the fixtures' test names the missing token
    const next = out.replace(VAR, (_m, name, fallback) => {
      if (tokens[name] !== undefined) return tokens[name];
      if (fallback === undefined) throw new Error(`theme token ${name} is not defined in the light theme`);
      return fallback.trim();
    });
    if (next === out) break;
    out = next;
  }
  // currentColor：svglib 不认；取图里第一个（已解析的）color 属性——app 的图都是在根组上给一次 color、子元素 stroke="currentColor"。
  if (out.includes('currentColor')) {
    const color = (out.match(/\scolor="(?!currentColor)([^"]+)"/) || [])[1] || THEME['--horosa-chart-stroke'] || '#3b3b3b';
    out = out.replace(/currentColor/g, color);
  }
  return out;
}

export const RENDERERS = {
  natal_wheel: renderNatalWheel,
  bi_wheel: renderBiWheel,
  declination_ladder: renderDeclinationLadder,
  ziwei: renderZiwei,
  guolao: renderGuolao,
  guolao_moira: renderGuolaoMoira,
  taiyi: renderTaiyi,
  liureng: renderLiureng,
  liuyao: renderLiuyao,
  uranian_dial: renderUranianDial,
  jinkou: renderJinkou,
  suzhan: renderSuzhan,
  babylon: renderBabylon,
  feigong: renderFeigong,
  michon: renderMichon,
  qizhengkin: renderQizhengKin,
  cetian: makeKinZiwei('cetian'),
  xianqin: makeKinZiwei('xianqin'),
  qimen: renderQimen,
  india_south: renderIndiaSouth,
  bazi: renderBazi,
  geomancy: renderGeomancy,
  xiaoliuren: renderXiaoliuren,
  xiaochengtu: renderXiaochengtu,
  guice: renderGuice,
  lingqi: renderLingqi,
  wuzhao: renderWuzhao,
  yizhangjing: renderYizhangjing,
  tongshefa: renderTongshefa,
  acg: renderAcg,
  sanshi: renderSanshi,
  heluo: renderHeluo,
  tarot: renderTarot,
};

/**
 * Render a batch of figures. Each request is { kind, data, options }; each answer is { ok, svg, width, height } or
 * { ok: false, error }. One bad figure never sinks the others — the Python side falls back to its own drawing for it.
 */
export function renderCharts(requests) {
  return (Array.isArray(requests) ? requests : []).map((request) => {
    const render = RENDERERS[request && request.kind];
    if (!render) {
      return { ok: false, error: `unknown chart kind: ${request && request.kind}` };
    }
    reseed(1);
    try {
      const drawn = render(request.data, request.options || {});
      const { themeScope, ...rest } = drawn;
      return { ok: true, ...rest, svg: mergeInlineSpans(resolveThemeVars(drawn.svg, themeScope)) };
    } catch (error) {
      return { ok: false, error: error instanceof Error ? error.message : String(error) };
    }
  });
}

/** The app's rare-character table (utils/rareChars.js RARE_CHARS: 通行写法 / 拆字 per CJK Ext-B+ character). The build writes
 * it to src/horosa_skill/data/rare_chars.json so the report's text pipeline — which runs without Node — uses the same table. */
export function rareCharTable() {
  return RARE_CHARS;
}

export function listKinds() {
  return Object.keys(RENDERERS);
}
