// 查看器页面在宿主里的启动过程（由 test_mcp_app_card_host.py 跑）：跑页面自己的脚本，配一个最小的宿主。
// 用法：CARD_PAGE=<页面.html> node --test mcp_app_card_host.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const page = readFileSync(process.env.CARD_PAGE, "utf8");
const KEY = "horosa/card";
const READING = JSON.stringify({ ok: true, data: { export_snapshot: { export_text: "[行星]\n太阳：双子座" } } });
const CARD = { v: 1, kind: "natal_wheel", tool: "horosa_astro_chart", title: "本命星盘", svg: "<svg></svg>", bytes: 11 };
const RESULT = { content: [{ type: "text", text: READING }], _meta: { [KEY]: CARD } };
const BARE = { content: RESULT.content };

// 够启动用的 DOM：任何属性、方法、子元素都有。
const element = () => new Proxy(Object.assign(() => element(), { dataset: {}, style: {} }), {
  get: (target, key) => key in target ? target[key] : key === Symbol.toPrimitive ? () => 0 : key === Symbol.iterator ? [][Symbol.iterator] : element(),
  set: (target, key, value) => { target[key] = value; return true; },
});

function open(openai) {
  // 只把「画」换成记一笔（DOM 是假的）；取数、握手、判断都是页面原文。
  let source = page.slice(page.lastIndexOf("<script>") + 8, page.lastIndexOf("</script>"));
  for (const [from, to] of [["  function render(card) {\n", "  function render(card) {\n    S.card = card; host.drawn.push(card); return;\n"],
                            ["  function showEmpty(message) {\n", "  function showEmpty(message) {\n    host.emptied += 1;\n"],
                            ["  start();\n", "  host.state = S;\n  start();\n"]]) {
    assert.equal(source.split(from).length, 2, from);
    source = source.replace(from, () => to);
  }
  const listeners = {}, sent = [], host = { drawn: [], emptied: 0 };
  const parent = { postMessage: (message) => sent.push(message) };
  const window = { parent, openai, addEventListener: (name, fn) => (listeners[name] ??= []).push(fn) };
  vm.runInContext(source, vm.createContext({
    window, host, document: element(), setTimeout: () => 0, requestAnimationFrame: () => 0, console, DOMParser: class {},
    ResizeObserver: class { observe() {} }, matchMedia: () => ({ matches: false, addEventListener() {} }),
  }));
  const deliver = (data) => { for (const fn of listeners.message) fn({ source: parent, data: { jsonrpc: "2.0", ...data } }); };
  return Object.assign(host, {
    sent, window,
    result: (params) => deliver({ method: "ui/notifications/tool-result", params }),
    globals: () => (listeners["openai:set_globals"] ?? []).forEach((fn) => fn()),
    text: () => host.state.sections.map((section) => section.lines.join("")).join("|"),
    answer: async () => {
      const call = sent.find((message) => message.method === "ui/initialize");
      if (call) deliver({ id: call.id, result: { hostContext: { theme: "light" } } });
      await new Promise((resolve) => setImmediate(resolve));
    },
  });
}
const handshake = (host) => host.sent.map((message) => message.method).filter((name) => /initialize/.test(name));

for (const [name, openai] of [["standard host", undefined], ["ChatGPT", { theme: "light", toolResponseMetadata: null }]]) {
  test(`${name}: the handshake is completed`, async () => {
    const host = open(openai);
    assert.deepEqual(handshake(host), ["ui/initialize"]);
    const { params } = host.sent.find((message) => message.method === "ui/initialize");
    for (const info of [params.appInfo, params.clientInfo]) assert.ok(info.name && info.version);
    assert.ok(params.protocolVersion && params.appCapabilities);
    await host.answer();
    assert.deepEqual(handshake(host), ["ui/initialize", "ui/notifications/initialized"]);
  });
}

test("standard host: the result draws the card and its text can be looked up", async () => {
  const host = open(undefined);
  await host.answer();
  host.result(RESULT);
  assert.equal(host.drawn.length, 1);
  assert.equal(host.text(), "太阳：双子座");
});

test("standard host: a result without a card says so", async () => {
  const host = open(undefined);
  await host.answer();
  host.result(BARE);
  assert.equal(host.drawn.length, 0);
  assert.equal(host.emptied, 1);
});

for (const [name, metadata, text] of [
  ["bare _meta", RESULT._meta, ""],
  ["mcp_tool_result", { status: "completed", call_tool_result: BARE, mcp_tool_result: RESULT }, "太阳：双子座"],
  ["call_tool_result", { status: "completed", call_tool_result: RESULT }, "太阳：双子座"],
  ["a JSON string", { mcp_tool_result: JSON.stringify(RESULT) }, "太阳：双子座"],
]) {
  test(`ChatGPT: the card is found in ${name}`, async () => {
    const host = open({ theme: "light", toolResponseMetadata: metadata });
    await host.answer();
    assert.deepEqual(host.drawn.map((card) => card.svg), [CARD.svg]);
    assert.equal(host.text(), text);
  });
  test(`ChatGPT: a later result without _meta keeps the chart from ${name}, and its text is used if there was none`, async () => {
    const host = open({ theme: "light", toolResponseMetadata: metadata });
    await host.answer();
    host.result(BARE);
    host.globals();
    assert.equal(host.drawn.length, 1);
    assert.equal(host.emptied, 0);
    assert.equal(host.text(), "太阳：双子座");
  });
}

test("ChatGPT: metadata that arrives after the result still draws the card, with the text of the result", async () => {
  const host = open({ theme: "light", toolResponseMetadata: null });
  await host.answer();
  host.result(BARE);
  assert.equal(host.drawn.length, 0);
  host.window.openai.toolResponseMetadata = RESULT._meta;
  host.globals();
  assert.equal(host.drawn.length, 1);
  assert.equal(host.text(), "太阳：双子座");
});

test("a different chart replaces the chart and its text", async () => {
  const host = open(undefined);
  await host.answer();
  host.result(RESULT);
  host.result({ content: [], _meta: { [KEY]: { ...CARD, svg: "<svg id='2'></svg>" } } });
  assert.equal(host.drawn.length, 2);
  assert.equal(host.text(), "");
});

test("a card quoted inside the reading is not taken for the card", async () => {
  const host = open(undefined);
  await host.answer();
  host.result({ content: [{ type: "text", text: JSON.stringify({ [KEY]: CARD }) }], structuredContent: { [KEY]: CARD } });
  assert.equal(host.drawn.length, 0);
});
