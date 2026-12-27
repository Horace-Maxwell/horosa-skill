// 梅花盘 · 快照三段(梅花体用 / 梅花断语 / 梅花应期)。取数只调 analyzeMeihua,与页面同一份;类象大表是参考资料,不进快照。
// 两种盘式都出:同一卦的另一种看法。六爻没齐时不出。
import { analyzeMeihua } from '../../gua/meihua/facade.js';
import { normalizeLiuyaoSettings } from '../../gua/liuyaoSchools.js';
import { dongText, faText, yaociNote, zhiNote, HU_FROM_BIAN, posturesText } from '../../gua/meihua/say.js';
import { GUA_ELEM } from '../../gua/meihua/bagua.js';
import { FAWEI_BOOK } from '../../gua/meihua/data/zhanBu.js';
import { HE_BOOKS } from '../../gua/meihua/data/hexiang.js';
import { movedOf, movedXiang, otherLine } from '../../gua/meihua/tiyong.js';

/** 页面 state 与事盘 payload.gua 同一个形状:yao / nongli / guaDesc / liuyaoSettings / cast / meihua */
export function meihuaArgsOf(st){
	const s = st || {};
	const m = s.meihua && typeof s.meihua === 'object' ? s.meihua : {};
	return {
		yao: s.yao, nongli: s.nongli, guaDesc: s.guaDesc, cast: s.cast,
		askType: normalizeLiuyaoSettings(s.liuyaoSettings).askType,
		settings: m.settings, topic: m.topic, pick: m.pick, posture: m.posture, ying: m.ying,
	};
}
export const analyzeMeihuaState = (st)=>analyzeMeihua(meihuaArgsOf(st));

const g = (x)=>`${x}${GUA_ELEM[x]}`;
const ROW_FROM = { yong: '用卦', tiHu: '体互', yongHu: '用互', bian: '变卦' };
const fromText = (keys)=>keys.map((k)=>ROW_FROM[k]).join('、');

export function meihuaLines(st){
	let a = null;
	try{ a = analyzeMeihuaState(st); }catch(e){ a = null; }
	if(!a){ return []; }
	const L = ['', '[梅花体用]'];
	L.push(`当前盘式：${st && st.meihua && st.meihua.board === 'meihua' ? '梅花' : '六爻'}`);
	if(faText(a)){ L.push(`起法：${faText(a)}（${a.xian ? '先得数' : '先得卦'}）`); }
	L.push(`动爻：${dongText(a)}${a.dong.calc ? `（${a.dong.calc}）` : ''}`);
	L.push(`本卦：${a.ben.name}（上${g(a.ben.up)}，下${g(a.ben.lo)}）`);
	if(a.pending){ return L; }
	L.push(`互卦：上${g(a.hu.up)}，下${g(a.hu.lo)}${a.hu.fromBian ? `（${HU_FROM_BIAN}）` : ''}`);
	L.push(`变卦：${a.bian.name}（上${g(a.bian.up)}，下${g(a.bian.lo)}）${zhiNote(a) ? `；${zhiNote(a)}` : ''}`);
	const moved = movedOf(a);
	movedXiang(a).slice(0, 1).forEach(([src, text])=>L.push(`变象：${moved.gua}变${moved.to}，${text}（${HE_BOOKS[src].name}）`));
	L.push(`体卦：${g(a.ti.gua)}，在${a.ti.side === 'up' ? '上' : '下'}${a.settings.tiRule === 'dong' ? '，动的一半为体' : ''}${a.ti.qi ? `，${a.ti.yueZhi}月${a.ti.qi === '平' ? '不旺不衰' : a.ti.qi}` : ''}`);
	L.push(`体党 ${a.dang.ti}，用党 ${a.dang.yong}${a.dang.note ? `：${a.dang.note}` : ''}`);
	L.push('| 位置 | 卦 | 与体 | 当令 | 先后 |');
	L.push('| --- | --- | --- | --- | --- |');
	a.rows.forEach((r)=>L.push(`| ${r.label} | ${g(r.gua)} | ${r.rel} | ${r.qi || '—'} | ${r.stage} |`));

	L.push('', '[梅花断语]');
	L.push(`结论：${a.verdict.title}`);
	a.verdict.lines.forEach((x)=>L.push(x));
	const t = a.topic;
	if(t.line){ L.push(`问${t.name}：${t.line}（${t.src}）`); }
	if(otherLine(a)){ L.push(`问${t.name}，别书：${otherLine(a)}（${FAWEI_BOOK}）`); }
	if(t.byGua){ L.push(`${t.byGua.on === 'yong' ? '看用卦' : '看变卦'}${t.byGua.gua}：${t.byGua.text}`); }
	t.notes.forEach((x)=>L.push(`${t.name}通则：${x}`));
	if(!a.verdict.tianshi){ a.zhushi.items.forEach((z)=>L.push(`${z.kind === 'sheng' ? '生体' : '克体'}的${g(z.gua)}（${fromText(z.from)}）：${z.text}${z.beiKe.length ? `（又受${z.beiKe.map(g).join('、')}克，力量减轻）` : ''}`)); }
	if(!a.verdict.tianshi && a.zhushi.neither){ L.push(a.zhushi.neither); }
	a.yaoci.list.forEach((y)=>{ if(y.text){ L.push(`动爻爻辞：${y.text}${yaociNote(a) ? `（${yaociNote(a)}）` : ''}`); } });
	a.ying.forEach((y)=>L.push(`当时所见（${y.kind}）：${g(y.gua)}${y.note ? ` ${y.note}` : ''}，${y.effect === 'none' ? '' : `${y.rel}，`}${y.text}`));

	L.push('', '[梅花应期]');
	if(a.verdict.tianshi){ L.push('问天时不分体用，不按体用推日子。'); return L; }
	const q = a.yingqi;
	q.ji.forEach((d)=>L.push(`转好：${d.text}（${g(d.gua)}生体，${d.speed}）`));
	q.xiong.forEach((d)=>L.push(`有阻：${d.text}（${g(d.gua)}克体）`));
	if(!q.ji.length && !q.xiong.length){ L.push('卦里没有生体、克体的卦，日子看体卦自己的时令。'); }
	if(q.zu.length){ L.push(`既有生又有克，中间有阻：${q.zu.map((z)=>`${g(z.gua)}克体阻${z.n}日`).join('，')}`); }
	if(q.cheng){ L.push(`成卦之数 ${q.cheng.base}：${posturesText(q.cheng)}（日）`); }
	if(q.quan){ L.push(`全卦之数 ${q.quan.n}：${q.quan.parts.map((p)=>`${p.gua}${p.n}`).join(' + ')}；久远的事才用，耐久的按年，近的按月、按日`); }
	return L;
}
