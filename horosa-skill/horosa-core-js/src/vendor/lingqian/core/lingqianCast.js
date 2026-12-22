// 灵签求签引擎(纯函数,零 UI 依赖)。
// 民间求签:摇签筒到落出一支签 → 掷筊请神明确认。筊是一对半月形木片,一平一凸:
//   一平一凸 = 圣筊(允,这支签算数);两平 = 笑筊;两凸 = 阴筊 —— 不得圣筊就把签放回、重求。
// 有的庙要连得三次圣筊才算,所以确认方式三档:不掷筊 / 一次圣筊 / 连三圣筊。
// 随机求签 = 真随机:种子是一段「真随机记录」(utils/trueRandom.js),落签与每一掷都按固定次序从记录里读(entropyTape),
// 重开签例是回放这条记录,不经伪随机数发生器。手动 / 时间种子是确定性起法:sha256(seed)→mulberry32,同种子同结果。
// 签一落定就冻结:存档存的是签号与求签经过,重开 / 无头重算只回放,绝不重求。
// headless shim：上游只用 node-forge 取 SHA-256。改用 Node 内置 crypto —— 摘要逐字节一致，
// 却省掉一个 npm 依赖（离线 runtime 要打包，且 loadcheck 会因缺包整棵 tarot/engine 加载失败）。
// 保留 forge 的调用形状而不改上游函数体，是为了让本文件其余部分继续逐字 verbatim。
import { createHash } from 'node:crypto';
function _sha256Md(){
	const parts = [];
	return {
		update(s){ parts.push(String(s)); return this; },
		digest(){ return { toHex: () => createHash('sha256').update(parts.join(''), 'utf8').digest('hex') }; },
	};
}
const forge = { md: { sha256: { create: _sha256Md } } };
import { isEntropySeed, newEntropySeed } from '../../utils/trueRandom.js';
import { entropyReader } from '../../utils/entropyTape.js';

// 一次求签取的真随机记录长度。每支签约 7 位、每一掷 2 位;连三圣筊平均 8 轮,32 字节读不完(读完也能按记录续接)。
export const LINGQIAN_ENTROPY_BYTES = 32;
// 重求轮数上限:连三圣筊每轮成功 1/8,200 轮都不成的概率约 2.6e-12;到上限就取最后一支(只为保证必然结束)。
export const LINGQIAN_MAX_ROUNDS = 200;

export const JIAO_MODES = Object.freeze([
	{ value: 'none', label: '不掷筊', need: 0 },
	{ value: 'one', label: '一次圣筊', need: 1 },
	{ value: 'three', label: '连三圣筊', need: 3 },
]);
export function jiaoNeed(mode){
	const hit = JIAO_MODES.find((m)=>m.value === mode);
	return hit ? hit.need : 1;
}

// 一掷的结果:两片各自平面朝上(true)或凸面朝上(false)
export const JIAO_FACES = Object.freeze({
	sheng: { label: '圣筊', tip: '一平一凸,神明允可' },
	xiao: { label: '笑筊', tip: '两平面朝上,神明笑而不答' },
	yin: { label: '阴筊', tip: '两凸面朝上,神明不允' },
});
export function jiaoOf(a, b){
	if(a !== b){ return 'sheng'; }
	return a ? 'xiao' : 'yin';
}

function sha256Hex(str){
	const md = forge.md.sha256.create();
	md.update(String(str === undefined || str === null ? '' : str), 'utf8');
	return md.digest().toHex();
}

function mulberry32(a){
	return function(){
		let t = (a += 0x6D2B79F5);
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

// 种子 → 读数器 { int(n), bool() };两种种子读法固定,改了旧签例重开就不是原来那一签
function readerOf(seed){
	if(isEntropySeed(seed)){
		const r = entropyReader(seed);
		return { int: (n)=>r.int(n), bool: ()=>r.bool() };
	}
	const rng = mulberry32(parseInt(sha256Hex(seed).substring(0, 8), 16) >>> 0);
	return { int: (n)=>Math.min(n - 1, Math.floor(rng() * n)), bool: ()=>rng() < 0.5 };
}

/**
 * 求签:seed + { count:签谱签数, jiao:确认方式 } → { no, rounds:[{ no, throws:['sheng'|'xiao'|'yin',…], ok }] }。
 * 消费次序固定:每轮先落签(int(count)),再按需掷筊(每掷两片各一位);一掷不得圣筊即本轮作废、放回重求。
 */
export function drawLingqian(seed, opts){
	const o = opts || {};
	const count = Math.max(1, Math.floor(Number(o.count) || 0));
	const need = jiaoNeed(o.jiao);
	const rd = readerOf(seed);
	const rounds = [];
	for(let i = 0; i < LINGQIAN_MAX_ROUNDS; i++){
		const no = rd.int(count) + 1;
		const throws = [];
		let ok = true;
		for(let k = 0; k < need; k++){
			const face = jiaoOf(rd.bool(), rd.bool());
			throws.push(face);
			if(face !== 'sheng'){ ok = false; break; }
		}
		rounds.push({ no, throws, ok });
		if(ok){ break; }
	}
	const last = rounds[rounds.length - 1];
	return { no: last.no, rounds };
}

// 时间种子:占时(精确到分)拼稳定整数(灵棋 / 地占同款口径,同一分钟同种子)
export function computeTimeSeed(fields){
	let y; let mo; let da; let h; let mi;
	const dv = fields && fields.date && fields.date.value;
	const tv = fields && fields.time && fields.time.value;
	if(dv && dv.format && tv && tv.format){
		y = parseInt(dv.format('YYYY'), 10);
		mo = parseInt(dv.format('MM'), 10);
		da = parseInt(dv.format('DD'), 10);
		h = parseInt(tv.format('HH'), 10);
		mi = parseInt(tv.format('mm'), 10);
	}else{
		const d = new Date();
		y = d.getFullYear(); mo = d.getMonth() + 1; da = d.getDate(); h = d.getHours(); mi = d.getMinutes();
	}
	const v = ((y % 100) * 100000000) + (mo * 1000000) + (da * 10000) + (h * 100) + mi;
	return v % 2147483647;
}

// 种子来源归一(灵棋同款三态):手动原样(空回落 0)/ 时间 = 占时种子 / 随机 = 当场取一段真随机记录
export function resolveLingqianSeed(seedMode, manualSeed, fields){
	if(seedMode === 'manual'){ return `${manualSeed === undefined || manualSeed === null || `${manualSeed}`.trim() === '' ? 0 : manualSeed}`; }
	if(seedMode === 'time_seed'){ return `t-${computeTimeSeed(fields)}`; }
	return newEntropySeed(LINGQIAN_ENTROPY_BYTES);
}

// 求签经过的一句话:「第 3 轮得第二十三签(前两轮未得圣筊,放回重求)· 圣筊 圣筊 圣筊」
export function roundsSummary(rounds, cnNo){
	const rs = Array.isArray(rounds) ? rounds : [];
	if(!rs.length){ return ''; }
	const last = rs[rs.length - 1];
	const noText = typeof cnNo === 'function' ? cnNo(last.no) : `第${last.no}签`;
	const throwsText = last.throws.map((f)=>(JIAO_FACES[f] ? JIAO_FACES[f].label : f)).join(' ');
	const head = rs.length > 1 ? `第 ${rs.length} 轮得${noText}(前 ${rs.length - 1} 轮未得圣筊,签放回重求)` : `得${noText}`;
	return throwsText ? `${head} · 掷筊:${throwsText}` : head;
}
