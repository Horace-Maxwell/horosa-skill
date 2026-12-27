// 英文界面档的组件侧小工具:有些句子是「星符 + 连接字 + 星符」拼出来的(♂ 入相 ♀，然 ♀ 先成 ♃ 而移情),
// 拆成多个节点后逐节点对照拼不出通顺英文 —— 这类句子由组件在英文档里直接按英文语序出整句。
// 数据层、导出、发给 AI 的内容照旧是中文;只影响显示。切换语言后组件要重画一次(subscribeUiScript)。
const headlessHook = () => { throw new Error('headless stub: React hooks are not available'); };
const useEffect = headlessHook;
const useState = headlessHook;
import { currentScriptMode, UI_EN, UI_JA, SCRIPT_APPLIED_EVENT, EN_KEEP_CLASS } from './scriptMode.js';

export function isUiEnglish(){
	return currentScriptMode() === UI_EN;
}

// 按对照表整句换字的显示语言(英文 / 日文):渲染前要整句先换、再拆粗体 / 术语节点的地方用这个判断 ——
// 拆开后的半句在两种语言的对照表里都查不到
export function isUiPhraseMode(){
	const m = currentScriptMode();
	return m === UI_EN || m === UI_JA;
}

// 标签比中文长的显示语言(英文 / 日文):按中文字宽定的列宽、分段控件、底栏要按长标签排
export function isUiLongLabels(){
	const m = currentScriptMode();
	return m === UI_EN || m === UI_JA;
}

// 订阅「切换显示语言」;返回退订函数。类组件在 componentDidMount 里挂、componentWillUnmount 里退
export function subscribeUiScript(cb){
	if(typeof window === 'undefined' || typeof cb !== 'function'){ return ()=>{}; }
	window.addEventListener(SCRIPT_APPLIED_EVENT, cb);
	return ()=>window.removeEventListener(SCRIPT_APPLIED_EVENT, cb);
}

function useUiFlag(read){
	const [flag, setFlag] = useState(()=>read());
	useEffect(()=>{
		const on = ()=>setFlag(read());
		const off = subscribeUiScript(on);
		on();
		return off;
	}, [read]);
	return flag;
}
// 函数组件用:当前是不是英文档 / 是不是长标签的档,切档后重画
export function useUiEnglish(){ return useUiFlag(isUiEnglish); }
export function useUiLongLabels(){ return useUiFlag(isUiLongLabels); }
// 当前显示语言档本身(简 / 繁 / 英 / 日 任一切换都重画):渲染时自己按档换字(toDisplayScript)、或按档量版面的组件用这个 ——
// 只订英文 / 长标签开关的,在 日 ↔ 简、英 ↔ 日 之间切换时开关不变、不重画,React 写进去的上一档的字留在页面上
export function useUiScriptMode(){ return useUiFlag(currentScriptMode); }

// 用户起的名字(命盘姓名、事盘事件)在英文档原样显示,不拿去查对照(王木 不是 Wood)。
// 返回要加在那个元素上的类名;空名、以及软件自己拼的「内圈：/ 外圈：…」标题返回 null(照常翻译)
export function userNameClass(name){
	const s = name === undefined || name === null ? '' : `${name}`.trim();
	return s && !/^(内圈|外圈)[：:]/.test(s) ? EN_KEEP_CLASS : null;
}

// 英文序数(1st 2nd 3rd 4th … 11th 12th 13th 21st 22nd)
export function enOrdinal(n){
	const v = Math.abs(Number(n));
	if(!Number.isFinite(v)){ return `${n}`; }
	const t = v % 100;
	if(t >= 11 && t <= 13){ return `${n}th`; }
	return `${n}${({ 1: 'st', 2: 'nd', 3: 'rd' })[v % 10] || 'th'}`;
}
