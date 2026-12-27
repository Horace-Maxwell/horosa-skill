// 英文档:译成英文的字落在占星符号字体里怎么办(显示层 scriptMode.js 用;只看 DOM 与字体,不碰转换状态 —— 节点的原文由调用方给)。
//
// 占星符号字体(ywastro / ywastrochart)把拉丁字母画成星座 / 行星符号;不少卡片把它设在整块容器上,
// 中文标签靠字体回退才显示正常。英文档下标签换成英文字母就会被画成一串符号 ——
// 译出英文的那段字,若所在元素用的是符号字体、且元素里没有直接写着的符号字母(符号一般在自带字体的子元素里),
// 给该元素挂 LATIN_FONT_ATTR 换回正文字体;切回中文时摘掉。
// 用 data 属性不用 class:React 改写 className(选中 / 悬停态)会把外加的类一并冲掉,它不管自己没渲染的属性
export const LATIN_FONT_ATTR = 'data-horosa-i18n-latin';
const GLYPH_FONT = /^\s*["']?ywastro/i;
export const CJK_RE = /[㐀-鿿]/;
// 返回 true = 可以显示英文(不是符号字体,或已换回正文字体);false = 换字体会毁掉符号、该段保持原文。
// 不留元素集合(卸载的节点不被拖住):属性本身就是记号;每次转换都复核(内容会被 React 改)
export function guardGlyphFontOf(el, origOf){
	if(!el || typeof el.hasAttribute !== 'function' || typeof window === 'undefined' || typeof window.getComputedStyle !== 'function'){ return true; }
	const ours = el.hasAttribute(LATIN_FONT_ATTR);
	if(!ours && !GLYPH_FONT.test(computedFont(el))){ return true; }
	// 换字体前:子孙里按符号字体画的符号字母(继承来的)记下来,换完若跟着变成正文字体 = 会毁符号
	const glyphHosts = ours ? [] : glyphLetterHosts(el, origOf);
	if(glyphHosts === null || glyphHosts.indexOf(el) >= 0){ return false; }
	if(!ours){
		el.setAttribute(LATIN_FONT_ATTR, '');
		if(glyphHosts.some((h)=>!GLYPH_FONT.test(computedFont(h)))){
			el.removeAttribute(LATIN_FONT_ATTR);
			return false;
		}
	}
	return true;
}
function computedFont(el){
	try{ return window.getComputedStyle(el).fontFamily || ''; }catch(_){ return ''; }
}
// el 子树里写着拉丁字母(且不含中文)、按符号字体画的文字节点所在元素;节点太多回 null(保守:不换字体)
const GLYPH_SCAN_MAX = 200;
function glyphLetterHosts(el, origOf){
	const out = [];
	let seen = 0;
	const walk = (n)=>{
		for(let c = n.firstChild; c; c = c.nextSibling){
			seen += 1;
			if(seen > GLYPH_SCAN_MAX){ return false; }
			if(c.nodeType === 3){
				const t = origOf(c);
				if(/[A-Za-z]/.test(t) && !CJK_RE.test(t) && GLYPH_FONT.test(computedFont(c.parentElement)) && out.indexOf(c.parentElement) < 0){ out.push(c.parentElement); }
			}else if(c.nodeType === 1 && !walk(c)){ return false; }
		}
		return true;
	};
	return walk(el) ? out : null;
}
export function clearGlyphFontGuards(){
	document.querySelectorAll(`[${LATIN_FONT_ATTR}]`).forEach((el)=>el.removeAttribute(LATIN_FONT_ATTR));
}
