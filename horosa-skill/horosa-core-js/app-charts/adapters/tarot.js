// 塔罗 — the app's card table (TarotMain.renderCenter → stage/CardStage.js, tarot.less `.trt-*`, redesigned in v3.18.0) is HTML:
// the title strip, then a cloth whose slots (card, position label above, name / 正逆 / keywords below or beside) carry the pixel
// geometry stage/spreadLayouts.js solved for an 880 × 760 table, the 牌阵连线, the 大阵 headings, or — for 开钥 — one row of
// cards per operation; and the attribution line.
// The run's board_context is the reading the engine drew (card ids, orientation, positions, deck, settings); the card objects are
// taken back from the app's own deck tables by id (the sid must match, otherwise nothing is drawn). renderCenter runs with the
// app's own code (SSR on a bare instance, every card face up) and its markup is laid out as SVG with the stylesheet's
// light-theme numbers.
// Pictures: the app's cardImageUrl names the file (tarot-art/<deck>/<file>.jpg). `options.art` lists the files this install ships
// ({ href: [w, h] }, from the Python package); a card whose file is not listed falls back to the app's own SymbolFace — what its
// <img onError> does. The <image> keeps the app-relative href; the Python side embeds the file.
import { createElement, Fragment } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { DOMParser } from 'linkedom';
import TarotMain from '@horosa-app/components/tarot/TarotMain.js';
import { getDeck, getDeckCards } from '@horosa-app/components/tarot/engine/deckRegistry.js';
import { cardImageUrl } from '@horosa-app/components/tarot/engine/cardArt.js';
import { makeBlankCard } from '@horosa-app/components/tarot/decks/core78.js';
import { SPREADS } from '@horosa-app/components/tarot/engine/spreads.js';
import { statePatchFromSavedSettings } from '@horosa-app/components/tarot/engine/settingsMap.js';
import { SymbolFace } from '@horosa-app/components/tarot/stage/CardFace.js';
import { cnxEsc as esc, cnxWidth } from './cnxkit.js';

const C = {
  text: 'var(--horosa-text, #1f1f1f)',
  soft: 'var(--horosa-text-soft, #666)',
  muted: 'var(--horosa-muted, #888)',
  accent: 'var(--horosa-accent, #9a6a25)',
  accentStrong: 'var(--horosa-accent-strong, #7d5419)',
  accentSoft: 'var(--horosa-accent-soft, rgba(154, 106, 37, 0.12))',
  paper: 'var(--horosa-surface-solid, #fffdf8)',
  raised: 'var(--horosa-surface-raised, #f3efe6)',
  border: 'var(--horosa-border, rgba(107, 92, 66, 0.2))',
  xiong: 'var(--horosa-jx-xiong, #c0392b)',
};
const n2 = (v) => Number(v.toFixed(2));

function tx(x, y, s, size, color, weight = 400, anchor = 'middle', extra = '') {
  if (s == null || `${s}`.trim() === '') return '';
  return `<text x="${n2(x)}" y="${n2(y)}" font-size="${size}" font-weight="${weight}" fill="${color}" text-anchor="${anchor}" dominant-baseline="central"${extra}>${esc(s)}</text>`;
}

function styleOf(el) {
  const out = {};
  `${(el && el.getAttribute('style')) || ''}`.split(';').forEach((decl) => {
    const i = decl.indexOf(':');
    if (i > 0) out[decl.slice(0, i).trim()] = decl.slice(i + 1).trim();
  });
  return out;
}

const has = (el, cls) => !!el && ` ${el.getAttribute('class') || ''} `.includes(` ${cls} `);
const kids = (el) => [...(el ? el.children : [])];
const px = (style, key) => parseFloat(style[key]) || 0;
const one = (el, cls) => kids(el).find((k) => has(k, cls));

// ─────────────────────────────── text blocks ───────────────────────────────

/** Break runs [{ t, size, color, weight }] into lines no wider than max: between CJK characters, at spaces in Latin runs, or —
 *  keepWords (word-break: keep-all) — only after punctuation. A `whole` run never breaks. */
function wrapRuns(runs, max, keepWords = false) {
  const atoms = runs.flatMap((r) => {
    if (r.whole) return [{ ...r }];
    const parts = `${r.t}`.match(keepWords ? /[^、，；。 ]+[、，；。 ]*/g : /[A-Za-z0-9.'’()&/\-]+ ?|\s+|./gu) || [];
    return parts.map((t) => ({ ...r, t }));
  });
  const lines = [[]];
  let used = 0;
  for (const a of atoms) {
    const w = cnxWidth(a.t, a.size) + (a.gap || 0);
    if (used && used + cnxWidth(a.t.trimEnd(), a.size) + (a.gap || 0) > max + 0.5) {
      lines.push([]);
      used = 0;
      if (!a.t.trim()) continue;
    }
    lines[lines.length - 1].push(used ? a : { ...a, gap: 0 });
    used += used ? w : w - (a.gap || 0);
  }
  return lines.filter((l) => l.length);
}

function drawRuns(out, lines, { x, y, width, lh, align }) {
  lines.forEach((line, i) => {
    if (align !== 'start' && line.every((a) => a.color === line[0].color && a.size === line[0].size && !a.gap)) {
      // one style: anchored, so a Latin line sits true whatever the font's real widths are
      out.push(tx(align === 'end' ? x + width : x + width / 2, y + lh * (i + 0.5), line.map((a) => a.t).join('').trim(), line[0].size, line[0].color, line[0].weight || 400, align));
      return;
    }
    const w = line.reduce((t, a) => t + cnxWidth(a.t, a.size) + (a.gap || 0), 0);
    let at = align === 'start' ? x : align === 'end' ? x + width - w : x + (width - w) / 2;
    for (let k = 0; k < line.length;) {
      let j = k + 1;
      while (j < line.length && line[j].color === line[k].color && line[j].size === line[k].size && !line[j].gap) j += 1;
      const text = line.slice(k, j).map((a) => a.t).join('');
      at += line[k].gap || 0;
      out.push(tx(at, y + lh * (i + 0.5), text.trimEnd(), line[k].size, line[k].color, line[k].weight || 400, 'start'));
      at += cnxWidth(text, line[k].size);
      k = j;
    }
  });
  return lines.length * lh;
}

const plain = (el, size, color, weight) => (el ? [{ t: el.textContent, size, color, weight }] : []);

/** .trt-cap: 牌位名 (beside only), 牌名 + 正逆, English, the second pair of the crossed cards, keywords, 尊位 */
function drawCaption(out, cap, slot, crowd) {
  const beside = has(cap, 'is-beside');
  const left = has(cap, 'is-left');
  const width = px(styleOf(cap), 'width');
  const x = !beside ? slot.x + slot.w / 2 - width / 2 : left ? slot.x - 12 - width : slot.x + slot.w + 12;
  const align = !beside ? 'middle' : left ? 'end' : 'start';
  let y = beside ? slot.y : slot.y + slot.h + (crowd ? 5 : 7);
  for (const el of kids(cap)) {
    if (has(el, 'trt-cap-label')) {
      y += drawRuns(out, wrapRuns(plain(el, 13, C.soft), width), { x, y, width, lh: 17.55, align }) + 3;
    } else if (has(el, 'trt-cap-name')) {
      const [b, i] = [el.querySelector('b'), el.querySelector('i')];
      const runs = plain(b, crowd ? 12 : 15, crowd ? C.soft : C.text, crowd ? 400 : 600);
      if (i && i.textContent) runs.push({ t: i.textContent, size: 12, color: has(i, 'is-reversed') ? C.xiong : C.muted, gap: 6, whole: true });
      y += drawRuns(out, wrapRuns(runs, width), { x, y, width, lh: crowd ? 15 : 21, align });
    } else if (has(el, 'trt-cap-en')) {
      y += drawRuns(out, wrapRuns(plain(el, crowd ? 11 : 12, C.muted), width), { x, y, width, lh: crowd ? 14 : 17, align });
    } else if (has(el, 'trt-cap-words')) {
      y += 2 + drawRuns(out, wrapRuns(plain(el, 12, C.muted), width, true), { x, y: y + 2, width, lh: 17.4, align });
    } else if (has(el, 'trt-cap-mark')) {
      y += 1 + drawRuns(out, wrapRuns(plain(el, 12, C.accentStrong), width), { x, y: y + 1, width, lh: 17.4, align });
    }
  }
  return y;
}

// ─────────────────────────────── a card ───────────────────────────────

// tarot.less for the symbol face, as presentation attributes (stroke widths are screen pixels: vector-effect non-scaling-stroke)
function faceAttrs(el, tone, scale) {
  const cls = (name) => has(el, name);
  const sw = (v) => n2(v / scale);
  if (cls('trt-face-paper')) return `fill="${C.paper}" stroke="none"`;
  if (cls('trt-face-tint')) return `fill="${C.accentSoft}" stroke="none"`;
  if (cls('trt-face-line')) return `fill="none" stroke="${C.accent}" stroke-width="${sw(cls('is-thin') ? 0.6 : 1)}"`;
  if (cls('trt-ink')) return `fill="none" stroke="${tone}" stroke-width="${sw(1.2)}" stroke-linecap="round" stroke-linejoin="round"`;
  if (cls('trt-ink-fill')) return `fill="${tone}" stroke="none"`;
  if (cls('trt-ink-thin')) return `stroke-width="${sw(0.7)}"`;
  const size = cls('trt-face-sign') ? 52 : cls('trt-face-inset') ? 11 : cls('is-small') ? 10 : 13;
  if (cls('trt-face-no') || cls('trt-face-index') || cls('trt-face-inset') || cls('trt-face-sign')) return `fill="${tone}" stroke="none" font-size="${size}"`;
  return '';
}

function faceMarkup(el, tone, scale) {
  const tag = el.tagName.toLowerCase();
  const own = [...el.attributes].filter((a) => a.name !== 'class' && a.name !== 'style').map((a) => `${a.name}="${esc(a.value)}"`);
  const font = styleOf(el)['font-family'];
  if (font) own.push(`font-family="${esc(font)}"`);
  const inner = el.children.length ? kids(el).map((k) => faceMarkup(k, tone, scale)).join('') : esc(el.textContent);
  return `<${tag} ${[faceAttrs(el, tone, scale), ...own].filter(Boolean).join(' ')}>${inner}</${tag}>`;
}

/** A face-up card in its box: the picture (or the app's symbol face) inside a 2 px frame in the suit colour */
function drawCard(el, box, ctx) {
  const suit = styleOf(el)['--trt-suit'] || C.accent;
  const img = el.querySelector('.trt-side.is-front .trt-face-img');
  const src = img && img.getAttribute('src');
  const { x, y, w, h } = box;
  const out = [`<rect x="${n2(x)}" y="${n2(y)}" width="${n2(w)}" height="${n2(h)}" rx="6" fill="${C.raised}" stroke="none"/>`];
  if (src && ctx.art[src]) {
    out.push(`<image href="${esc(src)}" x="${n2(x + 1)}" y="${n2(y + 1)}" width="${n2(w - 2)}" height="${n2(h - 2)}" preserveAspectRatio="none"/>`);
  } else {
    const face = src ? ctx.symbolFor(src) : el.querySelector('.trt-side.is-front .trt-face-svg');
    if (face) {
      const [sx, sy] = [(w - 2) / 100, (h - 2) / 170];
      const tone = has(face, 'is-red') ? C.xiong : has(face, 'is-black') ? C.text : C.accentStrong;
      out.push(`<g transform="translate(${n2(x + 1)} ${n2(y + 1)}) scale(${sx.toFixed(4)} ${sy.toFixed(4)})">${kids(face).map((k) => faceMarkup(k, tone, sx)).join('')}</g>`);
    }
  }
  out.push(`<rect x="${n2(x + 1)}" y="${n2(y + 1)}" width="${n2(w - 2)}" height="${n2(h - 2)}" rx="5" fill="none" stroke="${suit}" stroke-width="2"/>`);
  return turn(out.join(''), box, has(el, 'is-reversed') ? 180 : 0);
}

function turn(svg, { x, y, w, h }, deg) {
  if (!deg) return svg;
  const [cx, cy] = [x + w / 2, y + h / 2];
  return `<g transform="translate(${n2(cx)} ${n2(cy)}) rotate(${deg}) translate(${n2(-cx)} ${n2(-cy)})">${svg}</g>`;
}

// ─────────────────────────────── the table ───────────────────────────────

/** What is left of a line outside the text boxes (the app masks the 牌阵连线 where they meet a caption) */
function outside([x1, y1, x2, y2], boxes) {
  let parts = [[0, 1]];
  for (const b of boxes) {
    let [t0, t1] = [0, 1];
    for (const [p, d, lo, hi] of [[x1, x2 - x1, b.x, b.x + b.w], [y1, y2 - y1, b.y, b.y + b.h]]) {
      if (!d) { if (p < lo || p > hi) t1 = -1; continue; }
      const [a, z] = [(lo - p) / d, (hi - p) / d].sort((m, n) => m - n);
      t0 = Math.max(t0, a);
      t1 = Math.min(t1, z);
    }
    if (t0 < t1) parts = parts.flatMap(([a, z]) => [[a, Math.min(z, t0)], [Math.max(a, t1), z]].filter(([m, n]) => n - m > 1e-6));
  }
  return parts.map(([a, z]) => [x1 + (x2 - x1) * a, y1 + (y2 - y1) * a, x1 + (x2 - x1) * z, y1 + (y2 - y1) * z]);
}

function layoutCloth(cloth, x0, y0, ctx) {
  const size = styleOf(cloth);
  const crowd = has(cloth, 'is-crowd');
  const out = [];
  const links = cloth.querySelector('.trt-links');
  if (links) {
    const num = (el, key) => Number(el.getAttribute(key));
    const boxes = [...links.querySelectorAll('.trt-mask-off')].map((r) => ({ x: num(r, 'x'), y: num(r, 'y'), w: num(r, 'width'), h: num(r, 'height') }));
    for (const l of links.querySelectorAll('line')) {
      for (const [a, b, c, d] of outside(['x1', 'y1', 'x2', 'y2'].map((k) => num(l, k)), boxes)) {
        out.push(`<line x1="${n2(x0 + a)}" y1="${n2(y0 + b)}" x2="${n2(x0 + c)}" y2="${n2(y0 + d)}" stroke="${C.accent}" stroke-width="1" stroke-dasharray="2 5"/>`);
      }
    }
  }
  for (const head of kids(cloth).filter((el) => has(el, 'trt-headword'))) {
    const s = styleOf(head);
    const row = has(head, 'is-row');
    const width = px(s, 'width') - (row ? 8 : 0);
    const lines = wrapRuns(plain(head, 13, C.accentStrong), width);
    drawRuns(out, lines, { x: x0 + px(s, 'left'), y: y0 + px(s, 'top') - (row ? lines.length * 17.55 / 2 : 0), width, lh: 17.55, align: row ? 'end' : 'middle' });
  }
  const over = []; // z-index: the crossing card lies over the first one, a 盖牌 over its own card
  for (const el of kids(cloth).filter((k) => has(k, 'trt-slot'))) {
    const s = styleOf(el);
    const slot = { x: x0 + px(s, 'left'), y: y0 + px(s, 'top'), w: px(s, 'width'), h: px(s, 'height') };
    const label = one(el, 'trt-slot-label');
    if (label) {
      const width = px(styleOf(label), 'width');
      const lh = crowd ? 14.4 : 17.55;
      const lines = wrapRuns(plain(label, crowd ? 12 : 13, C.soft), width);
      drawRuns(out, lines, { x: slot.x + slot.w / 2 - width / 2, y: slot.y - (crowd ? 4 : 7) - lines.length * lh, width, lh, align: 'middle' });
    }
    const holder = one(el, 'trt-deal') || el;
    const card = one(holder, 'trt-card');
    if (!card) continue;
    const crossing = has(el, 'is-crossing');
    (crossing ? over : out).push(turn(drawCard(card, slot, ctx), slot, crossing ? 90 : 0));
    const lid = one(holder, 'trt-overlay');
    if (lid) {
      const ls = styleOf(lid);
      const [w, h] = [px(ls, 'width'), px(ls, 'height')];
      over.push(drawCard(one(lid, 'trt-card'), { x: slot.x + slot.w * 1.1 - w, y: slot.y + slot.h * 1.08 - h, w, h }, ctx));
    }
    const cap = one(el, 'trt-cap');
    if (cap) drawCaption(out, cap, slot, crowd);
  }
  return { svg: out.join('') + over.join(''), w: px(size, 'width'), h: px(size, 'height') };
}

/** 开钥: one section per operation — number, name, where the significator fell — over its counting chain; the fifth is a list */
function layoutOok(ook, x0, y0, width, ctx) {
  const out = [];
  let y = y0;
  kids(ook).forEach((sec, i) => {
    if (i) {
      y += 18;
      out.push(`<line x1="${x0}" y1="${n2(y + 0.5)}" x2="${x0 + width}" y2="${n2(y + 0.5)}" stroke="${C.border}" stroke-width="1"/>`);
      y += 17;
    }
    const head = sec.querySelector('header');
    let x = x0;
    const mid = y + 14;
    const put = (el, size, color, weight, gap) => {
      if (!el) return;
      out.push(tx(x, mid, el.textContent, size, color, weight, 'start'));
      x += cnxWidth(el.textContent, size) + gap;
    };
    put(head.querySelector('i'), 18, C.accentStrong, 400, 12);
    put(head.querySelector('h3'), 16, C.text, 600, 12);
    kids(head.querySelector('p')).forEach((el) => put(el, 13, el.tagName === 'B' ? C.accentStrong : C.muted, el.tagName === 'B' ? 500 : 400, 8));
    y += 28 + 10;
    const chain = sec.querySelector('.trt-ook-chain');
    if (chain) {
      let cx = x0;
      let rowH = 0;
      for (const item of kids(chain)) {
        if (!has(item, 'trt-ook-card')) { rowH = drawRuns(out, wrapRuns(plain(item, 13, C.muted), width), { x: x0, y, width, lh: 22, align: 'start' }); continue; }
        const w = px(styleOf(item), 'width');
        if (cx > x0 && cx + w > x0 + width) { cx = x0; y += rowH + 14; rowH = 0; }
        const face = one(item, 'trt-card') ? item : kids(item)[0];
        const fs = styleOf(face);
        const [fw, fh] = [px(fs, 'width'), px(fs, 'height')];
        out.push(drawCard(face.querySelector('.trt-card'), { x: cx + (w - fw) / 2, y, w: fw, h: fh }, ctx));
        let ty = y + fh + 6;
        for (const line of kids(item).slice(1)) {
          const name = line.tagName === 'B';
          const sig = name && has(item, 'is-sig');
          ty += drawRuns(out, wrapRuns(plain(line, name ? 12 : 11, sig ? C.accentStrong : name ? C.soft : C.muted, sig ? 600 : 400), w), { x: cx, y: ty, width: w, lh: name ? 16.2 : 14, align: 'middle' }) + (name ? 2 : 0);
        }
        rowH = Math.max(rowH, ty - y);
        cx += w + 12;
      }
      y += rowH;
    }
    for (const li of sec.querySelectorAll('li')) {
      let lx = x0;
      for (const el of kids(li)) {
        out.push(tx(lx, y + 4 + 10.2, el.textContent, 13, el.tagName === 'B' ? C.text : el.tagName === 'EM' ? C.muted : C.soft, el.tagName === 'B' ? 500 : 400, 'start'));
        lx += cnxWidth(el.textContent, 13) + 14;
      }
      y += 28.4;
    }
  });
  return { svg: out.join(''), w: width, h: y - y0 };
}

// ─────────────────────────────── entry ───────────────────────────────

function resolver(deck) {
  const byId = new Map(getDeckCards(deck.id).map((c) => [c.id, c]));
  return (ref) => {
    if (!ref) return null;
    let card = byId.get(ref.cardId);
    if (!card && ref.sid === 'blank' && ref.cardId === deck.size) card = makeBlankCard(deck.size); // TP4 空白牌 (78 + 1)
    if (!card || card.sid !== ref.sid) throw new Error(`tarot: card ${ref.cardId} / ${ref.sid} is not in the app's ${deck.id} deck`);
    return card;
  };
}

export function renderTarot(data, options = {}) {
  const bc = data && data.board_context;
  if (!bc || !Array.isArray(bc.draws)) throw new Error('tarot: needs board_context.draws (the engine reading)');
  const deck = getDeck(bc.deckId);
  if (!deck || deck.id !== bc.deckId) throw new Error(`tarot: unknown deck ${bc.deckId}`);
  if (!SPREADS[bc.spreadType]) throw new Error(`tarot: unknown spread ${bc.spreadType}`);
  const resolve = resolver(deck);
  const sig = bc.significator ? resolve(bc.significator) : null;
  const ook = bc.ook && Array.isArray(bc.ook.operations)
    ? { ...bc.ook, operations: bc.ook.operations.map((op) => ({ ...op, chain: op.chain.map((it) => ({ card: resolve(it), isReversed: !!it.isReversed })) })) }
    : bc.ook;
  const reading = {
    deckId: deck.id, deckTitle: deck.title, deckCaps: deck.caps, spreadType: bc.spreadType, spreadTitle: SPREADS[bc.spreadType].label,
    settings: bc.settings || {},
    significator: sig ? { sid: sig.sid, cardId: sig.id, card: sig } : null,
    draws: bc.draws.map((d) => ({ ...d, card: resolve(d), ...(d.overlay ? { overlay: { ...d.overlay, card: resolve(d.overlay) } } : {}) })),
    firstReversal: bc.firstReversal || null,
    ook,
  };
  const view = Object.create(TarotMain.prototype);
  view.state = {
    ...statePatchFromSavedSettings(reading.settings, {}), deckId: deck.id, spreadType: bc.spreadType, artStyle: 'image', reading,
    question: '', faceUp: null, phase: '', fan: null, detailCard: null, reporting: false, seedMode: 'random', dealt: 0,
  };
  view.props = {};
  const parse = (node) => new DOMParser().parseFromString(`<!doctype html><html><body>${renderToStaticMarkup(node)}</body></html>`, 'text/html');
  const doc = parse(createElement(Fragment, null, view.renderCenter()));
  const stage = doc.querySelector('.trt-stage');
  const cloth = stage && stage.querySelector('.trt-cloth');
  const chains = stage && stage.querySelector('.trt-ook');
  if (!cloth && !chains) throw new Error(`tarot: no spread to draw (${(doc.body.textContent || '').trim().slice(0, 80)})`);
  const bySrc = new Map(getDeckCards(deck.id).map((card) => [cardImageUrl(deck.id, card), card]));
  const ctx = {
    art: options.art && typeof options.art === 'object' ? options.art : {},
    symbolFor: (src) => parse(createElement(SymbolFace, { card: bySrc.get(src), deck })).querySelector('.trt-face-svg'),
  };
  const PAD = 18;
  const OOK_W = 720;
  // the title strip: 牌阵名 20 px, then 牌组 and 代表你的牌 in 13 px; the buttons at its right are not drawn
  const parts = [];
  const top = PAD + 28 + 2 + 20.8 + 10;
  const body = cloth ? layoutCloth(cloth, 0, 0, ctx) : layoutOok(chains, 0, 0, OOK_W, ctx);
  const W = Math.ceil(Math.max(body.w, 420) + PAD * 2);
  const text = stage.querySelector('.trt-head-text');
  parts.push(tx(PAD, PAD + 14, text.querySelector('h2').textContent, 20, C.text, 500, 'start', ' letter-spacing="0.6"'));
  let x = PAD;
  for (const span of kids(text.querySelector('p'))) {
    parts.push(tx(x, PAD + 30 + 10.4, span.textContent, 13, C.muted, 400, 'start'));
    x += cnxWidth(span.textContent, 13) + 15.6;
  }
  parts.push(`<g transform="translate(${n2((W - body.w) / 2)} ${n2(top)})">${body.svg}</g>`);
  let y = top + body.h;
  const attr = stage.querySelector('.trt-attr');
  if (attr) y += 8 + drawRuns(parts, wrapRuns(plain(attr, 12, C.muted), W - PAD * 2), { x: PAD, y: y + 8, width: W - PAD * 2, lh: 18, align: 'middle' });
  const H = Math.ceil(y + 10);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${parts.join('')}</svg>`;
  return { svg, width: W, height: H, themeScope: 'horosa-astro-redesign' };
}
