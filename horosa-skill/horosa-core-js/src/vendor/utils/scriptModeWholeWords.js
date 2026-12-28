// 日文档:短名目里的片假名一个词不从中间拆开(显示层 scriptMode.js 写完译文后调用;只看写上去的字与元素,不碰转换状态)。
//
// 日文没有词间空格,浏览器在任意两个字之间都能换行:窄栏里「ドラゴンヘッド」被切成「ドラゴンヘ / ッド」、
// 表格一列被挤成一字一行。整段正文照常逐字换行才排得匀,名目(字段名、选项、表格格子、页签)才该整词换行 ——
// 所以按写上去的字判断,给所在元素挂 JA_WORD_ATTR,样式里 keep-all(layouts/app/22d-long-labels.less):
// 只在空格 / 中点 / 顿号 / 斜线 / 括号处换行,整个词比格子还宽才断。WebKit 的 keep-all 只认空格(实测「パート・オブ・フォーチュン」
// 「ドミサイル／フォール」整条不断,把所在列撑宽、挤掉旁边一列),所以名目里这几处各补一个零宽空格(nameBreaks)。
// 用 data 属性不用 class:React 改写 className 会把外加的类冲掉,它不管自己没渲染的属性(与 LATIN_FONT_ATTR 同)
export const JA_WORD_ATTR = 'data-horosa-ja-word';
const KATAKANA_WORD = /[ァ-ヴー]{3}/;
const SENTENCE = /[。！？；…]/;
const LABEL_MAX = 34;      // 比这长的当正文
const PIECE_MAX = 15;      // 两个换行点之间最长几个字(自然のシグニフィケーター強化 = 14)
const KIDS_MAX = 6;
const KANJI_NAME = /^[㐀-鿿々]{2,4}$/;   // 表格里的短汉字名(支配星 / 海王星):中文同一格写得成一行,日文别的列宽了就被挤成一字一行

export function isWholeWordLabel(text){
	const v = `${text || ''}`.replace(/[\u2060\u200b]/g, '').trim();
	if(!v || v.length > LABEL_MAX || !KATAKANA_WORD.test(v) || SENTENCE.test(v)){ return false; }
	return v.split(/[\s、・･/／（）()「」『』|｜,，:：+＋~～〜→←·–—-]+/).every((s)=>s.length <= PIECE_MAX);
}

// 名目里的中点 / 顿号 / 斜线 / 冒号 / 箭头后、「の」后(プログレスの|アセンダント)、括号前补断行点(U+200B,不占宽)。盘图(SVG)里的字不折行,不补
const BREAK_AFTER = /([・、／：→–])(?=[^\s\u200b）)」])/g;
const BREAK_SLASH = /([ァ-ヴー㐀-鿿])\/(?=[ァ-ヴー㐀-鿿])/g;
const BREAK_NO = /([ァ-ヴー㐀-鿿]の)(?=[ァ-ヴー㐀-鿿A-Z]{2})/g;
const BREAK_PAREN = /([ァ-ヴーぁ-ん㐀-鿿]{2})(?=[（(「][^\s])/g;
// 带括号的短名目没有片假名也补(「時勢との照合（任意）」:字段名一律 keep-all,差几像素就被卡边切掉末一个字)
const PAREN_NAME = (v)=>v.length <= LABEL_MAX && /[（(]/.test(v) && !SENTENCE.test(v);
export function nameBreaks(text, el){
	if(!text || !/[・、／：→–/（(「の]/.test(text) || !el || 'ownerSVGElement' in el || !(isWholeWordLabel(text) || PAREN_NAME(text))){ return text; }
	return text.replace(BREAK_AFTER, '$1\u200b').replace(BREAK_SLASH, '$1/\u200b').replace(BREAK_NO, '$1\u200b').replace(BREAK_PAREN, '$1\u200b');
}

const isLabel = (el, text)=>isWholeWordLabel(text) || (KANJI_NAME.test(`${text || ''}`.replace(/[\u2060\u200b]/g, '').trim()) && typeof el.closest === 'function' && !!el.closest('th, td'));

// 一条名目常拆成几个文字节点(「字形」「空格」「名字」,译文写进头一个、其余写成零宽字符):
// 有兄弟节点时一律按整个元素合起来的字判断 —— 按刚写的那一截判断,写到空的那一截时会把记号摘掉。夹在长句里的一截也由此排除
export function markWholeWords(el, text){
	if(!el || typeof el.hasAttribute !== 'function'){ return; }
	const had = el.hasAttribute(JA_WORD_ATTR), kids = el.childNodes.length;
	const want = !('ownerSVGElement' in el) && kids <= KIDS_MAX && isLabel(el, kids > 1 ? el.textContent : text);
	if(want && !had){ el.setAttribute(JA_WORD_ATTR, ''); }else if(!want && had){ el.removeAttribute(JA_WORD_ATTR); }
}

export function clearWholeWords(){
	document.querySelectorAll(`[${JA_WORD_ATTR}]`).forEach((el)=>el.removeAttribute(JA_WORD_ATTR));
}
