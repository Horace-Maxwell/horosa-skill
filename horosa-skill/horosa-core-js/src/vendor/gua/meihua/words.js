// 类象一格里的词按顿号拆开。〔〕是出处:几个词共一个出处时只写在末一个后面,拆开时各自补上。
export function wordsOf(cell){
	const list = `${cell || ''}`.split(/、(?![^〔]*〕)/).filter(Boolean);
	let from = '';
	for(let i = list.length - 1; i >= 0; i--){
		const m = /〔[^〕]*〕$/.exec(list[i]);
		if(m){ from = m[0]; }else if(from){ list[i] += from; }
	}
	return list;
}
