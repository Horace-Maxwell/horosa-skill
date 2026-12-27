// perfFlags.js —— 流畅度优化项的独立开关(默认全开,调用时读取)。
//
// 每项优化只动「时机/调度」不动「内容/语义」,但仍各配 kill-switch:现场发现异常时
// 单项关闭立即回到旧行为,无需回滚代码。关闭方法(控制台执行后刷新):
//   safeLocalStorageSet('horosa.perf.lazySnapshot', '0')   // 快照惰性构建
//   safeLocalStorageSet('horosa.perf.ziweiRulesCache', '0')// 紫微 rules 会话缓存
//   safeLocalStorageSet('horosa.perf.chartDrawGuard', '0') // 图面重绘签名守卫
//   safeLocalStorageSet('horosa.perf.chartSCU', '0')       // 盘面重组件 shouldComponentUpdate
//   safeLocalStorageSet('horosa.perf.hookRaf', '0')        // 排盘 hook rAF 化
//   safeLocalStorageSet('horosa.perf.freezeInactiveTabs','0')// 冻结非激活 TabPane 重渲(顶层技法页签)
//   safeLocalStorageSet('horosa.perf.freezeSubTabs','0')   // R4-B1:冻结非激活【子页签】重渲(FreezeSubTab)
//   safeLocalStorageSet('horosa.perf.subTabDeferMount','0')// R4-B1:子页签「从未激活过则延迟首次渲染」
//   safeLocalStorageSet('horosa.perf.freezeTabPanes','0')  // 统一页签件:收起的页签先不跟着重渲,空闲时补齐(关=每次都跟着重渲)
//   safeLocalStorageSet('horosa.perf.tabSwitchBatch','0')  // 切子页签时「换页 + 记住停在哪页」并成一次渲染(关=先后渲两次)
//   safeLocalStorageSet('horosa.perf.riziWarmDirect','0')  // 日子馆:这一年的日课已在手时当场出榜,不先垫一拍「计算中」(关=每次都垫)
//   safeLocalStorageSet('horosa.perf.sanshiLeadingRecalc','0')// 三式合一:单次改动当场重算,只有连着来的才合并(关=每次先等 28ms)
//   safeLocalStorageSet('horosa.perf.idbBudgetLedger','0') // 本地结果缓存按内存账本核对容量(关=每次写完把整库读一遍)
//   safeLocalStorageSet('horosa.perf.guolaoPrewarmChain','0')// 七政:改动那一刻就把命盘 / 流年盘 / 判读规则接着取(关=只预热流年盘,命盘与规则等主盘回来再取)
//   safeLocalStorageSet('horosa.perf.guolaoSharedChart','0')// 七政盘缓存只存一份、页面只读共用(关=写入 / 读出 / 换罗计各深拷贝一份)
//   safeLocalStorageSet('horosa.perf.chart3dFirstSettle','0')// 3D 星盘刚打开时右栏高度与当日升落当场补齐(关=各等 80 / 220ms)
//   safeLocalStorageSet('horosa.perf.requestDedupe', '0')  // 计算请求 去重+短TTL缓存
//   safeLocalStorageSet('horosa.perf.techniqueCache', '0') // L2 技法结果缓存(10min,来回拨参数≈0)
//   safeLocalStorageSet('horosa.perf.idleWarmQueue', '0')  // 就绪后空闲预热队列(chunk/引擎/数据)
//   —— 以下九项为「点时间→出盘极速化」大修(2026-07) ——
//   safeLocalStorageSet('horosa.perf.fieldsFastCommit', '0')      // chartFree 页 fields 先行提交(快车道)
//   safeLocalStorageSet('horosa.perf.prewarmRequests', '0')       // 非快车道页并行预热请求集
//   safeLocalStorageSet('horosa.perf.silentTechniquePanels', '0') // 技法面板请求 silent+keep-stale(关=旧全屏 Spin)
//   safeLocalStorageSet('horosa.perf.ziweiLocalFirst', '0')       // 紫微默认本地引擎(关=旧 Java 默认)
//   safeLocalStorageSet('horosa.perf.leadingDebounce', '0')       // 主盘时间防抖 leading 立发(关=纯 trailing 180ms)
//   safeLocalStorageSet('horosa.perf.sharedNativeModel', '0')     // native 技法 center/aux 共享模型 memo
//   safeLocalStorageSet('horosa.perf.singleTriggerPredictive','0')// PD/ZR hook+didUpdate 同签名去重
//   safeLocalStorageSet('horosa.perf.stepPrefetch', '0')          // 时间步进方向预取
//   safeLocalStorageSet('horosa.perf.stepPrefetchArm', '0')       // R4-B2:选步长/出盘/切页即武装 ±N 步预取(关=只剩步进后预取)
//   safeLocalStorageSet('horosa.perf.stepPrefetchDepth', '2')     // R4-B2:武装深度 ±N(默认 3,合法 0..5,0=等效关)
//   safeLocalStorageSet('horosa.perf.dataWarmTasks', '0')         // R4-B3:排盘后数据层空闲预热(组式)细闸
//   safeLocalStorageSet('horosa.perf.neighborPrefetch', '0')      // R4-B3:分至图年份邻位预取(year±1)
//   safeLocalStorageSet('horosa.perf.speculativePrecompute', '0') // R4-B5:表单编辑期防抖预发同参请求(只暖缓存)
//   safeLocalStorageSet('horosa.perf.optionPrefetch', '0')        // R4-B5:选项 Hamming-1 投机预取(关=零任务)
//   safeLocalStorageSet('horosa.perf.bootChartRestore', '0')      // R4-B8:温启恢复上次的盘(关=启动回空白默认态)
//   safeLocalStorageSet('horosa.perf.bootStaleRestore', '0')      // 温启恢复认得 1~7 天前的盘结果,画上后再核对(关=只认 24 小时内的)
//   safeLocalStorageSet('horosa.perf.chartCloneLite', '0')        // 出盘缓存冻结共享引用(关=每次深拷贝)
//   safeLocalStorageSet('horosa.perf.hoverPrefetch', '0')         // 导航悬停预取 chunk(关=点击才载)
//   safeLocalStorageSet('horosa.perf.netResultCache', '0')        // 请求结果 L3 持久缓存(IndexedDB,跨重启 0 往返)
//   safeLocalStorageSet('horosa.perf.bootGate', '0')              // early 导航后端探活门(关=请求直发,未起时报错重试)
//   safeLocalStorageSet('horosa.perf.bootGateFastRetry', '0')     // 就绪门探活重试 50ms(关=回旧 350ms;壳确认事件两档都即时放行)
//   safeLocalStorageSet('horosa.perf.startupGateFollow', '0')     // 启动遮罩跟着就绪门 / 首张盘撤(关=只按自己的心跳退避撤)
//   safeLocalStorageSet('horosa.perf.bootPythonChart', '0')       // 开机首张盘先向排盘引擎要、正式结果到了再换(关=只等正式结果)
//   safeLocalStorageSet('horosa.perf.requestPriorityLane', '0')   // 后台预取请求带 X-Horosa-Priority 头(引擎侧让用户请求先算;关=永不加头)
//   safeLocalStorageSet('horosa.perf.rsaSessionKey', '0')         // RSA 会话密钥复用(关=每请求重算 2048 位模幂)
//   safeLocalStorageSet('horosa.perf.cryptoV2', '0')              // 响应改会话钥 AES-GCM + WebCrypto 异步解(关=旧 RSA 信封 + 主线程 JS 解)
//   safeLocalStorageSet('horosa.perf.recordStoreFastWrite', '0')  // 记录库写路径:逐记录序列化缓存+装饰排序+缓存对象身份保持(关=整库 stringify/parse 旧路径)
//   safeLocalStorageSet('horosa.perf.sourcesCache', '0')          // AI 分析源列表指纹缓存+引用稳定+单条 O(1) 查找(关=每次全建新数组)
//   safeLocalStorageSet('horosa.perf.agentBatchSelect', '0')      // AI 助手批量建档只在批尾选中末条(关=逐条选中)
//   safeLocalStorageSet('horosa.perf.contextCachePrune', '0')     // AI 源上下文缓存条数上限裁剪(关=缓存只增不减)
//   safeLocalStorageSet('horosa.perf.usageOrderedPreload', '0')   // chunk 预载 / 引擎与数据预热按本机技法使用频次排序(关=写死的概率序)
//   safeLocalStorageSet('horosa.perf.ephemerisLean', '0')         // 星历请求只要页面读得到的块(关=照旧要行运触发与逐日黄经全套)
//   —— 动起来的画面(拖动 / 播放 / 滚动) ——
//   safeLocalStorageSet('horosa.perf.acgSteadyMap', '0')          // 占星地图:时间地图先取后几个月、按节拍换;回到这一页没变就不重画(关=到点才取、每次进来重取)
//   safeLocalStorageSet('horosa.perf.dialReadoutStore', '0')      // 量化盘 90° 盘:拖指针 / 拖环只重画读数(关=每动一下整页重画)
//   safeLocalStorageSet('horosa.perf.dianjiSteadyScroll', '0')   // 典籍阅读器滚动:一帧只重画一次、没变的段落沿用(关=一帧重画几次、每次整卷重造)
//   safeLocalStorageSet('horosa.perf.dianjiTurnSlices', '0')      // 典籍翻卷:先画眼前两屏、其余逐帧补(关=整卷一次画完)
//   safeLocalStorageSet('horosa.perf.pdSpherePlayback', '0')      // 主限天球播放:尾迹一条线用到底、着色程序不重编(关=每帧重建尾迹)
//   safeLocalStorageSet('horosa.perf.personsZoomFrame', '0')      // 人物关系图缩放:一帧画一次、字号没变不改(关=每个滚轮事件改全部名字)
//   safeLocalStorageSet('horosa.perf.railPremount', '0')          // 主盘右栏「行星 / 古典」首张盘画完后闲时先建好(关=点开才建)
//   safeLocalStorageSet('horosa.perf.skyPlaySteady', '0')         // 天文馆与 3D 星盘播放:星历分段接得上、到数据那一帧不停(关=旧取段法)
//   safeLocalStorageSet('horosa.perf.lunarSharedTables', '0')    // 农历库年表 / 节气时刻按年共用(关=换年即整张重推、每个农历对象重建节气)
//   safeLocalStorageSet('horosa.perf.baziLocalFast', '0')        // 八字本地引擎:柱 / 流月历法表记住、流年干支只起一次、结果只复制一次(关=逐格重算 + 两次深拷贝)
//   safeLocalStorageSet('horosa.perf.recordBaselineOnce', '0')   // 记录还原 / 字段构造:缺键初值表一次调用只生成一张(关=每个缺键各生成一整张)
//   safeLocalStorageSet('horosa.perf.fourPillarLazy', '0')       // 四柱的神煞与刑冲合会谁读谁算(关=每起一次四柱都当场算好)
//   safeLocalStorageSet('horosa.perf.zeriLocalFast', '0')        // 择日本地引擎:太乙一刻只起一次四柱、奇门字形归一记住(关=各起一次、逐次替换)
//   safeLocalStorageSet('horosa.perf.settlePacing', '0')          // 连点 / 拖动时间:上一张盘落定就画最新一张(关=停手 180ms 才画)
//   safeLocalStorageSet('horosa.perf.updatingBadgeKeep', '0')     // 「更新中」徽标常驻只切显隐(关=随请求挂载 / 卸载)
//   safeLocalStorageSet('horosa.perf.prefetchAfterNohook', '0')   // 自己重算的页(三式 / 六壬)步进后也预取下一步(关=只在进页时预取)
//   safeLocalStorageSet('horosa.perf.doubleChartStable', '0')     // 双盘:内层数据没换就不重画(关=父层每次重渲都重画)
//   safeLocalStorageSet('horosa.perf.pillarsWithoutLuck', '0')    // 只要四柱 / 农历的取法不算运限表(关=照算照丢)
//   safeLocalStorageSet('horosa.perf.liurengOneDraw', '0')        // 六壬:行年回来后盘上写的干支与岁数没变就不重画(关=行年一回来就整盘再画一遍)
//   safeLocalStorageSet('horosa.perf.liurengBatchMeasure', '0')   // 六壬方盘:文字先全部放好再一起量、一起挪(关=逐个放逐个量)
//   safeLocalStorageSet('horosa.perf.pageStepPrefetch', '0')      // 印占 / 辅盘 / 推运各页按自己的时间轴预取下一步(关=点了才取)
//   safeLocalStorageSet('horosa.perf.optionIntent', '0')          // 鼠标停在一个选项上就先取它的结果(关=点了才取)
// 恢复:对应 key removeItem 或设 '1'。

export function flagEnabled(key){
	try{
		if(typeof window !== 'undefined' && window.localStorage){
			return window.localStorage.getItem(key) !== '0';
		}
	}catch(e){
		// localStorage 不可用时按默认开
	}
	return true;
}

// AI 分析源上下文缓存(IndexedDB context_cache)条数上限裁剪:按写计数触发,超过上限时沿
// updatedAt 索引删最旧(命中记录会被触摸续命)。关=不裁剪,回到「缓存只增不减」的旧行为。
export function contextCachePruneEnabled(){
	return flagEnabled('horosa.perf.contextCachePrune');
}

export function lazySnapshotBuildEnabled(){
	return flagEnabled('horosa.perf.lazySnapshot');
}

export function ziweiRulesCacheEnabled(){
	return flagEnabled('horosa.perf.ziweiRulesCache');
}

export function chartDrawGuardEnabled(){
	return flagEnabled('horosa.perf.chartDrawGuard');
}

export function chartSCUEnabled(){
	return flagEnabled('horosa.perf.chartSCU');
}

export function hookRafEnabled(){
	return flagEnabled('horosa.perf.hookRaf');
}

export function freezeInactiveTabsEnabled(){
	return flagEnabled('horosa.perf.freezeInactiveTabs');
}

// horosa_freeze_subtabs_v1(R4-B1):子页签冻结总闸。
// 关掉 → FreezeSubTab 的 sCU 恒真且不再延迟首渲,回到「技法内所有子面板每次父重渲都跟着重渲」的旧行为。
export function freezeSubTabsEnabled(){
	return flagEnabled('horosa.perf.freezeSubTabs');
}

// horosa_freeze_subtabs_v1 细闸:只管「从未激活过的子页签延迟到首次激活才渲染」。
// 关掉 → 子面板一开始就渲一次(冻结仍生效),用于排查「某面板必须挂载才注册副作用」类问题。
export function subTabDeferMountEnabled(){
	return flagEnabled('horosa.perf.subTabDeferMount');
}

// 统一页签件(XQTabs)里收起的页签:父层重渲时先不跟着渲、不跟着发请求,等眼前这页出完、空闲了再逐个补齐;
// 有人要读快照时当场补齐(utils/stalePanes)。关=所有开过的页签每次都跟着重渲重取(旧行为,改后刷新页面)。
export function freezeTabPanesEnabled(){
	return flagEnabled('horosa.perf.freezeTabPanes');
}

// 切子页签:「换到这一页」与「把停在哪页记进全局状态」并成一次渲染。关=先换页渲一次、再记一次又渲一次(旧行为)。
export function tabSwitchBatchEnabled(){
	return flagEnabled('horosa.perf.tabSwitchBatch');
}

// 日子馆:所选年份的日课已经算过时直接出榜;没算过的年份仍先出「计算中」再算(首扫约半秒)。关=每次都先垫一拍。
export function riziWarmDirectEnabled(){
	return flagEnabled('horosa.perf.riziWarmDirect');
}

// 三式合一重算:手上没有正在等 / 正在跑的那次就当场开跑,同一拍里的多次仍并成一次;连着来的照旧等 28ms 合并。关=每次都等。
export function sanshiLeadingRecalcEnabled(){
	return flagEnabled('horosa.perf.sanshiLeadingRecalc');
}

// 本地结果缓存的容量核对:内存里记每条的大小与写入时间,超了才按最旧先删。关=每次写完把整库连内容读一遍来加总。
export function idbBudgetLedgerEnabled(){
	return flagEnabled('horosa.perf.idbBudgetLedger');
}

// 七政四余:改时间 / 改设置那一刻就把本页的命盘、流年盘、判读规则接着取,不等主盘回来;正式流程到那一段时接在途 / 命中缓存。
// 关=只预热流年盘。
export function guolaoPrewarmChainEnabled(){
	return flagEnabled('horosa.perf.guolaoPrewarmChain');
}

// 七政四余:盘缓存只留一份只读的,页面直接共用;同一份盘、同一罗计口径只换算一次。
// 规则的预取与真请求因此逐字相同(预取的结果用得上)。关=写入、读出、换罗计各深拷贝一份。
export function guolaoSharedChartEnabled(){
	return flagEnabled('horosa.perf.guolaoSharedChart');
}

// 3D 星盘刚打开(含节气页切回 3D 盘):右栏高度挂上就量、当日升落头一次就算,不等「停下来再补」的那一拍;
// 之后改窗口大小 / 拖时刻照旧等停下来。关=头一次也各等 80 / 220ms。
export function chart3dFirstSettleEnabled(){
	return flagEnabled('horosa.perf.chart3dFirstSettle');
}

export function requestDedupeEnabled(){
	return flagEnabled('horosa.perf.requestDedupe');
}

export function techniqueCacheEnabled(){
	return flagEnabled('horosa.perf.techniqueCache');
}

// L3 持久结果缓存(IndexedDB):同参跨会话零网络零 RSA。默认开;置 '0' 一键回退到纯内存 L1/L2。
export function netResultCacheEnabled(){
	return flagEnabled('horosa.perf.netResultCache');
}

export function idleWarmQueueEnabled(){
	return flagEnabled('horosa.perf.idleWarmQueue');
}

// —— 「点时间→出盘极速化」大修(2026-07) 九开关 ——
// 与既有开关同则:默认开、只动时机/调度不动内容语义、单项关闭即回旧行为。

export function fieldsFastCommitEnabled(){
	return flagEnabled('horosa.perf.fieldsFastCommit');
}

export function prewarmRequestsEnabled(){
	return flagEnabled('horosa.perf.prewarmRequests');
}

export function silentTechniquePanelsEnabled(){
	return flagEnabled('horosa.perf.silentTechniquePanels');
}

export function ziweiLocalFirstEnabled(){
	// ⚠️ 本开关是【opt-in】(缺省=关),与其余默认开的开关相反。
	//    2026-07-19:24 例网格对拍已【全绿】(Java 兼容档三键 yearBoundary:lunar_1_1 /
	//    ziweiLunarBasis:calendar / lifeMasterBy:ming_branch,见 ziweiLocalParity.test)=
	//    排盘核心字节证明达成;但「切默认」还差【全响应形状】装配审计(nongli 文本/bazi 块/
	//    顶层兼容字段的本地组装逐字对拍)——审计过前本开关保持 opt-in 且暂无消费者(荷载待接线)。
	try{
		if(typeof window !== 'undefined' && window.localStorage){
			return window.localStorage.getItem('horosa.perf.ziweiLocalFirst') === '1';
		}
	}catch(e){ /* 默认关 */ }
	return false;
}

export function leadingDebounceEnabled(){
	return flagEnabled('horosa.perf.leadingDebounce');
}

export function bootGateEnabled(){
	// 桌面壳 early 导航(前后端启动重叠)时,请求层按目标根探活排队;
	// 关=请求直发(后端未起时走既有报错/重试/离线横幅,行为回到旧序)。
	return flagEnabled('horosa.perf.bootGate');
}

// 就绪门探活重试间隔 50ms(回环拒连探测近零成本;旧 350ms 让首盘平均多等 175ms)。
// 关=回旧 350ms。壳的 horosa:backend-confirmed 事件与之无关:两档都是事件一到立即放行。
export function bootGateFastRetryEnabled(){
	return flagEnabled('horosa.perf.bootGateFastRetry');
}

// 启动遮罩(StartupGate)何时撤:就绪门一放行就立刻复核心跳,首张盘已从本机缓存画出时先让出画面。
// 关=只按遮罩自己的心跳退避(0.3 / 0.6 / 0.9 … 最长 2.5 秒一次),盘早已画好也要等到下一次心跳成功。
export function startupGateFollowEnabled(){
	return flagEnabled('horosa.perf.startupGateFollow');
}

// 响应加解密 v2:请求头声明能力(X-Horosa-Crypto: gcm1),服务端用请求里已协商的会话钥做 AES-128-GCM
// (免每响应 RSA 私钥运算),前端用浏览器原生 WebCrypto 异步解、不占主线程。关=服务端回旧 RSA 信封(Encrypted: 1)。
// 依赖会话钥复用(rsaSessionKey 关时本能力自动不声明)与 crypto.subtle 在场。
export function cryptoV2Enabled(){
	return flagEnabled('horosa.perf.cryptoV2');
}

export function rsaSessionKeyEnabled(){
	// 9999 请求体加密的 AES 钥+RSA 密文会话内复用(每会话一次 2048 位模幂,
	// 旧式=每请求一次、主线程)。关=逐请求随机钥(字节行为回旧)。Java 侧零改动。
	return flagEnabled('horosa.perf.rsaSessionKey');
}

// 命盘/事盘记录库写路径的纯 CPU 优化(储存字节与旧路径恒等):
//   ① 逐记录序列化缓存(WeakMap<记录对象, JSON 串>):一次写只序列化新建/合并的 1-2 条,其余记录直接拼串;
//   ② 排序装饰-排序-去装饰:每记录 Date.parse 一次(旧比较器每次比较各 parse 两次);
//   ③ 写后缓存对象身份保持:未触碰记录跨写仍是同一对象(读缓存共享引用契约不变)。
// 关=回到整库 JSON.stringify + JSON.parse(text) 全量路径;失败/quota 分支两态同码。
export function recordStoreFastWriteEnabled(){
	return flagEnabled('horosa.perf.recordStoreFastWrite');
}

// AI 分析「可挂载源」列表(listAnalysisSources)指纹缓存:按记录指纹复用 entry 对象、
// 记录集无变化时返回同一数组引用(setState 同引用免重渲),findAnalysisSourceById 单条经内核 cid 索引 O(1) 查找。
// 关=每次全建新数组/新 entry 对象(旧行为)。
export function sourcesCacheEnabled(){
	return flagEnabled('horosa.perf.sourcesCache');
}

export function aiBodyEncryptEnabled(){
	// 9999 AI 分析请求体 RSA 会话束封套(与排盘 API 同机制)。关=回明文请求体
	// (后端有明文直通宽容,恒可回退);响应两态皆不加密。
	return flagEnabled('horosa.sec.aiBodyEncrypt');
}

export function sharedNativeModelEnabled(){
	return flagEnabled('horosa.perf.sharedNativeModel');
}

export function singleTriggerPredictiveEnabled(){
	return flagEnabled('horosa.perf.singleTriggerPredictive');
}

export function stepPrefetchEnabled(){
	return flagEnabled('horosa.perf.stepPrefetch');
}

// —— R4-B2(horosa_step_prefetch_arm_v1):「选步长即武装」 ——
// 病根:预取单位只来自上一次步进 hint(无 hint 硬编码 'm'),选完新步长的第一下必 miss
// (owner 原话「第一下卡之后不卡」)。武装 = 不等步进,先按当前档位把 ±1..±depth 预好。
export function stepPrefetchArmEnabled(){
	return flagEnabled('horosa.perf.stepPrefetchArm');
}

// 武装深度 ±N。默认 3(±1 即时命中,±2/±3 吃空闲窗);合法 0..5,0=等效关;
// 非法值一律回默认 —— 现场只需 safeLocalStorageSet('horosa.perf.stepPrefetchDepth','2') 即可调。
export function stepPrefetchDepth(){
	try{
		if(typeof window !== 'undefined' && window.localStorage){
			const raw = window.localStorage.getItem('horosa.perf.stepPrefetchDepth');
			if(raw !== null && raw !== undefined && raw !== ''){
				const n = parseInt(raw, 10);
				if(Number.isFinite(n) && n >= 0 && n <= 5){
					return n;
				}
			}
		}
	}catch(e){
		// localStorage 不可用时走默认
	}
	return 3;
}

// R4-B3:排盘后数据层空闲预热(scheduleDataWarmGroup)的细闸——在总闸 idleWarmQueue
// 之内再单独可关。预热只经各技法自己的缓存入口取数(结果与用户首点逐字节一致,只是提前付),
// 关掉即回到「首点付冷成本」的现状。
export function dataWarmTasksEnabled(){
	return flagEnabled('horosa.perf.dataWarmTasks');
}

// R4-B3:分至图年份邻位预取(year±1)的独立闸。
export function neighborPrefetchEnabled(){
	return flagEnabled('horosa.perf.neighborPrefetch');
}

// R4-B5 预测性预计算(speculativePrecompute):用户在排盘表单里编辑参数时,防抖后提前发出与
// 「提交」完全相同的确定性计算请求 —— 结果只进 services 层缓存(chartMem/在途合并),不落任何
// 状态、不动 UI;点提交时直接命中/加入在途 → 点击→显示≈渲染耗时。严禁随机/取现时类端点。
// 关掉(horosa.perf.speculativePrecompute=0)即回到「点提交才计算」。
export function speculativePrecomputeEnabled(){
	return flagEnabled('horosa.perf.speculativePrecompute');
}

// R4-B5(horosa_option_prefetch_v1):选项空间 Hamming-1 投机预取。
// 鼠标停在一个选项上就先取它的结果(utils/optionIntent)。关=点了才取。
export function optionIntentEnabled(){
	return flagEnabled('horosa.perf.optionIntent');
}

export function optionPrefetchEnabled(){
	return flagEnabled('horosa.perf.optionPrefetch');
}

// R4-B5b(horosa_option_debounce_v1):「选项即发」路径 leading 立发+250ms trailing 并帧
// (与时间轴 debounce 分通道)。关=每次选项变更各发各的旧行为。
export function optionDebounceEnabled(){
	return flagEnabled('horosa.perf.optionDebounce');
}

// R4-B5b(horosa_main_chain_abort_v1):/chart 主链新发先 abort 旧在途(网络层取消;
// 结果层正确性由主盘提交代次(astro 模型 chartCommitGen)保证,此闸释放连接与后端算力)。关=旧请求自然完成。
//
// 🔴🔴 **默认改为关**(horosa_main_chain_abort_default_off_v1)——实测它会连「本该活下来的
// 那一个」一起取消,造成 chartObj 永不更新的正确性事故:
//   病象:三式合一已起盘后按时间步进(如四分钟一档),中栏表头与奇门/太乙盘都跟着走,
//        **唯独外圈星度(顶/升/金/日/月)冻在起盘那一刻** —— 它的唯一数据源是 props.chartObj。
//   实测差分(同一时刻 17:21):点「确定」→ chartId 换、ASC 288.5→289.51、顶3→4 升18→19 ✅;
//        按步进 ⊕ → chartId/ASC/外圈**逐字不动** ❌。两者在组件层走同一段代码,差别只在
//        步进会连发两次 fetchByFields(确定只发一次)。
//   机理:两个并发 effect(dva 默认 takeEvery)在 `yield select` 处交错后,
//        「持有活 controller 的」与「持有最大 epoch 的」可能落到不同的 effect 上 ⇒
//        活着的那个被 epoch 判过期丢弃、epoch 最大的那个被 abort ⇒ **两个都不落 store**。
//        实测日志指纹:`start epoch=2 / start epoch=3 / abort epoch=2 / abort epoch=3`
//        —— 两条 abort、零条 SAVE。关掉本闸后同一操作立刻恢复正常(已实测复验)。
//   取舍:本闸的收益只是「提前释放连接与后端算力」,而过期响应本就会被 epoch 层丢弃,
//        正确性不依赖它;代价却是一整类「盘不跟时间走」的静默错值。**正确性优先**。
//   要再开:localStorage['horosa.perf.mainChainAbort']='1'(需先把上述竞态真正解决,
//        判据=连点步进时 chartId 必逐次变化)。
export function mainChainAbortEnabled(){
	try{
		if(typeof window !== 'undefined' && window.localStorage){
			return window.localStorage.getItem('horosa.perf.mainChainAbort') === '1';
		}
	}catch(e){
		// localStorage 不可用时按默认关
	}
	return false;
}

// R4-B8(horosa_boot_chart_restore_v1):温启恢复上次工作现场(owner 拍板默认开)。
export function bootChartRestoreEnabled(){
	return flagEnabled('horosa.perf.bootChartRestore');
}

// 温启恢复上次那张盘时,结果缓存放宽到与快照同一个 7 天窗:先画旧结果,服务就绪后按正常请求重算一次,不同才换上。
// 关=只认 24 小时内的结果(更久的要等服务起来才出盘)。其他请求始终只认 24 小时,不受本开关影响。
export function bootStaleRestoreEnabled(){
	return flagEnabled('horosa.perf.bootStaleRestore');
}

// 开机首张盘:后端还在起、排盘引擎已经在听时,先向引擎要盘的结果画上,正式结果一到整份换掉。
// 关=只等正式结果。先画的那份不进任何缓存、不进主盘状态(见 bootPythonChart.js)。
export function bootPythonChartEnabled(){
	return flagEnabled('horosa.perf.bootPythonChart');
}

export function chartCloneLiteEnabled(){
	return flagEnabled('horosa.perf.chartCloneLite');
}

// —— WS-N3(2026-07-16):导航悬停预取 ——
export function hoverPrefetchEnabled(){
	return flagEnabled('horosa.perf.hoverPrefetch');
}

// —— 3D 星盘大修 WS-0(2026-07-16) ——
export function astro3dOnDemandEnabled(){
	// 按需渲染:idle 停 rAF(交互/动画/参数变化时唤醒);关=旧持续 rAF 全速渲染
	return flagEnabled('horosa.perf.astro3dOnDemand');
}

// —— 3D 星盘大修 WS-1b(2026-07-16) ——
export function astro3dMorphEnabled(){
	// 改时间滑移补间:仅 chartObj 变化(坐标语义/显示集合未变)时行星沿最短弧 tween 滑到
	// 新位(~600ms),不走全量重建;关=旧全量 disposeMesh+重建
	return flagEnabled('horosa.perf.astro3dMorph');
}

// —— R3-A3(2026-07-21):kentang(:8899 直连 C 型)统一缓存壳 ——
export function kentangCacheEnabled(){
	// /pan 族请求 L1/L2/L3 缓存+在途去重(键=path+body,同 body 恒同果);
	// 关=逐字节旧行为(裸 fetchChartWithRetry 直通,每次全程 Python 重算)
	return flagEnabled('horosa.perf.kentangCache');
}

// —— R3-A1(2026-07-21):选定步长那一刻的双向预取 ——
export function stepSelectPrefetchEnabled(){
	// 时间组件选步长档即预取 ±1、±2 步(第一下也不冷);关=仅 settle 后预取(旧行为)
	return flagEnabled('horosa.perf.stepSelectPrefetch');
}

// AI 助手批量建档(同一轮 / 同一队列里连续多条 create_chart_record / create_case_record 串行写入):
// 开=各条只登记 cid,批尾对最后一条成功建档 refreshSources+selectSource 一次;
// 关=逐条刷新并选中(分析源焦点随每条建档跳动的旧行为)。单条建档两态同形,不受本开关影响。
export function agentBatchSelectEnabled(){
	return flagEnabled('horosa.perf.agentBatchSelect');
}

// 星历请求只要页面读得到的块(行运触发 / 逐日黄经用不着就不叫后端算、也不传);
// 关=照旧要全部。页面上显示的内容两态相同。
export function ephemerisLeanEnabled(){
	return flagEnabled('horosa.perf.ephemerisLean');
}

// —— 动起来的画面(拖动 / 播放 / 滚动) ——
// 天文馆与 3D 星盘的播放:每段星历一定含着正看的这一刻、前面留得最多,快用完之前就接上下一段;数据到的那一帧照常往前走。
// 关 = 旧取段法(一秒一年时每帧作废重取)。打开页面时读一次。
export function skyPlaySteadyEnabled(){
	return flagEnabled('horosa.perf.skyPlaySteady');
}

// 主限天球的播放:尾迹整段播放只用一条线(逐帧改写顶点),播放才用到的几种材质闲时先备好并一直留着,着色程序不再反复删了重编。
// 关 = 每帧拆掉重建尾迹的旧写法。建场时读一次。
export function pdSpherePlaybackEnabled(){
	return flagEnabled('horosa.perf.pdSpherePlayback');
}

// 量化盘 90° 盘:指针读数放在页面状态之外,拖指针时只有写着读数的那几处重画;拖太阳弧环一帧只报一次。关 = 每动一下整页重画。
export function dialReadoutStoreEnabled(){
	return flagEnabled('horosa.perf.dialReadoutStore');
}

// 典籍阅读器滚动:读到的段、页、亮着的段一起交、一帧只重画一次,内容没变的段落沿用上次的元素。
// 关 = 逐样交、每次整卷重新造一遍。打开书时读一次。
export function dianjiSteadyScrollEnabled(){
	return flagEnabled('horosa.perf.dianjiSteadyScroll');
}

// 主盘右栏「行星」「古典」两页:首张盘画完、手上没有动作时先在后台各建一次,头一次点开不用当场建;没点开过的不跟着换盘重画。
// 关 = 点开才建。打开页面时读一次。
export function railPremountEnabled(){
	return flagEnabled('horosa.perf.railPremount');
}

// 占星地图:时间地图播放先取好后面几个月、每 850 毫秒准时换一月(没取好就等,不跳月);回到这一页时参数与画着的相同就不重取重画。
// 关 = 到点才发请求、每次进来都重取。
export function acgSteadyMapEnabled(){
	return flagEnabled('horosa.perf.acgSteadyMap');
}

// 人物关系图的滚轮缩放与拖动画布:一帧只画最后那一下,名字字号没变就不碰。关 = 每个事件都把全部名字的字号重写一遍。画图时读一次。
export function personsZoomFrameEnabled(){
	return flagEnabled('horosa.perf.personsZoomFrame');
}

// 典籍翻卷:先画眼前两屏的段落,其余先占位子、逐帧补齐;要用到后面段落的动作一来就当场补完。关 = 整卷一次画完。打开书时读一次。
export function dianjiTurnSlicesEnabled(){
	return flagEnabled('horosa.perf.dianjiTurnSlices');
}

// 八字本地引擎的重复计算收敛:同一(柱名, 干支, 日干)的柱、同一年的流月历法表只算一次;流年干支从起点往下数;
// 取数入口对本地结果只留一份、交出去时各复制一次,只读的快照构造不复制。关=逐格重算、存一份再复制一份的旧路径。
export function baziLocalFastEnabled(){
	return flagEnabled('horosa.perf.baziLocalFast');
}

// 记录 → 字段(载入还原 / AI 与挂载的字段构造 / 齿轮基线):缺席的键都要问 schema 初值,一次调用里共用同一张初值表。
// 关=每个缺键各生成一整张再取一格(旧路径,结果相同)。
export function recordBaselineOnceEnabled(){
	return flagEnabled('horosa.perf.recordBaselineOnce');
}

// 四柱的神煞与刑冲合会:挂成首次读取才算的键(读到的值、键序、拷贝结果不变)。关=起四柱时当场算好。
export function fourPillarLazyEnabled(){
	return flagEnabled('horosa.perf.fourPillarLazy');
}

// 择日本地引擎的重复计算收敛:太乙一刻的四柱只起一次(不再另起整份八字)、奇门的字形归一按原串记住。
// 关=太乙另起整份八字、奇门每次逐条替换。
export function zeriLocalFastEnabled(){
	return flagEnabled('horosa.perf.zeriLocalFast');
}

// 连点 / 拖动时间的派发节奏:同一时刻只有一张盘在取,落定后立刻取最新的那一张;
// 停手满 180ms 仍没落定也照发(与旧节奏同一个兜底)。关 = 先发一枪、其余等停手 180ms 的旧节奏。
export function settlePacingEnabled(){
	return flagEnabled('horosa.perf.settlePacing');
}

// 全局「更新中」徽标常驻在页面里、只切显隐:挂载 / 卸载会让外壳的首子 / 独子选择器翻转,整页样式重算两次。
export function updatingBadgeKeepEnabled(){
	return flagEnabled('horosa.perf.updatingBadgeKeep');
}

// 自己重算、派发时带 nohook 的页(三式合一 / 六壬 / 七政弹层):步进之后同样按这次的步长预取下一步。
export function prefetchAfterNohookEnabled(){
	return flagEnabled('horosa.perf.prefetchAfterNohook');
}

// 双盘组件认「内层数据是不是同一份」:父层每次渲染都新包一层对象,不当作换盘。
export function doubleChartStableEnabled(){
	return flagEnabled('horosa.perf.doubleChartStable');
}

// 只读四柱 / 农历字段的取法不展开大运、流年、小运三张表(三表约占一次本地八字计算的九成)。
export function pillarsWithoutLuckEnabled(){
	return flagEnabled('horosa.perf.pillarsWithoutLuck');
}

// 六壬:盘上只写行年的干支与岁数;后端行年回来、这两项没变就不再整盘重画。
export function liurengOneDrawEnabled(){
	return flagEnabled('horosa.perf.liurengOneDraw');
}

// 六壬方盘的文字居中:整盘文字放好后一起量、一起挪,不再逐个放逐个量。
export function liurengBatchMeasureEnabled(){
	return flagEnabled('horosa.perf.liurengBatchMeasure');
}

// 印占 / 辅盘 / 推运各页按自己的时间轴预取前后几步(请求体由各页自己的取参函数出)。
export function pageStepPrefetchEnabled(){
	return flagEnabled('horosa.perf.pageStepPrefetch');
}

// 主限天球的时间轴:事件摆位沿用上一份、只重画亮灭变了的那几个。关 = 每次渲染重算重画全部事件。
export function pdTimelineMemoEnabled(){
	return flagEnabled('horosa.perf.pdTimelineMemo');
}

// 换时间时派生盘 / 表先留着上一帧,新结果到了就地换。关 = 中间换成载入占位。
export function holdFrameEnabled(){
	return flagEnabled('horosa.perf.holdFrame');
}

// 点按钮的水波、弹窗锁滚动:样式写在元素自己身上,不往全页插样式。关 = 组件库原做法(每次整页重算样式)。
export function quietPageStylesEnabled(){
	return flagEnabled('horosa.perf.quietPageStyles');
}
