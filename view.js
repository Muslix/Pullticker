// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
/* Formatting helpers shared by the test player and its unit tests. */
function html(value) {
  const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
  return String(value ?? '').replace(/[&<>"']/g, (c) => entities[c])
}
function readStored(text) {
  if (!text) return { events: [], manual: [], config: null }
  const parsed = JSON.parse(text)
  if (!parsed || !Array.isArray(parsed.events) || !Array.isArray(parsed.manual))
    throw Error('Ungültige lokale Pulls')
  return parsed
}
function balanceText(b, euro) {
  return (
    'Stapel ≈ ' +
    b.packs +
    (b.planned ? ' / ' + b.planned : '') +
    ' · ' +
    b.count +
    ' Karten<br>Kartenwert ' +
    euro(b.worth / 100) +
    (b.spent !== null
      ? '<br>Einsatz ' +
        euro(b.spent / 100) +
        '<strong class="' +
        (b.difference < 0 ? 'loss' : 'gain') +
        '">' +
        (b.difference > 0 ? '+' : '') +
        euro(b.difference / 100) +
        '</strong>'
      : '<br>Preis oben eintragen') +
    (b.missing ? b.missing + ' ohne Preis' : '')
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
  if (n < 3) return { label: 'offen', n }
  const ratios = valid.map((f) => (100 * f[left]) / (f[left] + f[right]))
  const mid = median(ratios)
  const stable = ratios.filter((v) => Math.abs(mid - v) <= 5).length >= n * 0.7
  const pct = Math.round(mid / 5) * 5
  const side = left === 'left' ? (pct < 50 ? 'links' : 'rechts') : pct < 50 ? 'oben' : 'unten'
  const thin = median(valid.map((f) => Math.min(f[left], f[right]))) < 4
  if (!stable || thin) {
    const agrees = ratios.filter((v) => (mid < 50 ? v < 40 : v > 60)).length >= n * 0.8
    return { label: agrees ? side + ' deutlich schmaler' : 'instabil', n, direction: agrees }
  }
  const label =
    '≈ ' +
    pct +
    '/' +
    (100 - pct) +
    (Math.abs(pct - 50) > 5 ? ' · ' + side + ' schmaler' : ' · recht mittig')
  return { label, n, pct }
}
function report(frames) {
  const x = axisResult(frames, 'left', 'right'),
    y = axisResult(frames, 'top', 'bottom')
  return [x, y, frames.length]
}
function resultRows([x, y, total]) {
  return (
    '<small>Gemeinsamer Pool · ' +
    total +
    ' Aufnahmen</small>' +
    [x, y]
      .map(
        (r, i) =>
          '<div class="qrow"><span>' +
          (i ? 'Oben / unten' : 'Links / rechts') +
          '</span><span>' +
          r.n +
          ' von ' +
          total +
          ' messbar</span></div>' +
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
  module.exports = { html, readStored, balanceText, addSample, report, resultRows }
function saleText(sale) {
  const currency = sale.currency || 'USD'
  const value = sale[currency.toLowerCase()]
  return value == null ? '–' : value.toLocaleString('de-DE', { style: 'currency', currency })
}
if (typeof module !== 'undefined') module.exports.saleText = saleText
