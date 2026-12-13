// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
const $ = (id) => document.getElementById(id),
  v = $('v'),
  pop = $('pop')
const params = new URLSearchParams(location.search),
  live = params.has('obs') || params.has('live'),
  linkMode = !live && params.has('links'),
  burning = params.has('burning')
const busSource = burning
$(live ? 'obsBtn' : burning ? 'busBtn' : 'mewBtn').classList.add('chosen')
if (live) {
  document.body.classList.add('obs')
  for (const id of ['v', 'fileSettings', 'videoControls']) $(id).hidden = true
  $('state').textContent = translate('Warte auf OBS …', 'Waiting for OBS …')
  $('count').textContent = translate('Externe Quelle', 'External source')
  $('timing').textContent = translate('Ausschnitt über die OBS-Brücke', 'Crop via OBS bridge')
}
function searchLabel(mode) {
  if (mode === 'CV-CUDA') return translate('CV-CUDA + GPU-Suche', 'CV-CUDA + GPU search')
  if (mode === 'CV-CUDA/CPU') return translate('CV-CUDA + CPU-Suche', 'CV-CUDA + CPU search')
  return mode + translate('-Suche', ' search')
}
const ctx = document.createElement('canvas').getContext('2d')
ctx.canvas.width = 742
ctx.canvas.height = 720
const euro = (n) => (n == null ? '–' : n.toLocaleString(locale, { style: 'currency', currency: 'EUR' }))
const clock = (t) =>
  t > 1e9
    ? new Date(t * 1000).toLocaleTimeString(locale)
    : Math.floor(t / 60) + ':' + String(Math.floor(t % 60)).padStart(2, '0')
const date = (d) => translate(d.split('-').reverse().join('.'), d)
const initial = $('details').innerHTML
let epoch = 0,
  busy = false,
  frameCount = 0,
  lastSample = -1,
  lastSeen = -2,
  active = '',
  lastStats = -1
function reset() {
  qualityBaseline = null
  interval = 0.095
  epoch++
  frameCount = 0
  lastSample = -1
  active = ''
  lastSeen = -2
  lastStats = -1
  clearOutline()
  pop.hidden = true
  $('badge').textContent = translate('Kartenprüfung', 'Card details')
  $('hero').innerHTML = translate('<p>Warte auf eine Karte …</p>', '<p>Waiting for a card …</p>')
  $('details').innerHTML = initial
  $('points').textContent = ''
  $('count').textContent = translate('0 Bilder geprüft', '0 frames analysed')
  $('timing').textContent = translate('Lokale Bildanalyse', 'Local image analysis')
}
let sales = {}
fetch('/sales.json', { cache: 'no-store' })
  .then((r) => r.json())
  .then((db) => {
    sales = db
    drawArchive()
  })
  .catch((error) => failure(error))
let shownVariant
const saleKey = (id, variant) => (variant === 'Reverse Holo' ? id + '#reverse' : id)
function show(c, t, note, population) {
  note = displayLabel(note)
  const pic = '<img src="/en/' + encodeURIComponent(c.id) + '.webp" alt="' + html(cardName(c)) + '">'
  $('hero').innerHTML = pic
  $('badge').textContent = c.hit
    ? '★ Hit · ' + clock(t)
    : translate('Bestätigt · ', 'Confirmed · ') + clock(t)
  const sold = sales[saleKey(c.id, current.variant)] || {}
  shownVariant = current.variant
  const tiers = ['Ungraded', 'PSA 9', 'PSA 10']
  const lines =
    tiers
      .map((g) => {
        const sale = sold[g]
        if (!sale)
          return (
            '<div class="row">' +
            g +
            translate(' <span>Kein Beleg</span>–</div>', ' <span>No record</span>–</div>')
          )
        return (
          '<div class="row">' +
          g +
          ' <span>' +
          html(date(sale.date.slice(0, 10))) +
          '</span>' +
          saleText(sale) +
          '</div>'
        )
      })
      .join('') +
    (Object.keys(sold).length
      ? translate(
          '<p>Jüngste erfasste Einzelverkäufe im Archiv. Neuere Verkäufe möglich.</p>',
          '<p>Latest recorded sales. More recent sales may exist.</p>',
        )
      : translate(
          '<p>Kein bestätigter Einzelverkauf verfügbar.</p>',
          '<p>No confirmed sale available.</p>',
        ))
  $('details').innerHTML =
    '<small>' +
    (cardName(c) === c.original ? '' : html(c.original) + ' · ') +
    html(c.setName || c.code) +
    ' · ' +
    html(c.lang || 'EN') +
    ' · ' +
    html(c.code) +
    ' ' +
    html(c.number) +
    '/' +
    html(c.total) +
    '</small><h2>' +
    html(cardName(c)) +
    '</h2>' +
    html(displayLabel(c.rarity)) +
    '<hr><div class="row">CM-Trend <b id="detailPrice">' +
    euro(c.price) +
    '</b></div><div class="row"><span>' +
    translate('Ø 30 Tage', '30-day avg') +
    '</span><span id="detailAvg">' +
    euro(c.avg) +
    translate('</span></div><p>Stand ', '</span></div><p>As of ') +
    html(date(c.date) || translate('unbekannt', 'unknown')) +
    translate(
      '</p><hr><label>Last sold · Archiv</label>',
      '</p><hr><label>Last sold · Archive</label>',
    ) +
    lines
  for (const [tier, sale] of Object.entries(sold)) {
    if (!tiers.includes(tier)) continue
    if (!sale.url?.startsWith('https://')) continue
    const link = document.createElement('a')
    link.href = sale.url
    link.target = '_blank'
    link.rel = 'noopener'
    link.textContent = tier + ' · ' + sale.market + ' / ' + sale.source
    $('details').append(link, document.createElement('br'))
    if (sale.note) {
      const note = document.createElement('p')
      note.className = 'warn'
      note.textContent = sale.note
      $('details').append(note)
    }
  }
  pop.className = c.hit ? 'hit' : ''
  pop.innerHTML =
    (c.hit ? '★ ' : '') +
    html(cardName(c)) +
    ' · ' +
    html(c.setName || c.code) +
    ' ' +
    html(c.lang || 'EN') +
    ' #' +
    html(c.number) +
    (Object.keys(sold).length
      ? translate('<span>Last sold · Archiv</span>', '<span>Last sold · Archive</span>')
      : '') +
    tiers
      .filter((g) => sold[g])
      .map(
        (g) =>
          '<div class="comp"><strong>' +
          g +
          '</strong><time>' +
          date(sold[g].date.slice(0, 10)) +
          '</time><strong class="' +
          (oldSale(sold[g]) ? 'warn' : '') +
          '">' +
          saleText(sold[g]) +
          (sold[g].note ? ' *' : '') +
          '</strong></div>',
      )
      .join('') +
    '<b id="popupPrice">' +
    euro(c.price) +
    translate('</b><span>Cardmarket-Trend</span>', '</b><span>Cardmarket trend</span>')
  pop.hidden = false

  $('notice').textContent =
    cardName(c) +
    ' · ' +
    note +
    (current?.pack ? translate(' · Stapel ', ' · Pack ') + current.pack : '')
  drawRanks(c.setKey, c.id)
  if (population?.psa_total != null) {
    const summary = document.createElement('p')
    summary.textContent =
      translate('PSA-Bestand · ', 'PSA population · ') +
      population.psa_total.toLocaleString(locale) +
      translate(' insgesamt · ', ' total · ') +
      (population.psa_10 ?? '–') +
      translate(' mit PSA 10 · ', ' graded PSA 10 · ') +
      (population.psa_last_updated || translate('Datum offen', 'Date unknown'))
    $('details').append(summary)
  }
  $('details').insertAdjacentHTML('afterbegin', '<div id="quality"></div>')
  if (c.hit) pop.insertAdjacentHTML('beforeend', '<span id="edgeSummary"></span>')
  pop.insertAdjacentHTML('beforeend', '<span id="stampInfo"></span><span>' + html(note) + '</span>')
  $('details').insertAdjacentHTML(
    'afterbegin',
    '<p><span id="finishInfo"></span> · ' + html(note) + '</p><p id="reflection"></p>',
  )
  updateVariant()
}

let interval = 0.095,
  qualityBaseline = null
function pace(t) {
  if (!v.getVideoPlaybackQuality) return
  const q = v.getVideoPlaybackQuality(),
    base = qualityBaseline
  if (base && t >= base.t && t - base.t < 1) return
  qualityBaseline = { t, total: q.totalVideoFrames, lost: q.droppedVideoFrames }
  if (!base || t < base.t) return
  const count = q.totalVideoFrames - base.total
  if (count < 12) return
  const ratio = (q.droppedVideoFrames - base.lost) / count
  if (ratio > 0.06) interval = Math.min(0.195, interval + 0.05)
  else if (ratio < 0.02) interval = Math.max(0.095, interval - 0.02)
}
const inputName = linkMode
  ? 'links'
  : live
    ? params.has('obs')
      ? 'obs'
      : 'live'
    : burning
      ? 'burning'
      : 'opening'
const basePlayer = params.get('player') || inputName
if (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(basePlayer))
  throw Error(translate('Ungültiger Sitzungsname', 'Invalid session name'))
const recording = params.get('recording')
let playerKey = !live && !linkMode && /^[a-f0-9]{48}$/.test(recording) ? 'file-' + recording : basePlayer
const sampleTime = (t) => (live || linkMode ? Date.now() / 1000 : t)
$('overlayLink').href = '/overlay?player=' + playerKey
const source = busSource ? 'burning' : params.get('crop') || 'opening'
const cropKey = 'pullticker.roi.' + source
let roi, defaultRoi
function setCrop(area) {
  if (
    !area ||
    ![area.x, area.y, area.width, area.height].every(Number.isFinite) ||
    area.x < 0 ||
    area.y < 0 ||
    area.width <= 0 ||
    area.height <= 0 ||
    area.x + area.width > 1.000001 ||
    area.y + area.height > 1.000001
  )
    throw Error(translate('Ausschnitt liegt außerhalb des Bildes', 'Crop is outside the frame'))
  roi = area
  for (const field of ['x', 'y', 'width', 'height']) $(field).value = Math.round(area[field] * 1000) / 10
}
fetch('/sources.json')
  .then((r) => r.json())
  .then((profiles) => {
    defaultRoi = profiles[source]
    setCrop(defaultRoi)
    const stored = localStorage.getItem(cropKey)
    if (stored) setCrop(JSON.parse(stored))
  })
  .catch((error) => failure(error))
$('applyCrop').onclick = () => {
  try {
    setCrop(Object.fromEntries(['x', 'y', 'width', 'height'].map((k) => [k, +$(k).value / 100])))
    localStorage.setItem(cropKey, JSON.stringify(roi))
    reset()
    command('seek')
    $('error').textContent = ''
  } catch (error) {
    failure(error)
  }
}
$('defaultCrop').onclick = () => {
  setCrop(defaultRoi)
  $('applyCrop').click()
}
let outlineTime = -1
function clearOutline() {
  $('cardBounds').removeAttribute('points')
  outlineTime = -1
}
$('showFrame').onchange = clearOutline
function drawOutline(q, t, fit) {
  if (!$('showFrame').checked || !q?.quad) return
  const w = v.videoWidth,
    h = v.videoHeight
  $('outline').setAttribute('viewBox', '0 0 ' + w + ' ' + h)
  $('cardBounds').setAttribute(
    'points',
    q.quad
      .map(fit.project)
      .map((point) => point.join(','))
      .join(' '),
  )
  $('cardBounds').classList.toggle('estimated', !q.allEdges)
  outlineTime = t
}
async function scan(t = v.currentTime) {
  const key = epoch
  if (!dataReady || !roi || busy || v.seeking || v.readyState < 2 || Math.abs(t - lastSample) < interval)
    return
  const timestamp = sampleTime(t)
  pace(t)
  busy = true
  lastSample = t
  try {
    const w = v.videoWidth,
      h = v.videoHeight
    const fit = fitFrame(roi, w, h, ctx.canvas.width, ctx.canvas.height)
    ctx.fillStyle = 'black'
    ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height)
    ctx.drawImage(v, ...fit.draw)
    const blob = await new Promise((r) => ctx.canvas.toBlob(r, 'image/jpeg', 0.93))
    if (key !== epoch) return
    await serial(async () => {
      if (key !== epoch) return
      const response = await fetch('/detect', {
        method: 'POST',
        headers: { 'X-Player': playerKey, 'X-Video-Time': String(timestamp) },
        body: blob,
        signal: AbortSignal.timeout(3500),
      })
      if (response.status === 409)
        throw Error(
          translate('Sitzung fehlt. Bitte den Player neu laden.', 'Session missing. Reload the player.'),
        )
      if (!response.ok)
        throw Error(translate('Bildanalyse · HTTP ', 'Analysis · HTTP ') + response.status)
      const { card, ms, samples, search, state, proof, sales: sold, population } = await response.json()
      if (key !== epoch) return
      frameCount++
      serverProof = proof
      applyState(state)
      if (!card) {
        if (active) {
          pop.hidden = true
          $('badge').textContent = translate('Zuletzt bestätigt', 'Last confirmed')
        }
        active = ''
      } else if (samples.length) {
        if (sold) sales[saleKey(card.id, current.variant)] = sold
        if (active !== card.id || shownVariant !== current.variant) {
          show(card, t, state.notice, population)
          active = card.id
        }
        lastSeen = t
        updateVariant()
        const last = samples.at(-1)
        drawOutline(last.quality, t, fit)
        for (const f of samples) checkQuality(f.quality, f.t, f.stamp, f.reflection)
        $('points').textContent = last.points + translate(' Punkte', ' points')
      }
      if (outlineTime >= 0 && t - outlineTime > 0.19) clearOutline()
      if (t - lastStats >= 0.45 || v.paused) {
        lastStats = t
        $('count').textContent = frameCount + translate(' Bilder geprüft', ' frames analysed')
        $('timing').textContent =
          ms + translate(' ms Analyse · ', ' ms analysis · ') + searchLabel(search)
      }
      $('state').textContent = v.paused
        ? translate('Pause', 'Paused')
        : active
          ? translate('Bestätigt', 'Confirmed')
          : translate('Suche', 'Searching')
    })
  } catch (error) {
    if (key === epoch) {
      failure(error)
      $('state').textContent = translate('Analysefehler', 'Analysis failed')
      clearOutline()
      pop.hidden = true
      active = ''
    }
  } finally {
    busy = false
  }
}
v.onseeking = () => {
  reset()
  if (dataReady) command('seek')
}
v.onseeked = () => scan()
v.onpause = () => ($('state').textContent = translate('Pause', 'Paused'))
v.onerror = () =>
  ($('state').textContent = translate(
    'Aufnahme konnte nicht gelesen werden',
    'Unable to read recording',
  ))
// Keep file names and bytes local. Sample the ends to distinguish repeated camera file names.
async function recordingId(file) {
  const identity = JSON.stringify([basePlayer, file.name, file.size, file.lastModified])
  const sample = new Blob([identity, file.slice(0, 65536), file.slice(-65536)])
  const digest = await crypto.subtle.digest('SHA-256', await sample.arrayBuffer())
  return Array.from(new Uint8Array(digest, 0, 24), (n) => n.toString(16).padStart(2, '0')).join('')
}
$('recording').onchange = async () => {
  const input = $('recording')
  const file = input.files[0]
  if (!file || live || linkMode || !dataReady) return
  input.disabled = true
  v.pause()
  reset()
  try {
    await serial(async () => {
      const fingerprint = await recordingId(file)
      const r = await fetch('/session', {
        method: 'POST',
        headers: { 'X-Player': basePlayer, 'Content-Type': 'application/json' },
        body: JSON.stringify({ op: 'recording', fingerprint }),
      })
      if (!r.ok) throw Error(translate('Aufnahme · HTTP ', 'Recording · HTTP ') + r.status)
      const { player, state } = await r.json()
      const url = new URL(location.href)
      if (player === basePlayer) url.searchParams.delete('recording')
      else url.searchParams.set('recording', fingerprint)
      history.replaceState(null, '', url)
      playerKey = player
      $('overlayLink').href = '/overlay?player=' + playerKey
      captures.clear()
      applyState(state, true)
      settings.reset()
      restoreProducts()
      if (v.src.startsWith('blob:')) URL.revokeObjectURL(v.src)
      v.src = URL.createObjectURL(file)
      $('state').textContent = translate('Bereit', 'Ready')
    })
  } catch {
    $('state').textContent = translate(
      'Aufnahme konnte nicht geöffnet werden',
      'Unable to open recording',
    )
  } finally {
    input.disabled = false
  }
}
$('speed').onchange = (e) => (v.playbackRate = +e.target.value)
$('full').onclick = () =>
  document.fullscreenElement ? document.exitFullscreen() : $('stage').requestFullscreen()
if (v.requestVideoFrameCallback) {
  const onFrame = (_, meta) => {
    v.requestVideoFrameCallback(onFrame)
    if (!v.paused) scan(meta.mediaTime)
  }
  v.requestVideoFrameCallback(onFrame)
} else
  setInterval(() => {
    if (!v.paused) scan()
  }, 100)
