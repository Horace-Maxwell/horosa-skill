// 太乙格局(主客诸将的处境)。纯派生:据盘上太乙、文昌、始击与主客大小将的落点判,逐条依《太乙局》
// (关囚 / 格 / 对 / 掩 / 击 / 迫 / 提挟 / 门发将具各段,体例依同卷总论「天目……在太乙同宫曰囚……客目客将……同宫曰掩,
// 冲宫曰格,挨宫之前后者通名曰击」):
//   主方(文昌、主大将、主参将):与太乙同宫为囚,前后一宫为迫,冲太乙为对;
//   客方(始击、客大将、客参将):与太乙同宫为掩,前后一宫为击,冲太乙为格;
//   前后一宫:落正宫为宫迫 / 宫击,落间辰为辰迫 / 辰击;在前(顺行之次)为外,在后为内;
//   主客同宫为关(客关主);一方之子落在太乙与对方之子中间、两边紧挨为提挟,同方两子分居太乙前后为挟太乙;
//   挟者落正宫为提,落间神为挟。四郭固经不直指,不判。
// 与计算服务 kintaiyi.taiyi_situations 同一判法,夹具 __tests__/taiyiSituationParity.fixture.json 两边共锁。

// 十六神顺行序(偶数索引 = 八正宫,奇数索引 = 八间辰)
const RING16 = '子丑艮寅卯辰巽巳午未坤申酉戌乾亥'.split('');
const NUM_TO_PALACE = { 1: '乾', 2: '午', 3: '艮', 4: '卯', 5: '中', 6: '酉', 7: '坤', 8: '子', 9: '巽' };
// 主客六子(次序同计算服务 SITUATION_PIECES;名用计算服务的写法,对拍夹具直接比)
export const SITUATION_PIECES = [['文昌', '主'], ['主大將', '主'], ['主參將', '主'], ['始擊', '客'], ['客大將', '客'], ['客參將', '客']];
const SIMP = { 文昌: '文昌', 主大將: '主大将', 主參將: '主参将', 始擊: '始击', 客大將: '客大将', 客參將: '客参将', 太乙: '太乙' };

const ringIdx = (p)=>RING16.indexOf(p);
const near = (a, b)=>{ const d = ((ringIdx(b) - ringIdx(a)) % 16 + 16) % 16; return d === 1 || d === 2; };
const tixie = (p)=>(ringIdx(p) % 2 === 0 ? 'ti' : 'xie');

// 判法本体(与计算服务逐行对应):positions = { 名: 十六神落点 / '中' / '' };回 [{ kind, from, to, side, how }]
export function taiyiSituations(taiyiPalace, positions){
	const ti = ringIdx(taiyiPalace);
	if(ti < 0){ return []; }
	const pieces = SITUATION_PIECES.map(([n, s])=>[n, s, (positions || {})[n]]).filter(([, , p])=>ringIdx(p) >= 0);
	const out = [];
	pieces.forEach(([name, side, pos])=>{
		const d = ((ringIdx(pos) - ti) % 16 + 16) % 16;
		const zhu = side === '主';
		if(d === 0){ out.push({ kind: zhu ? 'qiu' : 'yan', from: name, to: '太乙', side }); }
		else if(d === 8){ out.push({ kind: zhu ? 'dui' : 'ge', from: name, to: '太乙', side }); }
		else if([1, 2, 14, 15].indexOf(d) >= 0){
			out.push({ kind: zhu ? 'po' : 'ji', from: name, to: '太乙', side, how: (d <= 2 ? '外' : '内') + (d === 1 || d === 15 ? '辰' : '宫') });
		}
	});
	pieces.forEach(([kn, ks, kp])=>{
		if(ks !== '客'){ return; }
		pieces.forEach(([zn, zs, zp])=>{ if(zs === '主' && zp === kp){ out.push({ kind: 'guan', from: kn, to: zn, side: '主' }); } });
	});
	pieces.forEach(([xn, xs, xp])=>{            // 被挟者 x:一边紧挨太乙,另一边紧挨对方的 y
		if(xp === taiyiPalace){ return; }
		pieces.forEach(([yn, ys, yp])=>{
			if(ys === xs || yp === taiyiPalace){ return; }
			if((near(xp, taiyiPalace) && near(yp, xp)) || (near(taiyiPalace, xp) && near(xp, yp))){
				out.push({ kind: tixie(yp), from: yn, to: xn, side: xs, flank: true });
			}
		});
	});
	['主', '客'].forEach((side)=>{                // 同方两子分居太乙前后
		const mine = pieces.filter(([, s, p])=>s === side && p !== taiyiPalace);
		const before = mine.filter(([, , p])=>near(p, taiyiPalace));
		const after = mine.filter(([, , p])=>near(taiyiPalace, p));
		if(before.length && after.length){
			const kind = before.concat(after).every(([, , p])=>ringIdx(p) % 2 === 0) ? 'ti' : 'xie';
			out.push({ kind, from: before[0][0], to: after[0][0], side, around: [before.map(([n])=>SIMP[n]), after.map(([n])=>SIMP[n])] });
		}
	});
	return out;
}

const TEXT = {
	qiu: '与太乙同宫,拘系之象,主奔亡篡弑之祸;行兵遇之,所当之将凶',
	yan: '与太乙同宫,掩袭击杀之义,王纲失序、君弱臣强',
	po: '在太乙前后一宫,逼迫挟持之象;宫迫灾缓、辰迫灾急,外迫大臣逆命、内迫后妃同姓',
	ji: '在太乙前后一宫,上凌下替;外击诸侯逆命、外夷侵凌,内击同姓内宦专权',
	dui: '冲太乙之宫,大臣怀二心、不逊于君',
	ge: '冲太乙之宫,上下相格、臣挟君主之象,多侮犯之虞',
	guan: '主客之将同宫,将相自相嫉忌、事不由君,宜先举者胜',
	ti: '推势挟持之义,被挟一方凶',
	xie: '推势挟持之义,被挟一方凶',
};
const KIND_NAME = { qiu: '囚', yan: '掩', po: '迫', ji: '击', dui: '对', ge: '格', guan: '关', ti: '提', xie: '挟' };

function labelOf(it){
	const f = SIMP[it.from], t = SIMP[it.to], k = KIND_NAME[it.kind];
	if(it.kind === 'guan'){ return `${f}关${t}`; }
	if(it.around){ return `${it.around[0].join('、')}与${it.around[1].join('、')}${k}太乙`; }
	if(it.flank){ return `${f}与太乙${k}${t}`; }
	return `${f}${it.how || ''}${k}`;
}

// 盘上六子的落点(大将 / 参将缺落点名时由宫数推)
export function situationPositions(pan){
	const pal = (name, num)=>(pan[name] || NUM_TO_PALACE[Number(pan[num])] || '');
	return {
		文昌: pan.skyeyes || '', 主大將: pal('homeGeneralPalace', 'homeGeneral'), 主參將: pal('homeVGenPalace', 'homeVGen'),
		始擊: pan.sf || '', 客大將: pal('awayGeneralPalace', 'awayGeneral'), 客參將: pal('awayVGenPalace', 'awayVGen'),
	};
}

// 据 pan 判格局。返回 [{ name, text, kind, from, to, side }];from / to 是盘上可连线的子(太乙、文昌、始击、主客大小将)。
export function computeGeju(pan){
	if(!pan || !pan.taiyiPalace){ return []; }
	return taiyiSituations(pan.taiyiPalace, situationPositions(pan)).map((it)=>({
		name: labelOf(it), text: TEXT[it.kind], kind: it.kind, from: SIMP[it.from], to: SIMP[it.to], side: it.side,
	}));
}

// 五将发不发(《太乙局·门发将具》):文昌与主大小将无囚迫挟者为主将发;始击与客大小将无掩击格挟者为客将发。
// 主 / 客大将落中五:不出中门,杜塞无门。回 { zhu, ke, text }(zhu / ke = 发否;落中五为 false)。
const BAD = { 主: ['qiu', 'po', 'ti', 'xie'], 客: ['yan', 'ji', 'ge', 'ti', 'xie'] };
export function generalsFa(pan, geju){
	if(!pan){ return null; }
	const gj = geju || computeGeju(pan);
	const res = { text: '' };
	const parts = [];
	[['主', 'zhu', Number(pan.homeGeneral)], ['客', 'ke', Number(pan.awayGeneral)]].forEach(([side, key, gen])=>{
		if(gen === 5){ res[key] = false; parts.push(`${side}将${side}参不出中门,杜塞无门`); return; }
		const hit = gj.filter((g)=>g.side === side && BAD[side].indexOf(g.kind) >= 0).map((g)=>g.name);
		res[key] = !hit.length;
		parts.push(hit.length ? `${side}将不发(${hit.join('、')})` : `${side}将发`);
	});
	res.text = res.zhu && res.ke ? '五将发。' : `${parts.join(';')}。`;
	return res;
}

// 处境一行(计算服务「处境」一行的同一内容,流派覆盖动了落点时由此重写)
export function situationText(geju){
	return (geju || []).map((g)=>g.name).join('、');
}
