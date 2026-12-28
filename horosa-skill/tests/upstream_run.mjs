// 在 node 里直接跑上游页面模块里的函数（重生金标用；不进测试的缺省路径）。
//
//   node tests/upstream_run.mjs <Horosa-Web/astrostudyui> <入口代码文件> [输入 json 文件]
//
// 入口代码里用 `app/…` 指上游 src 下的文件（没导出的函数写 `app/x.js?expose=fnA,fnB`），默认导出一个 async (input) => 结果；结果以 JSON 写到 stdout。
// 真代码全部原样打包（esbuild 取上游自己 node_modules 里的那份），只换两样：界面库（antd / dva …）是空壳，
// utils/request 换成 globalThis.__request(url, body)——回放录好的回包、记下请求体。
import fs from 'node:fs';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import process from 'node:process';
import { pathToFileURL } from 'node:url';

const [ui, entry, inputFile] = process.argv.slice(2);
const src = path.join(fs.realpathSync(ui), 'src');
const require = createRequire(path.join(ui, 'package.json'));
const esbuild = require('esbuild');
const REAL = /^(node-forge|moment|lunar-javascript|astronomy-engine|tz-lookup|d3(-[a-z-]+)?|internmap|delaunator|robust-predicates)(\/|$)/;

// esbuild 把 CJS 模块包成「以它的原型为原型的新对象」，所以空壳的原型也要是它自己，具名导入才取得到东西。
const PROXY = 'const h={get:(t,k)=>k==="__esModule"?true:(k==="default"?p:(k===Symbol.toPrimitive?()=>"":(k==="then"?undefined:p))),apply:()=>p,construct:()=>p,getPrototypeOf:()=>p};const p=new Proxy(function(){},h);module.exports=p;';
// 组件只要能定义、不用能画：真 React 的 createElement 会去枚举空壳的默认属性，永远枚举不完。这里只把元素原样包起来（盘面细节全表从元素树取字）。
const REACT = 'class Component { constructor(props) { this.props = props; this.state = {}; } setState() {} forceUpdate() {} } const same = (x) => x;'
  + 'const React = { Component, PureComponent: Component, Fragment: "f", createElement: (type, props, ...kids) => ({ element: true, type, props: { ...props, children: kids.length > 1 ? kids : kids[0] } }), cloneElement: () => null, isValidElement: (x) => !!x && x.element === true, createRef: () => ({ current: null }),'
  + 'createContext: (value) => ({ Provider: "p", Consumer: "c", value }), memo: same, forwardRef: same, lazy: () => () => null, Children: { map: () => [], toArray: () => [], forEach() {} } };'
  + 'for (const name of ["useState", "useEffect", "useRef", "useMemo", "useCallback", "useContext", "useReducer", "useLayoutEffect", "useId", "useImperativeHandle"]) { React[name] = () => [undefined, () => {}]; } module.exports = React;';
const plugin = {
  name: 'upstream-run',
  setup(build) {
    build.onResolve({ filter: /^app\// }, (a) => {
      const [file, names] = a.path.slice(4).split('?expose=');
      return names ? { path: path.join(src, file), namespace: 'expose', pluginData: names } : { path: path.join(src, file) };
    });
    build.onLoad({ filter: /.*/, namespace: 'expose' }, (a) => ({
      contents: `${fs.readFileSync(a.path, 'utf8')}\nexport { ${a.pluginData} };\n`, loader: 'jsx', resolveDir: path.dirname(a.path),
    }));
    build.onResolve({ filter: /\.(less|css|png|jpg|svg|ttf|woff2?)$/ }, (a) => ({ path: a.path, namespace: 'shell' }));
    build.onResolve({ filter: /(^|\/)request(\.js)?$/ }, (a) => (path.resolve(path.dirname(a.importer), a.path).replace(/\.js$/, '') === path.join(src, 'utils/request') ? { path: 'request', namespace: 'request' } : undefined));
    build.onResolve({ filter: /^opencc-js\/dist\// }, (a) => ({ path: path.join(ui, 'node_modules', a.path) }));   // 包没导出这个子路径
    build.onResolve({ filter: /^react$/ }, () => ({ path: 'react', namespace: 'react' }));
    build.onLoad({ filter: /.*/, namespace: 'react' }, () => ({ contents: REACT, loader: 'js' }));
    build.onResolve({ filter: /^[^./]/ }, (a) => (a.kind === 'entry-point' || a.path.startsWith('app/') || REAL.test(a.path) || !a.importer.startsWith(src)
      ? undefined : { path: a.path, namespace: 'shell' }));
    build.onLoad({ filter: /.*/, namespace: 'shell' }, () => ({ contents: PROXY, loader: 'js' }));
    build.onLoad({ filter: /.*/, namespace: 'request' }, () => ({
      contents: 'const request = async (url, opts) => globalThis.__request(`${url}`, opts && opts.body ? JSON.parse(opts.body) : null, opts);'
        + 'const p = new Proxy({ __esModule: true, default: request }, { get: (t, k) => (Object.hasOwn(t, k) || k === "then" ? t[k] : () => undefined), getPrototypeOf: () => p }); module.exports = p;', loader: 'js',
    }));
  },
};

const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'horosa-upstream-run-')));
try {
  const bundle = path.join(tmp, 'bundle.cjs');
  const built = await esbuild.build({
    entryPoints: [path.resolve(entry)], outfile: bundle, bundle: true, platform: 'node', format: 'cjs', logLevel: 'silent',
    loader: { '.js': 'jsx' }, banner: { js: 'globalThis.React ??= { createElement: () => null, Fragment: null };' }, define: { 'process.env.NODE_ENV': '"production"' }, plugins: [plugin],
    nodePaths: [path.join(ui, 'node_modules')],
  }).catch((error) => ({ failed: (error.errors || [error]).slice(0, 12).map((e) => `${e.location ? `${e.location.file}:${e.location.line} ` : ''}${e.text || e}`) }));
  if (built.failed) { throw new Error(built.failed.join('\n')); }
  const store = new Map();
  const storage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, `${v}`), removeItem: (k) => store.delete(k), key: (i) => [...store.keys()][i] ?? null, get length() { return store.size; } };
  globalThis.localStorage = storage;
  const nothing = () => {};
  const node = () => new Proxy(function () {}, { get: (o, k) => (k === Symbol.toPrimitive ? () => '' : node()), apply: () => node(), construct: () => node(), set: () => true });
  Object.assign(globalThis, {
    addEventListener: nothing, removeEventListener: nothing, dispatchEvent: nothing, matchMedia: () => ({ matches: false, addEventListener: nothing, addListener: nothing }),
    location: { protocol: 'http:', hostname: 'localhost', host: 'localhost', href: 'http://localhost/', search: '', hash: '', pathname: '/', origin: 'http://localhost' },
    document: node(), sessionStorage: storage, requestAnimationFrame: nothing, cancelAnimationFrame: nothing,
  });
  globalThis.window = globalThis;
  // 上游的缺省后端地址是用户正开着的桌面版：没走 __request 的请求一律拒绝。
  globalThis.__fetch = globalThis.fetch;
  globalThis.fetch = async (url) => { throw new Error(`blocked request: ${url}`); };
  globalThis.console = new console.Console(process.stderr);   // stdout 只留给结果
  const { default: run } = (await import(pathToFileURL(bundle).href)).default;
  const result = await run(inputFile ? JSON.parse(fs.readFileSync(inputFile, 'utf8')) : null);
  await new Promise((done) => { process.stdout.write(JSON.stringify(result), done); });   // 管道一次只收 64 KB，要等写完再退
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
process.exit(0);
