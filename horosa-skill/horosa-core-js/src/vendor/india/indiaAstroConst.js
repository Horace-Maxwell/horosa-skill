// skill 窄 shim（bespoke）：印占细分（india/dasha.js · jyotishData.js · optionState.js）要的 AstroConst 命名空间。
// 上游 constants/AstroConst.js 是总汇；这里只 re-export 逐字 vendored 的三份子文件，不含任何自写值。
export * from './astroConst/bodies.js';
export * from './astroConst/chartOptions.js';
export * from './astroConst/indiaOptions.js';
