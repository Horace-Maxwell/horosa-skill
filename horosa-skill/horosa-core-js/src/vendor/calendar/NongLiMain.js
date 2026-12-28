
import { jieqiDeltaText } from '../utils/jieqiDelta.js';
import { leapPrefix } from '../utils/lunarText.js';













import {Week} from '../msg/types.js';

import { yearMonthKey, monthDayLabel, datePartOf, dateKeyOfStr } from '../bazi/dateStrSafe.js';
import { moonQuartersOfDays } from '../utils/moonPhaseDays.js';

// 日干支五行着色（与八字模块同色变量 --horosa-bazi-*）。农历网格 dayExtra 用。
const GAN_WX = { 甲: 'wood', 乙: 'wood', 丙: 'fire', 丁: 'fire', 戊: 'earth', 己: 'earth', 庚: 'metal', 辛: 'metal', 壬: 'water', 癸: 'water' };
const ZHI_WX = { 子: 'water', 丑: 'earth', 寅: 'wood', 卯: 'wood', 辰: 'earth', 巳: 'fire', 午: 'fire', 未: 'earth', 申: 'metal', 酉: 'metal', 戌: 'earth', 亥: 'water' };

// 格子里的月相记号(● ◐ ○ ◑ 由样式画)
const PHASE_CLASS = { 朔: 'is-new', 上弦: 'is-first', 望: 'is-full', 下弦: 'is-last' };

// AI 导出/挂载快照 builder（纯函数,jest 直测）。四同步:段头须与 aiExport preset('calendar') 逐字一致。
// 月历行只收与 days[0] 同月的项(days 可能带下月补位);字段均后端真值直引,不在前端重算。
export function buildNongliSnapshotText(state){
	const st = state || {};
	const days = Array.isArray(st.days) ? st.days : [];
	const lines = [];
	const monthOf = (d)=>{
		const birth = `${d && d.birth ? d.birth : ''}`;
		return yearMonthKey(birth);   // 民用日期串单源(公元前 / 五位年不切错位)
	};
	const dayOf = (d)=>{
		const birth = `${d && d.birth ? d.birth : ''}`;
		return monthDayLabel(birth);
	};

	const queryMonth = st.date && st.date.format ? st.date.format('YYYY-MM') : (days[0] ? monthOf(days[0]) : '');
	lines.push('[起盘信息]');
	if(queryMonth){ lines.push(`查询月份：${queryMonth}`); }
	if(st.date && st.date.zone !== undefined && st.date.zone !== null && `${st.date.zone}` !== ''){
		lines.push(`时区：${utcZoneText(st.date.zone)}`);   // zone 形如 +08:00(或小时数 8),此前拼成「东+08:00区」
	}
	if(st.lon){ lines.push(`历算经度：${st.lon}`); }

	const zone = st.date ? st.date.zone : null;
	let phases = {};
	if(days.length){
		const curMonth = monthOf(days[0]);
		const rows = days.filter((d)=>d && monthOf(d) === curMonth);
		phases = rows.length ? moonQuartersOfDays(datePartOf(rows[0].birth), datePartOf(rows[rows.length - 1].birth), zone) : {};
		if(rows.length){
			lines.push('');
			lines.push('[当月月历]');
			lines.push('| 公历 | 星期 | 农历 | 日干支 | 节气/朔望 |');
			lines.push('| --- | --- | --- | --- | --- |');
			rows.forEach((d)=>{
				let nl = `${d.day || ''}`;
				if(d.dayInt === 1){
					nl = `${leapPrefix(d)}${d.month || ''}${d.day || ''}`;
				}
				const notes = [];
				if(d.jieqi){ notes.push(`${d.jieqi} ${d.jieqiTime || ''}`.trim()); }
				if(d.moonTime){ notes.push(`朔 ${d.moonTime}`); }   // 历法服务只随日子给合朔(历代历书初一不在实朔当天时,落在初二 / 三十)
				const ph = phases[datePartOf(d.birth)];
				if(ph){ notes.push(`${ph.name} ${ph.time}`); }
				lines.push(`| ${dayOf(d)} | ${Week[`${d.dayOfWeek}`] || ''} | ${nl} | ${d.dayGanZi || ''} | ${notes.join('；')} |`);
			});
		}
	}

	const sel = st.dateSelected;
	if(sel && sel.birth){
		lines.push('');
		lines.push('[选中日详情]');
		lines.push(`公历：${sel.birth.split(' ')[0]} ${Week[`${sel.dayOfWeek}`] || ''}`);
		const selMonth = `${leapPrefix(sel)}${sel.month || ''}`;
		lines.push(`农历：${sel.year || ''}年${selMonth}${sel.day || ''}`);
		if(sel.yearNaying){ lines.push(`年纳音：${sel.yearNaying}`); }
		lines.push(`干支：${sel.yearJieqi || ''}年 ${sel.monthGanZi || ''}月 ${sel.dayGanZi || ''}日 ${sel.time || ''}时`);
		if(sel.jiedelta || sel.chef){ lines.push(`节候：${[jieqiDeltaText(sel), sel.chef].filter(Boolean).join('，')}`); }
		if(sel.jieqi){ lines.push(`节气：${sel.jieqi} ${sel.jieqiTime || ''}${sel.jieqiJdn ? `（jdn ${sel.jieqiJdn}）` : ''}`); }
		if(sel.moonTime){ lines.push(`朔：${sel.date || ''} ${sel.moonTime}${sel.moonJdn ? `（jdn ${sel.moonJdn}）` : ''}`); }
		const selDay = datePartOf(sel.birth);
		const selPhase = phases[selDay] || moonQuartersOfDays(selDay, selDay, zone)[selDay];   // 选中的可能是上月补位那几天
		if(selPhase){ lines.push(`${selPhase.name}：${selPhase.time}`); }
		if(sel.qimengYearGua){
			const gua = st.yearGua;
			// 卦名↔释文配对校验:clickDate 里 requestYearGua(异步) 与 saveAISnapshot
			// 同步背靠背,首版快照曾拼出「新卦名+旧卦释文」错配对;网络静默失败(requestYearGua 的
			// 空载荷守卫 return 不 setState)时第二版纠正不发生,错配恒留。释文只在与当前卦名配对
			// (guaName 随取数落档)时才拼;不配对=只出卦名,缺比错好。
			const descOk = gua && gua.desc && gua.guaName === sel.qimengYearGua;
			lines.push(`奇门年卦：${sel.qimengYearGua}${descOk ? `（${gua.desc}）` : ''}`);
		}
	}

	if(lines.length <= 1){
		return '';
	}
	lines.push('');
	lines.push('[方法说明]');
	lines.push('月干支：以当天正午12点是否已跨节气决定归属月。');
	lines.push('年柱口径：干支年以节气（立春）为界；农历年月日以朔望月与置闰为准，两者并列显示。');
	lines.push('节气/朔望时刻为该历算经度下的真时刻；jdn 为对应儒略日数。上弦、望、下弦按日月黄经差 90°、180°、270° 求得，准到分（公历 1583～9999 年）。');
	return lines.join('\n');
}

// 时区文本:'+08:00' → 'UTC+08:00';小时数 8 / '8' / -5.5 → 'UTC+08:00' / 'UTC-05:30'
export function utcZoneText(zone){
	if(zone === undefined || zone === null || `${zone}` === ''){ return 'UTC'; }
	const str = `${zone}`.trim();
	if(/^[+-]\d{2}:\d{2}$/.test(str)){ return `UTC${str}`; }
	const n = Number(str);
	if(!Number.isFinite(n)){ return `UTC${str}`; }
	const sign = n < 0 ? '-' : '+';
	const abs = Math.abs(n);
	const hh = `${Math.floor(abs)}`.padStart(2, '0');
	const mm = `${Math.round((abs - Math.floor(abs)) * 60)}`.padStart(2, '0');
	return `UTC${sign}${hh}:${mm}`;
}
