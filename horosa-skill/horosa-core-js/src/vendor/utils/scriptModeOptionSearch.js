// 界面语言 · 选项搜索(单源;scriptMode.js 注入依赖后导出,调用方照旧从 scriptMode 取)。
// 不 import scriptMode:依赖经 createOptionSearch 传入,免得两边循环引用(测试里展开真模块时会取到半成品)
import { overlayScope } from './scriptModeScope.js';

export function createOptionSearch({ matchesUserQuery, toDisplayScript, nodeText, currentScriptMode, phraseShown, generation }){
	// 选项搜索(单源):先比原文(与 matchesUserQuery 同口径);英文 / 日文档再比屏幕上的译名(Placidus / 出生図)——
	// 选项在屏幕上是译名,照屏幕输入的也要搜得到(此前只比中文原文,一个都搜不到)。只给选项清单这类短列表用(逐项要过一次对照)
	// 译名按「档 + 当前页 + 原文」记下:逐键入不重复过对照;译名一律不分大小写比(屏幕上是 Qian,照着打 qian 也要中)
	const optionShownCache = new Map();
	const OPTION_SHOWN_MAX = 4000;
	let cacheGen = -1;
	function optionShown(s){
		if(cacheGen !== generation() || optionShownCache.size >= OPTION_SHOWN_MAX){ optionShownCache.clear(); cacheGen = generation(); }
		const scope = overlayScope();
		const key = `${currentScriptMode()}\u0001${scope || ''}\u0001${s}`;
		if(optionShownCache.has(key)){ return optionShownCache.get(key); }
		const shown = toDisplayScript(s, scope);
		optionShownCache.set(key, shown);
		return shown;
	}
	function matchesOptionQuery(text, query, opts){
		if(matchesUserQuery(text, query, opts)){ return true; }
		const s = text === undefined || text === null ? '' : `${text}`;
		if(!s || !phraseShown()){ return false; }
		const shown = optionShown(s);
		return shown !== s && matchesUserQuery(shown, query, { ...(opts || {}), ci: true });
	}

	// antd Select 的 filterOption(单源):与组件缺省同口径(取 prop 那一栏、不分大小写),只多一步简繁归一。
	// prop 缺省按组件缺省:选项组看 label,其余看 value;'children' / 'label' 是 React 节点时取其中文字。
	const filterCache = {};
	function scriptFilterBy(prop){
		const k = prop || '';
		if(!filterCache[k]){
			filterCache[k] = function scriptFilterOption(input, option){
				if(!option){ return false; }
				const key = prop || (option.options ? 'label' : 'value');
				return matchesOptionQuery(nodeText(option[key]), input);
			};
		}
		return filterCache[k];
	}
	return { matchesOptionQuery, scriptFilterBy, scriptFilterOption: scriptFilterBy() };
}
