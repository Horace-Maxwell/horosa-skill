// 演禽「演法」AI 快照:把右栏演法结果(起禽四禽/择日值日/占卜我彼/投胎 + 当前流派)
// 序列化成文本,追加到 xianqin 挂载快照,供 AI 分析/导出消费(单一真值源=引擎+store,所见即所得)。
import { Solar } from 'lunar-javascript';
import { isLunarJsYearReliable } from '../bazi/lunarDomainGuard.js';
import { DIZHI } from './yanqinConst.js';
import { castQinChart, monthQin, toutaiDu, qinKeByWuxing, wuxingOfMansion } from './yanqinEngine.js';
import { resolveWoBi, resolveYanqinSettings, yanqinSchoolLabel, SANSUO_NOTE } from './yanqinSchools.js';
import { getYanqinSettings, getYanqinInputs } from './yanqinStore.js';
import { chaiziChart, STROKE_TO_YAO } from './chaiziEngine.js';
import { sanjiu, xiangXing, XIUYAO_IDX } from './xiuyaoEngine.js';
import { ZHIRI_JIXIONG } from './yanqinData.js';

function mod(n, m) { return ((n % m) + m) % m; }
const KE_TEXT = { meWin: '我克彼→吉(我胜)', theyWin: '彼克我→凶(彼胜)', meSheng: '我生彼→泄', theySheng: '彼生我→受助', peace: '比和→相持' };

// 拆字 / 宿曜两段:给了输入才出(子页是独立起盘,不随出生时间自出)
function chaiziLines(inp) {
	if (!inp || !(Number(inp.num) >= 1)) { return ''; }
	const strokes = `${inp.strokes || ''}`.split(/[,，、\s]+/).map((x) => x.trim()).filter(Boolean);
	const yaos = strokes.map((x) => STROKE_TO_YAO[x]).filter(Boolean);
	const r = chaiziChart(Number(inp.num), yaos);
	return `[演法·拆字]\n报数 ${Number(inp.num)}${strokes.length ? `、笔顺 ${strokes.join('')}` : ''} → 遇星(彼)${r.yuXing.name}、主星(我)${r.zhuXing.name}${r.liuXing.length ? `;流星 ${r.liuXing.map((x) => x.name).join('→')}` : ''}`;
}
function xiuyaoLines(inp) {
	if (!inp || XIUYAO_IDX[inp.ming] === undefined) { return ''; }
	const sj = sanjiu(inp.ming);
	const xx = XIUYAO_IDX[inp.other] !== undefined ? xiangXing(inp.ming, inp.other) : null;
	const rel = xx ? `;对方本命宿 ${inp.other} → 相性 ${xx.key ? `${xx.key}(${xx.meaning})` : `距 ${xx.distance} 宿(${xx.meaning})`}` : '';
	return `[演法·宿曜]\n本命宿 ${sj.ming}(用户指定)· 业 ${sj.ye} · 胎 ${sj.tai}${rel}`;
}

const HUOYAO_CN = { off: '不用活曜', fanqin: '活曜取番禽系', fanqin2: '活曜取翻禽系' };

// payload = parseFieldsDateTime 结果 {year,month,day,hour,...}
// override(可选):这一张盘临时指定的演法口径与子页输入(挂载齿轮 / 无头覆盖):
//   school / woBi / xunOffset / monthVerse / huoYaoVariant / sansuo / qinWuxing —— 没给的跟页面当前设置(resolveYanqinSettings);
//   chaizi:{ num, strokes } / xiuyao:{ ming, other } —— 没给的取右栏子页本次亲手填的(getYanqinInputs),都没有就不出这两段。
export function buildYanqinYanfaSnapshot(payload, override) {
	// 全年份域:年可为公元前(负,无 0 年);旧 `year > 0` 把 BC 演法快照整段吞成 ''。
	if (!payload || !Number.isFinite(payload.year) || payload.year === 0) { return ''; }
	const ov = override && typeof override === 'object' ? override : {};
	const s = resolveYanqinSettings(getYanqinSettings(), ov);
	const inputs = getYanqinInputs();
	const hourBranch = Math.floor((((payload.hour || 0) + 1) % 24) / 2);
	// 农历月(月禽/投胎):域外(BC/万年后)由调用方经远程桥注入 payload.lunarMonth(lunar-js 域外静默错);
	// 域内走 lunar-js;两者皆缺则退公历月兜底不崩。
	let lunarMonth = (payload.lunarMonth && payload.lunarMonth > 0) ? payload.lunarMonth : payload.month;
	if (!(payload.lunarMonth > 0) && isLunarJsYearReliable(payload.year)) {
		try { lunarMonth = mod(Math.abs(Solar.fromYmd(payload.year, payload.month, payload.day).getLunar().getMonth()) - 1, 12) + 1; } catch (e) { /* fallback */ }
	}
	const cast = castQinChart(payload.year, payload.month, payload.day, hourBranch, { useXun: s.xunOffset, huoYaoVariant: s.huoYaoVariant });
	if (!cast || !cast.dayQin) { return ''; }
	const mq = monthQin(payload.year, lunarMonth, s.monthVerse);
	const di = ZHIRI_JIXIONG.find((x) => x.head === cast.dayQin.name[0]) || {};
	const r = resolveWoBi(s);
	const ent = { shi: cast.hourQin, fan: cast.fanQin, dao: cast.daoJiang ? cast.daoJiang.zhuJiang : null };
	const me = ent[r.me]; const they = ent[r.they];
	// 我彼胜负按当前流派的禽星五行口径(std 七政 / wangfu 汪绂重配)判——与页面
	// YanQinBranchPanel 同传 s.qinWuxing;此前无头恒按七政,汪绂派页面与快照胜负可分叉。
	const ke = (me && they) ? KE_TEXT[qinKeByWuxing(wuxingOfMansion(me, s.qinWuxing), wuxingOfMansion(they, s.qinWuxing))] : '—';
	const bird = toutaiDu(lunarMonth, hourBranch);
	const school = yanqinSchoolLabel(s);
	const lines = [
		`[演法·流派]\n${school};${r.note};月禽口诀${s.monthVerse}版、旬头位移${s.xunOffset ? '加' : '不加'}、${HUOYAO_CN[s.huoYaoVariant] || s.huoYaoVariant}、禽星五行${s.qinWuxing === 'wangfu' ? '汪绂重配' : '七政'}`,
		`[演法·起禽]\n${cast.ganzhi}日 · ${cast.yuan}元${cast.jiang}将 · ${cast.weekday}曜;年禽${cast.yearQin.name}、月禽${mq.name}、日禽${cast.dayQin.name}、时禽${cast.hourQin.name}、翻禽${cast.fanQin.name}${cast.daoJiang ? '、倒将' + cast.daoJiang.zhuJiang.name : ''}${cast.huoYao ? '、活曜' + cast.huoYao.name : ''}`,
		`[演法·择日]\n值日宿 ${cast.dayQin.name}(${di.nature || '—'});宜${di.yi || '—'}/忌${di.ji || '—'}`,
		`[演法·占卜]\n三传:日${cast.dayQin.name}/时${cast.hourQin.name}/翻${cast.fanQin.name};我${me ? me.name : '—'}/彼${they ? they.name : '—'} → ${ke}${SANSUO_NOTE[s.sansuo] ? `;${SANSUO_NOTE[s.sansuo]}` : ''}`,
		`[演法·投胎]\n农历${lunarMonth}月${DIZHI[hourBranch]}时 → ${bird}`,
		chaiziLines(ov.chaizi || inputs.chaizi),
		xiuyaoLines(ov.xiuyao || inputs.xiuyao),
	].filter(Boolean);
	return lines.join('\n');
}
