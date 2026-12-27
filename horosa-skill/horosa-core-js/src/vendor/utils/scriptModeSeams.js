// 英文档接缝补空格(显示层 scriptMode.js 用;纯字串与 DOM 邻居判断,不碰转换状态)。
//
// 英文档接缝补空格:中文一句被加粗 / 链接切成几个节点时原文接缝处不带空格,换成英文后词会粘在一起
// (「设为<b>宿度制</b>时」→ "set toMansion Degree System")。译文在接缝那头是字母数字、
// 相邻兄弟节点那头也是字母数字(或还是中文,稍后也会换成英文)才补;原文本来带空白、邻居是空的 / 图标 / 标点都不动
const SEAM_WORD = /[A-Za-z0-9)\]”’%]/;
const SEAM_WORD_START = /[A-Za-z0-9(\[“‘]/;
const SEAM_CJK = /[㐀-鿿豈-﫿]/;
// 邻居以全角开括号起头、里面有字的(「木星<span>（问卜者）</span>」):稍后会换成「 (Querent)」
const SEAM_OPEN_NOTE = /^[（【][^）】]*[A-Za-z0-9\u3400-\u9fff]/;
// 句末 / 句中标点(邻居那侧可能还没换成英文,全角的也认);对面要是一段话(有单词或中文),纯数字 / 时刻不补
const SEAM_STOP = /[:;,.!?…]/;
const SEAM_STOP_PREV = /[:;,.!?…：；，。！？]/;
const SEAM_WORDY = /[A-Za-z]{2}|[㐀-鿿豈-﫿]/;
// 只穿过句内强调一类标签(span / label 是控件外壳,穿出去会把并排的控件当成一句)
export const SEAM_INLINE = new Set(['B', 'STRONG', 'EM', 'A', 'CODE', 'SMALL', 'MARK', 'U', 'SUB', 'SUP', 'FONT']);
const SEAM_BLOCK = new Set(['DIV', 'P', 'LI', 'UL', 'OL', 'TABLE', 'TR', 'TD', 'TH', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'SECTION', 'BR', 'HR']);
// 只装着占位字符的文字节点:整句已写进前一个节点,找邻居时跳过去
const RUN_FILL_ONLY = /^\u2060+$/;
function seamText(n){
	if(!n){ return ''; }
	// 整句写进第一个节点、其余写零宽连字符(scriptMode.js 的 RUN_FILL):看邻居时当它们不在
	const t = n.nodeType === 3 ? n.nodeValue : (n.nodeType === 1 && !SEAM_BLOCK.has(n.tagName) ? n.textContent : '');
	return (t || '').replace(/\u2060/g, '');
}
// 本节点在那一侧没有兄弟时,沿句内强调父元素(加粗 / 链接一类)往外找邻居,最多两层
function seamNeighbor(node, side, spanToo){
	let n = node;
	for(let depth = 0; depth < 3 && n; depth += 1){
		let sib = side === 'next' ? n.nextSibling : n.previousSibling;
		while(sib && sib.nodeType === 3 && RUN_FILL_ONLY.test(sib.nodeValue)){ sib = side === 'next' ? sib.nextSibling : sib.previousSibling; }
		if(sib){ return sib; }
		const p = n.parentElement;
		if(!p || !(SEAM_INLINE.has(p.tagName) || (spanToo && p.tagName === 'SPAN'))){ return null; }
		n = p;
	}
	return null;
}
// 译文自带的首尾空格(为接缝预留的):原文这一侧没有空白、而邻居是标点 / 开括号 / 没有邻居时去掉(免得「The bottom :」)
const SEAM_PUNCT_START = /[,.;:!?)\]，。；：！？）】、」』]/;
const SEAM_OPEN_END = /[\s(\[（【「『“‘]/;
export function spaceAtSeams(node, v, out){
	let s = out;
	const next = seamText(seamNeighbor(node, 'next'));
	// 「57'；」单独包在 span 里、span 后面才是「in ♄ bounds」:本节点没有兄弟,但标点后的空格要留,否则粘成「57';in」
	const keepPunctSpace = !next && /[;,:] $/.test(s) && !node.nextSibling && node.parentElement
		&& !SEAM_BLOCK.has(node.parentElement.tagName) && /^[A-Za-z0-9(\[“‘㐀-鿿]/.test(seamText(node.parentElement.nextSibling));
	// 「<span>农历:</span><span>2026年…</span>」:标签与取值各包一个行内标签,冒号后补一格(弹性布局里行尾空格不占位,不影响已有间距)
	const labelNext = !node.nextSibling && node.parentElement && !SEAM_BLOCK.has(node.parentElement.tagName) ? node.parentElement.nextSibling : null;
	// 取值常比标签晚到:右邻是还空着的行内标签也先补上
	const labelColon = !next && /[:：]$/.test(v) && /:$/.test(s) && !!labelNext
		&& (/^[A-Za-z0-9([“‘㐀-鿿]/.test(seamText(labelNext)) || (labelNext.nodeType === 1 && labelNext.tagName === node.parentElement.tagName && !labelNext.textContent));
	if(labelColon){ s = `${s} `; }
	else if(!keepPunctSpace && /\s$/.test(s) && !/\s$/.test(v) && (!next || SEAM_PUNCT_START.test(next[0]))){ s = s.replace(/\s+$/, ''); }
	const prev0 = seamText(seamNeighbor(node, 'prev'));
	if(/^\s/.test(s) && !/^\s/.test(v) && (!prev0 || SEAM_OPEN_END.test(prev0.slice(-1)))){ s = s.replace(/^\s+/, ''); }
	if(next && !/\s$/.test(v) && SEAM_WORD.test(s.slice(-1)) && (SEAM_WORD_START.test(next[0]) || SEAM_CJK.test(next[0]) || SEAM_OPEN_NOTE.test(next))){ s = `${s} `; }
	// 原文以全角 / 紧排标点收尾(「写成一句话:」「……吗?」「……。」),后面紧接另一段话:英文标点后要空一格
	if(next && SEAM_STOP.test(s.slice(-1)) && !/\s$/.test(v) && SEAM_WORDY.test(next) && (SEAM_WORD_START.test(next[0]) || SEAM_CJK.test(next[0]))){ s = `${s} `; }
	// 冒号 / 分号后紧跟的哪怕只是一个星体符号(单个字码)、括注前头紧挨着的字哪怕隔着一层 span:英文都要空一格
	// (全角标点自带半格空白,换成半角后就贴在一起了;弹性布局里行首行尾的空格不占位)
	const wide = /[:：；，。！？]$/.test(v) && /[:;,.!?]$/.test(s) ? seamText(seamNeighbor(node, 'next', true)) : '';
	if(wide && !/^\s/.test(wide) && !SEAM_PUNCT_START.test(wide[0])){ s = `${s} `; }
	const before = /^[（(〔【]/.test(v) && /^[([]/.test(s) ? seamText(seamNeighbor(node, 'prev', true)) : '';
	if(before && /[A-Za-z0-9)\]”’%°\u3400-\u9fff]$/.test(before)){ s = ` ${s}`; }
	const prev = seamText(seamNeighbor(node, 'prev'));
	const last = prev.slice(-1);
	if(last && SEAM_STOP_PREV.test(last) && !/^\s/.test(v) && SEAM_CJK.test(v[0]) && SEAM_WORD_START.test(s[0]) && SEAM_WORDY.test(prev)){ s = ` ${s}`; }
	if(last && !/^\s/.test(v) && SEAM_WORD_START.test(s[0]) && (SEAM_WORD.test(last) || SEAM_CJK.test(last))){ s = ` ${s}`; }
	return s;
}

// ── 一行里的节点怎么分组(scriptMode.js 用) ──
export const RUN_MAX = 24;   // 一行里最多认这么多个节点
// 整句占满的那个元素对外的接缝:句内强调一类按元素自己的兄弟算;span 只交出它自己
// (冒号后、括注前这两条会隔着 span 看邻居,别的不穿出去 —— 并排的控件不当成一句);其余元素没有接缝
export const outerSeam = (p)=>(SEAM_INLINE.has(p.tagName) ? p : { nextSibling: null, previousSibling: null, parentElement: p.tagName === 'SPAN' ? p : null });
const MIXED_INLINE = new Set([...SEAM_INLINE, 'SPAN', 'I', 'IMG', 'svg']);
export function mixedKids(node){
	const p = node && node.parentNode;
	if(!p || p.nodeType !== 1){ return null; }
	const kids = p.childNodes;
	if(kids.length < 2 || kids.length > RUN_MAX){ return null; }
	for(let i = 0; i < kids.length; i += 1){
		if(kids[i].nodeType === 3){ continue; }
		if(kids[i].nodeType !== 1 || !MIXED_INLINE.has(kids[i].tagName)){ return null; }
	}
	return Array.from(kids);
}
export function textGroupOf(kids, node){
	const at = kids.indexOf(node);
	let a = at;
	let b = at;
	while(a > 0 && kids[a - 1].nodeType === 3){ a -= 1; }
	while(b < kids.length - 1 && kids[b + 1].nodeType === 3){ b += 1; }
	return kids.slice(a, b + 1);
}
