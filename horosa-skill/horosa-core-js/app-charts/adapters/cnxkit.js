// Shared pieces for the 卜 boards drawn in the app's horosa-cnx / huangji board language (19-cnx-divination.less): the colour
// tokens they use (resolved through the page root's scopes `.horosa-astro-redesign.horosa-huangji-redesign` — adapters return
// both as themeScope; the astro one re-points --horosa-text-secondary), the
// translucent-accent fills the stylesheet writes as color-mix(accent N%, transparent) / rgba(accent-rgb, N), a text helper
// (HTML line boxes → dominant-baseline central at the box middle) and a width estimate for laying out pills and inline runs.
export const CNX = {
  text: 'var(--horosa-huangji-text, #262626)',
  muted: 'var(--horosa-huangji-muted, #8c8c8c)',
  accent: 'var(--horosa-huangji-accent, #9a6a25)',
  accentStrong: 'var(--horosa-huangji-accent-strong, #7a541c)',
  goldInk: 'var(--horosa-gold-ink, #7a541c)',
  line: 'var(--horosa-huangji-line, rgba(184, 137, 63, 0.18))',
  lineStrong: 'var(--horosa-huangji-line-strong, rgba(145, 110, 62, 0.40))',
  cardBg: 'var(--horosa-huangji-card-bg, rgba(255, 255, 255, 0.9))',
  // v3.14.0: the filled 一传 pill (.horosa-cnx-seq.is-1) = the page's call-to-action ground with its ink
  ctaBg: 'var(--horosa-huangji-cta-bg, #7d5419)',
  inkOnAccent: 'var(--horosa-huangji-ink-on-accent, #fffaf0)',
  accentSoft: (alpha) => `rgba(var(--horosa-huangji-accent-rgb, 154, 106, 37), ${alpha})`,
  tone: { ji: 'var(--horosa-jade, #3f9c5b)', ping: 'var(--horosa-huangji-accent, #9a6a25)', xiong: 'var(--horosa-danger, #cf1322)' },
};

/** Fill of a 传序 pill by its class (.horosa-cnx-seq base 16 %, .is-2 18 %, .is-3 12 %; .is-1 is the filled one). */
export function cnxSeqTone(cls) {
  const first = /(^|\s)is-1(\s|$)/.test(cls || '');
  if (first) return { fill: CNX.ctaBg, stroke: CNX.ctaBg, ink: CNX.inkOnAccent };
  const alpha = /(^|\s)is-2(\s|$)/.test(cls || '') ? 0.18 : (/(^|\s)is-3(\s|$)/.test(cls || '') ? 0.12 : 0.16);
  return { fill: CNX.accentSoft(alpha), stroke: CNX.lineStrong, ink: CNX.accentStrong };
}

// .horosa-cnx-board (v3.18.0): drawn straight on the page — no frame of its own — with padding clamp(12px, 1.6vw, 22px), at its
// upper bound from 1375 px up; title 24 px / 600 on a 30 px line, 5 px, kicker 12.5 px, 12 px, rule; the badge at the right.
export const CNX_PAD = 22;
const LH = 1.5715; // antd body line-height
export function cnxHeader(out, { width, title, kicker, badge, titleX = CNX_PAD }) {
  const y = CNX_PAD;
  out.push(cnxText(titleX, y + 15, title, 24, CNX.text, 600, 'start'));
  out.push(cnxText(CNX_PAD, y + 30 + 5 + 12.5 * LH / 2, kicker, 12.5, CNX.text, 400, 'start', ' opacity="0.78"'));
  const w = cnxWidth(badge, 12) + 22;
  const h = 12 * LH + 8;
  out.push(`<rect x="${width - CNX_PAD - w + 0.5}" y="${y + 0.5}" width="${w - 1}" height="${h - 1}" rx="12" fill="${CNX.accentSoft(0.14)}" stroke="${CNX.lineStrong}" stroke-width="1"/>`);
  out.push(cnxText(width - CNX_PAD - w / 2, y + h / 2, badge, 12, CNX.accentStrong, 700));
  const bottom = y + 30 + 5 + 12.5 * LH + 12 + 1;
  out.push(`<line x1="${CNX_PAD}" y1="${bottom - 0.5}" x2="${width - CNX_PAD}" y2="${bottom - 0.5}" stroke="${CNX.line}" stroke-width="1"/>`);
  return bottom;
}

export const cnxEsc = (s) => `${s == null ? '' : s}`.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

export function cnxText(x, y, s, size, color, weight = 400, anchor = 'middle', extra = '') {
  if (s == null || `${s}`.trim() === '') return '';
  return `<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" fill="${color}" text-anchor="${anchor}" dominant-baseline="central"${extra}>${cnxEsc(s)}</text>`;
}

/** Rough advance width: CJK / full-width = 1 em, Latin / digits / punctuation ≈ 0.56 em. */
export function cnxWidth(s, size) {
  return [...`${s == null ? '' : s}`].reduce((w, ch) => w + (/[\u0000-ɏ -⁯]/.test(ch) ? size * 0.56 : size), 0);
}
