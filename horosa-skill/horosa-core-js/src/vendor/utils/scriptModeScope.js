// 英文 / 日文档按页面取对照的分区(显示层 scriptMode.js 用;纯 DOM 位置判断,不碰转换状态)。
import { BOARD_SCOPE, GLYPH_PAGES, GLYPH_SCOPE } from './scriptConvert/enGlyphText.js';

// 英文档的页面分区:同一个词在不同页意思不同(「六合」在占星页是六分相、在六壬页是天将),区内先查该区对照、再查全站对照。
// 分区取法:① 最近的 I18N_SCOPE_ATTR 祖先(页面之外的固定区域,如导航分组名);
// ② 所在主页签面板(id = MAIN_PANEL_PREFIX + 页键,主导航 XQTabs id="horosa-main" 给出)→ 页键。
// 弹层 / 抽屉挂在 body 下、不在面板里,只查全站对照
export const I18N_SCOPE_ATTR = 'data-horosa-i18n';
// 帮助手册正文(HelpBook 根)里:加粗词之间单独成节点的连接字(和 / 与 / 或)才按连接词译,页面上同字不动
const HELP_BOOK_SELECTOR = '.horosa-help-book';
export function inHelpBook(el){
	try{ return !!(el && typeof el.closest === 'function' && el.closest(HELP_BOOK_SELECTOR)); }catch(_){ return false; }
}
const MAIN_PANEL_PREFIX = 'horosa-main-panel-';
// 页里嵌的是另一页的整套内容:节气盘的星盘 / 三维盘两类子页与占星页同一套用语,先按占星页的对照查
const PAGE_SCOPE_ALIAS = { jieqichart: 'astrochart jieqichart' };
const pageScope = (key)=>PAGE_SCOPE_ALIAS[key] || key || undefined;
const MAIN_TAB_PREFIX = 'horosa-main-tab-';
const APP_ROOT_ID = 'root';
// 盘图以外(不在 svg 里、也不是 HTML 画的盘面)的节点加一个「单字也译」的标记(规则见 scriptConvert/enGlyphText)
export const GLYPH_FACE_SELECTOR = 'svg, .horosa-wuzhao-grid, .horosa-castpad-toss-row, .horosa-huangji-gua-symbol, .horosa-glyph-board, .horosa-en-keep';
// 画在盘里、却是整行说明的字(盘角的起盘时刻 / 历法 / 口径):日文档里照常按对照译,不像盘上的单字那样只换字形
export const BOARD_PROSE_ATTR = 'data-horosa-prose';
// 用户写的、AI 答的正文(标签 / 断语 / 对话):繁体界面只换字形,不按软件用语换词(「文件三日内会到」说的是文书,不是檔案)
export const OWN_TEXT_ATTR = 'data-horosa-own';
// 盘图里的 <title> / <desc> 是悬停与朗读用的说明,不占盘面版位,也照常译
const SVG_NOTE = { title: 1, desc: 1 };
export function onGlyphFace(el){
	if(SVG_NOTE[`${el.localName || ''}`.toLowerCase()]){ return false; }
	return !!(el.closest(GLYPH_FACE_SELECTOR) && !el.closest(`[${BOARD_PROSE_ATTR}]`));
}
export function i18nScopeOf(el){
	const sc = baseScopeOf(el);
	if(!sc){ return sc; }
	const pages = sc.split(/\s+/);
	if(!pages.some((p)=>GLYPH_PAGES.indexOf(p) >= 0)){ return sc; }
	if(!el.closest(GLYPH_FACE_SELECTOR)){ return `${sc} ${GLYPH_SCOPE}`; }
	return pages.indexOf('zeri') >= 0 ? `${sc} ${BOARD_SCOPE}` : sc;
}
// 挂在 body 上的下拉 / 浮层(不在盘图里)的分区:跟当前主页签那一页取,与浮层里的文字在屏幕上的译法同一口径
// (给只拿到文字、拿不到节点的地方用,如下拉搜索按屏幕上的译名比对)
export function overlayScope(doc){
	const d = doc || (typeof document !== 'undefined' ? document : null);
	if(!d || typeof d.querySelector !== 'function'){ return undefined; }
	const tab = d.querySelector(`[id^="${MAIN_TAB_PREFIX}"][aria-selected="true"]`);
	const sc = tab ? pageScope(tab.id.slice(MAIN_TAB_PREFIX.length)) : undefined;
	if(!sc){ return sc; }
	return sc.split(/\s+/).some((p)=>GLYPH_PAGES.indexOf(p) >= 0) ? `${sc} ${GLYPH_SCOPE}` : sc;
}
// 按钮上的「确定 / 恢复 / 隐藏 / 完成」是操作词,不按页面里的同形词查(塔罗的「确定」是牌义)
const CTL_SCOPE = 'ctl';
const ctlFirst = (el, sc)=>(sc && el.closest('.ant-btn') ? `${CTL_SCOPE} ${sc}` : sc);
function baseScopeOf(el){
	if(!el || typeof el.closest !== 'function'){ return undefined; }
	const host = el.closest(`[${I18N_SCOPE_ATTR}]`);
	if(host){ return host.getAttribute(I18N_SCOPE_ATTR) || undefined; }
	const pane = el.closest(`[id^="${MAIN_PANEL_PREFIX}"]`);
	if(pane){ return ctlFirst(el, pageScope(pane.id.slice(MAIN_PANEL_PREFIX.length))); }
	// 挂在 body 上的浮层(提示 / 弹窗 / 下拉,在应用根之外):跟当前主页签那一页取(盘上的提示与盘面同一口径)
	const doc = el.ownerDocument;
	const root = doc && typeof doc.getElementById === 'function' ? doc.getElementById(APP_ROOT_ID) : null;
	if(!root || root.contains(el)){ return undefined; }
	const tab = doc.querySelector(`[id^="${MAIN_TAB_PREFIX}"][aria-selected="true"]`);
	return tab ? ctlFirst(el, pageScope(tab.id.slice(MAIN_TAB_PREFIX.length))) : undefined;
}
