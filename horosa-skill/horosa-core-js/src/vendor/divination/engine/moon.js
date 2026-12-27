// divination/engine/moon.js
// 月亮专项（卜卦核心，构建清单 §2.2 + Dorotheus Ch5）。
import { norm360, angularDist, chartIdOfKey } from './utils.js';
import { inViaCombusta } from './radicality.js';
import { applyingAspects } from './aspectsEngine.js';

const PTOLEMAIC_ANG = [0, 60, 90, 120, 180];
const CLASSICAL7 = ['sun', 'mercury', 'venus', 'mars', 'jupiter', 'saturn'];
// 中世纪「月不空」豁免座：金牛/巨蟹/射手/双鱼。
const VOC_EXEMPT = ['taurus', 'cancer', 'sagittarius', 'pisces'];

// 燃烧之路变体人话边界(与 radicality.viaCombustaRange 同四档;卜卦流派表 horarySchools 同文案)。
export function viaCombustaLabel(variant){
	if(variant === 'scorpioFull') return '天秤15°–天蝎30°';
	if(variant === 'bothFull') return '天秤0°–天蝎30°';
	if(variant === 'narrow') return '天秤28°–天蝎7°';
	return '天秤15°–天蝎15°';
}

// 燃烧之路：默认天秤 15° – 天蝎 15° ≈ 黄经 195°–225°;传 variant 则按 viaCombustaRange 四档边界
export function isViaCombusta(moonLon, variant){
	return inViaCombusta(moonLon, variant);
}

// opts（卜卦流派可选；不传 = 择日/既有调用，行为字节不变）：
//   vocMode ——
//     'classic'(默认=「无入相/正合主相位即空」1647 法,别名 'backend'。
//               2026-07 勘误:旧注「按星座界」系误录;后端 isVOC 亦已同步支持六口径(chartdynamics),
//               显示链吃全局 vocMode、判读链吃本 opts——两链语义一致。
//               不直读后端 isVOC 旗(那是本次请求的全局那一档),否则流派绑定值会被全局值顶掉)
//     'kenodromia'(希腊化,Antiochus:月亮前方 30° 内无任一主相位可完成即空;跨座不论,按两星实际速度前推)
//     'exempt4'(中世纪:按 1647 判空后,月落金牛 / 巨蟹 / 射手 / 双鱼不作空)
//     'by_orb'(容许度法:相位表内入相且距精确点 ≤12°30′ 才不空)
//     'by_sign_perfect'(现代:前推到某主相位精确点的弧 ≤ 本座余度才不空,不受容许度限制)
//     'by_sign_orb'(16c 变体:出座前逼近到容许度内即不空,不需完成 —— 前推到「精确点 − 该对容许度」的弧 ≤ 本座余度)
//   vocIncludeOuter —— true 时目标星含三王星(默认 false;六口径同一目标星集)
// 目标星:七政(1647 时代没有三王星;交点 / 朔望 / 阿拉伯点 / 四轴不算解空者 —— 月空说的是行星间的入相)。
// 取值次序:① 后端随盘下发的六口径结果 planets.moon.vocModes({口径: [只计七政, 加计三王星]},chartdynamics.vocAllModes;
//   相位成立 = 任一方自有轨够到、随本盘容许度判据与星体轨)—— 有就直接取,前后端同一份计算;
// ② 没有(旧快照 / 测试桩)才前端自算:1647 / 容许度法 / 四座豁免读月亮那一栏相位表(normalAsp 只收月轨够到的入相,
//   对方轨才够到的大偏离入相表里没有 —— 这是近似,也是此前前后端在约 0.6% 时刻上分叉的原因),其余三口径按黄经几何前推;
// ③ 相位表也缺时回落后端旗,绝不因取不到表凭空判空。
// 记忆化:择日扫描/压测会对成百上千个时刻各建一份 facts 并反复问月空 —— 旧实现读一面布尔旗是 O(1),
// 自算要遍历相位表。以「该盘月亮的相位表条目对象」为键缓存(值只由它决定;换盘即换对象),
// 不缓存无表回落旗的那条路径(测试会就地改 isVOC 再问一次)。
const OUTER3 = ['uranus', 'neptune', 'pluto'];
const CLASSIC_VOC_MEMO = new WeakMap();
const CLASSIC_VOC_MEMO_OUTER = new WeakMap();
export function classicVocOf(facts, includeOuter){
	const m = facts && facts.planets ? facts.planets.moon : null;
	const na = facts && facts.result && facts.result.aspects && facts.result.aspects.normalAsp;
	if(!m) return false;
	const entry = na ? na[chartIdOfKey('moon')] : null;
	if(!entry) return !!m.isVOC;
	const memo = includeOuter ? CLASSIC_VOC_MEMO_OUTER : CLASSIC_VOC_MEMO;
	if(typeof entry === 'object' && memo.has(entry)){
		return memo.get(entry);
	}
	const targets = includeOuter ? CLASSICAL7.concat(OUTER3) : CLASSICAL7;
	const voc = !applyingAspects(facts, 'moon').some((a) => targets.indexOf(a.other) >= 0 && PTOLEMAIC_ANG.indexOf(a.angle) >= 0);
	if(typeof entry === 'object'){ memo.set(entry, voc); }
	return voc;
}

// 几何前推三口径用的各星自有轨(与后端 flatlib props.object.orb 同表 —— 后端相位表的「星体轨」;
// 注意不同于 data/aspects.PLANET_ORB 的光半径表:金星这里 8°、那里 7°)
const VOC_OWN_ORB = { sun: 15, moon: 12, mercury: 7, venus: 8, mars: 8, jupiter: 9, saturn: 9, uranus: 5, neptune: 5, pluto: 5 };
// 月亮沿黄道前进、到达各目标星任一托勒密主相位精确点所需的正向弧(目标星视为静止;月亮远快于诸星):[{ arc, orb }]
// 月亮追上各主相位精确点时自己所走的弧(与后端 chartdynamics._vocAheadArcsWithOrb 同式):
// 黄经差 × 月速 ÷(月速 − 目标星速),容许度同比折算;取不到速度(测试桩)退回静止近似
function aheadArcs(facts, targets){
	const m = facts.planets.moon;
	const vm = Number(m.speed);
	const out = [];
	targets.forEach((k) => {
		const p = facts.planets[k];
		if(!p || p.lon === null || p.lon === undefined) return;
		const vt = Number(p.speed);
		const rel = vm - (Number.isFinite(vt) ? vt : 0);
		const scale = (Number.isFinite(vm) && vm > 0) ? (rel > 1e-6 ? vm / rel : null) : 1;
		if(scale === null) return;
		const L = Math.max(VOC_OWN_ORB.moon, VOC_OWN_ORB[k] !== undefined ? VOC_OWN_ORB[k] : 6);
		PTOLEMAIC_ANG.forEach((a) => {
			[norm360(p.lon - a), norm360(p.lon + a)].forEach((pt) => {
				const x = norm360(pt - m.lon);
				if(x > 1e-9) out.push({ arc: x * scale, orb: L * scale });
			});
		});
	});
	return out;
}

// 月空判定单源(六口径 + 四座豁免):moonReport / 择日考量 / 规则包 / 硬旗 / 话题深化 全部走它,
// 任何一处再直读 m.isVOC 都会重演 T-53(一条链吃流派、另一条吃全局)。
export function resolveMoonVoc(facts, opts){
	opts = opts || {};
	const m = facts && facts.planets ? facts.planets.moon : null;
	if(!m) return { voc: false, note: null, classic: false };
	const vocMode = (opts.vocMode === 'backend' || opts.vocMode === 'lilly') ? 'classic' : (opts.vocMode || 'classic');
	// ① 后端随盘的六口径结果(前后端同一份计算;流派绑定的口径与全局不同也照取自己那一档;认不得的口径按 1647,与后端同)
	const vm = m.vocModes;
	if(vm && Array.isArray(vm.classic)){
		const i = opts.vocIncludeOuter ? 1 : 0;
		const known = Array.isArray(vm[vocMode]);
		const voc = !!(known ? vm[vocMode] : vm.classic)[i];
		const classic = !!vm.classic[i];
		const note = (!known || vocMode === 'classic') ? null : (vocMode === 'exempt4' ? (classic && !voc ? 'exempt4' : null) : vocMode);
		return { voc, note, classic };
	}
	const targets = opts.vocIncludeOuter ? CLASSICAL7.concat(OUTER3) : CLASSICAL7;
	const moonApps = applyingAspects(facts, 'moon').filter((a) => targets.indexOf(a.other) >= 0 && PTOLEMAIC_ANG.indexOf(a.angle) >= 0);
	const classic = classicVocOf(facts, !!opts.vocIncludeOuter);
	const remain = 30 - (m.signlon !== undefined && m.signlon !== null ? m.signlon : (m.lon % 30));
	// 此刻正合 = 正在完成(精确点刚在身后,前推看不到;同后端):几何前推三档另认
	const exactNow = moonApps.some((a) => a.exact);
	let voc = classic;
	let note = null;
	if(vocMode === 'kenodromia'){
		// 希腊化(Antiochus):月亮前方 30° 内有任一主相位可完成 → 不空(跨座不论,不看容许度)
		voc = !exactNow && !aheadArcs(facts, targets).some((x) => x.arc <= 30 + 1e-9); note = 'kenodromia';
	}else if(vocMode === 'by_orb'){
		// 容许度法（12°30′）：距下一主相位精确点 ≤12.5° 即不空。星盘相位表缺省按星体轨收录(任一覆盖:月轨 12°、
		// 对方轨 7°–15°),表内入相的偏离多在 12.5° 以内,故「在表内且 orb≤12.5」为忠实近似（跨座相位同样计入）。
		voc = !moonApps.some((a) => typeof a.orb === 'number' && a.orb <= 12.5);
		note = 'by_orb';
	}else if(vocMode === 'by_sign_perfect'){
		// 现代口径：须在本座内「完成」——按黄经前推,到某主相位精确点的弧 ≤ 本座余度即不空(不受容许度限制)
		voc = !exactNow && !aheadArcs(facts, targets).some((x) => x.arc <= remain + 1e-9);
		note = 'by_sign_perfect';
	}else if(vocMode === 'by_sign_orb'){
		// 16c 变体：出座前「逼近到容许度内」即不空(不需完成)—— 到「精确点 − 该对容许度」的弧 ≤ 本座余度(已在容许度内的入相也算)
		voc = classic && !aheadArcs(facts, targets).some((x) => x.arc - x.orb <= remain + 1e-9);   // 容许度内的入相 / 正合本就已逼近(同后端)
		note = 'by_sign_orb';
	}else if(vocMode === 'exempt4' && voc && VOC_EXEMPT.indexOf(m.sign) >= 0){
		voc = false; note = 'exempt4';
	}
	return { voc, note, classic };
}

// 空相的缘由照本档口径写:六档问的不是同一件事,只有「本座内须完成」这一档才说「离开本座前不再成准确相位」
const VOC_WHY = {
	classic: '容许度内没有入相的主相位',
	exempt4: '容许度内没有入相的主相位',
	by_orb: '12°30′ 内没有入相的主相位',
	by_sign_perfect: '离开本座前不再成准确相位',
	by_sign_orb: '离开本座前不再进入任何主相位的容许度',
	kenodromia: '前方 30° 内没有主相位可完成',
};

export function moonReport(facts, opts){
	opts = opts || {};
	const m = facts.planets.moon;
	if(!m) return { findings: [], voc: false };
	const f = [];
	const mp = facts.meta.moonPhase || {};
	const vocMode = (opts.vocMode === 'backend' || opts.vocMode === 'lilly') ? 'classic' : (opts.vocMode || 'classic');

	// —— 月空判定（流派可选，单源 resolveMoonVoc）——
	const vocRes = resolveMoonVoc(facts, opts);
	const voc = vocRes.voc;
	const vocNote = vocRes.note;

	if(voc){
		f.push({ key: 'voc', polarity: 'negative', weight: 3, text_zh: `月亮空相（VOC）：${VOC_WHY[vocMode] || VOC_WHY.classic}，事多无果 / 问题可能不真` });
		// 四座减凶注记(vocMitigateSigns):非 exempt4 口径下月落豁免四座 → 出中性注记
		// (判空布尔不变,只提示传统认为凶性减轻)。exempt4 口径已直接豁免,不重复出注。
		if(opts.vocMitigateSigns && vocMode !== 'exempt4' && VOC_EXEMPT.indexOf(m.sign) >= 0){
			f.push({ key: 'voc_mitigated_sign', polarity: 'neutral', weight: 1, text_zh: '月虽空相，但落金牛/巨蟹/射手/双鱼（传统豁免座）→ 凶性减轻，可酌情从宽（注记，不改判定）' });
		}
	}else if(vocNote === 'exempt4'){
		f.push({ key: 'voc_exempt', polarity: 'neutral', weight: 1, text_zh: '月本为空相，但落金牛/巨蟹/射手/双鱼（中世纪豁免座）→ 仍主能成，不作空亡论' });
	}else if(vocNote === 'kenodromia' && vocRes.classic){
		f.push({ key: 'voc_active', polarity: 'neutral', weight: 1, text_zh: '按现行（1647「无入相即空」）口径为空相，但未来仍有对七曜的准确入相（希腊化口径不作空亡）' });
	}
	const inVc = isViaCombusta(m.lon, opts.viaCombustaVariant);
	if(inVc){
		// 注记边界随变体(此前恒写「天秤15°–天蝎15°」,窄口径/全宫变体下与判定不符)。
		f.push({ key: 'via_combusta', polarity: 'negative', weight: 2, text_zh: `月亮在燃烧之路（${viaCombustaLabel(opts.viaCombustaVariant)}）：最糟阻碍之一；尤忌婚姻/女性事务/买卖/出国（保密类除外）` });
	}
	if(mp.nearNew){
		f.push({ key: 'near_new', polarity: 'negative', weight: 1, text_zh: '临近新月（日月相距 <12°）：重要用事/手术宜避开前后数日' });
	}
	if(mp.nearFull){
		f.push({ key: 'near_full', polarity: 'negative', weight: 1, text_zh: '临近满月：手术/重要用事宜避开前后数日' });
	}
	if(mp.phase === 'waxing'){
		f.push({ key: 'waxing', polarity: 'neutral', weight: 1, text_zh: '月盈（增光）：宜建造/求取/创业；行度上偏慢（找回类难抓）' });
	}else if(mp.phase === 'waning'){
		f.push({ key: 'waning', polarity: 'neutral', weight: 1, text_zh: '月亏（减光）：宜遗嘱/手术/释放/戒断；行度上偏快（找回类易抓）' });
	}

	// 在交点 12° 内
	const nn = facts.planets.north_node;
	const sn = facts.planets.south_node;
	const nodeLon = nn ? nn.lon : (sn ? norm360(sn.lon + 180) : null);
	if(nodeLon !== null && angularDist(m.lon, nodeLon) <= 12){
		f.push({ key: 'on_nodes', polarity: 'negative', weight: 1, text_zh: '月亮在交点 12° 内，受限' });
	}

	// 落陷（天蝎）
	if(m.sign === 'scorpio'){
		f.push({ key: 'moon_fall', polarity: 'negative', weight: 2, text_zh: '月亮落陷于天蝎，带秘密/占有（婚姻盘尤忌）' });
	}
	// 末度数
	if(m.signlon !== undefined && m.signlon >= 28){
		f.push({ key: 'late_degree', polarity: 'negative', weight: 1, text_zh: '月亮在星座后段（≥28°），变动气质已现' });
	}

	const score = f.reduce((s, x) => s + (x.polarity === 'positive' ? x.weight : (x.polarity === 'negative' ? -x.weight : 0)), 0);
	// viaCombusta 布尔与上方注记同一边界(随燃烧之路变体),不再恒按传统 195°–225°
	return { findings: f, voc: voc, viaCombusta: inVc, phase: mp.phase, score };
}

export default moonReport;
