// 通书择日 AI 快照 builder（纯函数）。按流派分派；随各法实现逐步补全。
import { TONGSHU_SCHOOL_MAP } from './tongshuSchools.js';
import { parseDateParts, civilJdnOfDateStr } from '../bazi/dateStrSafe.js';
import { civilMonthDays, civilJdnOfYmd } from '../utils/civilCalendar.js';
import { buildHuangliDay } from './huangliDay.js';
import { yongshiVerdict } from './tongshuData.js';
import { donggongDay } from '../tongshu/donggong.js';
import { qimenDieShuDay } from '../tongshu/qimenDieShu.js';
import { sanyuanLiexiuDay, sanyuanYearPoints } from '../tongshu/sanyuanLiexiu.js';
import { wutuForDate, wutuMonth } from '../tongshu/wutu.js';
import { xuankongForHour, xuankongDay } from '../tongshu/xuankong.js';

// 各法 section builder 注册表（tasks 13/14 各法模块经 registerTongshuSection 接线）。
const SECTION_BUILDERS = { qimen: null, sanyuanliexiu: null, wutu: null, sanyuan: null };
export function registerTongshuSection(school, fn) {
	if (school in SECTION_BUILDERS) { SECTION_BUILDERS[school] = fn; }
}

// 日期串经单源拆(年带符号、1–5 位;公元前不会拆成 NaN)
function parseYmd(ymd) {
	const p = parseDateParts(ymd);
	return p ? { y: p.year, m: p.month, d: p.day } : { y: NaN, m: NaN, d: NaN };
}

function donggongSection(settings, ymd) {
	const { y, m, d } = parseYmd(ymd);
	const r = donggongDay({ y, m, d });
	const lines = [];
	lines.push(`日干支：${r.dayGZ}　${r.monthName}·${r.jianchu}${r.zhi}日`);
	if (settings && settings.event) {
		const yv = yongshiVerdict(buildHuangliDay(y, m, d), settings.event);
		lines.push(`用事「${settings.event}」：${yv.level === 'yi' ? `通书宜（宜 ${yv.hits.join('、')}）`
			: (yv.level === 'ji' ? `通书忌（忌 ${yv.hits.join('、')}）`
				: (yv.level === 'conflict' ? `通书宜忌相冲（命中 ${yv.hits.join('、')}）——按凶优先`
					: '通书无明确宜忌，参酌董公断语与建除'))}`);
	}
	lines.push(`综断：${r.verdict.text}`);
	if (r.jinshen.hit) { lines.push(`⚠ 金神七煞：${r.jinshen.full}值日，切不可犯（三吉星亦不能解）`); }
	if (r.sanxing) { lines.push(`三吉星：${r.sanxing}值日（最吉，能解凶星）`); }
	lines.push(`三煞方：${r.sansha.dir || '—'}（${(r.sansha.zhi || []).join('')}${r.sansha.ju ? '·' + r.sansha.ju : ''}）忌修造动土`);
	lines.push(`董公断语：${r.text}`);
	if ((r.notes || []).length) { lines.push(`节气：${r.notes.join('；')}`); }
	return lines;
}

// 第三参 ui(可选):页面把当前选中时辰传入({hour});挂载/无头缺省 → 玄空档自动优选
// (与页面无选中时的默认口径一致)。此前玄空段写死午时,与页面所选时辰口径分叉。
// 本月逐日表(候选段):只有确有月表的两派产段(董公=建除+金神七煞/三吉星+用事宜忌;
// 天元乌兔=逐日值星 + 太阳/太阴日),其余派返回空数组 → 不产段。与页面中栏同源同函数。
function monthTableSection(settings, ymd) {
	const { y, m, d } = parseYmd(ymd);
	if (!y || !m || !d) { return []; }
	const out = [];
	try{
		if (settings.school === 'donggong') {
			// 本月真实存在的日号(民用历单源:1500-02 有 29 日,1582-10 没有 5–14 日;与页面中栏同源)
			const rows = [];
			for (const d of civilMonthDays(y, m)) {
				const r = donggongDay({ y, m, d });
				const yv = settings.event ? yongshiVerdict(buildHuangliDay(y, m, d), settings.event) : null;
				const tag = yv ? (yv.level === 'yi' ? '宜' : (yv.level === 'ji' ? '忌' : (yv.level === 'conflict' ? '冲' : '—'))) : '';
				rows.push(`${String(d).padStart(2, ' ')}日 ${r.dayGZ} ${r.jianchu}${r.zhi}`
					+ `${r.jinshen && r.jinshen.hit ? '·金神七煞' : ''}${r.sanxing ? '·' + r.sanxing : ''}`
					+ `${tag ? '·用事' + tag : ''}`);
			}
			if (rows.length) {
				out.push('[本月逐日表]');
				out.push(`口径：董公 · ${y}年${m}月（建除 + 金神七煞/三吉星${settings.event ? ' + 用事「' + settings.event + '」宜忌' : ''}）`);
				rows.forEach((l)=> out.push(l));
			}
		}else if (settings.school === 'wutu') {
			// 🔴 与页面同参:wutuMonth 走的是「含该日的农历月」(自朔日起),传 d=1 会在朔日前的日子取到上一个农历月。
			const M = wutuMonth({ y, m, d }) || {};
			const rows = (M.rows || []).map((r)=>(
				`${r.ymd || ''} ${r.dayGZ || ''} ${r.star}（${r.jx === 'good' ? '吉' : '凶'}${r.isSun ? '·太阳日' : (r.isMoon ? '·太阴日' : '')}）`
			));
			if (rows.length) {
				out.push('[本月逐日表]');
				out.push(`口径：天元乌兔 · 含 ${ymd} 的农历月逐日值星（自朔日起）`);
				rows.forEach((l)=> out.push(l));
			}
		}
	}catch(e){ return []; }
	return out;
}

export function buildTongshuSnapshotText(settings, ymd, ui) {
	if (!settings || !ymd) { return ''; }
	const school = TONGSHU_SCHOOL_MAP[settings.school] || {};
	const lines = [];
	lines.push('[通书择日]');
	lines.push(`流派：${school.label || settings.school}`);
	// 只有声明 needs.event 的流派(董公)左栏才有「用事」;其余四派此前仍写出厂缺省「嫁娶」进 AI 真值。
	if (school.needs && school.needs.event) { lines.push(`用事：${settings.event || '—'}`); }
	lines.push(`用事日期：${ymd}`);

	lines.push('');
	if (settings.school === 'donggong') {
		lines.push(...donggongSection(settings, ymd));
	} else {
		const fn = SECTION_BUILDERS[settings.school];
		lines.push(...(fn ? fn(settings, ymd, ui || {}) : ['（该流派待实现）']));
	}

	// 各流派「本月逐日表」候选段:董公中栏有「本月逐日值日」(建除 + 金神七煞/三吉星 +
	// 所选用事宜忌)、天元乌兔有「本月逐日值星」,快照此前只写所选那一日 —— AI 看不到同月其它日的优劣,
	// 也就无法据快照回答「这个月还有哪天更合适」。按裁决作**默认关候选段**(段名已登记 preset 与 DEFAULT_OFF)。
	const monthLines = monthTableSection(settings, ymd);
	if (monthLines.length) {
		lines.push('');
		lines.push(...monthLines);
	}

	lines.push('');
	lines.push('[方法说明]');
	lines.push(`${school.note || ''}`);
	lines.push('通书择日须与老黄历日课、坐向、主事年命合参。');
	return lines.join('\n');
}

// —— 各法 section 注册（董公在 buildTongshuSnapshotText 内直连；其余在此登记）——
registerTongshuSection('qimen', (settings, ymd)=>{
	const { y, m, d } = parseYmd(ymd);
	const r = qimenDieShuDay({ y, m, d });
	const lines = [`日干支：${r.dayGZ}（裴晋公叠数法·出行择时）`];
	lines.push(`出行吉时：${r.bestHours.join('、') || '（本日无吉时，宜静守）'}`);
	// 补「解」句(row.jie,右栏渲染有快照无)。
	r.rows.forEach((row)=>{ lines.push(`${row.hourZhi}时(${row.range})：叠数${row.sum}·${row.jx}${row.shi ? '　' + row.shi : ''}${row.jie ? '　解：' + row.jie : ''}`); });
	return lines;
});

registerTongshuSection('sanyuanliexiu', (settings, ymd)=>{
	const { y, m, d } = parseYmd(ymd);
	const r = sanyuanLiexiuDay({ y, m, d });
	const USE_FIELDS = ['建宅', '安葬', '修造', '造命'];
	const useField = USE_FIELDS.includes(settings.liexiuUse) ? settings.liexiuUse : '建宅';
	const lines = [];
	if (r.hitStars.length) {
		r.hitStars.forEach((s)=>{
			lines.push(`⭐ 天帝加临（${s.hitInfo}）·制煞解厄百事吉`);
			USE_FIELDS.forEach((k)=>{ if (s[k]) { lines.push(`　${k}：${s[k]}`); } });
		});
	} else {
		lines.push('本日非天帝加临（古法只有天帝以节气定日：芒种后四日、大雪后三日；其余十五曜须按七政星历另算）。');
		// 补最近加临与全年加临清单(中栏渲染有快照无;与页面同引擎 sanyuanYearPoints 重推)。
		try {
			const points = sanyuanYearPoints(y);
			const allPts = [...sanyuanYearPoints(y - 1), ...points, ...sanyuanYearPoints(y + 1)];
			const base = civilJdnOfYmd(y, m, d);   // 民用历日序数(跨改历不多算 10 天)
			let nearest = null;
			allPts.forEach((pt)=>{
				const diff = civilJdnOfDateStr(pt.ymd) - base;
				if (!nearest || Math.abs(diff) < Math.abs(nearest.diff)) { nearest = { ...pt, diff }; }
			});
			if (nearest) {
				lines.push(`最近天帝加临：${nearest.ymd}（${nearest.info}，${nearest.diff === 0 ? '即今日' : (nearest.diff > 0 ? `${nearest.diff} 天后` : `${-nearest.diff} 天前`)}）`);
			}
			if (points.length) {
				lines.push(`${y} 年天帝加临日：${points.map((pt)=> `${pt.ymd}（${pt.info}）`).join('、')}`);
			}
		} catch (e) { /* 引擎异常不阻断其余行 */ }
	}
	lines.push(`用事类：${useField} —— 十六吉曜该用事断语：`);
	r.stars.forEach((s)=>{ if (s[useField]) { lines.push(`　${s.name}：${s[useField]}`); } });
	return lines;
});

registerTongshuSection('wutu', (settings, ymd)=>{
	const { y, m, d } = parseYmd(ymd);
	const r = wutuForDate({ y, m, d });
	const M = wutuMonth({ y, m, d });
	const lines = [];
	if (r) {
		lines.push(`日干支：${r.dayGZ}（农历${r.dayInMonth}日）`);
		lines.push(`乌兔值星：${r.star}（${r.jx === 'good' ? '吉' : '凶'}）${r.isSun ? '·太阳值日上吉' : (r.isMoon ? '·太阴值日次吉' : '')}`);
	}
	// 补月朔干支(中栏抬头渲染有快照无;逐日值星自朔日起排的锚点)。
	if (M.shuoGZ) { lines.push(`月朔：${M.shuoGZ} 日起排`); }
	lines.push(`本月太阳日：${M.sunDays.map((x)=> x.dayGZ).join('、') || '—'}`);
	lines.push(`本月太阴日：${M.moonDays.map((x)=> x.dayGZ).join('、') || '—'}`);
	return lines;
});

registerTongshuSection('sanyuan', (settings, ymd, ui)=>{
	const { y, m, d } = parseYmd(ymd);
	const D = xuankongDay({ y, m, d }, settings.mingYear);
	const lines = [];
	lines.push(`日课四柱：年${D.year.gz}(${D.year.gua}·${D.year.wxNum}·${D.year.yun}运) 月${D.month.gz}(${D.month.gua}·${D.month.wxNum}·${D.month.yun}运) 日${D.day.gz}(${D.day.gua}·${D.day.wxNum}·${D.day.yun}运)`);
	if (D.ming) { lines.push(`主事仙命：${D.ming.gz}（${D.ming.gua}·${D.ming.wxNum}）`); }
	lines.push(`宜用时辰（上吉+）：${D.bestHours.join('、') || '（本日无上吉时）'}`);
	// 此前写死午时 → 用户在页面选了别的时辰,AI 读到的却是午时日课(真值口径分叉)。
	// 现与页面同口径:所选时辰优先,未选自动优选(首个吉时,无则首行);另补格局注与日对仙命五机。
	const rows = Array.isArray(D.rows) ? D.rows : [];
	const autoRow = rows.find((x)=> x && x.level && x.level.jx === 'good') || rows[0];
	const hz = (ui && ui.hour) || (autoRow ? autoRow.hourZhi : '午');
	const full = xuankongForHour({ y, m, d, hourZhi: hz }, settings.mingYear);
	lines.push(`所选时辰日课（${hz}时）：${full.level.name}（时对日${full.wuji.timeVsDay || '—'}/月对日${full.wuji.monthVsDay || '—'}/年对日${full.wuji.yearVsDay || '—'}）${full.geju ? '·' + full.geju.name : ''}`);
	if (full.geju && full.geju.note) { lines.push(`格局注：${full.geju.note}`); }
	if (D.ming && full.dayVsMingRel) { lines.push(`日对仙命：${full.dayVsMingRel}`); }
	lines.push('坐向卦须六十四卦天圆图（源未载 24 山→64 卦，本法从缺）。');
	return lines;
});

export default buildTongshuSnapshotText;
