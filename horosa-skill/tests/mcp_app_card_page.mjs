// 查看器页面画好盘之后的每一项功能（由 test_mcp_app_card_page.py 跑）：跑页面自己的脚本，DOM 用随包 app-charts.cjs 里的那份，
// 版面按 SVG 坐标自己算（没有浏览器排版）。真浏览器里的样子另由人看；这里锁的是「点了什么、出来什么、发给宿主什么」。
// 用法：node mcp_app_card_page.mjs <页面.html> <繁体页面.html> <cards.json> <app-charts.cjs> [第几份/共几份]
// 输出一行 JSON：{scenarios: {名字: "ok" 或错误}, controls: {名字: "caught" / "missed" / 说明}}。
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import vm from "node:vm";

const [pagePath, hantPath, cardsPath, domPath, share = "0/1"] = process.argv.slice(2);
const [part, parts] = share.split("/").map(Number);  // 分几份同时跑：用例与对照各取自己那一份
createRequire(import.meta.url)(domPath);
const W = globalThis.window;
const PAGE = readFileSync(pagePath, "utf8"), HANT = readFileSync(hantPath, "utf8"), CARDS = JSON.parse(readFileSync(cardsPath, "utf8"));
const KEY = "horosa/card";
const tick = async () => { for (let i = 0; i < 4; i += 1) await new Promise((resolve) => setImmediate(resolve)); };

// ── 版面：按 SVG 自己的坐标给每个元素一个框（平移累加，不管旋转）──
const num = (el, name) => parseFloat(el.getAttribute(name)) || 0;
function origin(el) {
  let x = 0, y = 0;
  for (let at = el; at && at.getAttribute; at = at.parentNode) {
    const m = /translate\(\s*(-?[\d.]+)[ ,]+(-?[\d.]+)/.exec(at.getAttribute("transform") || "");
    if (m) { x += Number(m[1]); y += Number(m[2]); }
    if (at.tagName === "svg") break;
  }
  return [x, y];
}
function drawnBox(el) {
  const inner = el.tagName === "rect" ? el : el.tagName === "g" ? el.querySelector("rect") : null;
  const [dx, dy] = origin(inner || el);
  if (inner) return [dx + num(inner, "x"), dy + num(inner, "y"), num(inner, "width"), num(inner, "height")];
  const size = parseFloat(el.getAttribute("font-size")) || 16, width = (el.textContent || "").trim().length * size;
  const x = dx + num(el, "x") - (el.getAttribute("text-anchor") === "middle" ? width / 2 : 0);
  return [x, dy + num(el, "y") - size / 2, width, size];
}
const rect = (left, top, width, height) => ({ left, top, width, height, right: left + width, bottom: top + height });

// 浏览器解析「<!doctype html><body>…」会自己补上 <html>，这份 DOM 不会。
class Parser { parseFromString(text, type) { return new W.DOMParser().parseFromString(text.replace("<!doctype html><body>", "<!doctype html><html><body>") + "</body></html>", type); } }

function open(card, options = {}) {
  const o = { page: PAGE, locale: "zh-CN", caps: {}, context: {}, text: "", answers: {}, ...options };
  const document = new W.DOMParser().parseFromString(o.page, "text/html");
  const $ = (id) => document.getElementById(id);
  const clock = { now: 1e6, jobs: [], run(ms) { clock.now += ms; const due = clock.jobs.filter((job) => job.at <= clock.now); clock.jobs = clock.jobs.filter((job) => job.at > clock.now); for (const job of due) job.fn(); } };
  const host = { $, document, clock, sent: [], copied: [], pictures: [], fills: [], saved: [], };
  const listeners = {};
  const parent = { postMessage: (message) => { host.sent.push(message); reply(message); } };
  const deliver = (data) => { for (const fn of listeners.message) fn({ source: parent, data: { jsonrpc: "2.0", ...data } }); };
  function reply(message) {
    if (message.id === undefined || !message.method) return;
    const answer = message.method === "ui/initialize"
      ? { result: { hostCapabilities: o.caps, hostContext: { theme: "light", locale: o.locale, displayMode: "inline", availableDisplayModes: ["inline", "fullscreen"], ...o.context } } }
      : (o.answers[message.method] || (() => ({ result: {} })))(message.params, message);
    if (answer) queueMicrotask(() => deliver({ id: message.id, ...answer }));
  }
  const stage = $("stage");
  const paperBox = () => { const m = /translate\((-?[\d.e-]+)px,(-?[\d.e-]+)px\) scale\(([\d.e-]+)\)/.exec($("paper").style.transform || "") || [0, 0, 0, 1]; return m.slice(1).map(Number); };
  host.view = paperBox;
  const box = (el) => {
    if (el === stage) return rect(0, 0, 640, parseFloat(stage.style.height) || 420);
    if (host.boxes && host.boxes.has(el)) return host.boxes.get(el);
    const svg = el.closest && el.closest("#paper svg");
    if (!svg) return rect(0, 0, 640, 500);
    const [x, y, k] = paperBox();
    const [left, top, width, height] = el === svg ? [0, 0, num(svg, "width"), num(svg, "height")] : drawnBox(el);
    return rect(x + left * k, y + top * k, width * k, height * k);
  };
  let proto = Object.getPrototypeOf($("q"));
  while (!Object.prototype.hasOwnProperty.call(proto, "getBoundingClientRect")) proto = Object.getPrototypeOf(proto);
  proto.getBoundingClientRect = function () { return this.ownerDocument.horosaBox(this); };
  document.horosaBox = box;
  Object.defineProperty(stage, "clientWidth", { value: 640 });
  Object.defineProperty(stage, "clientHeight", { get: () => box(stage).height });
  stage.setPointerCapture = () => {};
  const create = document.createElement.bind(document);
  document.createElement = (tag) => {
    if (tag === "canvas") {
      return { getContext: () => ({ fillRect: (...at) => host.fills.push(at), drawImage: () => host.fills.push("picture") }), toDataURL: () => (o.noPicture ? "data:," : "data:image/png;base64," + "A".repeat(200)) };
    }
    const el = create(tag);
    if (tag === "a") el.click = () => host.saved.push(el.download || el.getAttribute("download"));
    if (tag === "textarea") { el.select = () => { host.selected = el.value; }; el.setSelectionRange = () => {}; }
    return el;
  };
  document.execCommand = () => { if (o.noCopy) return false; host.copied.push(host.selected); return true; };
  if (o.openai) o.openai.theme ??= "light";
  const window = { parent, innerHeight: 800, openai: o.openai, addEventListener: (name, fn) => (listeners[name] ??= []).push(fn) };
  const sandbox = {
    window, document, console, queueMicrotask, DOMParser: Parser,
    Date: { now: () => clock.now }, setTimeout: (fn, ms) => { const job = { fn, at: clock.now + (ms || 0) }; clock.jobs.push(job); return job; },
    clearTimeout: (job) => { clock.jobs = clock.jobs.filter((other) => other !== job); },
    requestAnimationFrame: (fn) => fn(), ResizeObserver: class { observe() {} }, matchMedia: () => ({ matches: false }),
    navigator: { language: o.locale, clipboard: { writeText: async (text) => { if (o.noCopy) throw new Error("denied"); host.copied.push(text); } } },
    getComputedStyle: () => ({ fontFamily: '-apple-system, "PingFang SC", sans-serif', fontSize: "14px" }),
    XMLSerializer: class { serializeToString(node) { return node.outerHTML; } },
    Image: class { set src(value) { host.pictures.push(decodeURIComponent(value)); queueMicrotask(() => this.onload()); } },
  };
  if (o.oldSafari) {
    // iOS 16.4 以前：式子里有「前面不是」就直接报错。
    sandbox.RegExp = new Proxy(RegExp, { construct: (target, args) => { if (/\(\?<[!=]/.test(String(args[0]))) throw new SyntaxError("Invalid regular expression: invalid group specifier name"); return new target(...args); } });
  }
  const start = o.page.lastIndexOf("<script>") + 8;
  vm.runInContext(o.page.slice(start, o.page.lastIndexOf("</script>")), vm.createContext(sandbox));

  const fire = (el, type, props = {}) => { const event = new W.Event(type, { bubbles: true, cancelable: true }); Object.assign(event, props); el.dispatchEvent(event); return event; };
  const all = (selector, within = document) => [...within.querySelectorAll(selector)];
  Object.assign(host, {
    fire, all, deliver, window, stage,
    result: (own = card, text = o.text) => deliver({ method: "ui/notifications/tool-result", params: {
      content: [{ type: "text", text: JSON.stringify({ data: { export_snapshot: { export_text: text } } }) }], ...(own ? { _meta: { [KEY]: own } } : {}) } }),
    items: () => all("#paper [data-horosa-hit]"),
    at: (el, x, y, type = "mouse") => { clock.now += 1000; for (const name of ["pointerdown", "pointerup"]) fire(el, name, { button: 0, pointerId: 1, pointerType: type, clientX: x, clientY: y }); },
    tap: (el, type) => { const b = box(el); host.at(el, (b.left + b.right) / 2, (b.top + b.bottom) / 2, type); },
    word: (text) => host.items().find((el) => el.textContent.trim() === text || el.getAttribute("data-hant-word") === text || el.getAttribute("data-horosa-glyph") === text),
    palace: (name) => host.items().find((el) => (el.getAttribute("aria-label") || "").startsWith(name)),
    term: () => ($("panel").hidden ? "" : $("term").textContent),
    lines: () => $("lines").textContent,
    type: (text) => { $("q").value = text; fire($("q"), "input"); },
    click: async (id) => { fire(typeof id === "string" ? $(id) : id, "click"); await tick(); },
    key: (key, props = {}) => fire(stage, "keydown", { key, ...props }),
    calls: (method) => host.sent.filter((message) => message.method === method).map((message) => message.params),
    toast: () => ($("toast").hidden ? "" : $("toast").textContent),
  });
  return host;
}
async function shown(kind, options) {
  const host = open(CARDS[kind], options);
  await tick();
  if (!(options && options.openai)) host.result();
  await tick();
  assert.equal(host.$("card").hidden, false, "the chart is drawn");
  return host;
}

// 存成网页文件的那一页：同一份脚本，数据在页面自己带的 JSON 里（reports/web_page.py 拼的就是这个形状）。
async function saved(page, file, options) {
  const data = JSON.stringify({ title: "测试盘", text: "", answer: "", when: "2026-12-21", lang: "zh", charts: [], ...file }).replace(/</g, "\\u003c");
  const host = open(null, { ...options, page: page.replace("<!--@CARD_FILE@-->", () => '<script type="application/json" id="horosa-file">' + data + "</scr" + "ipt>") });
  await tick();
  return host;
}

const BAZI = "[起盘信息]\n性别：男；日元 见下\n[四柱与三元]\n| 柱 | 干支 | 十神 |\n| --- | --- | --- |\n| 年柱 | 戊申 | 劫 |\n| 月柱 | 丙辰 | — |\n[说明]\n年柱在前";
const ZIWEI = "[宫位总览]\n命宫：命宫起点\n官禄宫：官禄宫一行\n官禄：另一行\n[运限]\n命宫大限";
const WHEEL = "[行星]\n月亮朔望点：不是整词\n月 (4th) 白羊\n太阳：双子\n[说明]\n岁月如流";

const scenarios = {
  "a saved page works on its own: chart, meaning, reading, interpretation": async (page) => {
    const wheel = { ...CARDS.natal_wheel, title: "本命盘", title_en: "Natal chart" };
    const host = await saved(page, { title: "小明的盘", charts: [wheel], text: WHEEL, answer: "## 性格\n**稳** </script><script>x" });
    assert.equal(host.$("card").hidden, false); assert.equal(host.$("title").textContent, "小明的盘");
    assert.equal(host.term(), "解读", "the interpretation opens first"); assert.match(host.lines(), /性格稳 <\/script><script>x/);
    host.tap(host.word("B"));
    assert.equal(host.term(), "月亮"); assert.match(host.lines(), /白羊/);
    assert.equal(host.$("ask").textContent, "复制这一处给 AI");
    await host.click("ask");
    assert.match(host.copied.at(-1), /「小明的盘|「本命盘/); assert.ok(host.copied.at(-1).endsWith(WHEEL), "the reading goes with the question");
    assert.equal(host.toast(), "问题和正文都复制好了，粘贴到任何 AI 对话里就能问。");
    await host.click("save");
    assert.deepEqual(host.saved, ["horosa-natal_wheel.png"]);
    await host.click("read"); assert.equal(host.term(), "正文");
    assert.deepEqual(host.sent, [], "nothing is sent anywhere");
    const english = await saved(page, { title: "本命盘", title_en: "Natal chart", lang: "en", charts: [wheel], text: WHEEL });
    assert.equal(english.$("title").textContent, "Natal chart"); assert.equal(english.term(), "Reading"); assert.equal(english.$("answer").hidden, true);
  },
  "a saved page switches between charts; without a chart it shows the reading": async (page) => {
    const host = await saved(page, { charts: [{ ...CARDS.natal_wheel, title: "春分盘" }, { ...CARDS.qimen, title: "奇门盘" }], text: "[甲]\n一行" });
    assert.deepEqual(host.all("#pick option").map((one) => one.textContent), ["春分盘", "奇门盘"]);
    const before = host.$("paper").innerHTML;
    host.$("pick").selectedIndex = 1; host.fire(host.$("pick"), "change"); await tick();
    assert.notEqual(host.$("paper").innerHTML, before); assert.equal(host.term(), "正文", "the open panel stays");
    const text = await saved(page, { text: "[条文]\n第一条\n[大运]\n第二条" });
    assert.equal(text.$("card").hidden, false); assert.ok(text.document.documentElement.classList.contains("plain"));
    assert.match(text.lines(), /第一条/); assert.equal(text.$("askAll").hidden, false);
    text.type("第二"); assert.match(text.lines(), /第二条/);
  },
  "a saved page keeps only pictures that are inside the file": async (page) => {
    const jpeg = "data:image/jpeg;base64,AAAA", svg = '<svg width="100" height="100"><image href="' + jpeg + '"/><image href="https://example.com/a.jpg"/><image href="tarot-art/rws/a.jpg"/><text x="5" y="20">甲</text></svg>';
    const host = await saved(page, { charts: [{ kind: "tarot", title: "牌阵", svg }], text: "[牌]\n甲" });
    assert.deepEqual(host.all("#paper image").map((one) => one.getAttribute("href")), [jpeg]);
    const picture = await saved(page, { charts: [{ kind: "picture", title: "动盘", png: "data:image/png;base64,AAAA", w: 300, h: 200 }], text: "[盘]\n甲" });
    assert.equal(host.all("#paper image").length, 1); assert.equal(picture.all("#paper image")[0].getAttribute("href"), "data:image/png;base64,AAAA");
    assert.match(picture.$("hint").textContent, /^拖动平移/, "nothing to tap: the hint does not say tap"); assert.match(host.$("hint").textContent, /^点盘上的字/);
    assert.equal(picture.term(), "正文"); await picture.click("close"); assert.equal(picture.term(), "");
    const bad = await saved(page, { charts: [{ kind: "picture", title: "动盘", png: "https://example.com/a.png", w: 300, h: 200 }], text: "[盘]\n甲" });
    assert.equal(bad.all("#paper image").length, 0);
    const inHost = await shown("natal_wheel", { page });
    inHost.result({ ...CARDS.natal_wheel, svg }); await tick();
    assert.equal(inHost.all("#paper image").length, 0, "in a chat app no picture is kept");
  },
  // 七种盘：每一个能点的字，点下去都有标题、有内容；不许有点了没反应或空白的。
  "every item on every chart opens something": async (page) => {
    for (const [kind, least] of Object.entries({ natal_wheel: 40, bi_wheel: 60, ziwei: 80, qimen: 40, liureng: 30, bazi: 20, liuyao: 20 })) {
      const host = await shown(kind, { page });
      const items = host.items();
      assert.ok(items.length >= least, `${kind}: ${items.length} items`);
      for (const el of items) {
        await host.click("close");
        host.tap(el);
        const name = `${kind}: ${el.textContent.trim().slice(0, 12) || el.getAttribute("data-horosa-glyph") || el.getAttribute("aria-label")}`;
        assert.ok(host.term(), name);
        assert.match(host.lines(), /含义/, name);  // 没给正文：能点的必有释义
        assert.doesNotMatch(host.lines() + host.term(), /undefined|null|NaN|\[object/, name);
      }
    }
  },
  "names printed short are looked up by their full name": async (page) => {
    const terms = async (kind) => { const host = await shown(kind, { page }); const out = new Set(); for (const el of host.items()) { host.tap(el); out.add(host.term()); } return out; };
    const wheel = await terms("natal_wheel");
    for (const name of ["太阳", "月亮", "第10宫", "第十宫", "上升"]) assert.equal(wheel.has(name), name !== "第10宫", name);
    assert.ok([...wheel].some((name) => name.endsWith("°")), "aspect symbols");
    const qimen = await terms("qimen");
    assert.ok(qimen.has("休门") && qimen.has("天蓬"), [...qimen].join());
    assert.ok(!(await terms("bazi")).has("年") && (await terms("ziwei")).has("命宫"));
  },
  "a tap shows the meaning and the lines of the reading, table rows with their column names": async (page) => {
    const host = await shown("bazi", { page, text: BAZI });
    host.tap(host.word("年柱"));
    assert.equal(host.term(), "年柱");
    assert.deepEqual(host.all("#lines table").map((table) => host.all("tr", table).map((tr) => host.all("th,td", tr).map((cell) => cell.textContent))), [[["柱", "干支", "十神"], ["年柱", "戊申", "劫"]]]);
    assert.deepEqual(host.all("#lines mark").map((el) => el.textContent), ["年柱", "年柱"]);
    assert.doesNotMatch(host.lines(), /\|/);
    assert.match(host.lines(), /年柱在前/);
  },
  "one-character names match whole words only, whole words first": async (page) => {
    const host = await shown("natal_wheel", { page, text: WHEEL });
    host.tap(host.word("B"));
    assert.equal(host.term(), "月亮");
    const lines = host.all("#lines .line").map((el) => el.textContent);
    assert.ok(!lines.some((line) => line.includes("岁月")), lines.join("\n"));
    assert.ok(lines.indexOf("月 (4th) 白羊") >= 0 && lines.indexOf("月 (4th) 白羊") < lines.indexOf("月亮朔望点：不是整词"), lines.join("\n"));
  },
  "old Safari (no lookbehind) still opens panels": async (page) => {
    const host = await shown("natal_wheel", { page, text: WHEEL, oldSafari: true });
    host.tap(host.word("B"));
    assert.match(host.lines(), /月 \(4th\) 白羊/);
  },
  "a palace marks its opposite and trine palaces": async (page) => {
    const host = await shown("ziwei", { page, text: ZIWEI });
    host.tap(host.palace("命宫"));
    assert.equal(host.term(), "命宫");
    const chips = host.all("#lines .chips button").map((el) => el.textContent);
    assert.deepEqual([chips[0], ...chips.slice(1).sort()], ["对宫 迁移宫", "三合 官禄宫", "三合 财帛宫"]);
    assert.equal(host.all("#paper rect.horosa-near").length, 3);
    await host.click(host.all("#lines .chips button").find((el) => /官禄/.test(el.textContent)));
    assert.equal(host.term(), "官禄宫");
    assert.match(host.lines(), /另一行/);  // 「官禄」也是官禄宫
    host.tap(host.all("#paper text").find((el) => el.textContent.trim() === "官禄"));
    assert.equal(host.term(), "官禄宫", "the printed name is the palace");
    assert.equal(host.$("note").textContent, "", "a palace and its printed name are one place");
    const star = host.all("#paper [data-hant-word]").find((el) => el.hasAttribute("data-horosa-hit") && el.closest("[aria-label]") === host.palace("命宫"));
    host.tap(star);
    assert.match(host.lines(), /所在宫位命宫/);
  },
  "where boxes overlap the nearest centre wins; a finger reaches further than a mouse": async (page) => {
    const host = await shown("natal_wheel", { page });
    const sun = host.word("A"), moon = host.word("B");
    host.boxes = new Map(host.items().map((el) => [el, rect(5000, 5000, 1, 1)]));
    host.boxes.set(sun, rect(100, 100, 40, 40)).set(moon, rect(110, 100, 40, 40));  // 月亮盖在太阳上面
    host.at(moon, 118, 120); assert.equal(host.term(), "太阳");
    host.at(sun, 135, 120); assert.equal(host.term(), "月亮");
    await host.click("close");
    host.at(host.stage, 120, 150, "mouse"); assert.equal(host.term(), "");
    host.at(host.stage, 120, 150, "touch"); assert.equal(host.term(), "太阳");
  },
  "drag, pinch, double tap, wheel and a page scroll": async (page) => {
    const host = await shown("natal_wheel", { page });
    const { stage, fire, view } = host, home = view();
    const ev = (type, id, x, y, kind = "touch") => fire(stage, type, { button: 0, pointerId: id, pointerType: kind, clientX: x, clientY: y });
    const swipe = (kind) => { ev("pointerdown", 1, 300, 300, kind); ev("pointermove", 1, 300, 200, kind); ev("pointerup", 1, 300, 200, kind); };
    assert.equal(stage.style.touchAction, "pan-y");
    swipe("touch");
    assert.deepEqual(view(), home, "an unzoomed swipe belongs to the page");
    assert.equal(host.term(), "");
    ev("pointerdown", 1, 250, 300); ev("pointerdown", 2, 350, 300); ev("pointermove", 1, 200, 300); ev("pointermove", 2, 400, 300); ev("pointerup", 1, 200, 300); ev("pointerup", 2, 400, 300);
    assert.ok(Math.abs(view()[2] / home[2] - 2) < 1e-6, "pinch doubles");
    assert.equal(stage.style.touchAction, "none");
    const before = view(); swipe("touch");
    assert.equal(Math.round(view()[1] - before[1]), -100, "a zoomed swipe pans");
    assert.equal(host.term(), "", "no gesture opens a panel");
    await host.click("zoomFit"); assert.deepEqual(view(), home);
    swipe("mouse"); assert.notDeepEqual(view(), home, "a mouse drags at any zoom");
    await host.click("zoomFit");
    const twice = () => { host.at(stage, 320, 320, "touch"); host.clock.now -= 900; host.at(stage, 320, 320, "touch"); host.clock.now += 5000; };
    twice(); assert.ok(view()[2] > home[2] * 2); twice(); assert.deepEqual(view(), home);
    const plain = fire(stage, "wheel", { deltaY: -100, clientX: 300, clientY: 300 });
    assert.equal(plain.defaultPrevented, false, "a plain wheel scrolls the page"); assert.deepEqual(view(), home);
    fire(stage, "wheel", { deltaY: -100, ctrlKey: true, clientX: 300, clientY: 300 }); assert.ok(view()[2] > home[2]);
    for (let i = 0; i < 40; i += 1) await host.click("zoomIn");
    assert.equal(view()[2], 8);
    ev("pointerdown", 1, 0, 0, "mouse"); ev("pointermove", 1, 90000, 90000, "mouse"); ev("pointerup", 1, 90000, 90000, "mouse");
    assert.ok(view()[0] <= 640 && view()[1] <= 640, "the chart cannot be dragged out of sight");
  },
  "keys: arrows step, plus minus and 0 zoom, Escape closes": async (page) => {
    const host = await shown("liuyao", { page });
    const home = host.view();
    host.tap(host.word("青龙")); host.key("ArrowDown"); assert.notEqual(host.term(), "青龙");
    host.key("Escape"); assert.equal(host.term(), "");
    const stars = await shown("ziwei", { page });
    const first = stars.items().find((el) => /^..$/.test(el.getAttribute("data-hant-word") || ""));  // 竖排：一个字一个元素
    stars.tap(first); const star = stars.term(); stars.key("ArrowDown");
    assert.notEqual(stars.term(), star, "a two-character name is one step");
    host.key("+"); assert.ok(host.view()[2] > home[2]);
    const at = host.view(); host.key("ArrowRight", { shiftKey: true }); assert.equal(Math.round(host.view()[0] - at[0]), -40);
    host.key("0"); assert.deepEqual(host.view(), home);
    assert.equal(host.key("a").defaultPrevented, false);
    assert.equal(host.key("0", { metaKey: true }).defaultPrevented, false, "browser shortcuts stay the browser's");
  },
  "search finds chart items by either name and lines of the reading": async (page) => {
    const host = await shown("ziwei", { page, text: ZIWEI });
    host.type("life"); assert.deepEqual(host.all("#lines .chips button").map((el) => el.textContent), ["命宫"]);
    assert.ok(host.all("#paper .horosa-found").length >= 1);
    host.fire(host.$("q"), "keydown", { key: "Enter" }); assert.equal(host.term(), "命宫");
    host.type("大限"); assert.deepEqual(host.all("#lines .line").map((el) => el.textContent), ["命宫大限"]);
    host.type("a.*(["); assert.match(host.lines(), /都没有「a\.\*\(\[」/);
    host.type(""); assert.equal(host.term(), "");
    assert.equal(host.all("#paper .horosa-found").length, 0);
  },
  "the whole reading opens by section, with real tables": async (page) => {
    const host = await shown("bazi", { page, text: BAZI });
    await host.click("read");
    assert.deepEqual(host.all("#lines summary").map((el) => el.textContent), ["起盘信息", "四柱与三元", "说明"]);
    assert.equal(host.all("#lines table tr").length, 3);
    assert.doesNotMatch(host.lines(), /\||---/);
    await host.click("copy"); assert.deepEqual(host.copied, [BAZI]);
    await host.click("read"); assert.equal(host.$("panel").hidden, true);
  },
  "text that arrives after the chart fills the open panel": async (page) => {
    const host = await shown("bazi", { page });
    host.tap(host.word("年柱")); assert.match(host.lines(), /没有带正文/);
    host.result(null, BAZI); assert.match(host.lines(), /年柱在前/);
    const other = await shown("bazi", { page });
    await other.click("read"); assert.match(other.lines(), /没有带正文/);
    other.result(null, BAZI); assert.match(other.lines(), /年柱在前/);
  },
  "copy gives plain text, and says so when it cannot": async (page) => {
    const host = await shown("bazi", { page, text: BAZI });
    host.tap(host.word("年柱")); await host.click("copy");
    assert.match(host.copied[0], /^年柱\n含义\n[\s\S]*柱 \| 干支 \| 十神\n年柱 \| 戊申 \| 劫\n/);
    assert.equal(host.toast(), "已复制");
    host.clock.run(4000); assert.equal(host.toast(), "");
    const denied = await shown("bazi", { page, noCopy: true });
    denied.tap(denied.word("年柱")); await denied.click("copy"); assert.match(denied.toast(), /没能复制/);
  },
  "asking: an array first, another shape only when the host says the shape is wrong": async (page) => {
    const methods = async (answer) => { const host = await shown("ziwei", { page, answers: { "ui/message": answer } }); host.tap(host.palace("命宫")); await host.click("ask"); return host; };
    const good = await methods(() => ({ result: {} }));
    const [params] = good.calls("ui/message");
    assert.ok(Array.isArray(params.content) && params.role === "user");
    assert.match(params.content[0].text, /紫微命盘.*命宫.*不要手算/);
    assert.equal(good.toast(), "已发到对话里");
    const strict = await methods((p) => (Array.isArray(p.content) ? { error: { code: -32602, message: "content" } } : { result: {} }));
    assert.deepEqual(strict.calls("ui/message").map((p) => Array.isArray(p.content)), [true, false]);
    assert.equal(strict.toast(), "已发到对话里");
    for (const answer of [() => ({ error: { code: -32000, message: "user said no" } }), () => ({ result: { isError: true } })]) {
      const refused = await methods(answer);
      assert.equal(refused.calls("ui/message").length, 1, "never asked twice");
      assert.match(refused.toast(), /已复制好/);
      assert.match(refused.copied[0], /命宫/);
    }
    const silent = await methods(() => null);
    silent.clock.run(20000); await tick();
    assert.equal(silent.toast(), "", "a host that is asking the user is not a failure");
  },
  "ChatGPT: its own calls are used for asking, full screen and memory": async (page) => {
    const used = [];
    const openai = { toolResponseMetadata: { [KEY]: CARDS.ziwei }, sendFollowUpMessage: async (p) => used.push(p.prompt), requestDisplayMode: async (p) => { used.push(p.mode); return p; }, setWidgetState: (s) => { openai.saved = s; } };
    const host = await shown("ziwei", { page, openai });
    await host.click("askAll"); await host.click("full");
    assert.equal(used.length, 2); assert.match(used[0], /完整解读/); assert.equal(used[1], "fullscreen");
    assert.equal(host.calls("ui/message").length, 0);
    host.tap(host.palace("命宫")); assert.equal(openai.saved.term, "命宫");
    const again = await shown("ziwei", { page, openai: { toolResponseMetadata: { [KEY]: CARDS.ziwei }, widgetState: openai.saved } });
    assert.equal(again.term(), "命宫");
  },
  "saving: the host's download when it has one, else the picture to keep by hand": async (page) => {
    const host = await shown("liuyao", { page, caps: { downloadFile: {} } });
    host.tap(host.word("青龙")); await host.click("save");
    const { resource } = host.calls("ui/download-file")[0].contents[0];
    assert.deepEqual([resource.mimeType, resource.uri, resource.blob], ["image/png", "file:///horosa-liuyao.png", "A".repeat(200)]);
    assert.equal(host.toast(), "已交给客户端保存");
    assert.equal(host.fills[1], "picture"); assert.equal(host.fills[0].length, 4);  // 先铺白底再画盘
    const picture = host.pictures[0];
    assert.match(picture, /xmlns="http:\/\/www\.w3\.org\/2000\/svg"/); assert.match(picture, /font-family:-apple-system/);
    assert.doesNotMatch(picture, /horosa-picked/, "the highlight is not part of the chart");
    for (const [caps, answer] of [[{}, null], [{ downloadFile: {} }, () => ({ result: { isError: true } })]]) {
      const plain = await shown("liuyao", { page, caps, answers: answer ? { "ui/download-file": answer } : {} });
      await plain.click("save");
      assert.match(plain.$("shot").getAttribute("src") || plain.$("shot").src, /^data:image\/png/);
    }
    const broken = await shown("liuyao", { page, noPicture: true }); await broken.click("save"); assert.match(broken.toast(), /没有生成/);
  },
  "Chinese text in the drawing never falls back to the system's guess": async (page) => {
    const host = await shown("ziwei", { page });
    const fonts = host.all("#paper [font-family]").map((el) => el.getAttribute("font-family"));
    assert.ok(fonts.length > 10 && fonts.every((name) => /^ywastro/.test(name) || /PingFang SC/.test(name)), fonts[0]);
  },
  "the AI is told what the user looks at, once they stop, and when they leave": async (page) => {
    const host = await shown("bazi", { page, text: BAZI, caps: { updateModelContext: { text: {} } } });
    host.tap(host.word("月柱")); host.clock.run(300); host.tap(host.word("年柱")); host.clock.run(599);
    assert.equal(host.calls("ui/update-model-context").length, 0);
    host.clock.run(1);
    assert.match(host.calls("ui/update-model-context")[0].content[0].text, /^用户正在看「八字命盘」盘上的「年柱」。[\s\S]*柱 年柱 · 干支 戊申 · 十神 劫/);
    await host.click("read"); host.clock.run(600);
    assert.deepEqual(host.calls("ui/update-model-context").map((p) => p.content.length), [1, 0]);
    const plain = await shown("bazi", { page }); plain.tap(plain.word("年柱")); plain.clock.run(9000);
    assert.equal(plain.calls("ui/update-model-context").length, 0, "only hosts that take it");
  },
  "the view is remembered for this chart only": async (page) => {
    const caps = { viewState: { maxBytes: 4096 } };
    const host = await shown("ziwei", { page, caps }); host.tap(host.palace("命宫"));
    const { state } = host.calls("ui/set-view-state").at(-1);
    assert.ok(JSON.stringify(state).length < 200);
    assert.equal((await shown("ziwei", { page, caps, context: { viewState: state } })).term(), "命宫");
    assert.equal((await shown("ziwei", { page, caps, context: { viewState: { ...state, card: "ziwei:other" } } })).term(), "");
    assert.equal((await shown("ziwei", { page, caps, context: { viewState: { ...state, term: "没有这个字" } } })).term(), "");
    const shared = await shown("ziwei", { page, caps: { viewState: { maxBytes: 4096, readOnly: true } } }); shared.tap(shared.palace("命宫"));
    assert.equal(shared.calls("ui/set-view-state").length, 0);
  },
  "the interface follows the host's language and can be switched": async (page) => {
    const host = await shown("ziwei", { page, locale: "en-GB", text: ZIWEI });
    assert.equal(host.$("read").textContent, "Reading"); assert.match(host.$("title").textContent, /Zi Wei/);
    host.tap(host.palace("命宫")); assert.match(host.term(), /^命宫 · Life/); assert.match(host.lines(), /^Related palacesOpposite 迁移宫 · /);
    assert.match(host.lines(), /命宫起点/, "the reading is never translated");
    await host.click("lang");
    assert.equal(host.$("read").textContent, "正文"); assert.equal(host.term(), "命宫"); assert.match(host.lines(), /^三方四正/);
    host.deliver({ method: "ui/notifications/host-context-changed", params: { theme: "dark", locale: "en-US" } });
    assert.equal(host.$("read").textContent, "正文", "the user's choice stays"); assert.equal(host.document.documentElement.dataset.theme, "dark");
  },
  "full screen follows the answer of the host": async (page) => {
    const host = await shown("ziwei", { page, answers: { "ui/request-display-mode": (p) => ({ result: p }) } });
    await host.click("full"); assert.ok(host.document.documentElement.classList.contains("full")); assert.equal(host.$("full").textContent, "退出全屏");
    await host.click("full"); assert.ok(!host.document.documentElement.classList.contains("full"));
    const no = await shown("ziwei", { page, answers: { "ui/request-display-mode": () => ({ result: { mode: "inline" } }) } });
    await no.click("full"); assert.match(no.toast(), /不支持全屏/);
    assert.equal((await shown("ziwei", { page, context: { availableDisplayModes: ["inline"] } })).$("full").hidden, true);
  },
  "host colours are taken as a pair or not at all": async (page) => {
    const style = (host) => host.document.documentElement.getAttribute("style") || "";
    const both = await shown("bazi", { page, context: { styles: { variables: { "--color-background-primary": "#111", "--color-text-primary": "#eee" } } } });
    assert.match(style(both), /--bg:\s*#111/); assert.match(style(both), /--fg:\s*#eee/);
    assert.doesNotMatch(style(await shown("bazi", { page, context: { styles: { variables: { "--color-background-primary": "#111" } } } })), /--bg/);
  },
  "nothing in a chart can run or reach out": async (page) => {
    const svg = "<svg width='100' height='100' onload='x()'><script>x()</script><image href='https://e.example/a.png'/><foreignObject><p>x</p></foreignObject><a href='https://e.example'><text x='1' y='9' onclick='x()'>年柱</text></a><a href='javascript:x()'><text>甲</text></a></svg>";
    const host = open({ ...CARDS.bazi, svg }, { page }); await tick(); host.result(); await tick();
    assert.doesNotMatch(host.$("paper").innerHTML, /script|onload|onclick|example|foreignObject/i);
    host.tap(host.word("年柱")); assert.equal(host.term(), "年柱");
  },
  "loading, cancelled, no chart and a broken chart each say what happened": async (page) => {
    const say = async (act) => { const host = open(CARDS.bazi, { page }); await tick(); act(host); return [host.$("card").hidden, host.$("empty").textContent]; };
    assert.deepEqual(await say(() => {}), [true, "正在排盘…"]);
    assert.deepEqual(await say((h) => h.deliver({ method: "ui/notifications/tool-cancelled", params: {} })), [true, "这次排盘取消了。"]);
    assert.match((await say((h) => h.result(null)))[1], /没有可显示的盘面/);
    assert.match((await say((h) => h.result({ ...CARDS.bazi, svg: "not a drawing" })))[1], /没有画出来/);
  },
  "Traditional output: names, notes and the reading are one script": async (_page, hant) => {
    const text = ZIWEI.replace(/宫/g, "宮").replace(/禄/g, "祿").replace(/总览/, "總覽").replace(/起点/, "起點").replace(/运/, "運");
    const host = await shown("ziwei_hant", { page: hant, locale: "zh-TW", text });
    host.tap(host.palace("命宮"));
    assert.equal(host.term(), "命宮"); assert.match(host.lines(), /含義/); assert.match(host.lines(), /命宮起點/);
    assert.equal(host.all("#paper rect.horosa-near").length, 3);
    const change = host.items().find((el) => !el.hasAttribute("data-hant-word") && ["祿", "權", "科", "忌"].includes(el.textContent.trim()));
    host.tap(change); assert.match(host.term(), /^化[祿權科忌]$/);
  },
};

// 每条：把一处改坏，点名的那条用例必须红（证明用例真的在看这件事）。
const controls = {
  "short names are not expanded": ["if (own(short, raw)) return short[raw];", "", "names printed short are looked up by their full name"],
  "the printed palace name is another item": ["if (raw && /[宫宮]$/.test(name) && raw === name.slice(0, -1)) return name;", "", "a palace marks its opposite and trine palaces"],
  "a palace is counted twice": ['if (target.matches("[aria-label]")) return false; ', "", "a palace marks its opposite and trine palaces"],
  "a saved page waits for a host": ["    if (FILE) { openFile(); return; }\n", "", "a saved page works on its own: chart, meaning, reading, interpretation"],
  "the question is copied without the reading": ['say("attached") + "\\n" + S.text)', 'say("attached"))', "a saved page works on its own: chart, meaning, reading, interpretation"],
  "switching charts drops the open panel": ['if (view === "answer") answer(); else if (view === "reading") reading(); });', "});", "a saved page switches between charts; without a chart it shows the reading"],
  "a picture says tap me": ['S.card && !S.items.length ? "hintPlain" : ', "", "a saved page keeps only pictures that are inside the file"],
  "a linked picture is loaded": [' && /^data:image\\/(?:png|jpeg);base64,/.test(el.getAttribute("href") || "")) continue;', ") continue;", "a saved page keeps only pictures that are inside the file"],
  "a picture chart is remembered like a drawing": ["if (!S.card || FILE) return;", "if (!S.card) return;", "a saved page keeps only pictures that are inside the file"],
  "house numbers are not named": ["if (/_wheel$/.test(kind) && ", "if (false && ", "names printed short are looked up by their full name"],
  "labels with nothing to show are tappable": ["usable(term) && Boolean(noteOf(term) || lookup(term).hits.length)", "usable(term)", "every item on every chart opens something"],
  "table rows lose their column names": ["body(tabled(hit.sec, hit.lines), re)", "body(hit.lines, re)", "a tap shows the meaning and the lines of the reading, table rows with their column names"],
  "one character matches anywhere": ["const loose = (k) => k.length > 1", "const loose = (k) => k.length > 0", "one-character names match whole words only, whole words first"],
  "whole words are not put first": [".sort((a, b) => a[0] - b[0] || a[1] - b[1])", "", "one-character names match whole words only, whole words first"],
  "lookbehind is assumed": ["catch (_) { return false; } })();\n  const wordRe", "catch (_) { return true; } })();\n  const wordRe", "old Safari (no lookbehind) still opens panels"],
  "the wrong palaces are called trine": ['["trine", at(4)]', '["trine", at(3)]', "a palace marks its opposite and trine palaces"],
  "the box on top wins": ["const cost = away * 1000 + Math.hypot((box.left + box.right) / 2 - e.clientX, (box.top + box.bottom) / 2 - e.clientY);", "const cost = -S.items.findIndex((item) => item.el === el);", "where boxes overlap the nearest centre wins; a finger reaches further than a mouse"],
  "a finger has to hit the character": ['(e.pointerType === "mouse" ? 4 : 14)', "4", "where boxes overlap the nearest centre wins; a finger reaches further than a mouse"],
  "an unzoomed swipe is taken from the page": ['if (e.pointerType === "touch" && !S.zoomed && S.mode !== "fullscreen") return;', "", "drag, pinch, double tap, wheel and a page scroll"],
  "a plain wheel zooms": ['if (!e.ctrlKey && !e.metaKey && S.mode !== "fullscreen") return;', "", "drag, pinch, double tap, wheel and a page scroll"],
  "the chart can be dragged away": ["S.x = Math.min(sw * 0.75, Math.max(sw * 0.25 - S.w * S.scale, S.x));", "", "drag, pinch, double tap, wheel and a page scroll"],
  "arrows step by character": ["if (along < 1 || (item.term === S.term && Math.hypot(x - fx, y - fy) < size * 1.8)) continue;", "if (along < 1) continue;", "keys: arrows step, plus minus and 0 zoom, Escape closes"],
  "browser shortcuts are swallowed": ["if (e.ctrlKey || e.metaKey || e.altKey) return;", "", "keys: arrows step, plus minus and 0 zoom, Escape closes"],
  "search text is a pattern": ['new RegExp("(" + escapeRe(q) + ")", "gi")', 'new RegExp("(" + q + ")", "gi")', "search finds chart items by either name and lines of the reading"],
  "search ignores English names": ["[term, english(term), ", "[term, ", "search finds chart items by either name and lines of the reading"],
  "late text is not shown": ["    refresh();\n  }\n  // 面板", "  }\n  // 面板", "text that arrives after the chart fills the open panel"],
  "one message shape only": ['content: [block] }, PATIENT)', 'content: block }, PATIENT)', "asking: an array first, another shape only when the host says the shape is wrong"],
  "every refusal is asked again": ["if (!error || ![-32600, -32602, -32603].includes(error.code)) throw error;", "", "asking: an array first, another shape only when the host says the shape is wrong"],
  "a slow answer counts as a refusal": ["const PATIENT = 600000;", "const PATIENT = 15000;", "asking: an array first, another shape only when the host says the shape is wrong"],
  "ChatGPT's own message call is not used": ['if (window.openai && typeof window.openai.sendFollowUpMessage === "function")', "if (false)", "ChatGPT: its own calls are used for asking, full screen and memory"],
  "the picture has no background": ['pen.fillStyle = "#fff"; pen.fillRect(0, 0, canvas.width, canvas.height);', "", "saving: the host's download when it has one, else the picture to keep by hand"],
  "the highlight is saved with the picture": ['el.classList.remove("horosa-picked", "horosa-near", "horosa-found");\n    svg.setAttribute("xmlns"', ';\n    svg.setAttribute("xmlns"', "saving: the host's download when it has one, else the picture to keep by hand"],
  "a refused download is reported as saved": ["if (!(res && res.isError)) { toast(\"saved\"); return; }", 'toast("saved"); return;', "saving: the host's download when it has one, else the picture to keep by hand"],
  "the drawing keeps one Latin font": ['el.getAttribute("font-family") + ", " + fonts', 'el.getAttribute("font-family")', "Chinese text in the drawing never falls back to the system's guess"],
  "the AI is told at every tap": ["    }, 600);", "    }, 0);", "the AI is told what the user looks at, once they stop, and when they leave"],
  "the AI is never told they left": ['if (view !== "term") tellModel();', "", "the AI is told what the user looks at, once they stop, and when they leave"],
  "the view of another chart is restored": [" || state.card !== cardId()) return;", ") return;", "the view is remembered for this chart only"],
  "a shared view is written": [" && !S.caps.viewState.readOnly", "", "the view is remembered for this chart only"],
  "the host's language is ignored": ['S.lang = /^zh/i.test(host) ? "zh" : "en";', 'S.lang = "zh";', "the interface follows the host's language and can be switched"],
  "a new context undoes the user's language": ["if (!S.langPicked) S.lang", "S.lang", "the interface follows the host's language and can be switched"],
  "a refused full screen is not said": ['if (got !== mode) toast("fullFailed");', "", "full screen follows the answer of the host"],
  "half a colour pair is taken": [' && colors["--color-text-primary"]', "", "host colours are taken as a pair or not at all"],
  "the drawing is not cleaned": ["    clean(svg);\n", "", "nothing in a chart can run or reach out"],
  "a cancelled chart keeps loading": ['if (!S.card) showEmpty("cancelled");', "", "loading, cancelled, no chart and a broken chart each say what happened"],
};

// 页面里没人接的错（async 里抛的）也算这条用例没过；不接的话整个进程会退出，后面的都跑不到。
let stray = null;
process.on("unhandledRejection", (error) => { stray = error; });
const said = (error) => String(error && error.message || error).slice(0, 600);
const run = async (name, page) => {
  stray = null;
  try { await scenarios[name](page, HANT); await tick(); return stray ? "stray: " + said(stray) : "ok"; } catch (error) { return said(error); }
};
const mine = (_, i) => i % parts === part;
const out = { scenarios: {}, controls: {} }, green = {};
for (const name of Object.keys(scenarios).filter(mine)) out.scenarios[name] = green[name] = await run(name, PAGE);
for (const [name, [good, bad, scenario]] of Object.entries(controls).filter(mine)) {
  const found = PAGE.split(good).length - 1;
  if (found !== 1) out.controls[name] = `the line to break is in the page ${found} times`;
  else if ((green[scenario] ??= await run(scenario, PAGE)) !== "ok") out.controls[name] = "its scenario is not green on the real page";
  else out.controls[name] = (await run(scenario, PAGE.replace(good, () => bad))) === "ok" ? "missed" : "caught";
}
console.log(JSON.stringify(out));
