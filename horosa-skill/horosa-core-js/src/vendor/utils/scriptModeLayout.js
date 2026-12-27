// 换界面语言之后的版面复位:表格重新量高、页签条放回原位(显示层 scriptMode.js 用;只动版面,不碰转换状态)。

// 中英互换后让表格重新量一次高:英文折行多、表格行被撑高,换回中文时 WebKit 留着旧行高不收(DOM 一字不差,
// 表格下面的内容却比没切过时低几像素)。给根元素加一下标记(样式里表格下内边距 1px)、量一次、再撤掉即可;
// 只加 1px 再撤,滚动位置不动。盘与页面收到通知后会再画一遍,所以过一会儿再量一次。
const RELAYOUT_ATTR = 'data-horosa-relayout';
const RELAYOUT_AGAIN_MS = 400;
let relayoutTimer = null;
function relayoutTablesOnce(){
	const root = typeof document === 'undefined' ? null : document.documentElement;
	if(!root){ return; }
	// 重排期间短暂不显示的板块会丢滚动位置:先记下,排完放回
	const scrolled = Array.from(document.querySelectorAll('.horosa-kinastro-board, .horosa-kinastro-board *'))
		.filter((el)=>el.scrollTop || el.scrollLeft).map((el)=>[el, el.scrollTop, el.scrollLeft]);
	root.setAttribute(RELAYOUT_ATTR, '1');
	void root.offsetHeight;
	root.removeAttribute(RELAYOUT_ATTR);
	void root.offsetHeight;
	scrolled.forEach(([el, top, left])=>{ el.scrollTop = top; el.scrollLeft = left; });
}
export function relayoutTables(){
	relayoutTablesOnce();
	if(relayoutTimer){ clearTimeout(relayoutTimer); }
	relayoutTimer = setTimeout(()=>{ relayoutTimer = null; relayoutTablesOnce(); }, RELAYOUT_AGAIN_MS);
}

// 中英互换后把页签条放回原来的位置:英文页签长、会自己滚一段让当前页签露出来,换回中文后停在半路。
// 每一条记「哪一档、停在哪个页签、偏移多少」;回到同一档、页签没换过,就放回那一次的偏移。
// 偏移在页签条组件自己的状态里,经它认的滚轮事件改(会按可滚范围收住);等它按新字宽量完再放,所以放两次。
const TAB_LIST = '.ant-tabs-nav > .ant-tabs-nav-wrap > .ant-tabs-nav-list';
const TAB_RESTORE_MS = [120, 450];
const tabStrips = new WeakMap();
let tabTimers = [];
function tabStripState(list){
	const m = /translate\(\s*(-?[\d.]+)px\s*,\s*(-?[\d.]+)px\s*\)/.exec(list.style.transform || '');
	const tabs = Array.from(list.children).filter((el)=>el.classList.contains('ant-tabs-tab'));
	return { x: m ? Number(m[1]) : 0, y: m ? Number(m[2]) : 0, tab: tabs.findIndex((el)=>el.classList.contains('ant-tabs-tab-active')), count: tabs.length };
}
// mode:切换之前显示的是哪一档
export function rememberTabStrips(mode){
	// 上一次切换还没放完就又切:现在的偏移是半路的,不记
	const settled = !tabTimers.length;
	tabTimers.forEach(clearTimeout);
	tabTimers = [];
	if(!settled){ return; }
	Array.from(document.querySelectorAll(TAB_LIST)).forEach((list)=>{
		const seen = tabStrips.get(list) || {};
		seen[mode] = tabStripState(list);
		tabStrips.set(list, seen);
	});
}
function restoreTabStrips(mode){
	Array.from(document.querySelectorAll(TAB_LIST)).forEach((list)=>{
		const was = (tabStrips.get(list) || {})[mode];
		if(!was){ return; }
		const now = tabStripState(list);
		if(now.tab !== was.tab || now.count !== was.count || (now.x === was.x && now.y === was.y)){ return; }
		// 只看自己这一层:页签条可能套在外层竖排页签里
		const own = list.closest('.ant-tabs');
		const vertical = !!own && (own.classList.contains('ant-tabs-left') || own.classList.contains('ant-tabs-right'));
		const delta = vertical ? now.y - was.y : now.x - was.x;
		if(!delta || typeof WheelEvent !== 'function'){ return; }
		list.parentElement.dispatchEvent(new WheelEvent('wheel', { deltaX: vertical ? 0 : delta, deltaY: vertical ? delta : 0, bubbles: false, cancelable: true }));
	});
}
export function queueTabStrips(mode){
	tabTimers = TAB_RESTORE_MS.map((ms, i)=>setTimeout(()=>{
		if(i === TAB_RESTORE_MS.length - 1){ tabTimers = []; }
		restoreTabStrips(mode);
	}, ms));
}
