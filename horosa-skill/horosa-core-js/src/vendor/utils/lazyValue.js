// 首次读取才算、算过记住的值,与挂到对象上的键描述符:可枚举、可改写,与普通键一样被展开、拷贝、成文。
export function onceOf(compute){
	let done = false;
	let value;
	return ()=>{ if(!done){ value = compute(); done = true; } return value; };
}
export function lazyValue(compute){
	let read = onceOf(compute);
	return { enumerable: true, configurable: true, get: ()=>read(), set: (v)=>{ read = ()=>v; } };
}
