// 六爻装卦表「状态」一格的唯一判据与次序:页面装卦表(LiuYaoBoard)与 AI 快照(guazhan/main/snapshot)同用。
// 此前两处各写一份 —— 快照固定只标 长生 / 帝旺 / 绝,不认「长生用法」(缺省十二宫全用,页面标沐浴 / 冠带… 快照不标),
// 也没有暗动、余气强与月破的「当月 / 长期」,AI 读到的状态比页面少。
// tone 供页面上色(danger / accent / jade / muted,页面自有色板);快照只取文字 t。
const KEY_FOUR = ['长生', '帝旺', '墓', '绝'];
export function liuyaoStatusTags(y, settings){
	const out = [];
	if(!y){ return out; }
	const s = settings || {};
	if(y.yuePo){ out.push({ t: `月破${s.yuepoMode === 'always' ? '·长期' : '·当月'}`, tone: 'danger', title: (y.yuepoDetail && y.yuepoDetail.note) || '' }); }
	if(y.xunKong){ out.push({ t: y.voidKind || '旬空', tone: y.voidKind === '真空' ? 'danger' : 'accent', title: y.zhenKongJue || '' }); }
	if(y.ruMu){ out.push({ t: '入墓', tone: 'accent' }); }
	// 十二长生:受「长生用法」控制(off 不显 / four 只生旺墓绝 / full12 全十二宫;缺省 full12,与设置缺省同档)
	const csUse = s.changshengUse || 'full12';
	if(csUse !== 'off' && y.changsheng && (csUse === 'full12' || KEY_FOUR.indexOf(y.changsheng) >= 0)){
		const tone = (y.changsheng === '长生' || y.changsheng === '帝旺') ? 'jade' : (['墓', '绝', '死', '病'].indexOf(y.changsheng) >= 0 ? 'danger' : 'muted');
		out.push({ t: y.changsheng, tone });
	}
	if(y.anDong === '暗动'){ out.push({ t: '暗动', tone: 'jade' }); }
	(y.sanCeng || []).forEach((t)=>{ if(t === '岁破' || t === '日破'){ out.push({ t, tone: 'danger' }); } });
	if(y.yuqiStrong){ out.push({ t: '余气强', tone: 'jade' }); }
	return out;
}
