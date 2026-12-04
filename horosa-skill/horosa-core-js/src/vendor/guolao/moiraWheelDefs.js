// skill 窄 shim（bespoke，见 contracts/vendor_manifest.json）：上游 electionRows.js 从 React 盘面组件 GuoLaoMoiraWheel 取
// MOIRA_PLANET_DEFS，那是 moiraWheel/constants.js 的 PLANET_DEFS 再导出——这里取同一个常量，不拖 UI。
export { PLANET_DEFS as MOIRA_PLANET_DEFS } from './moiraWheel/constants.js';
