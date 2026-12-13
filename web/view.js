// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
const { translate: viewText, locale: viewLocale } =
  typeof module === 'undefined' ? { translate, locale } : require('./i18n.js')
/* Formatting helpers shared by the test player and its unit tests. */
// Map a source crop to the analysis canvas and undo its padding for the outline.
function fitFrame(roi, w, h, width, height) {
  const x = Math.round(roi.x * w),
    y = Math.round(roi.y * h)
  const sw = Math.min(w - x, Math.round(roi.width * w)),
    sh = Math.min(h - y, Math.round(roi.height * h))
  if (sw < 1 || sh < 1) throw Error(viewText('Leerer Ausschnitt', 'Empty crop'))
  const scale = Math.min(width / sw, height / sh)
  const dw = Math.max(1, Math.round(sw * scale)),
    dh = Math.max(1, Math.round(sh * scale))
  const left = Math.floor((width - dw) / 2),
    top = Math.floor((height - dh) / 2)
  return {
    draw: [x, y, sw, sh, left, top, dw, dh],
    project: ([u, v]) => [
      x + (((u * width) / 556 - left) * sw) / dw,
      y + (((v * height) / 540 - top) * sh) / dh,
    ],
  }
}
function html(value) {
  const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
  return String(value ?? '').replace(/[&<>"']/g, (c) => entities[c])
}
function balanceText(b, euro) {
  return (
    viewText('Stapel ≈ ', 'Packs ≈ ') +
    b.packs +
    (b.planned ? ' / ' + b.planned : '') +
    ' · ' +
    b.count +
    (b.count === 1 ? viewText(' Karte', ' card') : viewText(' Karten', ' cards')) +
    viewText('<br>Kartenwert ', '<br>Card value ') +
    euro(b.worth / 100) +
    (b.spent !== null
      ? viewText('<br>Einsatz ', '<br>Spent ') +
        euro(b.spent / 100) +
        '<strong class="' +
        (b.difference < 0 ? 'loss' : 'gain') +
        '">' +
        (b.difference > 0 ? '+' : '') +
        euro(b.difference / 100) +
        '</strong>'
      : viewText('<br>Preis oben eintragen', '<br>Enter the price above')) +
    (b.missing ? '<br>' + b.missing + viewText(' ohne Preis', ' without a price') : '')
  )
}
function addSample(cap, q, time, stamp, motion, sample) {
  if (cap.pool.some((f) => f.sample === sample)) return false
  cap.pool.push({ ...q, time, stamp, motion, sample })
  if (cap.pool.length > 60) cap.pool.shift()
  cap.last = time
  cap.frame = cap.pool.filter((f) => f.token).reduce((a, b) => (!a || a.rank < b.rank ? b : a), null)
  return true
}
function axisResult(frames, left, right) {
  const valid = frames.filter((f) => f[left] && f[right])
  const median = (a) => a.sort((x, y) => x - y)[Math.floor(a.length / 2)]
  const n = valid.length
  if (n < 3) return { label: viewText('offen', 'unknown'), n }
  const ratios = valid.map((f) => (100 * f[left]) / (f[left] + f[right]))
  const mid = median(ratios)
  const stable = ratios.filter((v) => Math.abs(mid - v) <= 5).length >= n * 0.7
  const pct = Math.round(mid / 5) * 5
  const side =
    left === 'left'
      ? pct < 50
        ? viewText('links', 'left')
        : viewText('rechts', 'right')
      : pct < 50
        ? viewText('oben', 'top')
        : viewText('unten', 'bottom')
  const thin = median(valid.map((f) => Math.min(f[left], f[right]))) < 4
  if (!stable || thin) {
    const agrees = ratios.filter((v) => (mid < 50 ? v < 40 : v > 60)).length >= n * 0.8
    return {
      label: agrees
        ? side + viewText(' deutlich schmaler', ' much narrower')
        : viewText('instabil', 'unstable'),
      n,
      direction: agrees,
    }
  }
  const label =
    '≈ ' +
    pct +
    '/' +
    (100 - pct) +
    (Math.abs(pct - 50) > 5
      ? ' · ' + side + viewText(' schmaler', ' narrower')
      : viewText(' · recht mittig', ' · near centre'))
  return { label, n, pct }
}
function report(frames) {
  const x = axisResult(frames, 'left', 'right'),
    y = axisResult(frames, 'top', 'bottom')
  return [x, y, frames.length]
}
function resultRows([x, y, total]) {
  return (
    viewText('<small>Gemeinsamer Pool · ', '<small>Combined sample · ') +
    total +
    viewText(' Aufnahmen</small>', ' frames</small>') +
    [x, y]
      .map(
        (r, i) =>
          '<div class="qrow"><span>' +
          (i ? viewText('Oben / unten', 'Top / bottom') : viewText('Links / rechts', 'Left / right')) +
          '</span><span>' +
          r.n +
          viewText(' von ', ' of ') +
          total +
          viewText(' messbar</span></div>', ' measurable</span></div>') +
          '<div class="qbar">' +
          (r.pct != null ? '<i style="left:' + r.pct + '%"></i>' : '') +
          '</div><div>' +
          r.label +
          '</div>',
      )
      .join('')
  )
}

if (typeof module !== 'undefined')
  module.exports = { fitFrame, html, balanceText, addSample, report, resultRows }
function saleText(sale) {
  const currency = sale.currency || 'USD'
  const value = sale[currency.toLowerCase()]
  return value == null ? '–' : value.toLocaleString(viewLocale, { style: 'currency', currency })
}
if (typeof module !== 'undefined') module.exports.saleText = saleText
