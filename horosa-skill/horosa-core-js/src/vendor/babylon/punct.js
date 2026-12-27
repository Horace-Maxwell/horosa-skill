// 巴比伦快照的标点:夹在中文里的半角冒号、分号、逗号、括号一律换全角。
// 六十进制数(15;24、3,6,8)与时刻(10:42)里的照旧;括号里外都没有中文的(Φ(UŠ)、(=33.16°))照旧。
// 存下来的旧快照读进报告时也过一遍,新旧同一套写法。
const HAN = /[\u3400-\u9fff]/;
const HAN_END = /[\u3400-\u9fff」）]/;
const DIGIT = /\d/;
const WIDE = { ':': '：', ';': '；', ',': '，' };

export function babylonPunct(text){
	return `${text || ''}`.split('\n').map((line)=>{
		if(!HAN.test(line)){ return line; }
		const c = line.split('');
		const open = [];
		c.forEach((x, i)=>{
			if(x === '('){ open.push(i); return; }
			if(x === ')'){
				const from = open.pop();
				if(from === undefined){ return; }
				if(HAN.test(c.slice(from + 1, i).join('')) || (from > 0 && HAN_END.test(c[from - 1]))){ c[from] = '（'; c[i] = '）'; }
				return;
			}
			if(WIDE[x] && !(DIGIT.test(c[i - 1] || '') && DIGIT.test(c[i + 1] || ''))){ c[i] = WIDE[x]; }
		});
		return c.join('');
	}).join('\n');
}
