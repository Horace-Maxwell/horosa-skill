// divination/horary/significators.js
// 问题类别 → 征象星指派（按宫位/转宫 + 自然征象星）。
// 问卜者恒为 1宫主 + 月亮；事项为 用事宫主 + 自然征象星。
import { PLANETS } from '../data/planets.js';
import { ascRulerKey } from '../engine/radicality.js';   // 1 宫主单一来源(原样再导出,导出名不变)

export { ascRulerKey };

// category → { quesitedHouse, naturalSig[], roleLabels }
export const CATEGORY_DEF = {
	general: { quesitedHouse: null, natural: [], quesitedLabel: '事项', note: '综合：事项守护星取月亮下一个入相的星（命主星本身除外）/ 相关宫主。' },
	wealth: { quesitedHouse: 2, natural: ['fortune', 'jupiter'], quesitedLabel: '财物' },
	family: { quesitedHouse: 3, natural: [], quesitedLabel: '兄弟/亲属' },
	property: { quesitedHouse: 4, natural: ['saturn', 'moon'], quesitedLabel: '房产/田宅' },
	// 父/母宫位由 opts.parentHousesVariant 动态决定(传统 4父/10母 vs 现代 4母/10父),
	// 在 assignSignificators 内按 variant 改写 quesitedHouse——CATEGORY_DEF 静态表只放缺省。
	father: { quesitedHouse: 4, natural: ['sun', 'saturn'], quesitedLabel: '父亲', parentRole: 'father' },
	mother: { quesitedHouse: 10, natural: ['moon', 'venus'], quesitedLabel: '母亲', parentRole: 'mother' },
	pregnancy: { quesitedHouse: 5, natural: ['jupiter', 'venus', 'moon'], quesitedLabel: '子嗣' },
	health: { quesitedHouse: 6, natural: [], quesitedLabel: '疾病', patientIsQuerent: true },
	marriage: { quesitedHouse: 7, natural: ['venus'], quesitedLabel: '对象/婚姻' },
	lawsuit: { quesitedHouse: 7, natural: ['mars'], quesitedLabel: '对手' },
	theft: { quesitedHouse: 7, natural: [], quesitedLabel: '盗贼/失物', theft: true },
	death: { quesitedHouse: 8, natural: ['saturn'], quesitedLabel: '死亡/遗产' },
	travel: { quesitedHouse: 9, natural: ['mercury'], quesitedLabel: '旅行/远行' },
	career: { quesitedHouse: 10, natural: ['sun'], quesitedLabel: '职位/事业' },
	hope: { quesitedHouse: 11, natural: ['jupiter'], quesitedLabel: '愿望/朋友' },
	enemy: { quesitedHouse: 12, natural: [], quesitedLabel: '私敌' },
	// B3/B7-失物 专题补类（2026-07 批2）：消息/书信=3宫+水星;失物(非盗窃)=2宫动产+月亮线索。
	message: { quesitedHouse: 3, natural: ['mercury'], quesitedLabel: '消息/书信' },
	lost: { quesitedHouse: 2, natural: ['moon'], quesitedLabel: '失物', lost: true },
	// 走失活物(小活物 6 宫;大牲畜论 12 宫在专题内对照)+通用买卖(7 宫交易对手,Sahl 四角通例)。
	lost_animal: { quesitedHouse: 6, natural: ['moon'], quesitedLabel: '走失活物', lostAnimal: true },
	trade: { quesitedHouse: 7, natural: ['mercury'], quesitedLabel: '交易对手', trade: true },
};

// ── 转宫法/衍生宫（05§5）：「P 宫的第 T 宫」→ 本盘第 R 宫。
//  经典验证例：兄弟的钱 3+2→4;配偶的钱 7+2→8;朋友的事业 11+10→8;孙子女 5+5→9。──
export function turnedHouseOf(pHouse, tHouse){
	const P = Number(pHouse); const T = Number(tHouse);
	if(!(P >= 1 && P <= 12 && T >= 1 && T <= 12)) return null;
	return ((P + T - 2) % 12) + 1;
}

// 父母宫口径（05§5.3 之争）：'traditional'(默认)=4父/10母;'modern'=4母/10父。
export function parentHouses(variant){
	return variant === 'modern' ? { father: 10, mother: 4 } : { father: 4, mother: 10 };
}

// ── 月亮升格为主象征的四条件（05§4.1）：上升巨蟹/命主逆行或无力/命主与事项主无相位/同主一星。──
export function moonPromotionCheck(facts, lord1, lordQ, hasAspectL1Q){
	const reasons = [];
	if(facts.meta.ascSign === 'cancer') reasons.push('上升巨蟹（月本为命主）');
	const lp = lord1 && facts.planets[lord1];
	if(lp && lp.retro) reasons.push('命主星逆行');
	if(lp && (lp.dignityScore <= -4 || lp.peregrine)) reasons.push('命主星无力（落陷/游走）');
	// 同主一星时「两主有无相位」无从谈起(一颗星不和自己成相),不出这条,只出下面的「同主一星」
	if(lord1 && lordQ && lord1 !== lordQ && lord1 !== 'moon' && hasAspectL1Q === false) reasons.push('命主与事项主无相位');
	if(lord1 && lordQ && lord1 === lordQ) reasons.push('同主一星');
	return { promote: reasons.length > 0, reasons };
}

// 「问卜者 = …」一行与各星力量卡的职名(页面判读卡与快照同一份说法)。问者星就是月亮时不写成「月亮 ＋ 月亮」:
// 法 D = 月亮代表问者(共用星让给所问之事);上升巨蟹 = 1 宫主月亮兼共同征象。tail 里的星名由调用方按自己的中文名表填。
export function querentAssignment(sig){
	const q = sig ? sig.querentKey : null;
	const shared = sig && sig.sharedRuler ? sig.sharedRuler : null;
	if(q === 'moon' && shared && shared.method === 'D'){ return { viaMoonD: true, star: 'moon', gave: shared.planet }; }
	if(q === 'moon'){ return { lordIsMoon: true, star: 'moon' }; }
	return { star: q };
}
// 一颗星在本盘担的职(同一颗星身兼数职并写):问卜者 / 所问之事 / 共同征象(月亮未兼问者时)
export function significatorRoles(sig, key){
	const roles = [];
	if(!sig){ return roles; }
	if(key === sig.querentKey){ roles.push('问卜者'); }
	if(key === sig.quesitedKey){ roles.push(sig.quesitedLabel || '事项'); }
	if(key === 'moon' && roles.indexOf('问卜者') < 0){ roles.push('共同征象'); }
	return roles;
}

// 征象星点位(恒星会合、后端实测恒星行共用):同一颗星身兼数职只出一行,职名并写(「命主/事项·金星」),
// 不对同一个黄经各命中一次;月亮兼任问者(同主一星法 D)时「月亮」这一职并入前面的职名(点名已是月亮)。
export function significatorPointRows(querentKey, quesitedKey){
	const rows = [];
	[['命主', querentKey], ['事项', quesitedKey], ['月亮', 'moon']].forEach((pair) => {
		const role = pair[0]; const k = pair[1];
		if(!k){ return; }
		const hit = rows.find((r) => r.key === k);
		if(!hit){ rows.push({ key: k, roles: [role] }); return; }
		if(role !== '月亮'){ hit.roles.push(role); }
	});
	return rows.map((r) => ({ key: r.key, label: r.roles.join('/') }));
}
// 「命主·金星」;只担「月亮」这一职时名目与星名是同一个词,写一次(不印「月亮·月亮」)
export function pointName(label, star){ return label === star ? star : `${label}·${star}`; }

// 人称档:问「谁」的事——'self'(默认=现状零回归)或他人(转宫起算宫)。
// 值→该人的本盘起算宫;'parent' 随 parentHousesVariant 两派取父宫。
export const PERSON_SCOPE_HOUSE = { self: null, spouse: 7, child: 5, sibling: 3, friend: 11, boss: 10, pet: 6 };
export function personScopeHouse(scope, parentVariant){
	if(!scope || scope === 'self'){ return null; }
	if(scope === 'parent'){ return parentHouses(parentVariant).father; }
	if(PERSON_SCOPE_HOUSE[scope]){ return PERSON_SCOPE_HOUSE[scope]; }
	const n = Number(scope);
	return (n >= 2 && n <= 12) ? n : null;   // 自定义宫(高级面板数字)
}
const PERSON_SCOPE_CN = { spouse: '配偶', child: '子女', sibling: '兄弟姊妹', friend: '朋友', boss: '上司', pet: '宠物', parent: '父母' };

// 指派征象星。
// opts（可选;不传=既有行为字节不变）：
//   onePlanetBoth —— 同主一星裁决法 'A'(紧连偏正面注记)|'B'(事在问者之手)|'C'(看共用星被否容纳)|
//                    'D'(让给所问,问者改月亮)|'E'(改用 almuten 拆分,由引擎二次处理);缺省=保持现状(同星双任)。
//   parentHousesVariant —— 'traditional'|'modern'(供父母类转宫)。
//   personScope —— 'self'(缺省=现状)|'spouse'|'child'|'sibling'|'friend'|'boss'|'pet'|'parent'|'2'..'12':
//                  问他人之事时,用事宫经转宫法自动换算(如问配偶的事业=7 起第 10 宫=本盘 4 宫)。
//   querentGender —— ''(缺省=现状)|'male'|'female':婚恋类对象自然征象按问者性别分流
//                  (男问者→对象取金/月;女问者→对象取日/火;1647 口径)。
//   naturalSignifEnhanced —— true 时:①父/母类自然征象按昼夜分流(昼盘父=日/夜盘父=土;
//                  母类同理金/月);②用事宫主三重受克(燃/逆/陷凑二)时自然征象升 co-quesited 标注。
export function assignSignificators(facts, category, opts){
	opts = opts || {};
	const def = CATEGORY_DEF[category] || CATEGORY_DEF.general;
	const lord1 = ascRulerKey(facts);
	let qh = def.quesitedHouse;
	// 父母宫两派:传统 4父/10母(缺省表值即传统);现代对调为 4母/10父。
	if(def.parentRole && opts.parentHousesVariant === 'modern'){
		qh = (def.parentRole === 'father') ? 10 : 4;
	}
	// 转宫:问他人之事 → 用事宫从该人起算(radical 宫经 turnedHouseOf 换算)。
	let personHouse = null;
	let turnedLabel = null;
	// theft 类排除转宫:盗贼恒=本盘 7 宫(runTheft/11 步/描述皆按本盘宫语义),
	// 转宫会造出「指派层的贼」与「盗窃模块的贼」两颗不同星的分裂脑。
	if(opts.personScope && opts.personScope !== 'self' && qh && !def.theft){
		personHouse = personScopeHouse(opts.personScope, opts.parentHousesVariant);
		if(personHouse){
			const turned = turnedHouseOf(personHouse, qh);
			if(turned){
				turnedLabel = `${PERSON_SCOPE_CN[opts.personScope] || '第' + personHouse + '宫人'}的${def.quesitedLabel}`;
				qh = turned;
			}
		}
	}
	let lordQ = qh && facts.houses[qh] ? facts.houses[qh].ruler : null;
	// general：取月亮下一个入相的星作事项守护
	if(!lordQ && category === 'general'){
		lordQ = null; // 由 engine 用月亮入相补
	}
	// 自然征象分流(全部门控,缺省=现状 filter 首个存在):
	//  ①婚恋性别分流(querentGender 非空才启):男问者对象=金/月,女问者对象=日/火;
	//  ②父/母昼夜分流(naturalSignifEnhanced):昼盘父=日·夜盘父=土;母类昼=金·夜=月。
	let naturalPool = def.natural || [];
	if(category === 'marriage' && (opts.querentGender === 'male' || opts.querentGender === 'female')){
		naturalPool = opts.querentGender === 'male' ? ['venus', 'moon'] : ['sun', 'mars'];
	}else if(def.parentRole && opts.naturalSignifEnhanced){
		const day = !!facts.meta.isDiurnal;
		naturalPool = def.parentRole === 'father' ? (day ? ['sun', 'saturn'] : ['saturn', 'sun']) : (day ? ['venus', 'moon'] : ['moon', 'venus']);
	}
	const natural = naturalPool.filter((k) => facts.planets[k])[0] || null;
	const out = {
		querentKey: def.patientIsQuerent ? lord1 : lord1,
		quesitedKey: lordQ,
		quesitedHouse: qh,
		quesitedLabel: turnedLabel || def.quesitedLabel,
		natural,
		moon: 'moon',
		def,
	};
	if(turnedLabel){
		out.turned = { personScope: opts.personScope, personHouse, radicalHouse: def.quesitedHouse, turnedHouse: qh };
	}
	// 宫内行星 co-significator(用事宫内驻星,非两主非月;低权重证词候选=H7,此处纯增+UI 表接显)。
	if(qh && facts.houses[qh] && Array.isArray(facts.houses[qh].planets)){
		const co = facts.houses[qh].planets.filter((k) => k && k !== lord1 && k !== lordQ && k !== 'moon' && facts.planets[k]);
		if(co.length){ out.coSignificators = co; }
	}
	// 自然征象兜底升格(naturalSignifEnhanced 门控):用事宫主三重受克面(燃烧/逆行/落陷)
	// 凑满两项 → 自然征象升 co-quesited(标注性;完成法主径不换,H7 天平可计)。
	if(opts.naturalSignifEnhanced && natural && lordQ && natural !== lordQ){
		const pq = facts.planets[lordQ];
		if(pq){
			const afflictions = [pq.combustion === 'combust', !!pq.retro, pq.dignityScore <= -4].filter(Boolean).length;
			if(afflictions >= 2){
				out.naturalPromoted = true;
				out.naturalPromotionReason = `用事宫主 ${(PLANETS[lordQ] || {}).cn || lordQ} 三重受克面凑 ${afflictions} 项（燃烧/逆行/落陷）→ 自然征象星升 co-quesited`;
			}
		}
	}
	// 同主一星（命主=事项主）：按所选裁决法处置;缺省保持现状（法A式注记由 UI 呈现）。
	if(lord1 && lordQ && lord1 === lordQ){
		out.sharedRuler = { planet: lord1, method: opts.onePlanetBoth || null };
		if(opts.onePlanetBoth === 'D'){
			out.querentKey = 'moon';
			out.sharedRuler.note = '同主一星（法D）：共用星让给所问之事，问者改由月亮代表。';
		}else if(opts.onePlanetBoth === 'B'){
			out.sharedRuler.note = '同主一星（法B）：事在问者之手，主动权在问卜者。';
		}else if(opts.onePlanetBoth === 'C'){
			out.sharedRuler.note = '同主一星（法C）：视共用星是否被容纳——被容纳且不受克则成，未容纳则不成。';
		}else if(opts.onePlanetBoth === 'E'){
			out.sharedRuler.note = '同主一星（法E）：以事项宫头 almuten 拆出另一象征星（见征象 Tab almuten 行）。';
		}else if(opts.onePlanetBoth === 'A'){
			out.sharedRuler.note = '同主一星（法A）：二者紧密相连，事多半成，质量看该星尊贵。';
		}
	}
	return out;
}

export default assignSignificators;
