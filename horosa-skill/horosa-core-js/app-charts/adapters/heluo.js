// 河洛理数 — the app's center column (HeLuoMain.render → HeLuoViews.HeLuoCenter inside StageParts.Stage, shusuan.less /
// luckTable.less `.shus-*`) is HTML. m is the page's getModel() product; the run's result carries all of it — the skill's
// tools/heluo.js returns the same chart / dayun / judge / solarTerm the text was built from, plus a board_context with the two
// things only the board reads (年柱纳音, chartExtras) — so the app's own component renders (SSR, nothing re-derived here) and
// the markup is laid out as SVG with the stylesheet's numbers.
// The column is one long page; on paper it is split along the app's own sections, one figure each (options.part): detail =
// the 先天 / 后天 / 天数 / 地数 strip + 四柱 + 起卦详情, xian / hou = the 先天卦 / 后天卦 sections (爻画 + 纳甲六亲世应 + 元堂, the
// facts beside it, then 卦义 … 爻辞推命), daxian = the twelve 大限 heads of the 大限与流年 table (the ~80 yearly rows are in the
// report's own table). Buttons and the 流月 / 流日 drill-down are not drawn.
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { DOMParser } from 'linkedom';
import HeLuoMain from '@horosa-app/components/shusuan/HeLuoMain.js';
import { HeLuoCenter } from '@horosa-app/components/shusuan/HeLuoViews.js';
import { cnxText as tx, cnxWidth } from './cnxkit.js';

const C = {
  text: 'var(--horosa-text, #1f1f1f)',
  soft: 'var(--horosa-text-soft, #888)',
  muted: 'var(--horosa-muted, #999)',
  accent: 'var(--horosa-accent, #c9a86a)',
  accentStrong: 'var(--horosa-accent-strong, #b07d20)',
  line: 'var(--horosa-border-soft, rgba(107, 92, 66, 0.13))',
  lineStrong: 'var(--horosa-border-strong, rgba(107, 92, 66, 0.28))',
  panel: 'var(--horosa-panel-soft, rgba(245, 240, 231, 0.8))',
  ji: 'var(--horosa-jx-ji, #156b39)',
  xiong: 'var(--horosa-jx-xiong, #c0392b)',
};
const W = 768;
const X0 = 24; // .shus-body padding 18 24
const INNER = W - X0 * 2;
const NO_LINE_START = /[。，、；：？！」』）》〉】,.;:?!)\]]/;

const cls = (el) => ` ${(el && el.getAttribute && el.getAttribute('class')) || ''} `;
const has = (el, name) => cls(el).includes(` ${name} `);
const txt = (el) => (el ? el.textContent : '');

// inline text with the colours its spans carry: [{ ch, color, weight }] — `.shus-tags` children sit 16 px apart
function runs(el, color = C.text, weight = 400) {
  const out = [];
  const walk = (node, c, w) => {
    // ・ → ·: the report's text font has no U+30FB, and one missing character would switch the whole line to another font
    if (node.nodeType === 3) { for (const ch of node.textContent.replace(/・/g, ' · ')) out.push({ ch, c, w }); return; }
    if (node.nodeType !== 1) return;
    const nc = has(node, 'shus-ji') ? C.ji : has(node, 'shus-xiong') ? C.xiong
      : (has(node, 'shus-ping') || has(node, 'shus-quiet') || has(node, 'is-bad') || has(node, 'shus-lead-year')) ? C.soft
        : has(node, 'shus-lead-age') ? C.accentStrong : c;
    const nw = node.tagName === 'B' || node.tagName === 'STRONG' ? 600 : w;
    const kids = [...node.childNodes];
    kids.forEach((kid, i) => {
      if (i && has(node, 'shus-tags')) out.push({ ch: '\u3000', c: nc, w: nw });
      walk(kid, nc, nw);
    });
  };
  walk(el, color, weight);
  return out;
}

// browser line breaking for CJK text: any character may start a line except closing punctuation (it hangs instead)
function wrap(chars, size, width) {
  const lines = [[]];
  let used = 0;
  for (const it of chars) {
    if (it.ch === '\n') { lines.push([]); used = 0; continue; }
    const w = cnxWidth(it.ch, size);
    if (used && used + w > width && !NO_LINE_START.test(it.ch)) { lines.push([]); used = 0; }
    lines[lines.length - 1].push(it);
    used += w;
  }
  return lines;
}

function drawLine(out, line, x, y, size) {
  let at = x;
  for (let i = 0; i < line.length;) {
    let j = i;
    while (j < line.length && line[j].c === line[i].c && line[j].w === line[i].w) j += 1;
    const s = line.slice(i, j).map((it) => it.ch).join('');
    const lead = s.length - s.trimStart().length;
    out.push(tx(at + cnxWidth(s.slice(0, lead), size), y, s.trim(), size, line[i].c, line[i].w, 'start'));
    at += cnxWidth(s, size);
    i = j;
  }
}

function paragraph(out, chars, x, y, size, lh, width) {
  const lines = wrap(chars, size, width);
  lines.forEach((line, i) => drawLine(out, line, x, y + (i + 0.5) * lh, size));
  return lines.length * lh;
}

const rule = (out, x, y, w, color = C.line) => out.push(`<line x1="${x}" y1="${y}" x2="${x + w}" y2="${y}" stroke="${color}" stroke-width="1"/>`);

// .shus-facts: dt 13 px (minmax(min(96px, 40%), 148px)) | gap 20 | dd 14 px, both on a 1.7 line, padding 5 0, a hairline between
function facts(out, dl, x, y, width) {
  if (!dl) return 0;
  const dtW = Math.min(148, Math.max(96, width * 0.205));
  let at = y;
  const rows = [...dl.children];
  rows.forEach((row, i) => {
    out.push(tx(x, at + 5 + 11.9, txt(row.querySelector('dt')), 13, C.soft, 400, 'start'));
    const h = paragraph(out, runs(row.querySelector('dd')), x + dtW + 20, at + 5, 14, 23.8, width - dtW - 20);
    at += 10 + h;
    if (i < rows.length - 1) { rule(out, x, at + 0.5, width); at += 1; }
  });
  return at - y;
}

// .shus-sec-head: h3 16 px 600 on a 1.6 line; the quiet note at the right edge; 8 px below
function secHead(out, sec, y) {
  out.push(tx(X0, y + 12.8, txt(sec.querySelector('h3')), 16, C.text, 600, 'start'));
  const note = sec.querySelector('.shus-sec-head .shus-quiet');
  if (note) out.push(tx(W - X0, y + 14.2, txt(note), 13, C.muted, 400, 'end'));
  return 25.6 + 8;
}

// .shus-grid: rounded hairline frame on the soft panel, cells parted by hairlines
function grid(out, y, h, cols) {
  out.push(`<rect x="${X0 + 0.5}" y="${y + 0.5}" width="${INNER - 1}" height="${h - 1}" rx="10" fill="${C.panel}" stroke="${C.line}" stroke-width="1"/>`);
  for (let i = 1; i < cols; i += 1) {
    const x = X0 + (INNER / cols) * i;
    out.push(`<line x1="${x}" y1="${y}" x2="${x}" y2="${y + h}" stroke="${C.line}" stroke-width="1"/>`);
  }
}

function partDetail(doc, out) {
  let y = 14;
  out.push(tx(X0, y + 14, txt(doc.querySelector('.shus-head h2')), 20, C.text, 600, 'start'));
  y += 28 + 14;
  rule(out, 0, y + 0.5, W);
  y += 1 + 18;
  const [strip, pillars] = doc.querySelectorAll('.shus-body > .shus-grid');
  // 先天卦 / 后天卦 / 天数 / 地数: label 12 px, value 16 px 600; cell padding 10 14 11
  grid(out, y, 65, 4);
  [...strip.children].forEach((cell, i) => {
    const x = X0 + (INNER / 4) * i + 14;
    out.push(tx(x, y + 10 + 9.6, txt(cell.querySelector('.shus-cell-label')), 12, C.soft, 400, 'start'));
    drawLine(out, runs(cell.querySelector('.shus-cell-value'), C.text, 600), x, y + 10 + 19.2 + 1 + 12, 16);
  });
  y += 65 + 14;
  // 四柱: label 12 px over the 干支 in 28 px, one colour per character by element, centred
  grid(out, y, 81, 4);
  [...pillars.children].forEach((cell, i) => {
    const cx = X0 + (INNER / 4) * (i + 0.5);
    out.push(tx(cx, y + 10 + 9.6, txt(cell.querySelector('.shus-cell-label')), 12, C.soft));
    const chars = [...cell.querySelectorAll('strong i')];
    if (!chars.length) out.push(tx(cx, y + 48, txt(cell.querySelector('strong')), 28, C.text, 600));
    chars.forEach((c, k) => {
      const color = (/color:\s*([^;]+)/.exec(c.getAttribute('style') || '') || [])[1] || C.text;
      out.push(tx(cx + (k - (chars.length - 1) / 2) * 30, y + 10 + 19.2 + 19.6, c.textContent, 28, color, 600));
    });
  });
  y += 81 + 28;
  const sec = doc.querySelector('.shus-body > .shus-sec');
  y += secHead(out, sec, y);
  return y + facts(out, sec.querySelector('.shus-facts'), X0, y, INNER);
}

// .shus-yaos: rows 28 px high — 纳甲六亲 (世 / 应 darker) right-aligned | 96 × 7 bar | 爻名, 14 px gaps, 300 px wide; 元堂 in accent
function yaoRows(out, el, x, y) {
  const side = (300 - 96 - 28) / 2;
  [...el.children].forEach((row, i) => {
    const cy = y + i * 28 + 14;
    const yuan = has(row, 'is-yuan');
    const [najia, bar, name] = row.children;
    const mark = najia.querySelector('em');
    let right = x + side;
    if (mark) {
      out.push(tx(right, cy, txt(mark), 13, yuan ? C.accentStrong : C.text, 400, 'end'));
      right -= cnxWidth(`${txt(mark)} `, 13);
    }
    out.push(tx(right, cy, txt(najia.querySelector('span')), 13, yuan ? C.accentStrong : C.soft, 400, 'end'));
    const bx = x + side + 14;
    const fill = yuan ? C.accent : C.text;
    if (has(bar, 'is-yang')) out.push(`<rect x="${bx}" y="${cy - 3.5}" width="96" height="7" fill="${fill}" stroke="none"/>`);
    else for (const dx of [0, 96 * 0.57]) out.push(`<rect x="${bx + dx}" y="${cy - 3.5}" width="${96 * 0.43}" height="7" fill="${fill}" stroke="none"/>`);
    out.push(tx(bx + 96 + 14, cy, txt(name), 13, yuan ? C.accentStrong : C.soft, 400, 'start'));
  });
  return 6 * 28;
}

function partGua(doc, out, index) {
  const sec = doc.querySelectorAll('.shus-body > .shus-sec')[index];
  let y = 14 + secHead(out, sec, 14);
  const [gua, meta] = sec.querySelectorAll('.shus-grid > .shus-cell');
  const half = INNER / 2;
  const inner = [];
  drawLine(inner, runs(gua.querySelector('.shus-gua-name'), C.text, 600), X0 + 14, y + 10 + 14, 18);
  const left = 10 + 28 + 10 + yaoRows(inner, gua.querySelector('.shus-yaos'), X0 + 14, y + 10 + 28 + 10) + 11;
  const right = 10 + facts(inner, meta.querySelector('.shus-facts'), X0 + half + 14, y + 10, half - 28) + 11;
  const h = Math.max(left, right);
  grid(out, y, h, 2);
  out.push(...inner);
  y += h + 6;
  const paras = [...sec.children].find((el) => has(el, 'shus-facts'));
  if (paras) return y + facts(out, paras, X0, y, INNER);
  const none = [...sec.children].find((el) => has(el, 'shus-quiet'));
  return y + (none ? paragraph(out, runs(none, C.muted), X0, y, 13, 22, INNER) : 0);
}

// the 大限 heads: 先天 / 后天 + ages + years | 卦 | 动爻 | 吉凶 | the line's text with 阳9 / 阴6 at the right edge
function partDaxian(doc, out) {
  const secs = doc.querySelectorAll('.shus-body > .shus-sec');
  let y = 14 + secHead(out, secs[secs.length - 1], 14);
  const col = { lead: X0, gua: X0 + 216, yao: X0 + 290, ji: X0 + 338, text: X0 + 372 };
  const textW = W - X0 - 40 - col.text;
  const cell = (row, name) => row.querySelector(`.shus-c-${name}`);
  rule(out, X0, y + 0.5, INNER, C.lineStrong);
  y += 1;
  for (const row of doc.querySelectorAll('.shus-lt-row.is-step')) {
    const mid = y + 7 + 11.9;
    const lead = cell(row, 'lead').querySelector('.shus-lt-btn') || cell(row, 'lead');
    let x = col.lead;
    for (const part of lead.children) {
      const size = part.tagName === 'B' ? 16 : (has(part, 'shus-lead-year') ? 13 : 14);
      const line = runs({ nodeType: 1, childNodes: [part], getAttribute: () => '', tagName: 'DIV' });
      drawLine(out, line, x, mid, size);
      x += cnxWidth(part.textContent, size) + 9;
    }
    drawLine(out, runs(cell(row, 'gua')), col.gua, mid, 14);
    drawLine(out, runs(cell(row, 'yao')), col.yao, mid, 14);
    drawLine(out, runs(cell(row, 'ji')), col.ji, mid, 14);
    const [verse, year] = cell(row, 'text').children;
    out.push(tx(W - X0, mid, txt(year), 13, C.soft, 400, 'end'));
    const h = paragraph(out, runs(verse), col.text, y + 7, 13, 23.8, textW);
    y += 7 + Math.max(h, 23.8) + 4;
    rule(out, X0, y + 0.5, INNER);
    y += 1;
  }
  return y;
}

export function renderHeluo(data, options = {}) {
  const h = data && data.heluo;
  const ctx = h && h.board_context;
  if (!h || !h.chart || !h.dayun || !h.judge || !ctx || !ctx.extras) {
    throw new Error('heluo: needs heluo.chart / dayun / judge and board_context (nayin, extras) from the engine result');
  }
  const norm = (data && data.input_normalized) || {};
  // HeLuoMain.getModel()'s m, every member taken from the run
  const opts = {};
  for (const key of ['ziShuMode', 'jiGongMode', 'zhiZunEnabled', 'pureGanKunVariant', 'liunianStep2', 'huangdiOffset']) {
    if (norm[key] !== undefined) opts[key] = norm[key];
  }
  // the page tells 先天 from 后天 steps by object identity (dy.xian.indexOf(step)); the result went through JSON, so give the
  // three lists the same objects back
  const dy = { ...h.dayun, all: [...h.dayun.xian, ...h.dayun.hou] };
  const m = {
    fourPillars: h.fourPillars, monthZhi: h.monthZhi, hourZhi: h.hourZhi, birthYear: h.birthYear, gender: h.gender,
    chart: h.chart, dy, jg: h.judge, st: h.solarTerm, nayin: ctx.nayin, extras: ctx.extras, opts,
  };
  const view = Object.create(HeLuoMain.prototype);
  view.props = { slot: 'center', quHuaGong: norm.quHuaGong, opts };
  const html = renderToStaticMarkup(createElement(HeLuoCenter, { m, najia: (name) => view.najia(name), jieQi: () => '' }));
  const doc = new DOMParser().parseFromString(`<!doctype html><html><body>${html}</body></html>`, 'text/html');
  const out = [];
  const part = options.part || 'detail';
  let bottom;
  if (part === 'detail') bottom = partDetail(doc, out);
  else if (part === 'xian') bottom = partGua(doc, out, 1);
  else if (part === 'hou') bottom = partGua(doc, out, 2);
  else if (part === 'daxian') bottom = partDaxian(doc, out);
  else throw new Error(`heluo: unknown part ${part}`);
  const H = Math.ceil(bottom + 14);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${out.join('')}</svg>`;
  return { svg, width: W, height: H, themeScope: 'horosa-astro-redesign horosa-huangji-redesign' };
}
