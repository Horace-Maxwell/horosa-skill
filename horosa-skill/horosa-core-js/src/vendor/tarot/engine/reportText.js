// 塔罗 AI/导出快照文本(确定性增强):头(牌组·牌阵·设置·种子·指示牌) + 逐牌(各派名·正逆·占象·含义·尊位)
//   + 综合块 + 可选定局/生命牌摘要。供 UI 直断与 AI 快照共用,单一真值源。
import { getDeck, getDeckCards } from './deckRegistry.js';
import { displayName, cardMeaning, correspondenceCell } from './cardSchema.js';
import { orientationLabel } from './spreads.js';
import { synthesizeText, yesNo, quintessence, theosophicalGroups, birthCards, yearCard, majorByNumber, countingChain, pairings, clarifier, YESNO_MODE_LABEL } from './verdict.js';
import { REVERSAL_TEMPLATES } from './reversalModes.js';
import { comboHints, COMBO_GUARD_NOTES } from '../decks/comboThemes.js';
import { computeTimingLines, TIMING_METHOD_LABEL } from './timingMethods.js';
import { courtSignDetect } from '../decks/courtSystems.js';
import { seedDisplayText } from '../../utils/trueRandom.js';

// 含义列（G5 双轨 + G2 逆位模式）:按 meaningSystem/reversalMode 走 cardMeaning 单一真值。
function meaningOf(card, isReversed, system, reversalMode){
	return cardMeaning(card, isReversed, system, reversalMode);
}

// 设置行补非缺省口径(与页面「读法体系」节同源标签;缺省档不写,零回归)。
const MEANING_LABEL = { manual: '逐牌义', waite: 'Waite 1911', degrees: '数字度' };
const REVERSAL_GEN_LABEL = { fingers3: '三指定牌', all: '全逆' };
function nonDefaultCalibre(eff, deck, caps){
	const out = [];
	const isTarot = (caps.readingMethod || 'tarot') === 'tarot';
	if(!isTarot){ return out; }
	const mDefault = (deck && deck.meaningDefault) || 'manual';
	if(eff.meaningSystem && eff.meaningSystem !== mDefault && MEANING_LABEL[eff.meaningSystem]){ out.push(`牌义 ${MEANING_LABEL[eff.meaningSystem]}`); }
	if(eff.reversals){
		if(eff.reversalMode && eff.reversalMode !== 'stored'){ out.push(`逆位读法 ${(REVERSAL_TEMPLATES[eff.reversalMode] && REVERSAL_TEMPLATES[eff.reversalMode].label) || eff.reversalMode}`); }
		if(eff.reversalGen && eff.reversalGen !== 'shuffle'){ out.push(`逆位产生 ${REVERSAL_GEN_LABEL[eff.reversalGen] || eff.reversalGen}`); }
		if(eff.crossingUpright === false){ out.push('交叉牌不横置'); }
	}
	// 宫廷两体系在页面「显示进阶对应」关着时不出控件:快照同样不写(页面看不见的设置不进 AI 内容)
	if(eff.showCorrespondences){
		if(eff.courtElementSystem === 'alt'){ out.push('宫廷元素 位阶制'); }
		if(eff.courtZodiacSystem === 'simple'){ out.push('宫廷星座 单座制'); }
	}
	return out;
}

// reading 来自 engine/reading.buildReading。question 可单独传(优先于 reading.question)。
// opts.clarifier=true → [定局] 段附澄清牌(页面点「抽一张澄清牌」后才显示,快照同步;默认不写)。
export function buildReadingText(reading, question, opts){
	if(!reading || !Array.isArray(reading.draws) || !reading.draws.length){
		return '【塔罗】尚未抽牌，请先在塔罗页抽牌后再导出。';
	}
	const deck = getDeck(reading.deckId);
	const eff = reading.settings || {};
	const q = question !== undefined && question !== null ? question : reading.question;
	// 段头独占一行([段]),供 AI 导出/挂载「纳入内容」按段裁剪(与 aiExport tarot preset 逐一对齐);
	// 各段为条件产出(无内容即不出该段头,⊆ 语义天然豁免)。段头仅进 AI 快照文本,不影响右栏牌面渲染。
	const lines = [];
	lines.push('[牌阵综览]');
	lines.push(`【${reading.deckTitle || (deck && deck.title) || '塔罗'}】${reading.spreadTitle || ''}(${reading.manual ? '实体牌：按报出的牌面成阵' : `种子:${seedDisplayText(reading.seed)}`})`);
	// 设置行与 [定局] 按 deck.caps 门控(与页面同源):无变体能力的牌组(雷诺曼/基帕/西比拉/扑克)不写「变体 A」,
	// 雷诺曼读法不出「定局」页,快照亦不写 Yes/No(此前 AI 拿到页面不承认的定局结论)。
	const caps = (deck && deck.caps) || {};
	const meta = [eff.reversals ? '逆位 ON' : '逆位 OFF'];
	if(eff.dignities){ meta.push('元素尊位 ON'); }
	// 「字母/路径变体」与页面同门控:牌组有变体能力且「显示进阶对应」开着才出控件,快照才写
	if(eff.variant && caps.variant !== false && eff.showCorrespondences){ meta.push(`变体 ${eff.variant}`); }
	nonDefaultCalibre(eff, deck, caps).forEach((x)=>meta.push(x));   // 非缺省读法口径
	lines.push(`设置:${meta.join(' · ')}`);
	if(q){ lines.push(`所问：${q}`); }
	((opts && opts.timeLines) || []).forEach((l) => lines.push(l));   // 起牌时刻(与各卜类快照同一写法)
	if(reading.significator && reading.significator.card){
		lines.push(`指示牌:${displayName(reading.significator.card, deck)}`);
	}
	// TP1 单张逆位占卜:计数诊断入综览(与右栏总览同源)。
	if(reading.firstReversal){
		if(reading.firstReversal.error){ lines.push(`单张逆位占卜：${reading.firstReversal.error}`); }
		else{
			lines.push(`单张逆位占卜：翻至第${reading.firstReversal.count}张现逆位(${reading.firstReversal.level})——${reading.firstReversal.note}`);
			// 自问句(右栏「可就此牌自问」渲染有快照无)。
			if(Array.isArray(reading.firstReversal.questions) && reading.firstReversal.questions.length){
				lines.push(`　可就此牌自问：${reading.firstReversal.questions.join('；')}`);
			}
		}
	}
	// TP2 牌底牌(基调,开关开启时)。
	if(reading.bottomCard && reading.bottomCard.card){
		lines.push(`牌底牌(基调)：${displayName(reading.bottomCard.card, deck)}(${orientationLabel(reading.bottomCard.isReversed)})——牌堆最深处亦最显明，为整局定调`);
	}
	// TP4 切牌(问卜者心态,开关开启时)。
	if(reading.cutCard && reading.cutCard.card){
		lines.push(`切牌(心态)：${displayName(reading.cutCard.card, deck)}(${orientationLabel(reading.cutCard.isReversed)})——问卜者对此问的底层心态`);
	}
	lines.push('[逐牌详解]');
	// 补「位义」列(牌阵位含义 position.meaning+宫位元素相合注 slotElement——解读骨架,
	// 「牌位」tab 渲染有快照曾无;缺省 —)。
	// 「占象」格与页面牌义表 / 卡片同一函数(进阶对应开着时带路径 / 质点 / 象限后缀,关着不带)
	lines.push('| 位置 | 位义 | 牌 | 正逆 | 占象 | 关键词 | 尊位 |');
	lines.push('| --- | --- | --- | --- | --- | --- | --- |');
	reading.draws.forEach((d) => {
		const card = d.card;
		if(!card){ return; }
		const dig = d.dignity ? `${d.dignity.strength}(${d.dignity.notes})` : '—';
		const orient = d.crossed ? '横置' : orientationLabel(d.isReversed);
		const posMeaning = [d.position && d.position.meaning ? d.position.meaning : '', d.position && d.position.slotElement ? `元素${d.position.slotElement}` : '']
			.filter(Boolean).join('·') || '—';
		lines.push(`| 位置${d.position.i}(${d.position.label}) | ${posMeaning} | ${displayName(card, deck)} | ${orient} | ${correspondenceCell(card, deck, eff, caps)} | ${meaningOf(card, d.isReversed, eff.meaningSystem, eff.reversalMode)} | ${dig} |`);
	});
	// TP4 大牌加盖(表后逐条,与右栏牌义页同源)。
	reading.draws.forEach((d) => {
		if(!d.overlay || !d.overlay.card){ return; }
		lines.push(`加盖：位置${d.position.i} ${d.card.name_cn} → 盖 ${displayName(d.overlay.card, deck)}(${orientationLabel(d.overlay.isReversed)})：${meaningOf(d.overlay.card, d.overlay.isReversed, eff.meaningSystem, eff.reversalMode)}`);
	});
	if(reading.summary){ lines.push('[综合断语]'); lines.push(synthesizeText(reading.summary)); }
	// 定局摘要(Yes/No + 精华牌;TP2 精华牌按 quintMode 口径,fool22 时另出三张分组加法)
	// 雷诺曼读法(lenormand/kipper)页面不出「定局」页 → 快照同样不出该段(与 TarotMain 定局 TabPane 同门控)。
	if(caps.readingMethod !== 'lenormand') try{
		const cards = getDeckCards(reading.deckId);
		const v = yesNo(reading.draws, eff.verdictMode || 'majority');
		const quint = quintessence(reading.draws, cards, undefined, eff.quintMode);
		lines.push('[定局]');
		// 定局口径写中文标签(页面同 YESNO_MODE_LABEL;此前直出英文键 weighted_center)
		const vm = eff.verdictMode || 'majority';
		lines.push(`Yes/No=${v.verdict}(${YESNO_MODE_LABEL[vm] || vm},score ${v.score})${quint ? ` · 精华牌 ${displayName(quint, deck)}${eff.quintMode === 'fool22' ? '(愚人廿二口径)' : ''}` : ''}`);
		// 牌间关系(相邻/镜像/桥接)与澄清牌:页面定局页有、快照曾缺。
		try{
			const pr = pairings(reading.draws);
			const pairName = (pp)=>`${displayName(pp.a, deck)}×${displayName(pp.b, deck)}`;
			if(pr.adjacent.length){ lines.push(`相邻串:${pr.adjacent.map(pairName).join('　')}`); }
			if(pr.mirror.length){ lines.push(`镜像对:${pr.mirror.map(pairName).join('　')}`); }
			if(pr.bridge){ lines.push(`桥接(首尾)：${pairName(pr.bridge)}`); }
			if(opts && opts.clarifier){
				const cl = clarifier(reading.draws, cards, reading.restIds);
				if(cl){ lines.push(`澄清牌:${displayName(cl, deck)} — ${meaningOf(cl, false, eff.meaningSystem, eff.reversalMode)}`); }
			}
		}catch(_e){ /* 牌间关系失败不阻断快照 */ }
		if(eff.quintMode === 'fool22'){
			const groups = theosophicalGroups(reading.draws, cards);
			if(groups && groups.total){
				lines.push(`数值加法：底层 ${displayName(groups.total, deck)} · 外显 ${groups.outer ? displayName(groups.outer, deck) : '—'} · 左/承受 ${groups.left ? displayName(groups.left, deck) : '—'} · 右/主动 ${groups.right ? displayName(groups.right, deck) : '—'}`);
			}
		}
		// 计数链与右栏定局 tab 同源(此前显示有而 AI 不见)。
		const chain = countingChain(reading.draws, 0, Math.min(reading.draws.length, 8));
		if(chain && chain.length > 1){ lines.push(`计数链:${chain.map((c)=>displayName(c, deck)).join(' → ')}`); }
		// TP4 组合征象(命中才出;转化/健康类附护栏)。
		const hints = comboHints(reading.draws);
		hints.forEach((h) => { lines.push(`征象:${h.theme}(${h.matched.join('、')})——${h.hint}`); });
		const guards = [...new Set(hints.filter((h) => h.guard).map((h) => COMBO_GUARD_NOTES[h.guard]))];
		guards.forEach((g) => lines.push(g));
		// TP4 计时(按当前计时法;与右栏定局 tab 同源)。
		const tl = computeTimingLines(reading, cards, eff.timingMethod, { unit: eff.timingUnit });
		if(tl.length){ lines.push(`计时(${TIMING_METHOD_LABEL[eff.timingMethod] || '花色单位'}):${tl.join(' ｜ ')}`); }
		// TP7 宫廷指认(阵含宫廷牌时;伴牌触发星座检测与右栏同源)。
		const courts = courtSignDetect(reading.draws);
		courts.forEach((c) => {
			const det = c.hits.length ? `伴牌检测：更似${c.hits.map((h) => `${h.signCn}座`).join('/')}之人` : (c.baseSignCn ? `单座制约${c.baseSignCn}座` : '');
			// 年龄/外貌取自 courtSignDetect 备好的结果(单源),不在此另行查表
			lines.push(`宫廷指认：${c.name}=${c.age}；${c.appearance}${det ? `;${det}` : ''}(先人物解，不通再事件解)`);
		});
	}catch(e){ /* 定局可选,失败不阻断 */ }
	// [对读] TP2 马赛两两解读(与右栏「对读」tab 同源 reading.pairs;塔罗读法牌组产出)。
	if(reading.pairs){
		const pr = reading.pairs;
		const prLines = [];
		(pr.majors || []).forEach((m) => { if(m.text && m.text !== '—'){ prLines.push(`${m.name}:${m.text}`); } });
		(pr.adjacent || []).forEach((x) => {
			const body = [x.relation, x.couple, x.gaze].filter(Boolean).join('；');
			if(body){ prLines.push(`${x.a}×${x.b}:${body}`); }
		});
		(pr.couples || []).forEach((x) => { prLines.push(`配偶对 ${x.a}×${x.b}：${x.text}`); });
		if(prLines.length){
			lines.push('[对读]');
			prLines.forEach((l) => lines.push(l));
		}
	}
	// 生命牌(若给生日)
	if(eff.birth && eff.birth.year && eff.birth.month && eff.birth.day){
		try{
			const cards = getDeckCards(reading.deckId);
			const bc = birthCards(Number(eff.birth.year), Number(eff.birth.month), Number(eff.birth.day));
			const pc = majorByNumber(cards, bc.personality <= 21 ? bc.personality : 0);
			const sc = majorByNumber(cards, bc.soul);
			lines.push('[生命牌]');
			lines.push(`人格 ${pc ? displayName(pc, deck) : bc.personality} · 灵魂 ${sc ? displayName(sc, deck) : bc.soul}`);
			if(eff.birth.refYear){
				const yn = yearCard(Number(eff.birth.month), Number(eff.birth.day), Number(eff.birth.refYear));
				const yc = majorByNumber(cards, yn <= 21 ? yn : 0);
				lines.push(`${eff.birth.refYear} 流年牌:${yc ? displayName(yc, deck) : yn}`);
			}
		}catch(e){ /* 生命牌可选 */ }
	}
	// [开钥] G7:opening_of_key 五操作摘要(与右栏「开钥」tab 同源 reading.ook)。
	if(reading.ook){
		lines.push('[开钥]');
		if(reading.ook.error){ lines.push(reading.ook.error); }
		else if(reading.ook.operations){
			reading.ook.operations.forEach((op) => {
				const chain = (op.chain || []).slice(0, 6).map((it) => displayName(it.card, deck)).join(' → ');
				lines.push(`操作${op.op} ${op.name}→落「${op.pileLabel}」(堆${op.pileSize}张)；计数链：${chain || '—'}`);
			});
			if(reading.ook.op5){ lines.push(`收束:${reading.ook.op5.summary}`); }
		}
	}
	if(reading.draws.length === 1){ lines.push('（单张牌阵：以上即为对所问之事的一句核心指引。）'); }
	// [组合读法] 雷诺曼一系专属段:与右栏「组合读法」renderLenormand 同源 reading.lenormand
	// (仅 lenormand 读法牌组由 buildReading 挂载该数据;塔罗/神谕牌组不产段)。内容为本盘组合对读,非全库。
	const len = reading.lenormand;
	if(len){
		const fmtNames = (arr) => (arr || []).filter(Boolean).join('·') || '—';
		const lenLines = [];
		if(len.kind === 'pair' && len.pair){
			lenLines.push(`◆ 成句(名词×修饰)：${len.pair}`);
		}else if(len.kind === 'box9' && len.box9){
			lenLines.push('◆ 9 宫盒');
			lenLines.push(`焦点：${len.box9.center ? len.box9.center.name_cn : '—'}`);
			lenLines.push(`环绕：${(len.box9.around || []).map((c) => c && c.name_cn).filter(Boolean).join('、') || '—'}`);
		}else if(len.kind === 'gt' && len.gt){
			const gt = len.gt;
			lenLines.push('◆ 指示牌定位');
			lenLines.push(`男（${gt.manName || '本人'}）：${gt.man ? `行${gt.man.row + 1} 列${gt.man.col + 1}` : '未在阵中'}　女（${gt.womanName || '本人'}）：${gt.woman ? `行${gt.woman.row + 1} 列${gt.woman.col + 1}` : '未在阵中'}`);
			if(gt.manLines){
				lenLines.push('◆ 男·贯穿线');
				lenLines.push(`过去：${fmtNames(gt.manLines.past)}`);
				lenLines.push(`未来：${fmtNames(gt.manLines.future)}`);
				lenLines.push(`显意(上)：${fmtNames(gt.manLines.above)}　潜意(下)：${fmtNames(gt.manLines.below)}`);
			}
			lenLines.push('◆ 跳马 / 四角');
			lenLines.push(`男·跳马：${fmtNames(gt.manKnight)}`);
			lenLines.push(`四角(结论)：${fmtNames(gt.corners)}`);
			const houseReads = (gt.houses || []).slice(0, 12).filter((h) => h && h.read);
			if(houseReads.length){
				lenLines.push('◆ 宫位叠读(前12)');
				houseReads.forEach((h) => lenLines.push(`${h.pos}. ${h.read}`));
			}
		}
		if(lenLines.length){
			lines.push('[组合读法]');
			lenLines.forEach((l) => lines.push(l));
		}
	}
	return lines.join('\n');
}

export default buildReadingText;
