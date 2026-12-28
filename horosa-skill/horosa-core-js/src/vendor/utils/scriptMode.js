// 界面简繁(全局显示层):设置 → 「切换繁体 / 切换简体」。
//
// 只改「看到的字」,不改任何数据:
//   · 页面上的文字节点与少数显示属性(title / placeholder / aria-label / alt / 按钮 value)在渲染后就地转繁体,
//     原文逐节点记住;切回简体 = 把记住的原文放回去(不做繁转简,繁转简一对多、回不准)。
//   · 存储、复制、发给 AI 的内容全部来自数据层(简体原文),不经过这里。
//   · 导出 / 截图(html2canvas / html-to-image 一类)一律经 withOriginalScript:期间暂停转换、canvas 补丁旁路,
//     导出内容永远是简体原文(护栏 scriptModeExportGuard.test.js)。
//   · 少数从页面读字做判断的地方(AI 导出按页签名认技法 / 子页)经 readOriginalText 读原文,繁体下判断不变。
//   · 搜索(下拉搜索 / 斜杠命令 / 报告内搜索)经 matchesUserQuery / scriptMatchIndex / scriptTextEquals 比对(算法在
//     scriptConvert/scriptMatch.js,逐位对齐的纯函数):照屏幕输入的繁体、直接输入的简体都能搜到简体数据。
//   · 不碰:输入框 / 多行输入的值、可编辑区、代码块(pre)、<script>/<style>(含 SVG 里的),以及标了 .horosa-script-keep 的子树。
//   · 画在 canvas 上的字(风水罗盘 / 天文馆 / 3D 标签)在绘制时转换;宿主经 subscribeScriptMode 在切换后重画。
//   · 逐字出图(一个字一个节点)的地方给节点标 data-hant-word(整词)+ data-hant-idx(位次),按整词转再取那一位
//     (「天后」逐字画仍是「天后」,缩写「后」带全称「天后」)。d3 逐字画字只走 GraphHelper.appendPerCharText
//     (静态守卫 perCharTextHelper.test.js);React 里单字成节点的(奇门九星 / 八门、天将缩写)展开 scriptWordAttrs(全名, 位次)。
// 设置存 localStorage「horosa.ui.script」(hans / hant,登记在 storageKeyRegistry,随备份);
// 开机回放:global.js 首帧前 prebootScriptMode(繁体先遮住页面、提前加载转换器),layouts/app.js 再 bootScriptMode。
import { safeLocalStorageSet } from '../gua/safeStorage.js';
import {
	matchAcrossScripts, indexAcrossScripts, equalsAcrossScripts, queryVariantsAcrossScripts,
} from './scriptConvert/scriptMatch.js';
import { spanAcrossScripts, mapUnitIndexBetween } from './scriptConvert/scriptMatch.js';
import { mixedKids, outerSeam, RUN_MAX, spaceAtSeams, textGroupOf } from './scriptModeSeams.js';
import { CJK_RE, LATIN_FONT_ATTR, guardGlyphFontOf, clearGlyphFontGuards } from './scriptModeGlyphFont.js';
import { clearWholeWords, markWholeWords, nameBreaks } from './scriptModeWholeWords.js';
import { onGlyphFace, i18nScopeOf, inHelpBook, I18N_SCOPE_ATTR, OWN_TEXT_ATTR } from './scriptModeScope.js';
import { createOptionSearch } from './scriptModeOptionSearch.js';
import { queueTabStrips, relayoutTables, rememberTabStrips } from './scriptModeLayout.js';
import { addJaFormVariants, jaMatchConvOf } from './scriptConvert/jaMatch.js';
const setScriptFonts = () => {};
import { SCRIPT_WORD_ATTR, SCRIPT_IDX_ATTR } from './scriptModeWordAttrs.js';
export { LATIN_FONT_ATTR };

export { I18N_SCOPE_ATTR } from './scriptModeScope.js';
export { SCRIPT_WORD_ATTR, SCRIPT_IDX_ATTR, perCharTextProps, scriptWordAttrs } from './scriptModeWordAttrs.js';

export const SCRIPT_HANS = 'hans';
export const SCRIPT_HANT = 'hant';
// 英文界面(显示层同一套机制:页面字按对照表换成英文,原文逐节点记住;对照表外的字保持原文)。与简繁共用一个存储键、一个开关位。
export const UI_EN = 'en';
// 日文界面(同一套机制:对照表里有的换成日文;没有的段按汉字回落 = 繁体再换日本字形,见 scriptConvert/jaConverter)。
// 盘面(svg / HTML 画的盘)、逐字出图、画布、古籍原文与用户起的名字只换字形,不按对照改写(版面与原文不动)
export const UI_JA = 'ja';
// 日文档正式提供(菜单在正式包里也给出);壳层 shell_text.rs 的 JA_FOLLOWS_SYSTEM 与此同一个开关
export const UI_JA_OFFERED = true;
export const SCRIPT_LS_KEY = 'horosa.ui.script';
// 本机已采用过的那次「安装器选的界面语言」的编号(device-local,不随备份;登记在 storageKeyRegistry)。
// 安装器「安装类型」一步选了某种语言 → 桌面壳开机采用、经初始化脚本交来 window.__HOROSA_INSTALLER_SCRIPT_CHOICE(编号);
// 页面没采用过这个编号就采用一次壳的档,之后在应用里切换照常保留,直到下一次安装另选。
export const SCRIPT_INSTALLER_CHOICE_LS_KEY = 'horosa.ui.script.installerChoice';
export const SCRIPT_APPLIED_EVENT = 'horosa:script-applied';
export const SCRIPT_KEEP_CLASS = 'horosa-script-keep';

const TEXT_ATTRS = ['title', 'placeholder', 'aria-label', 'alt'];
const VALUE_INPUT_TYPES = { button: 1, submit: 1, reset: 1 };
// 选择器里的类型名对 SVG 元素也按小写本地名匹配;可编辑区 = 带 contenteditable 且不是 "false"(含 plaintext-only);
// 富文本编辑面(.ql-editor)无论只读与否都按原样(它的内容是数据,编辑器会从页面读回去)。
// 文字跳过:以上全部 + 多行输入框(它的文字节点就是值);显示属性跳过:不含多行输入框 —— 占位符 / 提示照转,与单行输入框一致。
const EDIT_SURFACE = `[contenteditable]:not([contenteditable="false"]),.ql-editor`;
const SKIP_SELECTOR = `script,style,noscript,textarea,pre,${EDIT_SURFACE},.${SCRIPT_KEEP_CLASS}`;
const SKIP_ATTR_SELECTOR = `script,style,noscript,pre,${EDIT_SURFACE},.${SCRIPT_KEEP_CLASS}`;
const SKIP_LOCAL_NAMES = { script: 1, style: 1, noscript: 1, textarea: 1, pre: 1 };
// 开机为繁体时,转换器到位前先遮住页面(免得先闪一下简体);最多遮这么久,到点无论如何放开。
const PENDING_ATTR = 'data-horosa-script-pending';
const PENDING_MAX_MS = 2500;

export function normalizeScriptMode(mode){
	return mode === SCRIPT_HANT || mode === UI_EN || mode === UI_JA ? mode : SCRIPT_HANS;
}

export function getStoredScriptMode(){
	try{
		if(typeof window === 'undefined' || !window.localStorage){ return SCRIPT_HANS; }
		return normalizeScriptMode(window.localStorage.getItem(SCRIPT_LS_KEY));
	}catch(_){ return SCRIPT_HANS; }
}

// ── 运行态 ────────────────────────────────────────────────────────────────────────────
let convert = null;          // 已加载的 toHantUi(界面档:字形 + 软件用语)
let convertGlyph = null;     // 只换字形(用户自己起的名字)
let convertClassic = null;   // 古籍转换档(玄学史古籍原文 / 引文:落在 CLASSIC_SCOPE_CLASS 容器内的节点用它)
export const CLASSIC_SCOPE_CLASS = 'horosa-script-classic';
// 英文档保持原文:典籍 / 歌诀 / 断语原文这类「原文」所在的容器(只管英文档;简繁档照常转换)。规范见 i18n/en/README「不译」
export const EN_KEEP_CLASS = 'horosa-en-keep';
const EN_ORIG_SELECTOR = `.${CLASSIC_SCOPE_CLASS},.${EN_KEEP_CLASS}`;
let matchKeyFn = null;       // 已加载的 toMatchKey(繁体折回简体写法)
let matchConv = null;        // 检索比对用的转换器对象(scriptConvert/scriptMatch 的 conv;即转换器模块本身)
let loading = null;          // 加载中的 Promise
let active = false;          // 页面当前是否处于转换档(繁体或英文;原文逐节点记住)
let displayMode = SCRIPT_HANS; // 转换档是哪一档(active 时为 SCRIPT_HANT / UI_EN)
let scriptGen = 0;   // 档 / 对照换过一次加一(选项搜索的译名缓存跟着作废)
let enConvert = null;        // 已加载的英文对照(toEn)
let enLoading = null;
let jaConvert = null;        // 已加载的日文对照(toJa;要与繁体转换器一起到位)
let jaKanji = null;          // 日文汉字回落(toJaKanji:只换字形,逐码点等长)
let jaFold = null;           // 日本字形折回繁体(foldJaForms:检索用,逐码点等长)
let jaFormsOf = null;        // 一个日本字形的全部繁体来处(hantOfJaForm)
let jaLoading = null;
let wanted = SCRIPT_HANS;    // 最近一次请求的模式(加载期间来回切,以最后一次为准)
let loadingWanted = false;   // 转换器正在加载、还没切到 wanted(targetScriptMode 用)
let observer = null;
let textRec = new WeakMap(); // 文字节点 → { orig, conv }
let attrRec = new WeakMap(); // 元素 → { 属性名: { orig, conv } }
// 自己写出去的改动会回来一条变动记录:逐节点记下待回的条数,回来时认领跳过(不把它当成框架的新原文)
let selfText = new WeakMap();
let selfAttr = new WeakMap();
let canvasOrig = null;
let pauseDepth = 0;          // withOriginalScript 嵌套深度(> 0:不挂在页面上的 canvas 不转换)
const holds = new Set();     // 进行中的 withOriginalScript(切换简繁时一并结束)
let holdBypassed = false;    // 暂停期间有不挂在页面上的 canvas 按原文画过(可能是 3D 标签纹理):结束后请订阅方重画
let holdActivity = 0;        // 暂停期间导出画布旁路画字的次数:看门狗据此判「还在干活」(在跑的长导出不被到点打断)
// 不挂在页面上的画布分两类:页面自己的离屏画布(图表库量宽用的那张、3D 标签纹理)在暂停之外也画字;导出新建的画布
// (html2canvas / html-to-image / 合成图)只在暂停期间画。暂停之外画过字的记为「页面的」:暂停期间照常转换、
// 不给看门狗续期 —— 否则页面上任何一次量字都给卡死的导出续一段,繁体界面一直解不开;导出期间图表量宽也会量成简体宽度
let pageOwnedCanvas = new WeakMap();
const OBSERVE_OPTS = {
	childList: true, subtree: true, characterData: true,
	attributes: true, attributeFilter: TEXT_ATTRS.concat(['value', 'contenteditable']),
};

export function currentScriptMode(){
	return active ? displayMode : SCRIPT_HANS;
}

// 繁体档(检索的简繁归一、查询写法只在繁体档生效;英文档不改检索口径)
// 此刻显示的是哪一档
function shownMode(){ return active ? displayMode : SCRIPT_HANS; }
function jaShown(){
	return active && displayMode === UI_JA;
}
function hantShown(){
	return active && displayMode === SCRIPT_HANT;
}

export function isHantActive(){
	return hantShown();
}

// 按对照表整句换字的档(英文 / 日文):整句拼接、页面分区、手册对照这些机制两档共用
function phraseMode(){
	return displayMode === UI_EN || displayMode === UI_JA;
}
function phraseConv(v, scope, inHelp){
	return displayMode === UI_EN ? enConvert(v, scope, inHelp) : jaConvert(v, scope, inHelp);
}
// 当前转换档的显示转换(繁体 = 简繁转换器;英文 / 日文 = 对照表)
function displayReady(){
	if(displayMode === UI_EN){ return !!enConvert; }
	if(displayMode === UI_JA){ return !!(jaConvert && jaKanji && convert); }
	return !!convert;
}
function displayConv(v, scope){
	return phraseMode() ? phraseConv(v, scope) : convert(v);
}
// 画布上的字(罗盘 / 天文馆 / 3D 标签):日文档只换字形(画好的版面不因译文变长而挤);其余同 displayConv
function canvasConv(v){
	return displayMode === UI_JA ? jaKanji(v) : displayConv(v);
}

// 交给网页之外去画的文字(系统通知横幅、原生窗口标题这类壳侧原生界面;显示层的 DOM / canvas 转换够不着)按当前档转:
// 繁体档且转换器已到位 → 转繁体,否则原样。只给「显示」用:存储、导出、发给 AI 的内容不经这里(数据层永远简体)。
// scope:英文档按哪个显示分区查(渲染前先整行换、免得被拆成多个节点后对不上的长文用);繁体档不看它。
export function toDisplayScript(text, scope){
	const s = text === undefined || text === null ? '' : `${text}`;
	if(!active || !displayReady() || !s){ return s; }
	try{ return displayConv(s, scope); }catch(_){ return s; }
}

// 只要整句现成的译文(英文 / 日文档;没有就给空串):导出文档拿它与逐段拼出来的比,有现成的一律用现成的
export function toDisplayWhole(text, scope){
	const s = text === undefined || text === null ? '' : `${text}`;
	const conv = displayMode === UI_EN ? enConvert : (displayMode === UI_JA ? jaConvert : null);
	if(!active || !s || !conv || typeof conv.whole !== 'function'){ return ''; }
	try{ return conv.whole(s, scope) || ''; }catch(_){ return ''; }
}

// 带占位的句子({0} {1} …)的译文句式,占位原样留着:占位处要放星体符号一类图形、不能先填成字再译的地方用。没有给空串
export function toDisplayPattern(text, scope){
	const s = text === undefined || text === null ? '' : `${text}`;
	const conv = displayMode === UI_EN ? enConvert : (displayMode === UI_JA ? jaConvert : null);
	if(!active || !s || !conv || typeof conv.pattern !== 'function'){ return ''; }
	try{ return conv.pattern(s, scope) || ''; }catch(_){ return ''; }
}

const importConverter = ()=>import(/* webpackChunkName: "script-hant" */ './scriptConvert/hantConverter.js');
let converterLoader = importConverter;

// 古籍原文、干支这类只换字形、不翻译的文字(导出文档用):繁体 / 日文档换成当地字形,简体与英文档照原样
export function toDisplayClassic(text){
	const s = text === undefined || text === null ? '' : `${text}`;
	if(!active || !s){ return s; }
	try{
		if(displayMode === SCRIPT_HANT){ return convertClassic ? convertClassic(s) : s; }
		if(displayMode === UI_JA){ return jaKanji ? jaKanji(s, true) : s; }
	}catch(_){ /* 照原样 */ }
	return s;
}

// 远端检索(库里简繁混存)不论界面简繁都要带上其它写法:先按需加载转换器(加载失败回 false,调用方照常只发原词)
export function ensureScriptConverter(){
	return loadConverter().then(()=>true, ()=>false);
}

const importEnConverter = ()=>import(/* webpackChunkName: "ui-en" */ './scriptConvert/enConverter.js');
let enConverterLoader = importEnConverter;
// 帮助手册对照量大,单独一块。它也是全站对照的最后一层(见 enConverter 的 exact),所以等它到了再换字:
// 先换再补的话,同一段字第一次切英文按逐段拼的译法、以后按整段的译法,两次不一样,行高也跟着变。
// 与英文对照同时开始取(都是本机文件);迟迟不到就先换字,到了再把页面过一遍(手册里没换上的字这时换上)
const importEnHelp = ()=>import('./scriptConvert/en/help.json', { with: { type: 'json' } });
let enHelpLoader = importEnHelp;
let enHelpLoading = null;
const EN_HELP_WAIT_MS = 2000;
function loadEnHelp(m, table){
	if(enHelpLoading || !m || typeof m.setHelpTable !== 'function'){ return enHelpLoading || Promise.resolve(); }
	enHelpLoading = (table || enHelpLoader()).then((t)=>{
		m.setHelpTable((t && t.default) || t);
		runFailed = new WeakMap();   // 手册对照到了:先前整句没对上的重试
		pieceFailed = new WeakMap();
		scriptGen += 1;   // 下拉搜索的译名也重取
		reconvertFromOriginals(UI_EN);
	}).catch(()=>{ enHelpLoading = null; });
	return enHelpLoading;
}
// 手册对照迟到后整页从原文重转(与切档同一条路):已经换过的节点(日文按汉字回落、英文只译出半截)记着上次的结果,
// 只补没换过的会让它们一直停在旧译法上
function reconvertFromOriginals(mode){
	if(!active || displayMode !== mode || typeof document === 'undefined' || !document.documentElement){ return; }
	stopObserver(); restoreAll();
	convertSubtree(document.documentElement);
	startObserver(); queueTabStrips(mode);
}
function loadEnConverter(){
	if(enConvert){ return Promise.resolve(enConvert); }
	if(!enLoading){
		const table = enHelpLoader();
		table.catch(()=>{ /* 由 loadEnHelp 收 */ });
		enLoading = enConverterLoader()
			.then((m)=>Promise.race([loadEnHelp(m, table), new Promise((r)=>setTimeout(r, EN_HELP_WAIT_MS))]).then(()=>m))
			.then((m)=>{ enConvert = (m && (m.toEn || m.default)) || null; return enConvert; })
			.catch((e)=>{ enLoading = null; throw e; });
	}
	return enLoading;
}

const importJaConverter = ()=>import(/* webpackChunkName: "ui-ja" */ './scriptConvert/jaConverter.js');
let jaConverterLoader = importJaConverter;
// 日文手册对照:与英文手册同理,单独一块、同时开始取、迟迟不到就先换字,到了再把页面过一遍
const importJaHelp = ()=>import('./scriptConvert/ja/help.json', { with: { type: 'json' } });
let jaHelpLoader = importJaHelp;
let jaHelpLoading = null;
function loadJaHelp(m, table){
	if(jaHelpLoading || !m || typeof m.setHelpTable !== 'function'){ return jaHelpLoading || Promise.resolve(); }
	jaHelpLoading = (table || jaHelpLoader()).then((t)=>{
		m.setHelpTable((t && t.default) || t);
		runFailed = new WeakMap();
		pieceFailed = new WeakMap();
		scriptGen += 1;
		reconvertFromOriginals(UI_JA);
	}).catch(()=>{ jaHelpLoading = null; });
	return jaHelpLoading;
}
// 日文对照要先有繁体转换器(汉字回落 = 繁体再换日本字形):两块一起取,都到了才算到位
function loadJaConverter(){
	if(jaConvert && jaKanji && convert){ return Promise.resolve(jaConvert); }
	if(!jaLoading){
		const table = jaHelpLoader();
		table.catch(()=>{ /* 由 loadJaHelp 收 */ });
		jaLoading = Promise.all([loadConverter(), jaConverterLoader()])
			.then(([, m])=>{
				if(m && typeof m.setKanjiBase === 'function'){ m.setKanjiBase(convertGlyph || convert, convertClassic); }   // 日本字形从只换字形的繁体来:软件用语那张表是给繁体读者的(保存 ≠ 儲存)
				return Promise.race([loadJaHelp(m, table), new Promise((r)=>setTimeout(r, EN_HELP_WAIT_MS))]).then(()=>m);
			})
			.then((m)=>{
				jaConvert = (m && (m.toJa || m.default)) || null;
				jaKanji = (m && typeof m.toJaKanji === 'function') ? m.toJaKanji : null;
				jaFold = (m && typeof m.foldJaForms === 'function') ? m.foldJaForms : null;
				jaFormsOf = (m && typeof m.hantOfJaForm === 'function') ? m.hantOfJaForm : null;
				return jaConvert;
			})
			.catch((e)=>{ jaLoading = null; throw e; });
	}
	return jaLoading;
}
function loaderFor(mode){
	if(mode === UI_EN){ return loadEnConverter(); }
	if(mode === UI_JA){ return loadJaConverter(); }
	return loadConverter();
}

function loadConverter(){
	if(convert){ return Promise.resolve(convert); }
	if(!loading){
		loading = converterLoader()
			.then((m)=>{
				convert = (m && (m.toHantUi || m.toHant || m.default)) || null;
				convertGlyph = (m && m.toHant) || null;
				convertClassic = (m && typeof m.toHantClassic === 'function') ? m.toHantClassic : null;
				matchKeyFn = (m && typeof m.toMatchKey === 'function') ? m.toMatchKey : null;
				matchConv = convert ? { ...m, toHant: convert, ...(convertGlyph ? { toHantGlyph: convertGlyph } : {}) } : null;
				return convert;
			})
			.catch((e)=>{ loading = null; throw e; });
	}
	return loading;
}

function skippedElement(el){
	if(!el || el.nodeType !== 1){ return false; }
	try{ return !!el.closest(SKIP_SELECTOR); }catch(_){ return false; }
}

// 显示属性是否跳过(多行输入框的占位符照转;它里面的值不转)
function attrsSkipped(el){
	if(!el || el.nodeType !== 1){ return false; }
	try{ return !!el.closest(SKIP_ATTR_SELECTOR); }catch(_){ return false; }
}

function isEditable(n){
	const ce = n.getAttribute('contenteditable');
	return ce !== null && `${ce}`.toLowerCase() !== 'false';
}

function isEditSurface(n){
	return isEditable(n) || !!(n.classList && n.classList.contains('ql-editor'));
}

// 逐字出图:父元素带整词与位次 → 按整词转,取对应那几位(转换逐码点等长)
function afterNumber(node, v){
	if(!/^\s*[月日]\s*$/.test(v)){ return false; }
	const prev = node.previousSibling;
	return !!(prev && prev.nodeType === 3 && /\d\s*$/.test(prev.nodeValue || ''));
}
// 日文档里只换字形、不按对照改写的地方:盘面(svg / HTML 画的盘;盘角标了 data-horosa-prose 的说明行除外)、古籍原文 / 引文、用户起的名字
function keepsOrig(p){
	try{ return !!(p && typeof p.closest === 'function' && p.closest(EN_ORIG_SELECTOR)); }catch(_){ return false; }
}
function jaShapeOnly(p){
	try{ return keepsOrig(p) || !!(p && typeof p.closest === 'function' && onGlyphFace(p)); }catch(_){ return false; }
}
// 繁体档:用户自己起的名字、写的正文与 AI 的回答只换字形、不换用语(命盘叫「软件工程师」的,不替人改成「軟體工程師」)
const HANT_GLYPH_ONLY = `.${EN_KEEP_CLASS},[${OWN_TEXT_ATTR}]`;
function hantConv(p, v){
	return convertGlyph && p && typeof p.closest === 'function' && p.closest(HANT_GLYPH_ONLY) ? convertGlyph(v) : convert(v);
}
// 盘面上的字(干支、星名、卦名)只换字形;可盘上也写着整句的话(「先在左边起盘」一类):
// 八个字以上、整句在对照里有译文的,照界面文字译;没有译文的仍只换字形
const BOARD_SENTENCE_MIN = 8;
const HAN_ALL_RE = /[\u3400-\u9fff]/g;
function boardSentence(v, p){
	if((v.match(HAN_ALL_RE) || []).length < BOARD_SENTENCE_MIN || typeof jaConvert.whole !== 'function'){ return ''; }
	try{ return jaConvert.whole(v, i18nScopeOf(p)) || ''; }catch(_){ return ''; }
}
function convertInContext(node, v){
	const p = node.parentElement;
	if(displayMode === UI_JA){
		// 逐字出图:按整词换字形再取那一位(换形逐码点等长)
		if(p && p.hasAttribute(SCRIPT_WORD_ATTR)){
			const word = Array.from(p.getAttribute(SCRIPT_WORD_ATTR) || '');
			const idx = parseInt(p.getAttribute(SCRIPT_IDX_ATTR), 10);
			const part = Array.from(v);
			if(idx >= 0 && word.slice(idx, idx + part.length).join('') === v){
				const cw = Array.from(jaKanji(word.join('')));
				if(cw.length === word.length){ return cw.slice(idx, idx + part.length).join(''); }
			}
			return jaKanji(v);
		}
		const classic = !!(p && typeof p.closest === 'function' && p.closest(`.${CLASSIC_SCOPE_CLASS}`));
		if(classic || jaShapeOnly(p)){
			const said = classic || keepsOrig(p) ? '' : boardSentence(v, p);
			return said || jaKanji(v, classic);
		}
		return nameBreaks(jaConvert(v, afterNumber(node, v) ? undefined : i18nScopeOf(p), inHelpBook(p)), p);
	}
	// 英文档:古籍原文 / 引文不译;逐字出图(一个字一个节点)无法逐字对英文,保持原文
	if(displayMode === UI_EN){
		if(p && ((typeof p.closest === 'function' && p.closest(EN_ORIG_SELECTOR)) || p.hasAttribute(SCRIPT_WORD_ATTR))){ return v; }
		// 「3」「月」「18」「日」拆成几个节点时,数字后头的「月 / 日」是日期,不是月亮太阳:不带页面分区去查
		const out = enConvert(v, afterNumber(node, v) ? undefined : i18nScopeOf(p), inHelpBook(p));
		return out === v ? v : spaceAtSeams(node, v, out);
	}
	// 古籍原文 / 引文区域:范 / 里 缺省保留原字(姓氏范、里坊里),界面其余处逐字不变
	if(convertClassic && p && typeof p.closest === 'function' && p.closest(`.${CLASSIC_SCOPE_CLASS}`)){
		return convertClassic(v);
	}
	if(p && p.hasAttribute(SCRIPT_WORD_ATTR)){
		const word = Array.from(p.getAttribute(SCRIPT_WORD_ATTR) || '');
		const idx = parseInt(p.getAttribute(SCRIPT_IDX_ATTR), 10);
		const part = Array.from(v);
		if(idx >= 0 && word.slice(idx, idx + part.length).join('') === v){
			const cw = Array.from(convert(word.join('')));
			if(cw.length === word.length){ return cw.slice(idx, idx + part.length).join(''); }
		}
	}
	return hantConv(p, v);
}

// 处理一批记录期间自己写出的改动,其记录要到下一批才回来:先记在 deferred,这批处理完再入账
// (否则同一批里后面那条框架写来的记录会被误认领)
let deferred = null;
function noteSelfText(node){
	if(deferred){ deferred.push([node, null]); return; }
	selfText.set(node, (selfText.get(node) || 0) + 1);
}
function noteSelfAttr(el, name){
	if(deferred){ deferred.push([el, name]); return; }
	let m = selfAttr.get(el);
	if(!m){ m = {}; selfAttr.set(el, m); }
	m[name] = (m[name] || 0) + 1;
}

function writeText(node, val){
	if(observer){ noteSelfText(node); }
	node.nodeValue = val;
	if(displayMode === UI_JA){ markWholeWords(node.parentElement, val); }
}

function writeAttr(el, name, val){
	if(observer){ noteSelfAttr(el, name); }
	el.setAttribute(name, val);
}

function claimSelfText(node){
	const n = selfText.get(node);
	if(!n){ return false; }
	if(n <= 1){ selfText.delete(node); }else{ selfText.set(node, n - 1); }
	return true;
}

function claimSelfAttr(el, name){
	const m = selfAttr.get(el);
	if(!m || !m[name]){ return false; }
	m[name] -= 1;
	return true;
}

// fresh = 这是框架写来的新值(即使恰好等于上次转出的结果,也当新原文)
function convertTextNode(node, fresh){
	// 观察者这一批里按此刻的值转了就记下:同一节点排在后面的改字记录不再处理,否则刚写上的译文会被当成新原文,切回中文也带着英文
	if(batchDone && !batchDone.has(node)){
		const rec = textRec.get(node);
		if(fresh || !rec || (node.nodeValue || '') !== rec.conv){ batchDone.add(node); }
	}
	if(phraseMode()){
		const run = textRun(node);
		if(run){ convertRunOrSingles(run, node, fresh); return; }
		const kids = mixedKids(node);
		if(kids){ convertMixedOrSingles(kids, node, fresh); return; }
		if(displayMode === UI_EN){ convertAmongBlocks(node, fresh); return; }
	}
	convertSingle(node, fresh);
}

// 英文档整句对照:JSX「第 {n} 宫」「{n} 岁」渲染成一个元素里几个相邻文字节点("第 " "3" " 宫"),
// 逐节点对照永远对不上(单个「第 」「 宫」没有意思)。元素里只有文字节点(2..RUN_MAX 个)时先按整句对照:
// 对上了整句写进第一个节点、其余清空(各节点仍记着自己的原文,切回中文 / 导出放回原样);对不上照旧逐节点
let batchDone = null;              // 观察者这一批里已按此刻的值处理过的文字节点(整句一并处理的兄弟节点也记上,批里后面的旧记录不再处理)
// 「清空」写的是零宽连字符(U+2060,不占宽、不给断行点),不写 '':框架自己把某段改成 '' 时(如 {cond ? 'x' : ''})
// 与「我们清空的」区分得开 —— 否则会把旧原文当成该节点此刻的原文写回去,切回中文也带着
const RUN_FILL = '\u2060';
let runFailed = new WeakMap();     // 元素 → 上次整句没对上的原文(同一句不再重试;对照表增补 / 复原时清掉)
let pieceFailed = new WeakMap();   // 同上,一行里的某一截(键 = 那一截的第一个文字节点)
function textRun(node){
	const p = node && node.parentNode;
	if(!p || p.nodeType !== 1){ return null; }
	const kids = p.childNodes;
	if(kids.length < 2 || kids.length > RUN_MAX){ return null; }
	for(let i = 0; i < kids.length; i += 1){ if(kids[i].nodeType !== 3){ return null; } }
	return Array.from(kids);
}
function nodeOrig(n, node, fresh){
	const v = n.nodeValue || '';
	if(n === node && fresh){ return v; }
	const rec = textRec.get(n);
	return rec && v === rec.conv ? rec.orig : v;
}
// 日文档:整句结果与「只换字形」一样 = 对照里没有这句,交给逐节点(各节点各自换形,不把整句挤进第一个节点)
function jaNoGain(joined, out){
	return displayMode === UI_JA && out === jaKanji(joined);
}
function convertRun(run, node, fresh){
	const p = node.parentElement;
	if(!p || (typeof p.closest === 'function' && p.closest(EN_ORIG_SELECTOR)) || p.hasAttribute(SCRIPT_WORD_ATTR)){ return false; }
	if(displayMode === UI_JA && jaShapeOnly(p)){ return false; }
	const origs = run.map((n)=>nodeOrig(n, node, fresh));
	const joined = origs.join('');
	if(!CJK_RE.test(joined) || runFailed.get(p) === joined){ return false; }
	const out = phraseConv(joined, i18nScopeOf(p), inHelpBook(p));
	if(out === joined || jaNoGain(joined, out)){ runFailed.set(p, joined); return false; }
	if(displayMode === UI_EN && !guardGlyphFont(p)){ return false; }
	runFailed.delete(p);
	// 接缝补空格:整句占满这个元素,邻居是元素自己的兄弟(句内强调一类才穿出去,同 spaceAtSeams);日文不补
	const conv = displayMode === UI_EN ? spaceAtSeams(outerSeam(p), joined, out) : nameBreaks(out, p);
	run.forEach((n, i)=>{
		if(batchDone){ batchDone.add(n); }
		const c = i === 0 && conv ? conv : RUN_FILL;
		textRec.set(n, { orig: origs[i], conv: c, run: true });
		if(n.nodeValue !== c){ writeText(n, c); }
	});
	return true;
}
function convertRunOrSingles(run, node, fresh){
	const rec = textRec.get(node);
	if(!fresh && rec && rec.run && (node.nodeValue || '') === rec.conv){ return; }   // 已整句转过、没变
	if(convertRun(run, node, fresh)){ return; }
	dropRunRecs(run, node, fresh);
	run.forEach((n)=>{ if(batchDone){ batchDone.add(n); } convertSingle(n, n === node ? fresh : false); });
}
// 一行字夹着行内元素(「微宫 <b>巨蟹</b>」):照旧逐段转;有一段还露中文时,把行内元素当占位符、整行再对一次。
// 译文里占位符一个不少、次序不变,且每段译文都有原来的文字节点可放,才采用;元素里面的字各转各的
const MIXED_HOLE = 0xE000;         // 占位用的私有区字符,界面文字里不会有
function convertMixed(kids, node, fresh){
	const p = node.parentElement;
	if(!p || (typeof p.closest === 'function' && p.closest(EN_ORIG_SELECTOR)) || p.hasAttribute(SCRIPT_WORD_ATTR)){ return false; }
	if(displayMode === UI_JA && jaShapeOnly(p)){ return false; }
	const origs = kids.map((n)=>(n.nodeType === 3 ? nodeOrig(n, node, fresh) : null));
	let holes = 0;
	const joined = origs.map((t)=>{ if(t !== null){ return t; } holes += 1; return String.fromCharCode(MIXED_HOLE + holes - 1); }).join('');
	if(!CJK_RE.test(joined) || runFailed.get(p) === joined){ return false; }
	const fail = ()=>{ runFailed.set(p, joined); return false; };
	const out = phraseConv(joined, i18nScopeOf(p), inHelpBook(p));
	// 英文:还带中文 = 没整行译成;日文:与只换字形相同 = 对照里没有这一行
	if(out === joined || (displayMode === UI_EN && CJK_RE.test(out)) || jaNoGain(joined, out)){ return fail(); }
	const conv = displayMode === UI_EN ? spaceAtSeams(outerSeam(p), joined, out) : nameBreaks(out, p);
	const marks = (conv.match(/[\uE000-\uE0FF]/g) || []).map((c)=>c.charCodeAt(0) - MIXED_HOLE);
	if(marks.length !== holes || marks.some((m, i)=>m !== i)){ return fail(); }
	const segs = conv.split(/[\uE000-\uE0FF]/);
	const groups = [[]];
	kids.forEach((n, i)=>{ if(n.nodeType === 3){ groups[groups.length - 1].push(i); } else { groups.push([]); } });
	if(groups.some((g, i)=>!g.length && segs[i].trim())){ return fail(); }
	if(displayMode === UI_EN && !guardGlyphFont(p)){ return false; }
	runFailed.delete(p);
	groups.forEach((g, gi)=>g.forEach((i, k)=>{
		const n = kids[i];
		if(batchDone){ batchDone.add(n); }
		const c = k === 0 && segs[gi] ? segs[gi] : RUN_FILL;
		textRec.set(n, { orig: origs[i], conv: c, run: true });
		if(n.nodeValue !== c){ writeText(n, c); }
	}));
	return true;
}
// 日文档:图标 + 一段文字(图标里没有字),这一段就是整行。它已有自己的译文就到此为止 ——
// 再把图标当占位符整行查,会撞上别处「{0}导入」这类句式,把对的译文换掉
function jaLoneDone(kids, node){
	if(kids.some((n)=>n !== node && (n.nodeType === 3 ? n.nodeValue : n.textContent || '').trim())){ return false; }
	const rec = textRec.get(node);
	return !!rec && rec.conv !== jaKanji(rec.orig);
}
// 日文档:这个字在它所标的分区里自己写了译法(行星名「☽ 月」「♅ 天」)—— 不再连前面的字形整行去套「{0} 月 → {0} か月」「{0} 天 → {0} 日」
function jaKeptInScope(kids, node){
	const p = node.parentElement;
	if(!jaConvert || typeof jaConvert.keepsInScope !== 'function' || !p || !p.closest(`[${I18N_SCOPE_ATTR}]`)){ return false; }
	return jaConvert.keepsInScope(kids.map((n)=>(n.nodeType === 3 ? nodeOrig(n, null, false) : '')).join(''), i18nScopeOf(p));   // 「{图标} {名}」会拆成空格与字两个节点,合起来看
}
// 英文档:整行没有对照、逐段又对不上时,把行里挨在一起的几个文字节点当一截再查一次 ——
// 「第 {n} 爻 <b>飞来生伏</b> …」里「第」「3」「爻 」是三个节点,逐个查只译得出「爻」,屏幕上就成了「第3 Line」
function convertPiece(kids, node){
	if(displayMode !== UI_EN){ return false; }
	const group = textGroupOf(kids, node);
	const p = node.parentElement;
	if(group.length < 2 || !p || !group.some((n)=>CJK_RE.test(n.nodeValue || ''))){ return false; }
	if((typeof p.closest === 'function' && p.closest(EN_ORIG_SELECTOR)) || p.hasAttribute(SCRIPT_WORD_ATTR)){ return false; }
	const origs = group.map((n)=>nodeOrig(n, null, false));
	const joined = origs.join('');
	if(pieceFailed.get(group[0]) === joined){ return false; }
	const out = phraseConv(joined, i18nScopeOf(p), inHelpBook(p));
	if(out === joined || CJK_RE.test(out) || !guardGlyphFont(p)){ pieceFailed.set(group[0], joined); return false; }
	const conv = spaceAtSeams({ previousSibling: group[0].previousSibling, nextSibling: group[group.length - 1].nextSibling, parentElement: p }, joined, out);
	group.forEach((n, i)=>{
		if(batchDone){ batchDone.add(n); }
		const c = i === 0 && conv ? conv : RUN_FILL;
		textRec.set(n, { orig: origs[i], conv: c, piece: true });
		if(n.nodeValue !== c){ writeText(n, c); }
	});
	return true;
}
// 逐段转这一个节点;它所在的一截上回是连着译的、现在有一段变了,就先放回原文、各自重来
function convertSingleInGroup(kids, node, fresh){
	const group = textGroupOf(kids, node);
	if(group.some((n)=>{ const r = textRec.get(n); return r && r.piece; })){
		dropRunRecs(group, node, fresh);
		group.forEach((n)=>{ if(n !== node){ if(batchDone){ batchDone.add(n); } convertSingle(n, false); } });
	}
	convertSingle(node, fresh);
}
// 同一层还夹着整块(div 一类)的:不当一行看,只连自己挨着的几段
function convertAmongBlocks(node, fresh){
	const kids = node.parentNode && node.parentNode.nodeType === 1 ? node.parentNode.childNodes : [];
	const near = (n)=>!!n && n.nodeType === 3;
	if(kids.length < 2 || kids.length > RUN_MAX || !(near(node.previousSibling) || near(node.nextSibling))){ convertSingle(node, fresh); return; }
	const rec = textRec.get(node);
	if(!fresh && rec && rec.piece && (node.nodeValue || '') === rec.conv){ return; }
	const list = Array.from(kids);
	convertSingleInGroup(list, node, fresh);
	convertPiece(list, node);
}
function convertMixedOrSingles(kids, node, fresh){
	const rec = textRec.get(node);
	if(!fresh && rec && (rec.run || rec.piece) && (node.nodeValue || '') === rec.conv){ return; }
	const texts = kids.filter((n)=>n.nodeType === 3);
	if(texts.some((n)=>{ const r = textRec.get(n); return r && r.run; })){
		if(convertMixed(kids, node, fresh)){ return; }
		dropRunRecs(kids, node, fresh);
		texts.forEach((n)=>{ if(batchDone){ batchDone.add(n); } convertSingle(n, n === node ? fresh : false); });
		texts.forEach((n)=>convertPiece(kids, n));
		return;
	}
	convertSingleInGroup(kids, node, fresh);
	// 英文:这一段还露着中文才整行再试;日文:段段都是汉字,一律整行再试一次(整行没有对照就作罢)
	if(displayMode === UI_JA ? !(jaLoneDone(kids, node) || jaKeptInScope(kids, node)) : CJK_RE.test(node.nodeValue || '')){ if(convertMixed(kids, node, false)){ return; } }
	convertPiece(kids, node);
}
// 整句译文作废(某节点改了字 / 增删了节点后整句对不上):整句记录的节点先放回原文,再逐节点转
function dropRunRecs(nodes, node, fresh){
	nodes.forEach((n)=>{
		const r = n.nodeType === 3 ? textRec.get(n) : null;
		if(!r || !(r.run || r.piece)){ return; }
		textRec.delete(n);
		if(!(n === node && fresh) && n.nodeValue === r.conv){ writeText(n, r.orig); }
	});
}
// 元素的子节点增删后:里面若有整句记录,整句重来(删掉的节点不再算;加进元素节点则不再是整句、逐节点转)
function rerunTextRun(el){
	if(!el || el.nodeType !== 1 || !phraseMode()){ return; }
	const kids = el.childNodes;
	if(kids.length > RUN_MAX + 2){ return; }
	let hit = null;
	for(let i = 0; i < kids.length; i += 1){
		const r = kids[i].nodeType === 3 ? textRec.get(kids[i]) : null;
		if(r && (r.run || r.piece)){ hit = kids[i]; break; }
	}
	if(!hit){
		// 原先不是整句(夹着元素节点)、删掉元素后成了纯文字:按整句转一次
		const run = kids.length ? textRun(kids[0]) : null;
		if(run && !(batchDone && run.every((n)=>batchDone.has(n)))){ convertTextNode(kids[0]); }
		// 夹着行内元素、还露着中文的一行:元素换了,整行再试一次
		const left = run ? null : Array.from(kids).find((n)=>n.nodeType === 3 && (displayMode === UI_JA ? CJK_RE.test(scriptOriginalNodeText(n)) : CJK_RE.test(n.nodeValue || '')));
		if(left && mixedKids(left)){ convertTextNode(left); }
		return;
	}
	const list = Array.from(kids);
	if(batchDone && list.every((n)=>n.nodeType !== 3 || batchDone.has(n))){ return; }   // 这一批里已按此刻的值整句转过
	dropRunRecs(list, null, false);
	runFailed.delete(el);
	const first = list.find((n)=>n.nodeType === 3);
	if(first){ convertTextNode(first); }
	if(!textRun(first)){ list.forEach((n)=>{ if(n.nodeType === 3 && n !== first){ if(batchDone){ batchDone.add(n); } convertTextNode(n); } }); }
}

function convertSingle(node, fresh){
	const v = node.nodeValue;
	if(!v){ return; }
	const rec = textRec.get(node);
	if(!fresh && rec && v === rec.conv){ return; }
	const conv = convertInContext(node, v);
	if(conv === v){
		if(rec){ textRec.delete(node); }
		if(displayMode === UI_EN){ recheckGlyphFont(node.parentElement); }
		return;
	}
	// 英文档:落在占星符号字体里、又没法整块换字体的,保持原文(否则英文字母被画成符号)。
	// 节点上是新写来的字(v 即新原文)就不动它;仍是上次的译文才写回那份原文
	if(displayMode === UI_EN && !guardGlyphFont(node.parentElement)){
		if(rec){
			textRec.delete(node);
			if(v === rec.conv){ writeText(node, rec.orig); }
		}
		return;
	}
	textRec.set(node, { orig: v, conv });
	writeText(node, conv);
}

const guardGlyphFont = (el)=>guardGlyphFontOf(el, (c)=>nodeOrig(c, null, false));
// 元素里的字变了(没经转换,如换成符号字母):已换字体的元素复核,换不了就摘类、把子树里的译文写回原文
// (换了字体的是最近的带属性祖先:子孙继承它的字体)
function recheckGlyphFont(start){
	const el = start && typeof start.closest === 'function' ? start.closest(`[${LATIN_FONT_ATTR}]`) : null;
	if(!el){ return; }
	el.removeAttribute(LATIN_FONT_ATTR);
	if(guardGlyphFont(el)){ return; }
	const revert = (n)=>{
		for(let c = n.firstChild; c; c = c.nextSibling){
			if(c.nodeType === 1){ revert(c); continue; }
			const rec = c.nodeType === 3 ? textRec.get(c) : null;
			if(rec){
				textRec.delete(c);
				if(c.nodeValue === rec.conv){ writeText(c, rec.orig); }
			}
		}
	};
	revert(el);
}

// 观察者这一批里已按此刻的值处理过的属性:同批后面的旧记录不再处理,否则刚写上的译文会被当成新原文,切回中文也带着英文
let batchAttrs = null;
function attrDone(el, name){
	const set = batchAttrs && batchAttrs.get(el);
	return !!(set && set.has(name));
}

function convertAttr(el, name, fresh){
	if(batchAttrs){
		let set = batchAttrs.get(el);
		if(!set){ set = new Set(); batchAttrs.set(el, set); }
		set.add(name);
	}
	const v = el.getAttribute(name);
	let map = attrRec.get(el);
	const rec = map ? map[name] : null;
	if(v === null || v === undefined || v === ''){
		if(rec){ delete map[name]; }
		return;
	}
	if(!fresh && rec && v === rec.conv){ return; }
	// 悬停与朗读文字不占盘面版位:日文档里盘图上的也整句译,只有古籍原文 / 引文 / 用户起的名字换字形
	let conv;
	if(!phraseMode() || !displayReady()){ conv = !phraseMode() && convert ? hantConv(el, v) : displayConv(v); }
	else if(displayMode === UI_JA && keepsOrig(el)){ conv = jaKanji(v); }
	else{ conv = phraseConv(v, i18nScopeOf(el), inHelpBook(el)); }
	if(conv === v){
		if(rec){ delete map[name]; }
		return;
	}
	if(!map){ map = {}; attrRec.set(el, map); }
	map[name] = { orig: v, conv };
	writeAttr(el, name, conv);
}

function convertElementAttrs(el){
	for(let i = 0; i < TEXT_ATTRS.length; i += 1){
		if(el.hasAttribute(TEXT_ATTRS[i])){ convertAttr(el, TEXT_ATTRS[i]); }
	}
	if(el.tagName === 'INPUT' && VALUE_INPUT_TYPES[`${el.type}`.toLowerCase()] && el.hasAttribute('value')){
		convertAttr(el, 'value');
	}
}

// 子树:文字节点 + 元素显示属性;跳过不该碰的子树(整棵不进)
function convertSubtree(root){
	if(!root){ return; }
	if(root.nodeType === 3){
		if(!skippedElement(root.parentElement)){ convertTextNode(root); }
		return;
	}
	if(root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11){ return; }
	if(root.nodeType === 1 && skippedElement(root)){
		if(`${root.localName || ''}`.toLowerCase() === 'textarea' && !attrsSkipped(root)){ convertElementAttrs(root); }
		return;
	}
	const doc = root.ownerDocument || root;
	const walker = doc.createTreeWalker(root, 1 | 4, {
		acceptNode(n){
			if(n.nodeType === 1){
				const ln = `${n.localName || ''}`.toLowerCase();
				if(SKIP_LOCAL_NAMES[ln]){
					if(ln === 'textarea'){ convertElementAttrs(n); }   // 多行输入框:占位符 / 提示照转,值(文字节点)不进
					return 2;                                          // REJECT:整棵子树不进
				}
				if(isEditSurface(n)){ return 2; }
				if(n.classList && n.classList.contains(SCRIPT_KEEP_CLASS)){ return 2; }
			}
			return 1;
		},
	});
	if(root.nodeType === 1){ convertElementAttrs(root); }
	let n = walker.nextNode();
	while(n){
		if(n.nodeType === 3){ convertTextNode(n); }
		else{ convertElementAttrs(n); }
		n = walker.nextNode();
	}
}

// 当场把一棵子树按当前档转好(不等观察者下一批):导出交互盘面网页时,临时切主题重画出来的盘面、
// 临时挂上的说明片段都要在同一段同步代码里取下,等不到观察者。简体档 / 转换器没到 = 不动。
export function convertForDisplayNow(root){
	if(!active || !displayReady() || !root){ return; }
	try{ convertSubtree(root); }catch(_){ /* 转不了照原样 */ }
}

function handleRecords(records){
	if(!active || !displayReady()){ return; }
	const outer = deferred === null;
	if(outer){ deferred = []; }
	try{
		handleBatch(records);
	}finally{
		if(outer){
			const list = deferred;
			deferred = null;
			if(observer){ list.forEach(([n, name])=>{ if(name === null){ noteSelfText(n); }else{ noteSelfAttr(n, name); } }); }
		}
	}
}

function handleBatch(records){
	const doneText = new Set();     // 同一批里同一节点只按它此刻的值处理一次
	const outerDone = batchDone;
	const outerAttrs = batchAttrs;
	batchDone = doneText;
	batchAttrs = new Map();
	try{
		handleBatchRecords(records, doneText);
	}finally{
		batchDone = outerDone;
		batchAttrs = outerAttrs;
	}
}

function handleBatchRecords(records, doneText){
	for(let i = 0; i < records.length; i += 1){
		const r = records[i];
		if(!inManagedDoc(r.target)){ continue; }
		if(r.type === 'characterData'){
			const t = r.target;
			if(!t || claimSelfText(t) || doneText.has(t)){ continue; }
			if(t.parentElement && !skippedElement(t.parentElement)){ doneText.add(t); convertTextNode(t, true); }
		}else if(r.type === 'childList'){
			if(r.target && r.target.nodeType === 1 && !skippedElement(r.target)){ rerunTextRun(r.target); }   // 整句转过的元素增删了节点:整句重来
			const added = r.addedNodes;
			for(let k = 0; k < added.length; k += 1){
				const node = added[k];
				if(node.nodeType === 3){
					if(!doneText.has(node) && node.parentElement && !skippedElement(node.parentElement)){ doneText.add(node); convertTextNode(node); }
				}else if(node.nodeType === 1){
					convertSubtree(node);   // 跳过的子树在里面判(多行输入框只转占位符)
				}
			}
		}else if(r.type === 'attributes'){
			const el = r.target;
			const name = r.attributeName;
			if(!el || el.nodeType !== 1 || claimSelfAttr(el, name)){ continue; }
			if(name === 'contenteditable'){
				// 可编辑性是动态的(富文本由只读改成可编辑):变成可编辑区 → 放回原文、不再管它(编辑器会从页面读回去当数据);
				// 由可编辑改回不可编辑 → 当新内容转换
				if(isEditable(el)){ releaseSubtree(el); }
				else if(!skippedElement(el)){ convertSubtree(el); }
				continue;
			}
			if(!attrsSkipped(el) && !attrDone(el, name)){
				if(name === 'value'){
					if(el.tagName === 'INPUT' && VALUE_INPUT_TYPES[`${el.type}`.toLowerCase()]){ convertAttr(el, 'value', true); }
				}else{
					convertAttr(el, name, true);
				}
			}
		}
	}
}

function startObserver(){
	if(observer || typeof MutationObserver === 'undefined' || typeof document === 'undefined'){ return; }
	observer = new MutationObserver(handleRecords);
	observer.observe(document.documentElement, OBSERVE_OPTS);
}

// 记录是否属于本页文档(打印 / 导出用的临时文档不处理)
function inManagedDoc(node){
	const d = node && node.ownerDocument;
	return !d || d === document;
}

function stopObserver(){
	if(!observer){ return; }
	try{ observer.disconnect(); }catch(_){ /* noop */ }
	observer = null;
	selfText = new WeakMap();
	selfAttr = new WeakMap();
}

// 把 root 子树里记住的原文放回去;回放回的 [节点, 记录] 清单(供之后换回)
function swapToOriginal(root, swapped){
	const doc = root.ownerDocument || root;
	const visit = (n)=>{
		if(n.nodeType === 3){
			const rec = textRec.get(n);
			if(rec && n.nodeValue === rec.conv){ writeText(n, rec.orig); swapped.push([n, null, rec]); }
		}else if(n.nodeType === 1){
			const map = attrRec.get(n);
			if(map){
				Object.keys(map).forEach((name)=>{
					if(n.getAttribute(name) === map[name].conv){ writeAttr(n, name, map[name].orig); swapped.push([n, name, map[name]]); }
				});
			}
		}
	};
	if(root.nodeType === 3){ visit(root); return swapped; }
	if(root.nodeType === 1){ visit(root); }
	const walker = doc.createTreeWalker(root, 1 | 4);
	let n = walker.nextNode();
	while(n){ visit(n); n = walker.nextNode(); }
	return swapped;
}

// 子树变成可编辑区:记住的原文放回去并忘掉记录(之后观察者不再进这棵子树)
function releaseSubtree(root){
	const back = swapToOriginal(root, []);
	back.forEach(([n, name])=>{
		if(name === null){ textRec.delete(n); }
		else{ const m = attrRec.get(n); if(m){ delete m[name]; } }
	});
	const doc = root.ownerDocument || root;
	const walker = doc.createTreeWalker(root, 1 | 4);
	let n = root;
	while(n){
		if(n.nodeType === 3){ textRec.delete(n); }else{ attrRec.delete(n); }
		n = walker.nextNode();
	}
}

// 把整页记住的原文放回去(切回简体)
function restoreAll(){
	if(typeof document === 'undefined'){ return; }
	swapToOriginal(document.documentElement, []);
	textRec = new WeakMap();
	attrRec = new WeakMap();
	runFailed = new WeakMap();
	pieceFailed = new WeakMap();
	clearGlyphFontGuards();
	clearWholeWords();
}

// 画布是否挂在页面上(导出用的画布都是新建、不挂文档的;OffscreenCanvas 没有 isConnected = 不挂)
function canvasOnPage(ctx){
	const c = ctx && ctx.canvas;
	return !!(c && c.isConnected === true);
}

// canvas 上画的字:绘制 / 量宽时转繁体(量宽与绘制同一份字,版面不变)。
// withOriginalScript 期间只旁路不挂在页面上的画布(html2canvas / html-to-image / 导出合成图都是这种);
// 页面上的画布(天文馆 / 罗盘 / echarts)照常转换 —— 此前全局暂停,导出那几秒里重画的页面画布画成简体、一直不回来。
function patchCanvas(){
	if(canvasOrig || typeof window === 'undefined' || !window.CanvasRenderingContext2D){ return; }
	const proto = window.CanvasRenderingContext2D.prototype;
	canvasOrig = { fillText: proto.fillText, strokeText: proto.strokeText, measureText: proto.measureText };
	const wrap = (fn)=>function wrapped(text, ...rest){
		if(active && displayReady() && typeof text === 'string'){
			if(!canvasOnPage(this)){
				const key = (this && this.canvas) || this;
				if(pauseDepth === 0){
					if(key && typeof key === 'object' && !pageOwnedCanvas.has(key)){ pageOwnedCanvas.set(key, true); }
				}else if(!(key && typeof key === 'object' && pageOwnedCanvas.has(key))){
					holdBypassed = true;
					holdActivity += 1;
					return fn.call(this, text, ...rest);
				}
			}
			return fn.call(this, canvasConv(text), ...rest);
		}
		return fn.call(this, text, ...rest);
	};
	proto.fillText = wrap(canvasOrig.fillText);
	proto.strokeText = wrap(canvasOrig.strokeText);
	proto.measureText = wrap(canvasOrig.measureText);
}

function unpatchCanvas(){
	if(!canvasOrig || typeof window === 'undefined' || !window.CanvasRenderingContext2D){ return; }
	const proto = window.CanvasRenderingContext2D.prototype;
	proto.fillText = canvasOrig.fillText;
	proto.strokeText = canvasOrig.strokeText;
	proto.measureText = canvasOrig.measureText;
	canvasOrig = null;
}

// 根属性:data-horosa-script 标当前档;lang 四档各标各的 —— 简体也要标:不标时系统按「首选语言」的先后挑中文字体,
// 首选里繁体在前的机器会把简体界面画成台湾字形、逗号句号居中
const ROOT_LANG = { [SCRIPT_HANS]: 'zh-Hans', [SCRIPT_HANT]: 'zh-Hant', [UI_EN]: 'en', [UI_JA]: 'ja' };
function setRootAttrs(mode){
	if(typeof document === 'undefined' || !document.documentElement){ return; }
	const root = document.documentElement;
	root.setAttribute('data-horosa-script', mode);
	root.setAttribute('lang', ROOT_LANG[mode] || 'zh-Hans');
	setScriptFonts(mode === UI_JA ? 'ja' : (mode === SCRIPT_HANT ? 'hant' : ''));
}

function setPending(){
	const root = document.documentElement;
	if(root.hasAttribute(PENDING_ATTR)){ return; }
	root.setAttribute(PENDING_ATTR, '1');
	root.style.visibility = 'hidden';
	setTimeout(clearPending, PENDING_MAX_MS);
}

function clearPending(){
	if(typeof document === 'undefined' || !document.documentElement){ return; }
	const root = document.documentElement;
	if(root.hasAttribute(PENDING_ATTR)){
		root.removeAttribute(PENDING_ATTR);
		root.style.visibility = '';
	}
}

function broadcast(mode, extra){
	scriptGen += 1;   // 档 / 对照换过:下拉搜索的译名重取
	try{
		if(typeof window !== 'undefined' && typeof window.dispatchEvent === 'function' && typeof CustomEvent === 'function'){
			window.dispatchEvent(new CustomEvent(SCRIPT_APPLIED_EVENT, { detail: { mode, ...(extra || {}) } }));
		}
	}catch(_){ /* noop */ }
}

// 结束全部进行中的 withOriginalScript(切换简繁时):暂停计数归零、去掉 keep 类;接着由切换本身整页转换 / 还原
function releaseAllHolds(){
	Array.from(holds).forEach((h)=>{ try{ h.release(false); }catch(_){ /* noop */ } });
	holds.clear();
	pauseDepth = 0;
	holdBypassed = false;
}

function enableNow(mode){
	const want = mode === UI_EN || mode === UI_JA ? mode : SCRIPT_HANT;
	releaseAllHolds();
	if(active && displayMode === want){ return; }
	const fromEnglish = active && phraseMode();
	rememberTabStrips(shownMode());
	if(active){
		// 繁体 ↔ 英文:先把原文全部放回,再按新的一档整页转换(两档都从简体原文转,不在转换结果上再转)
		stopObserver();
		restoreAll();
		active = false;
	}
	displayMode = want;
	active = true;
	patchCanvas();
	convertSubtree(document.documentElement);
	startObserver();
	setRootAttrs(want);
	broadcast(want);
	queueTabStrips(want);
	if(fromEnglish){ relayoutTables(); }
}

function disableNow(){
	releaseAllHolds();
	if(!active){ setRootAttrs(SCRIPT_HANS); return; }
	const fromEnglish = phraseMode();
	rememberTabStrips(shownMode());
	stopObserver();
	active = false;
	displayMode = SCRIPT_HANS;
	restoreAll();
	unpatchCanvas();
	setRootAttrs(SCRIPT_HANS);
	broadcast(SCRIPT_HANS);
	queueTabStrips(SCRIPT_HANS);
	if(fromEnglish){ relayoutTables(); }
}

// 应用模式(不写存储);回 Promise<实际模式>。转换器加载失败 → 留在简体,不遮页面,并广播实际模式(菜单文字跟着对)。
export function applyScriptMode(mode, { boot = false } = {}){
	const want = normalizeScriptMode(mode);
	wanted = want;
	if(typeof document === 'undefined' || !document.documentElement){ return Promise.resolve(SCRIPT_HANS); }
	if(want === SCRIPT_HANS){
		loadingWanted = false;
		clearPending();
		disableNow();
		return Promise.resolve(SCRIPT_HANS);
	}
	const ready = ()=>(want === UI_EN ? !!enConvert : (want === UI_JA ? !!(jaConvert && jaKanji && convert) : !!convert));
	if(ready()){
		loadingWanted = false;
		enableNow(want);
		clearPending();
		return Promise.resolve(want);
	}
	if(boot){ setPending(); }
	loadingWanted = true;
	return loaderFor(want).then(()=>{
		if(wanted === want && ready()){ enableNow(want); }
		if(wanted === want){ loadingWanted = false; }
		clearPending();
		return currentScriptMode();
	}).catch(()=>{
		if(wanted === want){ loadingWanted = false; }
		clearPending();
		const actual = currentScriptMode();
		broadcast(actual, { failed: true });
		return actual;
	});
}

// 正在去的那一档:转换器还在加载(开机回放 / 刚切换)时 = 最近一次请求的档,其余 = 当前生效档。
// 给桌面壳报档用:开机时转换器还没到,报 currentScriptMode() 会先报简体、再报真档 —— 原生菜单闪一下,
// 壳记下的档也先被写成简体。加载失败时照常广播实际档(subscribeScriptMode 收得到),壳随之改回。
export function targetScriptMode(){
	return loadingWanted ? wanted : currentScriptMode();
}

// 用户切换:应用 + 写存储(只在真正生效后写,失败不留下「设了却没变」的存档)。
// 回 Promise<{ mode: 实际模式, persisted: 是否写进了存储 }>;没写进去 = 这次生效、下次开机会回到原样(调用方要提示)。
export function setScriptMode(mode){
	return applyScriptMode(mode).then((actual)=>{
		const persisted = safeLocalStorageSet(SCRIPT_LS_KEY, actual) === true;
		return { mode: actual, persisted };
	});
}

// 开机取档:安装器这次选过界面语言(壳交来没采用过的选择编号)→ 采用一次壳的档,盖过本地存的;
// 否则本地存过就用存的;本机第一次开(还没存过)时用桌面壳按系统语言定下的档并记下 ——
// 壳只在全新安装时按系统首选语言定档(用过本应用的老用户壳给简体,照旧),经初始化脚本交给页面(window.__HOROSA_SHELL_SCRIPT)。
// 网页版 / 测试没有这两个量 = 简体(原样)。
export function bootStoredScriptMode(){
	try{
		if(typeof window === 'undefined' || !window.localStorage){ return SCRIPT_HANS; }
		const raw = window.localStorage.getItem(SCRIPT_LS_KEY);
		const shellMode = window.__HOROSA_SHELL_SCRIPT;
		const choice = window.__HOROSA_INSTALLER_SCRIPT_CHOICE;
		if(typeof choice === 'string' && choice
			&& (shellMode === SCRIPT_HANS || shellMode === SCRIPT_HANT || shellMode === UI_EN || shellMode === UI_JA)
			&& window.localStorage.getItem(SCRIPT_INSTALLER_CHOICE_LS_KEY) !== choice){
			safeLocalStorageSet(SCRIPT_LS_KEY, shellMode);
			safeLocalStorageSet(SCRIPT_INSTALLER_CHOICE_LS_KEY, choice);
			return shellMode;
		}
		if(raw === null){
			const fromShell = shellMode;
			if(fromShell === SCRIPT_HANT || fromShell === UI_EN || fromShell === UI_JA){
				safeLocalStorageSet(SCRIPT_LS_KEY, fromShell);
				return fromShell;
			}
		}
		return normalizeScriptMode(raw);
	}catch(_){ return SCRIPT_HANS; }
}

// 首帧前(global.js 里同步调用):存的是繁体就先遮住页面、提前加载转换器;bootScriptMode 再接手。
export function prebootScriptMode(){
	if(typeof window === 'undefined' || typeof document === 'undefined' || !document.documentElement){ return; }
	const stored = bootStoredScriptMode();
	if(stored === SCRIPT_HANS){ return; }
	setPending();
	loaderFor(stored).catch(()=>{ clearPending(); });
}

// 开机回放 + 跟随别的窗口改了设置(同源多窗口共用 localStorage;别处整个清空存储 = 复位到简体)
let bootDone = false;
export function bootScriptMode(){
	if(bootDone || typeof window === 'undefined'){ return; }
	bootDone = true;
	const stored = bootStoredScriptMode();
	if(stored !== SCRIPT_HANS){ applyScriptMode(stored, { boot: true }); }
	else{ setRootAttrs(SCRIPT_HANS); }
	try{
		window.addEventListener('storage', (e)=>{
			if(!e){ return; }
			if(e.key === SCRIPT_LS_KEY){ applyScriptMode(normalizeScriptMode(e.newValue)); }
			else if(e.key === null){ applyScriptMode(SCRIPT_HANS); }
		});
	}catch(_){ /* noop */ }
}

// 从页面读字做判断的地方用它:繁体下先把 root 子树里的原文临时放回,读完再换回繁体。
// read(root) 必须同步。读期间被换回的节点产生的变动记录随后照常处理(自产记录认领跳过),不丢别的真实变动。
export function readOriginalText(root, read){
	if(!active || !root || typeof root !== 'object' || typeof document === 'undefined'){ return read(root); }
	const swapped = [];
	try{
		if(root.nodeType === 3 || root.nodeType === 1 || root.nodeType === 9 || root.nodeType === 11){
			swapToOriginal(root, swapped);
		}
		return read(root);
	}finally{
		swapBack(swapped);
		if(observer){ handleRecords(observer.takeRecords()); }
	}
}

// 文字节点的简体原文(只读,不动 DOM):繁体期间被转换过的节点回记住的原文,其余回节点当前文字。
// 逐节点扫页面字做检索 / 高亮一类用它;要整棵子树的原文用 readOriginalText。
// 转换逐码点等长、UTF-16 不一定等长(扩展区字),原文上的下标落回节点要经 scriptNodeOffset 换算,不能直接用。
export function scriptOriginalNodeText(node){
	if(!node || node.nodeType !== 3){ return ''; }
	const v = node.nodeValue || '';
	const rec = active ? textRec.get(node) : null;
	return rec && v === rec.conv ? rec.orig : v;
}

// 原文(scriptOriginalNodeText 给的那份)上的 UTF-16 下标 → 节点当前文字上同一码点的下标(Range.setStart / setEnd 用);
// 截到节点文字长度以内,永不越界
// edge('start' | 'end'):英文档里译过的节点与原文没有逐字对应,起点落 0、终点落尾 = 整个节点算命中
export function scriptNodeOffset(node, origIndex, edge){
	if(!node || node.nodeType !== 3){ return 0; }
	const cur = node.nodeValue || '';
	const orig = scriptOriginalNodeText(node);
	// 译过的节点:与原文没有逐字对应(等长也不对应,如「确定」→ OK);日文档只换了字形的节点(= 汉字回落的结果)照逐字对应
	if(active && orig !== cur && (displayMode === UI_EN || (displayMode === UI_JA && !(jaKanji && jaKanji(orig) === cur)))){
		if(edge === 'start'){ return 0; }
		if(edge === 'end'){ return cur.length; }
	}
	return mapUnitIndexBetween(orig, cur, origIndex);
}

// 命中位置与长度 { index, length }(hay 的 UTF-16 量;无命中 index = -1)。与 scriptMatchIndex 同一方案(matchPlan,含放宽一档),
// 另给命中在 hay 上占的长度(扩展区字使它不一定等于 query.length):高亮与「找下一处」用它
export function scriptMatchSpan(hay, query, { ci = true, from = 0, anyScript = false } = {}){
	const q = query === undefined || query === null ? '' : `${query}`;
	const h = hay === undefined || hay === null ? '' : `${hay}`;
	const plan = matchPlan(anyScript);
	if(!plan){
		if(!q){ return { index: 0, length: 0 }; }
		const i = ci ? h.toLowerCase().indexOf(q.toLowerCase(), from) : h.indexOf(q, from);
		return { index: i, length: i >= 0 ? q.length : 0 };
	}
	return spanAcrossScripts(h, q, plan.conv, { ci, from, relaxFold: plan.relaxFold });
}

function swapBack(swapped){
	for(let i = 0; i < swapped.length; i += 1){
		const [n, name, rec] = swapped[i];
		if(name === null){
			if(n.nodeValue === rec.orig){ writeText(n, rec.conv); }
		}else if(n.getAttribute(name) === rec.orig){
			writeAttr(n, name, rec.conv);
		}
	}
}

// 导出 / 截图用:fn 执行期间(含其中的 await)导出内容是简体原文 ——
//   · 不挂在页面上的画布旁路 canvas 补丁(html2canvas 一类新建画布用 fillText 画字,画出来是原文);页面上的画布照常转换;
//   · roots(已在页面上、要截的元素):先把原文放回、挂 .horosa-script-keep 让观察者跳过,结束后去掉并重新转换;
//   · 导出时新建的隐藏宿主由调用方挂 .horosa-script-keep(SCRIPT_KEEP_CLASS),观察者不进。
// 看门狗 maxHoldMs(缺省 60 秒,计的是空闲时长):整整一个 maxHoldMs 里没有任何导出画布按原文画字 = 判挂起,
//   到点结束、恢复 roots 与转换;一直在画字的长导出(分段截图)每画一次就续上,不会半途被打断
//   (此前固定 60 秒到点:超过 60 秒的导出后半段离屏画布按繁体画字,同一份 PDF 简繁混杂)。切换简繁时一并结束。
//   只有导出画布(暂停之外从没画过字的离屏画布)的画字算续期;页面自己的离屏画布(图表量宽等)不算。
//   另有总时长上限 maxTotalMs(缺省 30 个 maxHoldMs):续得再久也到点解开,不让任何续期源把繁体界面永久钉住。
// 暂停期间有不挂在页面上的画布按原文画过 → 结束后广播一次重画(那可能是页面的 3D 标签纹理,画完不会自己再画)。
// 简体模式下等于直接执行 fn。回 Promise<fn 的结果>。
export const ORIGINAL_SCRIPT_MAX_HOLD_MS = 60000;
export const ORIGINAL_SCRIPT_MAX_TOTAL_HOLDS = 30;
export function withOriginalScript(fn, { roots, maxHoldMs = ORIGINAL_SCRIPT_MAX_HOLD_MS, maxTotalMs } = {}){
	const list = (Array.isArray(roots) ? roots : (roots ? [roots] : [])).filter((r)=>r && r.nodeType === 1);
	pauseDepth += 1;
	const marked = [];
	if(active){
		list.forEach((r)=>{
			if(!r.classList.contains(SCRIPT_KEEP_CLASS)){ r.classList.add(SCRIPT_KEEP_CLASS); marked.push(r); }
			swapToOriginal(r, []);
		});
	}
	let released = false;
	let timer = null;
	const hold = {
		release(reconvert){
			if(released){ return; }
			released = true;
			if(timer){ clearTimeout(timer); timer = null; }
			holds.delete(hold);
			pauseDepth = Math.max(0, pauseDepth - 1);
			marked.forEach((r)=>{ r.classList.remove(SCRIPT_KEEP_CLASS); });
			if(reconvert && active && displayReady()){ marked.forEach((r)=>{ if(r.isConnected){ convertSubtree(r); } }); }
			if(reconvert && pauseDepth === 0 && holdBypassed){
				holdBypassed = false;
				if(active){ broadcast(displayMode, { repaint: true }); }
			}
		},
	};
	holds.add(hold);
	if(typeof maxHoldMs === 'number' && maxHoldMs > 0 && Number.isFinite(maxHoldMs)){
		let seen = holdActivity;
		const cap = (typeof maxTotalMs === 'number' && maxTotalMs > 0 && Number.isFinite(maxTotalMs)) ? maxTotalMs : maxHoldMs * ORIGINAL_SCRIPT_MAX_TOTAL_HOLDS;
		let elapsed = 0;
		let wait = Math.min(maxHoldMs, cap);
		const watch = ()=>{
			timer = null;
			if(released){ return; }
			elapsed += wait;
			if(holdActivity !== seen && elapsed < cap){   // 这一段里导出画布画过字:还在干活,续上(总时长封顶)
				seen = holdActivity;
				wait = Math.min(maxHoldMs, cap - elapsed);
				timer = setTimeout(watch, wait);
				return;
			}
			hold.release(true);
		};
		timer = setTimeout(watch, wait);
	}
	const done = ()=>hold.release(true);
	let out;
	try{
		out = fn();
	}catch(e){
		done();
		return Promise.reject(e);
	}
	return Promise.resolve(out).then((v)=>{ done(); return v; }, (e)=>{ done(); throw e; });
}

// ── 搜索比对(单源):只用于比对,不改任何数据 ───────────────────────────────────────────
// 简体模式与原先逐字节等价(原样比);繁体模式按「看到的字」比:算法在 scriptConvert/scriptMatch.js
// (纯函数,不依赖界面档位):被搜文字逐位接受 原文字 / 显示字 / 繁体专用字的简体写法 —— 照屏幕输入、直接输入简体、
// 混着输入都能命中,而不会因整串繁 → 简切词不同而漏命中 / 乱命中(「乾」不命中「天干地支」、「坐」命中「坐标」)。
// 含(matchesUserQuery)/ 命中位置(scriptMatchIndex)/ 整名相等(scriptTextEquals)三个入口(连同给高亮用的 scriptMatchSpan)同读一份比对方案(matchPlan),
// anyScript 时三者都带「放宽一档」(scriptMatch 的 relaxFold),口径一致:含 ⇔ 命中位置 ≥ 0(折回改了长度的除外),整名相等 ⇒ 含。
// 工具层 / 计算层不直接用本文件,也不直接调 scriptMatch 的纯函数:一律经 scriptNeutralMatch(恒 anyScript,与界面档位无关)。

// 比对方案:null = 原样比(简体界面且不带 anyScript,或什么转换器都没装);否则 { conv, relaxFold }。
// 只装了归一函数(无头空壳 / 测试桩)时,三个入口都退回两边归一(= 放宽一档、没有显示空间)。
// 日文档按看到的日本字形比(不带 anyScript 时;anyScript 的调用方不对着屏幕,照旧走繁简口径)
function matchPlan(anyScript){
	if(!anyScript && jaShown()){
		const ja = jaMatchConvOf(matchConv, jaKanji);
		if(ja){ return { conv: ja, relaxFold: false }; }
	}
	if(!hantShown() && !anyScript){ return null; }
	if(matchConv){ return { conv: matchConv, relaxFold: !!anyScript }; }
	if(matchKeyFn){ return { conv: { toMatchKey: matchKeyFn }, relaxFold: true }; }
	return null;
}

// 把用户照屏幕输入的繁体折回简体写法(存检索条件 / 按名查表用)。简体模式原样;只改繁体专用字。
// 子串检索不要用它两边各折一次再 indexOf(整串折回在子串上不稳定),用 matchesUserQuery / scriptMatchIndex。
// anyScript:不看界面简繁、只要转换器已加载就按同一算法比 —— 给不对着屏幕检索的调用方(AI 工具 / 无头 / 命令行:
// 检索词可能是繁体也可能是简体,与界面当前显示无关;调用前先 await ensureScriptConverter())。
export function scriptMatchKey(s, { anyScript = false } = {}){
	const str = s === undefined || s === null ? '' : `${s}`;
	// 日文档:照屏幕输入的日本字形(暦 / 択)先折回繁体,再归一成简体
	if(!anyScript && jaShown() && matchKeyFn && jaFold){ return matchKeyFn(jaFold(str)); }
	if((!hantShown() && !anyScript) || !matchKeyFn){ return str; }
	return matchKeyFn(str);
}

// hay 里是否含 query。ci:不分大小写(缺省是);prefix:只认开头;anyScript 见 scriptMatchKey。
// 不对着屏幕检索(anyScript:AI 工具 / 无头 / 命令行)放宽一档:两边的繁体专用字都折回简体后再比 ——
// 检索词来自史料 / 别处,写法未必是屏幕上的显示写法(「張三豐」要命中「张三丰」,而「丰」显示时不换字)。
// 折回只改繁体专用字,「乾」这类本身也是简体的字不折,所以「乾」仍不命中「天干地支」;繁体专用字「幹」折成「干」会命中「天干」
// (偏召回的设计口径,见 AGENTS 第 6 条)。屏幕上的检索仍只认「看到的字」,不放宽。
export function matchesUserQuery(hay, query, { ci = true, prefix = false, anyScript = false } = {}){
	const plan = matchPlan(anyScript);
	if(!plan){
		let q = query === undefined || query === null ? '' : `${query}`;
		if(!q){ return true; }
		let h = hay === undefined || hay === null ? '' : `${hay}`;
		if(ci){ q = q.toLowerCase(); h = h.toLowerCase(); }
		return prefix ? h.startsWith(q) : h.indexOf(q) >= 0;
	}
	return matchAcrossScripts(hay, query, plan.conv, { ci, prefix, relaxFold: plan.relaxFold });
}

// 命中位置(hay 的 UTF-16 下标,命中长度 = query.length;无命中回 -1)。from:从第几位起找(找下一处)。
// 与 matchesUserQuery 同一方案(含放宽一档);折回改了长度、下标落不回原文的那类命中不计。
export function scriptMatchIndex(hay, query, { ci = true, from = 0, anyScript = false } = {}){
	const q = query === undefined || query === null ? '' : `${query}`;
	const h = hay === undefined || hay === null ? '' : `${hay}`;
	const plan = matchPlan(anyScript);
	if(!plan){
		if(!q){ return 0; }
		return ci ? h.toLowerCase().indexOf(q.toLowerCase(), from) : h.indexOf(q, from);
	}
	return indexAcrossScripts(h, q, plan.conv, { ci, from, relaxFold: plan.relaxFold });
}

// 整名相等(按名找命令 / 星体 / 天体一类):简体模式原样比;繁体模式看到的字 / 原文 / 混写都算同名;anyScript 同带放宽一档
export function scriptTextEquals(hay, query, { ci = true, anyScript = false } = {}){
	const q = query === undefined || query === null ? '' : `${query}`;
	const h = hay === undefined || hay === null ? '' : `${hay}`;
	const plan = matchPlan(anyScript);
	if(!plan){ return ci ? h.toLowerCase() === q.toLowerCase() : h === q; }
	return equalsAcrossScripts(h, q, plan.conv, { ci, relaxFold: plan.relaxFold });
}

// 查询词的其它写法(单源):给没法两边都归一的检索端用(后端检索、iframe 里的 SQL LIKE)——
// 那边的库简繁混存,发「原词 + 这些写法」,任一写法命中即算。
// 简体模式回 [](只发原词,与原先逐字节等价);繁体模式或 anyScript(远端库简繁混存,不论界面档位都要)回:
// 显示写法 + 一简多繁逐位展开的各繁体写法(历 → 曆 / 歷,钟 → 鐘 / 鍾)+ 查询含繁体专用字时的简体写法,至多 8 条。
// 不发「整串繁 → 简」(那会把「乾」变成「干」、「著」变成「着」,远端结果凭空扩张)。
export function scriptQueryVariants(query, { anyScript = false } = {}){
	const raw = `${query === undefined || query === null ? '' : query}`.trim();
	if(!raw || (!hantShown() && !anyScript && !jaShown()) || !matchKeyFn || !matchConv){ return []; }
	const out = queryVariantsAcrossScripts(raw, matchConv);
	if(jaFold && jaFormsOf){ addJaFormVariants(out, raw, { matchConv, matchKeyFn, jaFormsOf }); }
	return out;
}

function nodeText(v){
	if(v === undefined || v === null || typeof v === 'boolean'){ return ''; }
	if(typeof v === 'string' || typeof v === 'number'){ return `${v}`; }
	if(Array.isArray(v)){ return v.map(nodeText).join(''); }
	if(typeof v === 'object' && v.props){ return nodeText(v.props.children); }
	return '';
}

// 选项搜索(matchesOptionQuery / scriptFilterBy / scriptFilterOption)实现在 scriptModeOptionSearch.js,由此处注入依赖后导出
// (调用方照旧从 scriptMode 取;子模块不回头 import 本文件,免得循环引用)
const optionSearch = createOptionSearch({
	matchesUserQuery, toDisplayScript, nodeText, currentScriptMode,
	phraseShown: ()=>active && phraseMode() && displayReady(),   // 整句换的档(英文 / 日文)且已能换
	generation: ()=>scriptGen,   // 档 / 对照每换一次加一:选项译名缓存跟着作废
});
export const { matchesOptionQuery, scriptFilterBy, scriptFilterOption } = optionSearch;

// ── 订阅切换(单源;与 appearance.subscribeAppearance 同范式:合帧、同值不回调)─────────────────
// canvas 上的字(天文馆标签 / 3D 标签 / 风水罗盘 / echarts)画好后不会自己变,宿主在这里订阅后重画。
export function subscribeScriptMode(fn){
	if(typeof fn !== 'function' || typeof window === 'undefined'){ return ()=>{}; }
	let detached = false;
	let pending = false;
	let last = currentScriptMode();
	const schedule = (typeof requestAnimationFrame === 'function') ? requestAnimationFrame : (cb)=>setTimeout(cb, 16);
	let force = false;   // 导出结束后的重画请求(档位没变也回调一次)
	const kick = (ev)=>{
		if(ev && ev.detail && ev.detail.repaint){ force = true; }
		if(detached || pending){ return; }
		pending = true;
		schedule(()=>{
			pending = false;
			if(detached){ return; }
			const now = currentScriptMode();
			if(now === last && !force){ return; }
			force = false;
			last = now;
			try{ fn(now); }catch(e){ /* 订阅方重画失败不上抛:下一次真实更新仍会画 */ }
		});
	};
	window.addEventListener(SCRIPT_APPLIED_EVENT, kick);
	return ()=>{
		detached = true;
		window.removeEventListener(SCRIPT_APPLIED_EVENT, kick);
	};
}

// 测试用:复位运行态(不碰存储)
export function __resetScriptModeForTest(){
	scriptGen += 1;
	stopObserver();
	unpatchCanvas();
	clearPending();
	active = false;
	displayMode = SCRIPT_HANS;
	wanted = SCRIPT_HANS;
	loadingWanted = false;
	textRec = new WeakMap();
	attrRec = new WeakMap();
	runFailed = new WeakMap();
	pieceFailed = new WeakMap();
	pauseDepth = 0;
	holds.forEach((h)=>{ try{ h.release(false); }catch(_){ /* noop */ } });
	holds.clear();
	holdBypassed = false;
	pageOwnedCanvas = new WeakMap();
	if(typeof document !== 'undefined' && document.documentElement){ document.documentElement.removeAttribute('lang'); }
	bootDone = false;
}

// 测试用:换掉转换器。extra = 转换器的其余导出(isTradOnlyChar / hansCandidatesOf / hantCandidatesOf / matchFormsOf …;
// 传真转换器模块即可),缺省只有 toHant / toMatchKey 两样
export function __setConverterForTest(fn, keyFn, extra){
	convert = fn;
	convertGlyph = (extra && typeof extra.toHant === 'function') ? extra.toHant : null;
	convertClassic = (extra && typeof extra.toHantClassic === 'function') ? extra.toHantClassic : null;
	matchKeyFn = keyFn === undefined ? null : keyFn;
	matchConv = fn ? { ...(extra || {}), toHant: fn, ...(convertGlyph ? { toHantGlyph: convertGlyph } : {}), ...(matchKeyFn ? { toMatchKey: matchKeyFn } : {}) } : null;
}

// 测试用:换掉转换器的加载方式(缺省 = 动态 import 分包);传空复原
export function __setConverterLoaderForTest(loader){
	converterLoader = typeof loader === 'function' ? loader : importConverter;
	loading = null;
}

// 测试用:换掉英文对照(fn = toEn;传空 = 未加载)
export function __setEnConverterForTest(fn){
	enConvert = typeof fn === 'function' ? fn : null;
	scriptGen += 1;
	enLoading = null;
}

// 测试用:换掉英文对照的加载方式(缺省 = 动态 import 分包);传空复原
export function __setEnConverterLoaderForTest(loader){
	enConverterLoader = typeof loader === 'function' ? loader : importEnConverter;
	enLoading = null;
}
// 测试用:换掉日文对照(fn = toJa,kanji = toJaKanji;传空 = 未加载)
export function __setJaConverterForTest(fn, kanji, fold, formsOf){
	jaConvert = typeof fn === 'function' ? fn : null;
	scriptGen += 1;
	jaKanji = typeof kanji === 'function' ? kanji : null;
	jaFold = typeof fold === 'function' ? fold : null;
	jaFormsOf = typeof formsOf === 'function' ? formsOf : null;
	jaLoading = null;
}
// 测试用:换掉日文对照 / 日文手册对照的加载方式;传空复原
export function __setJaConverterLoaderForTest(loader, helpLoader){
	jaConverterLoader = typeof loader === 'function' ? loader : importJaConverter;
	jaHelpLoader = typeof helpLoader === 'function' ? helpLoader : importJaHelp;
	jaLoading = null;
	jaHelpLoading = null;
}
// 测试用:换掉帮助手册对照的加载方式;传空复原
export function __setEnHelpLoaderForTest(loader){
	enHelpLoader = typeof loader === 'function' ? loader : importEnHelp;
	enHelpLoading = null;
}
