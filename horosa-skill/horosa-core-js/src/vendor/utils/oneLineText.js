// 用户在多行框里写的一句话(所问之事)写进「一行一项」的正文:换行并成空格,否则第二行起被当成别的内容丢掉。本来就一行的一字不动
export function oneLineText(t){
	const s = t === undefined || t === null ? '' : `${t}`;
	return /[\r\n]/.test(s) ? s.replace(/\s*[\r\n]+\s*/g, ' ').trim() : s;
}
