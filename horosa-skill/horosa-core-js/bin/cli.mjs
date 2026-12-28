#!/usr/bin/env node
import { existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import process from 'node:process';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';

import { listTools, runTool } from '../src/tools/index.js';

async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) {
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString('utf8');
}

function printJson(data) {
  process.stdout.write(`${JSON.stringify(data, null, 2)}\n`);
}

async function main() {
  const [command = 'help', arg] = process.argv.slice(2);
  if (command === 'list') {
    printJson({ ok: true, tools: listTools() });
    return;
  }
  if (command === 'render-charts') {
    // 报告盘图：跑星阙 app 自己的绘图代码（dist/app-charts.cjs，见 app-charts/build.mjs）。
    // stdin = { figures: [{ kind, data, options }] } → { ok, results: [{ ok, svg, width, height } | { ok:false, error }] }
    try {
      const bundlePath = fileURLToPath(new URL('../dist/app-charts.cjs', import.meta.url));
      if (!existsSync(bundlePath)) {
        printJson({ ok: false, error: { code: 'app_charts.missing', message: 'dist/app-charts.cjs is not built' } });
        process.exitCode = 1;
        return;
      }
      const raw = await readStdin();
      const parsed = raw.trim() ? JSON.parse(raw) : {};
      const charts = createRequire(import.meta.url)(bundlePath);
      // 写完就退：app 原版代码在加载时留着轮询用的 setTimeout，事件循环要空等约 2.5 s 才自然退出，每份报告都白等。
      // 只在 stdout 真的写完之后退出（管道下 write 是异步的，直接 exit 会截断输出）。
      const body = `${JSON.stringify({ ok: true, kinds: charts.listKinds(), results: charts.renderCharts(parsed.figures || []) }, null, 2)}\n`;
      await new Promise((resolve) => process.stdout.write(body, resolve));
      process.exit(0);
    } catch (error) {
      printJson({ ok: false, error: { code: 'cli.execution_failed', message: error instanceof Error ? error.message : String(error) } });
      process.exitCode = 1;
    }
    return;
  }
  if (command === 'app-text') {
    // 上游 app 原版代码出的正文（同一个 bundle，见 app-charts/adapters/texts.js）。逐行 JSON：
    // stdin 首行 = { calls: [{ name, args }] }；末行 stdout = { ok, texts: [...可用名], results: [{ ok, value } | { ok:false, error }] }。
    // 上游自己的无头函数中途要向后端取数：stdout 出一行 { request: { id, path, body } }，调用方回一行 { id, result } 或 { id, error }。
    const write = (value) => new Promise((resolve) => process.stdout.write(`${JSON.stringify(value)}\n`, resolve));
    try {
      const bundlePath = fileURLToPath(new URL('../dist/app-charts.cjs', import.meta.url));
      if (!existsSync(bundlePath)) {
        await write({ ok: false, error: { code: 'app_charts.missing', message: 'dist/app-charts.cjs is not built' } });
        process.exitCode = 1;
        return;
      }
      const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
      const waiting = new Map();
      let idle = null;
      let started;
      const first = new Promise((resolve) => { started = resolve; });
      lines.on('line', (line) => {
        if (!line.trim()) return;
        const message = JSON.parse(line);
        const wait = waiting.get(message.id);
        if (!wait) { started(message); return; }
        waiting.delete(message.id);
        if (message.error) wait.reject(new Error(message.error)); else wait.resolve(message.result);
        if (!waiting.size && idle) idle();
      });
      lines.on('close', () => {
        started({});
        waiting.forEach((wait) => wait.reject(new Error('stdin closed')));
        waiting.clear();
        if (idle) idle();
      });
      const parsed = await first;
      const bundle = createRequire(import.meta.url)(bundlePath);
      let id = 0;
      const request = (path, body) => new Promise((resolve, reject) => {
        id += 1;
        waiting.set(id, { resolve, reject });
        write({ request: { id, path, body } });
      });
      const results = await bundle.runTexts(parsed.calls || [], { request });
      // 上游会同时要几样数据、一样失败就不等其余的（Promise.all）。调用方对每个请求都会写回答：不收完就退，
      // 对方正写着的那条就写不进去（Windows 上永远堵住，别处是 EPIPE，整份正文跟着丢）。
      while (waiting.size) await new Promise((resolve) => { idle = resolve; });
      await write({ ok: true, texts: bundle.listTexts(), results });
      process.exit(0);   // 同 render-charts：app 代码加载时留着轮询 setTimeout，写完即退
    } catch (error) {
      await write({ ok: false, error: { code: 'cli.execution_failed', message: error instanceof Error ? error.message : String(error) } });
      process.exit(1);
    }
  }
  if (command !== 'run' || !arg) {
    printJson({
      ok: false,
      error: {
        code: 'cli.invalid_arguments',
        message: 'Usage: horosa-core-js list | horosa-core-js run <tool>',
      },
    });
    process.exitCode = 2;
    return;
  }

  try {
    const raw = await readStdin();
    const parsed = raw.trim() ? JSON.parse(raw) : {};
    // Coerce a null / scalar payload (e.g. stdin is literally `null`, a number, or a string) to {}
    // so tools degrade to a structured "insufficient input" result instead of throwing on
    // `payload.field`. Objects and arrays pass through unchanged (they already degrade gracefully).
    const payload = parsed && typeof parsed === 'object' ? parsed : {};
    // await：多数 runner 同步（await 对其为 no-op），zhengchuan 因异步载条文正文库返 Promise。
    const result = await runTool(arg, payload);
    // 顶层 `ok` 是**传输层**语义（CLI 跑起来没有），Python 侧 js_client 读完即 pop；
    // 技法自身的成败一律走 `data.ok`（两层不能混）。展开放在前面、传输标志放在后面 ——
    // 反过来写的话，任何返回顶层 ok 的 tool 都能把传输标志顶掉，语义失败会被误报成引擎崩溃。
    if (result && typeof result === 'object' && Object.prototype.hasOwnProperty.call(result, 'ok')) {
      process.stderr.write(`[horosa-core-js] warning: tool '${arg}' returned a top-level 'ok'; 技法成败请放 data.ok。\n`);
    }
    printJson({ ...result, ok: true });
  } catch (error) {
    printJson({
      ok: false,
      error: {
        code: 'cli.execution_failed',
        message: error instanceof Error ? error.message : String(error),
      },
    });
    process.exitCode = 1;
  }
}

await main();
