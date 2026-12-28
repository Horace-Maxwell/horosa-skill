// divination/engine/perfection.js
// 完成与破坏（判断「能否成事」核心）。Sahl §1.4 三完成法为主骨架 + Sibly 4 完成 / 7 破坏
// + 完成度三分（Sahl §1.8 / 补充 B.1）+ 难易/主动方（B.2）。
import { PLANETS } from '../data/planets.js';
import { aspectBetween, applyingAspects, separatingAspects, antiscionBetween } from './aspectsEngine.js';
import { receives, mutualReceptionBetween } from './reception.js';
import { signedDelta } from './utils.js';

const SPEED_ORDER = ['moon', 'mercury', 'venus', 'sun', 'mars', 'jupiter', 'saturn', 'uranus', 'neptune', 'pluto'];
function speedIdx(k){ const i = SPEED_ORDER.indexOf(k); return i < 0 ? 99 : i; }
function lighter(a, b){ return speedIdx(a) < speedIdx(b); }   // a 比 b 轻/快
function cn(k){ return (PLANETS[k] || {}).cn || k; }
const EASY = [0, 60, 120];

const PTOL = [0, 60, 90, 120, 180];

function hasReception(facts, a, b){
	return receives(facts, a, b) || receives(facts, b, a) || mutualReceptionBetween(facts, a, b);
}

// 接纳质量分层(1647 口径:庙/旺=主尊贵接纳才可靠化解硬相位;界/面=次尊贵仅减损)。
// receives 返回的 rulerShip/token 与 mutualPairsOf 的 level 双源归一。
const STRONG_TOKENS = ['ruler', 'exalt', 'domicile'];
// ⚠ 键名对拍(H0 教训的复读):receives() 项的真键名=supplierRulership(reception.js 归一层),
// 且自带 strong 布尔(hasStrongReception 已算好)——绝不猜 rulerShip/dignity 等不存在的键。
function shipIsStrong(r){
	if(!r){ return false; }
	if(r.strong !== undefined){ return !!r.strong; }
	const ships = r.supplierRulership || [];
	return ships.some((s) => STRONG_TOKENS.indexOf(`${s}`.toLowerCase()) >= 0);
}
function receptionQuality(facts, a, b){
	const rAB = receives(facts, a, b);
	const rBA = receives(facts, b, a);
	const mu = mutualReceptionBetween(facts, a, b);
	const any = !!(rAB || rBA || mu);
	const strong = !!((mu && mu.some((x) => x.strong)) || shipIsStrong(rAB) || shipIsStrong(rBA));
	// 双次尊贵(1647:两项以上次尊贵≈一项主尊贵):单向接纳 token≥2 或互容双向皆 weak
	const doubleMinor = !!((rAB && ((rAB.supplierRulership || []).length >= 2)) || (rBA && ((rBA.supplierRulership || []).length >= 2))
		|| (mu && mu.length && mu.every((x) => x.level === 'weak') && mu.length >= 1 && ((mu[0].dignity || []).length >= 4)));
	return { any, strong, doubleMinor, mutual: mu, oneWayAB: rAB, oneWayBA: rBA };
}
// 硬相位可否被接纳化解——receptionForHardAspects 三档('any'=现状零回归/'strong'/'strong_or_double_minor')
function receptionMitigatesHard(q, opts){
	const mode = (opts && opts.receptionForHardAspects) || 'any';
	if(mode === 'strong'){ return q.strong; }
	if(mode === 'strong_or_double_minor'){ return q.strong || q.doubleMinor; }
	return q.any;
}

// 完成法第三星候选集:传统口径下交点/福点/四轴/点位**永不**传光收光(bug 恒清非门控);
// 三王星按 perfectionCandidates 档('withOuter'=现状零回归/'classical7'——古典五档绑七政)。
const CLASSICAL7 = ['moon', 'mercury', 'venus', 'sun', 'mars', 'jupiter', 'saturn'];
const OUTERS = ['uranus', 'neptune', 'pluto'];
function perfectionCands(facts, sigA, sigB, opts){
	const withOuter = !opts || opts.perfectionCandidates !== 'classical7';
	const pool = withOuter ? CLASSICAL7.concat(OUTERS) : CLASSICAL7;
	return pool.filter((k) => k !== sigA && k !== sigB && facts.planets[k]);
}

// 阻碍 / 挫败 / 切断识别（两征象星入相位成相前，光线被第三星截断或事项另有所属）。
// 时序判据两口径（opts.interferenceTiming）：
//   'degree'(默认,零回归)＝以「入相位所差度数」近似「谁先成相」；
//   'speed'＝按带符号速度折算到达时间 t=Δ/|相对速度| 比较（04§4.3 文档口径）。
// 术语调和公式（04§4.4）：阻止/挫败命名第三星抢先的「行为」；切断 abscission 命名
// 「较快第三星抢先与 mover 完成相位、把 mover 的光线截走」这一结果情形。
function arriveMetric(facts, x, fromKey, toKey, mode){
	if(typeof x.orb !== 'number') return null;
	if(mode !== 'speed') return x.orb;
	const pa = facts.planets[fromKey]; const pb = facts.planets[toKey];
	const rel = Math.abs(((pa && pa.speed) || 0) - ((pb && pb.speed) || 0));
	return rel > 1e-6 ? x.orb / rel : x.orb * 1e6;
}
function detectInterference(facts, sigA, sigB, mover, target, dAB, opts){
	if(typeof dAB !== 'number') return null;
	const mode = (opts && opts.interferenceTiming) || 'degree';
	const dABm = mode === 'speed' ? arriveMetric(facts, { orb: dAB }, mover, target, mode) : dAB;
	const cands = perfectionCands(facts, sigA, sigB, opts);   // 交点/福点/点位永不作阻断第三星
	// 阻碍 prohibition：第三星 T 抢先入相 target（比 mover 更快成相）→ 第三方/意外插入截断。
	for(let i = 0; i < cands.length; i++){
		const T = cands[i];
		const app = applyingAspects(facts, T).find((x) => x.other === target && PTOL.indexOf(x.angle) >= 0);
		if(app && typeof app.orb === 'number' && arriveMetric(facts, app, T, target, mode) < dABm - 0.01){
			return { kind: 'prohibition', planet: T, text: `阻碍（prohibition）：${cn(T)} 抢先与 ${cn(target)} 成相（还差 ${app.orb.toFixed(1)}°，早于两征象星的 ${dAB.toFixed(1)}°）→ 光线被第三方截断，事遭插入 / 阻挠。` };
		}
	}
	// 切断 abscission（opts.detectAbscission 才启用——默认关，保持既有默认输出零回归）：
	// 较快第三星 T 抢先与 mover 完成相位 → mover 的光线在到达 target 前被截走。
	if(opts && opts.detectAbscission){
		for(let i = 0; i < cands.length; i++){
			const T = cands[i];
			const app = applyingAspects(facts, T).find((x) => x.other === mover && PTOL.indexOf(x.angle) >= 0);
			if(app && typeof app.orb === 'number' && arriveMetric(facts, app, T, mover, mode) < dABm - 0.01){
				return { kind: 'abscission', planet: T, text: `光线切断（abscission）：${cn(T)} 抢先与 ${cn(mover)} 完成相位（还差 ${app.orb.toFixed(1)}°，早于两征象星的 ${dAB.toFixed(1)}°）→ ${cn(mover)} 的光线在抵达 ${cn(target)} 前被截断。` };
			}
		}
	}
	// 挫败 frustration：target 先与另一（非 mover）星成相 → 事项另有所属，被抢先。
	// 「另一星」与阻碍 / 切断用同一份候选:阿拉伯点、交点、四轴、小行星没有光,目标星走到它们上头不算另有所属
	const targetApps = applyingAspects(facts, target)
		.filter((x) => cands.indexOf(x.other) >= 0 && PTOL.indexOf(x.angle) >= 0)
		.sort((a, b) => (arriveMetric(facts, a, target, a.other, mode) - arriveMetric(facts, b, target, b.other, mode)));
	if(targetApps.length && typeof targetApps[0].orb === 'number' && arriveMetric(facts, targetApps[0], target, targetApps[0].other, mode) < dABm - 0.01){
		const T = targetApps[0].other;
		return { kind: 'frustration', planet: T, text: `挫败（frustration）：${cn(target)} 先与 ${cn(T)} 成相（还差 ${targetApps[0].orb.toFixed(1)}°，早于与 ${cn(mover)} 的 ${dAB.toFixed(1)}°）→ 事项另有所属，被抢先一步。` };
	}
	return null;
}

// ── 无-orb 序列完成（orbMode='sequence' 门控;04§4.0 序列口径）：不问当下是否入容许度,
// 只问「按当前速度线性外推,两星能否在双方各自离开本座之前把某个托勒密相位走到精确」。
// 逆行以带符号速度自然参与（背向 → 无正解 → 正确地不完成）。返回最早可成的 {angle, tDays, orbNow}。
export function sequenceFuturePerfect(facts, a, b){
	const pa = facts.planets[a]; const pb = facts.planets[b];
	if(!pa || !pb || pa.lon === undefined || pb.lon === undefined) return null;
	const va = pa.speed || 0; const vb = pb.speed || 0;
	const rel = va - vb;
	if(Math.abs(rel) < 1e-6) return null;
	const d0 = signedDelta(pb.lon, pa.lon);   // a−b ∈ (−180,180]
	const remainIn = (p, v, t) => {
		if(p.signlon === undefined) return true;
		const end = p.signlon + v * t;
		return end >= 0 && end < 30;
	};
	let best = null;
	[0, 60, 90, 120, 180].forEach((A) => {
		const targets = (A === 0 || A === 180) ? [A === 0 ? 0 : 180, A === 0 ? 0 : -180] : [A, -A];
		targets.forEach((T) => {
			for(let k = -1; k <= 1; k++){
				const t = (T - d0 + 360 * k) / rel;
				if(t > 1e-6 && remainIn(pa, va, t) && remainIn(pb, vb, t)){
					if(!best || t < best.tDays){ best = { angle: A, tDays: t, orbNow: Math.min(Math.abs(T - d0), 360 - Math.abs(T - d0)) }; }
				}
			}
		});
	});
	return best;
}

// 完成度三分（3 大征象：上升星/月亮/事件守护星，免受 凶/逆/燃/陷 的数量）
// opts.exemptCombust(可选):燃烧豁免的征象星键(合日即所求时不因燃烧判不安全);缺省=现状。
// 三分是按「职位」分的:命主、月亮、事项主各占一份。同一颗星身兼两职(命主 = 事项主;或问者改由月亮代表)时,
// 这颗星的状态就是两职的状态 —— 安全则两份都成、不安全则两份都失;只按不同的星数会让这类盘永远到不了「全成」、
// 一颗安全一颗不安全时又分不出哪颗是主,整体偏向判不成。证词只出一条(按档位),不会因此重复计分。
// safe / unsafe 列的是不同的星(各一次);count / total 数的是职位。身兼两职时另带 sharedStar。
export const THIRDS_SHARED_NOTE = '同一颗星身兼两职，按职位各计一份：它安全，两份都算安全；不安全，两份都不算';
export function completionThirds(facts, sigKeys, opts){
	const safe = [];
	const unsafe = [];
	const exempt = (opts && Array.isArray(opts.exemptCombust)) ? opts.exemptCombust : [];
	const given = sigKeys.filter(Boolean);
	const keys = given.filter((k, i) => given.indexOf(k) === i);
	const okOf = {};
	keys.forEach((k) => {
		const p = facts.planets[k];
		if(!p) return;
		const ok = !p.retro && (p.combustion !== 'combust' || exempt.indexOf(k) >= 0) && p.dignityScore > -4;
		okOf[k] = ok;
		(ok ? safe : unsafe).push(k);
	});
	const roles = given.filter((k) => Object.prototype.hasOwnProperty.call(okOf, k));
	const n = roles.filter((k) => okOf[k]).length;
	const total = roles.length;
	let fraction = 'none';
	if(total > 0){
		if(n === total && total >= 3) fraction = 'all';
		else if(n >= 2) fraction = '2/3';
		else if(n === 1) fraction = '1/3';
	}
	const out = { safe, unsafe, count: n, total, fraction };
	if(keys.length < given.length){ out.sharedStar = true; out.stars = safe.length + unsafe.length; }
	return out;
}

// 主分析：sigA=问卜者征象星, sigB=事项征象星
export function analyzePerfection(facts, sigA, sigB, opts){
	opts = opts || {};
	const detail = [];
	const result = { perfects: false, method: null, translator: null, collector: null, ease: null, byWhom: null, destroyed: false, destruction: null, detail, aspect: null };
	if(!sigA || !sigB || !facts.planets[sigA] || !facts.planets[sigB]){
		detail.push('征象星不全，无法判断完成法。');
		return result;
	}
	// 同主一星(命主 = 事项主,同一颗星):完成法问的是「两颗征象星」怎样接通。一颗星不能与自己成相,
	// 也谈不上谁替它传光、它和自己汇集到第三星、它与自己互容 —— 不以两星成相论,直接返回:
	// 不判成、不判破,也没有入相腿可折应期(旧码会把同一颗星的入相当成「汇集」双腿,判成并按假腿出应期)。
	if(sigA === sigB){
		result.sameSignificator = true;
		detail.push(`同主一星：不以两星成相论 —— 命主与事项主同为 ${cn(sigA)}，一颗星不能与自己成相、传光或汇集，完成法不适用；看这颗星本身的状态与月亮。`);
		return result;
	}
	const pA = facts.planets[sigA];
	const pB = facts.planets[sigB];

	// —— 完成法 ——
	// 1) 入相位 Application（先查阻碍/挫败：光线在成相前被截 → 阻断完成）
	// 非托勒密角(45°/135° 等)不构成完成法——后端相位表含半刑族,旧码未滤,
	// 45° 入相曾被判「直接完成(hard)」。
	let asp = aspectBetween(facts, sigA, sigB);
	if(asp && PTOL.indexOf(asp.angle) < 0){ asp = null; }
	result.aspect = asp;
	if(asp && asp.applying){
		const mover = (asp.from === sigA) ? sigA : sigB;
		const target = (asp.from === sigA) ? sigB : sigA;
		// 现代心理档（lenient）淡化机械截断，仅取主完成法；其余档按古典识别阻碍/挫败(/切断,门控)。
		const inter = (opts.perfectionStrict === 'lenient') ? null : detectInterference(facts, sigA, sigB, mover, target, asp.orb, opts);
		if(inter){
			result.destroyed = true; result.destruction = inter.kind; result.interferer = inter.planet;
			detail.push(inter.text);
		}
	}
	if(asp && asp.applying && !result.destroyed){
		const mover = (asp.from === sigA) ? sigA : sigB;
		// 接纳分层:receptionForHardAspects 档决定「哪一级接纳能化解硬相位」
		// ('any'=任意接纳即化解=现状零回归;'strong'=仅庙旺;'strong_or_double_minor' 含双次尊贵)。
		const recQ = receptionQuality(facts, sigA, sigB);
		const rec = recQ.any ? recQ : null;
		const recMitigates = receptionMitigatesHard(recQ, opts);
		// 撤回 refranation 独立破坏态（opts.refranationAsDestruction 门控;默认仍为风险注记=零回归）。
		// 变体：refranationIncludeSignChange —— mover 在精确前先出本座（顺行且剩余弧 < 所差度数）亦作撤回。
		let refranationHit = null;
		const pm = facts.planets[mover];
		if(opts.refranationAsDestruction && pm){
			if(pm.retro){ refranationHit = `撤回（refranation）：入相方 ${cn(mover)} 逆行、精确前自我反向 → 相位永不完成。`; }
			else if(opts.refranationIncludeSignChange && pm.signlon !== undefined && typeof asp.orb === 'number' && (30 - pm.signlon) < asp.orb){
				refranationHit = `撤回（变体）：入相方 ${cn(mover)} 将在精确前先换星座（剩余 ${(30 - pm.signlon).toFixed(1)}° < 所差 ${asp.orb.toFixed(1)}°）→ 相位不在本座完成。`;
			}
		}
		if(refranationHit){
			result.destroyed = true; result.destruction = 'refranation';
			detail.push(refranationHit);
		}else if((asp.angle === 90 || asp.angle === 180) && recMitigates && opts.perfectionStrict === 'strict'){
			// 严格档独有差异:硬相位即使有接纳也只减损不豁免——完成但带「得而复失/成而后悔」。
			// (standard 档接纳即化解=零回归;strict 只在「硬相位+有接纳」的边缘局面显形。)
			result.perfects = true; result.method = 'application'; result.ease = 'hard'; result.regret = true;
			detail.push(`两征象星以${asp.angle}°硬相位入相、虽有接纳——严格档：接纳仅减损不免破，事可成但常伴反复/后悔。`);
		}else if((asp.angle === 90 || asp.angle === 180) && !recMitigates){
			// 冲相三态（opts.oppositionVerdict='yes_but' 时 180° 无接纳 → YES-but 得而复失;默认破坏=零回归）。
			if(asp.angle === 180 && opts.oppositionVerdict === 'yes_but'){
				result.perfects = true; result.method = 'application'; result.ease = 'hard'; result.regret = true;
				detail.push(`两征象星对分入相位且无接纳 → 事可成但常「得而复失/成而后悔」（冲相三态口径）。`);
			}else{
				result.destroyed = true;
				result.destruction = 'no_reception_hard';
				detail.push(`${cn(sigA)} 与 ${cn(sigB)} 以${asp.angle}°（${asp.angle === 90 ? '四分' : '对分'}）入相位且${recQ.any ? '接纳不足级（本档要求庙旺级）' : '无接纳'} → 破坏。`);
			}
		}else{
			result.perfects = true; result.method = 'application';
			result.ease = EASY.indexOf(asp.angle) >= 0 ? 'easy' : 'hard';
			detail.push(`两征象星入相位（${asp.angle}°）→ 直接完成${result.ease === 'easy' ? '（三/六合，轻松达成）' : '（四/对分，艰难拖延后达成）'}${rec ? '，且有接纳化解' : ''}。`);
			// 主动方（B.2）：谁入相谁
			if(asp.from === sigA) { result.byWhom = 'querent_effort'; detail.push('问卜者入相位对方 → 靠问卜者努力促成。'); }
			else { result.byWhom = 'other_initiates'; detail.push('对方入相位问卜者 → 由对方主动/自愿促成。'); }
			// 折返 refranation：入相方逆行 → 临成又退，恐反复/告吹。
			if(pm && pm.retro){ result.refranationRisk = true; detail.push(`注意：入相方 ${cn(mover)} 逆行 → 恐折返（refranation），临成又退、事有反复。`); }
			// 留驻精化:顺行但临留驻('S'=将转向)的入相方,精确前可能转逆=同类撤回风险。
			else if(opts.backendConditionNotes && pm && pm.stationState === 'S'){
				result.refranationRisk = true;
				detail.push(`注意：入相方 ${cn(mover)} 临留驻（将转向）→ 有折返之虞（精确前转逆），事有停滞反复。`);
			}
		}
	}

	// 1b) 无-orb 序列完成（orbMode='sequence' 门控）：后端容许度表未见入相位时,按线性外推判
	//     「本座内最终精确」。硬相位无接纳仍按破坏/三态口径。
	if(!result.perfects && !result.destroyed && opts.orbMode === 'sequence' && !(asp && asp.applying)){
		const seq = sequenceFuturePerfect(facts, sigA, sigB);
		if(seq){
			const rec = hasReception(facts, sigA, sigB);
			if((seq.angle === 90 || seq.angle === 180) && !rec && !(seq.angle === 180 && opts.oppositionVerdict === 'yes_but')){
				result.destroyed = true; result.destruction = 'no_reception_hard';
				detail.push(`序列外推：两征象星将以 ${seq.angle}° 精确但无接纳 → 破坏（无-orb 序列口径）。`);
			}else{
				result.perfects = true; result.method = 'application'; result.sequence = true;
				result.ease = EASY.indexOf(seq.angle) >= 0 ? 'easy' : 'hard';
				if(seq.angle === 180 && !rec && opts.oppositionVerdict === 'yes_but'){ result.regret = true; }
				// 无条件覆写:残留的陈旧出相位会让应期拿「出相 orb」折算,与序列将精确的相位无关。
				// from 恒取 sigA 是既有近似(sequenceFuturePerfect 不区分追者;应期基准星可用
				// timingVariant='applied'/'byHouse' 档另取)——非本轮引入,标注留案。
				result.aspect = { angle: seq.angle, orb: seq.orbNow, from: sigA, to: sigB, sequence: true };
				detail.push(`序列完成（无-orb）：线性外推约 ${Math.round(seq.tDays * 10) / 10} 天后 ${cn(sigA)} 与 ${cn(sigB)} 以 ${seq.angle}° 精确（双方均未出本座）→ 事终能成。`);
			}
		}
	}

	// 1c) 互容独立成事法（receptionPerfection 门控,default false=现状零回归;1647 口径:
	//     庙/旺级互容本身即成事路径,无需相位;weak 级互容不成事(留作证词)。
	if(!result.perfects && !result.destroyed && opts.receptionPerfection){
		const q = receptionQuality(facts, sigA, sigB);
		if(q.strong && q.mutual){
			result.perfects = true; result.method = 'reception';
			detail.push(`互容成事：${cn(sigA)} 与 ${cn(sigB)} 互落对方主尊贵（庙/旺级互容）→ 双方互相接纳，事可成（互容成事口径）。`);
		}
	}

	// 2) 光线传递 Translation（较轻星先出相一方、再入相另一方）—— 明确指出谁在哪两者之间传递
	if(!result.perfects && !result.destroyed){
		const cands = perfectionCands(facts, sigA, sigB, opts);   // 交点/福点永不传光;三王按档
		for(let i = 0; i < cands.length; i++){
			const T = cands[i];
			// 传递四判全部限托勒密角(45° 半刑不传光);入相腿用 find 取 orb → timingLeg(应期用 T→target 腿)
			const sepA = separatingAspects(facts, T).some((x) => x.other === sigA && PTOL.indexOf(x.angle) >= 0);
			const appB = applyingAspects(facts, T).find((x) => x.other === sigB && PTOL.indexOf(x.angle) >= 0);
			const sepB = separatingAspects(facts, T).some((x) => x.other === sigB && PTOL.indexOf(x.angle) >= 0);
			const appA = applyingAspects(facts, T).find((x) => x.other === sigA && PTOL.indexOf(x.angle) >= 0);
			if(sepA && appB){
				result.perfects = true; result.method = 'translation'; result.translator = T; result.translatorFrom = sigA; result.translatorTo = sigB;
				result.timingLeg = { orb: appB.orb, angle: appB.angle, mover: T, target: sigB };
				detail.push(`光线传递：${cn(T)} 刚从 ${cn(sigA)} 出相位、正入相位 ${cn(sigB)} → 由 ${cn(T)} 把 ${cn(sigA)} 的光线带给 ${cn(sigB)}（中间人/信使＝${cn(T)}）促成。`);
				break;
			}
			if(sepB && appA){
				result.perfects = true; result.method = 'translation'; result.translator = T; result.translatorFrom = sigB; result.translatorTo = sigA;
				result.timingLeg = { orb: appA.orb, angle: appA.angle, mover: T, target: sigA };
				detail.push(`光线传递：${cn(T)} 刚从 ${cn(sigB)} 出相位、正入相位 ${cn(sigA)} → 由 ${cn(T)} 把 ${cn(sigB)} 的光线带给 ${cn(sigA)}（中间人/信使＝${cn(T)}）促成。`);
				break;
			}
		}
	}

	// 3) 集中/汇集 Collection（两征象星各入相同一较重星）—— 明确指出汇集于谁
	//    严格派条件（opts.collectionRequireReception 门控）：汇集星须同时被双方容纳
	//    （CA p.111「they both receive him in some of their essential dignities」——C 落 A 与 B 的尊贵中）。
	if(!result.perfects && !result.destroyed){
		const cands = perfectionCands(facts, sigA, sigB, opts);   // speedIdx=99 冒充法官的交点/福点根除
		for(let i = 0; i < cands.length; i++){
			const C = cands[i];
			const aToC = applyingAspects(facts, sigA).find((x) => x.other === C && PTOL.indexOf(x.angle) >= 0);
			const bToC = applyingAspects(facts, sigB).find((x) => x.other === C && PTOL.indexOf(x.angle) >= 0);
			if(aToC && bToC && !lighter(C, sigA) && !lighter(C, sigB)){
				if(opts.collectionRequireReception){
					const bothReceive = receives(facts, sigA, C) && receives(facts, sigB, C);
					if(!bothReceive){
						detail.push(`汇集候选 ${cn(C)} 未被双方容纳（严格派要求 C 落两征象星尊贵中）→ 不作汇集完成。`);
						continue;
					}
				}
				result.perfects = true; result.method = 'collection'; result.collector = C;
				// 应期腿=双腿较大 orb(后成相的那腿才是「事成」时点)
				const slow = (aToC.orb >= bToC.orb) ? { orb: aToC.orb, angle: aToC.angle, mover: sigA } : { orb: bToC.orb, angle: bToC.angle, mover: sigB };
				result.timingLeg = { orb: slow.orb, angle: slow.angle, mover: slow.mover, target: C };
				detail.push(`光线汇集：${cn(sigA)} 与 ${cn(sigB)} 同时入相位较重的 ${cn(C)} → 两方的光线汇集到 ${cn(C)}，经「法官/居中求助对象＝${cn(C)}」促成${opts.collectionRequireReception ? '（且满足双方容纳的严格条件）' : ''}。`);
				break;
			}
		}
	}

	// 4) 落位 Position（征象星互落对方/事项宫位）
	if(!result.perfects && !result.destroyed){
		const qh = opts.quesitedHouse;
		// 删 pB.house===qh 误判支:事项主落自己本宫=有力(尊贵证词),不是落位成事——
		// 传统落位法=征象星**互入对方**宫位(问方星入事项宫/事项星入一宫)。
		if(qh && (pA.house === qh || pB.house === 1)){
			result.perfects = true; result.method = 'position';
			detail.push('落位：征象星落对方宫位（问方星入事项宫/事项星入命宫）→ 完成。');
		}
		// 映点也可促成（力≈六合/三合）。antiscia 开关门控(spec default=true):
		// 只有显式 false 才关闭 —— true/undefined(择日等旧调用不传)保持历史恒开行为,默认路径字节不变。
		if(!result.perfects && opts.antiscia !== false){
			const ant = antiscionBetween(facts, sigA, sigB);
			if(ant){
				result.perfects = true; result.method = 'antiscion';
				detail.push('两征象星成映点（力量≈六合/三合）→ 完成。');
			}
		}
	}

	// —— 破坏识别（补强）——
	// 燃烧豁免（opts.combustExemptConjAnswer 门控）：当「与太阳合相」本身即所求之「是」
	// （事项征象星=太阳且完成法为合相入相位）时，燃烧不作破坏——否则日永无法与任何星合。
	const conjIsAnswer = !!(opts.combustExemptConjAnswer && result.perfects && result.method === 'application'
		&& result.aspect && result.aspect.angle === 0 && (sigA === 'sun' || sigB === 'sun'));
	if(pA.combustion === 'combust' || pB.combustion === 'combust'){
		if(conjIsAnswer){
			detail.push('征象星虽入燃烧范围，但「与太阳合相」正是所问之答案 → 燃烧豁免，不作破坏、不计燃烧扣分。');
			// 豁免落成可消费事实:被豁免的征象星键(horaryEngine 据此把该星燃烧证词转中性、完成度三分同免;
			// 此前豁免只换本行文案——完成时燃烧本就只加注记,开/关裁决恒同=死开关)。
			result.combustExempt = [sigA, sigB].filter((k) => (k === sigA ? pA : pB).combustion === 'combust');
		}
		else if(result.perfects){ detail.push(`注意：${pA.combustion === 'combust' ? cn(sigA) : cn(sigB)} 燃烧，完成受严重削弱。`); }
		else { result.destroyed = true; result.destruction = 'combustion'; detail.push('征象星燃烧 → 最严重破坏。'); }
	}
	// 破坏后救援扫描:传统口径「刑冲被截不排除中介成事」——destroyed 时仍查
	// 传递/汇集/strong 互容,命中记 result.rescue;rescueAfterDestruction 档(default false=现状)
	// 决定是否改判为完成(改判时 overrodeDestruction 记录供 UI/快照可释)。
	// 只有「光线被截/无接纳刑冲」族可由中介救(传统口径「刑冲被截不排除中介成事」);
	// 燃烧/撤回/出相位不在此列——化解燃烧的是与太阳互容(radicality #8 救济),不是两主互容。
	const RESCUABLE = ['prohibition', 'frustration', 'abscission', 'no_reception_hard'];
	if(result.destroyed && !result.perfects && RESCUABLE.indexOf(result.destruction) >= 0){
		let rescue = null;
		const rCands = perfectionCands(facts, sigA, sigB, opts);
		for(let i = 0; i < rCands.length && !rescue; i++){
			const T = rCands[i];
			const sepA = separatingAspects(facts, T).some((x) => x.other === sigA && PTOL.indexOf(x.angle) >= 0);
			const appB = applyingAspects(facts, T).find((x) => x.other === sigB && PTOL.indexOf(x.angle) >= 0);
			const sepB = separatingAspects(facts, T).some((x) => x.other === sigB && PTOL.indexOf(x.angle) >= 0);
			const appA = applyingAspects(facts, T).find((x) => x.other === sigA && PTOL.indexOf(x.angle) >= 0);
			if(sepA && appB){ rescue = { method: 'translation', by: T, leg: { orb: appB.orb, angle: appB.angle, mover: T, target: sigB } }; }
			else if(sepB && appA){ rescue = { method: 'translation', by: T, leg: { orb: appA.orb, angle: appA.angle, mover: T, target: sigA } }; }
		}
		if(!rescue){
			for(let i = 0; i < rCands.length && !rescue; i++){
				const C = rCands[i];
				const aToC = applyingAspects(facts, sigA).find((x) => x.other === C && PTOL.indexOf(x.angle) >= 0);
				const bToC = applyingAspects(facts, sigB).find((x) => x.other === C && PTOL.indexOf(x.angle) >= 0);
				if(aToC && bToC && !lighter(C, sigA) && !lighter(C, sigB)){
					const slow = (aToC.orb >= bToC.orb) ? { orb: aToC.orb, angle: aToC.angle, mover: sigA } : { orb: bToC.orb, angle: bToC.angle, mover: sigB };
					rescue = { method: 'collection', by: C, leg: { orb: slow.orb, angle: slow.angle, mover: slow.mover, target: C } };
				}
			}
		}
		if(!rescue){
			const q = receptionQuality(facts, sigA, sigB);
			if(q.strong && q.mutual){ rescue = { method: 'reception', by: null }; }
		}
		if(rescue){
			result.rescue = rescue;
			if(opts.rescueAfterDestruction){
				result.perfects = true; result.method = rescue.method;
				if(rescue.method === 'translation'){ result.translator = rescue.by; }
				if(rescue.method === 'collection'){ result.collector = rescue.by; }
				if(rescue.leg){ result.timingLeg = rescue.leg; }
				result.overrodeDestruction = result.destruction;
				result.destroyed = false; result.destruction = null;
				detail.push(`破而得救：虽遭破坏，但${rescue.by ? cn(rescue.by) + ' 的' : ''}${rescue.method === 'translation' ? '光线传递' : (rescue.method === 'collection' ? '光线汇集' : '庙旺互容')}仍可促成 → 改判可成(带波折)。`);
			}else{
				detail.push(`注：虽判破坏，盘面另见${rescue.by ? cn(rescue.by) + ' 的' : ''}${rescue.method === 'translation' ? '光线传递' : (rescue.method === 'collection' ? '光线汇集' : '庙旺互容')}——本档不改判，仅供参酌（打开「破后中介可改判」则改判）。`);
			}
		}
	}

	// 刚出相 = 事败（无任何完成法且两征象星正出相）
	if(!result.perfects && !result.destroyed){
		const sep = separatingAspects(facts, sigA).find((x) => x.other === sigB && PTOL.indexOf(x.angle) >= 0);
		if(sep){ result.destroyed = true; result.destruction = 'separation'; detail.push('两征象星刚出相位 → 事已过/绝对失败。'); }
	}
	if(!result.perfects && !result.destroyed){
		detail.push('未见明确完成法（入相/传递/汇集/落位），亦未见硬破坏 → 多半不成，宜结合其他证词。');
	}
	return result;
}

export default analyzePerfection;
