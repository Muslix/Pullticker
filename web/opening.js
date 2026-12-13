// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
let db = { events: [], manual: [], unknown: [], config: null },
  dataReady = false,
  serverBalance = null,
  serverProof = null
let catalog = {},
  rows = [],
  current = null
function failure(error) {
  console.error('Pullticker', error)
  $('error').textContent = error.message || String(error)
}
let queue = Promise.resolve()
function serial(fn) {
  const result = queue.then(fn)
  queue = result.catch(failure)
  return result
}
function applyState(state, force = false) {
  const all = new Map([...state.events, ...state.manual].map((r) => [r.key, r]))
  const old = current
  const previous = rows
  db = { events: state.events, manual: state.manual, unknown: state.unknown, config: state.config }
  current = all.get(state.current) || null
  rows = state.rows.map((key) => all.get(key))
  serverBalance = state.balance
  if (
    force ||
    previous.length !== rows.length ||
    old?.key !== current?.key ||
    old?.variant !== current?.variant ||
    old?.supported !== current?.supported ||
    old?.optical !== current?.optical
  ) {
    render()
  } else updateBalance()
  $('missing').textContent = state.unknown.length
    ? state.unknown.length +
      translate(
        ' gespeicherte Pulls fehlen im aktuellen Katalog. Sie bleiben gespeichert.',
        ' saved pulls are missing from this catalogue. They remain saved.',
      )
    : ''
  if (force && current) {
    if (active === current.id && shownVariant !== current.variant)
      show(catalog[active], current.t, state.notice, null)
    updateVariant()
  }
}
function command(op, body = {}) {
  return serial(async () => {
    const r = await fetch('/session', {
      method: 'POST',
      headers: { 'X-Player': playerKey, 'Content-Type': 'application/json' },
      body: JSON.stringify({ op, ...body }),
    })
    if (!r.ok) throw Error(translate('Sitzung · ', 'Session · ') + op + ' · HTTP ' + r.status)
    applyState(await r.json(), true)
  })
}
const settings = $('settings')
const priceInCents = (x) => Math.round(x * 100)
let sets = {}
function preview() {
  const product = $('product').value
  if (!product) return
  const size = sets[$('set').value].products[product]
  $('packs').readOnly = size != null
  if (size != null) $('packs').value = size
  if (!+$('packs').value) {
    $('volume').textContent = translate('Boosterzahl eintragen', 'Enter pack count')
    $('total').textContent = '–'
    return
  }
  const count = +$('packs').value * +$('qty').value
  $('volume').textContent = count + translate(' Booster · gesamt', ' packs · total')
  $('total').textContent =
    $('cost').value && settings.checkValidity()
      ? euro((priceInCents(+$('cost').value) * +$('qty').value) / 100)
      : '–'
}
function loadProducts() {
  $('product').replaceChildren()
  for (const name of Object.keys(sets[$('set').value].products))
    $('product').add(new Option(displayLabel(name), name))
  $('packs').value = ''
  preview()
}
$('product').onchange = () => {
  $('packs').value = ''
  preview()
}
$('set').onchange = loadProducts
settings.oninput = preview
const productsReady = fetch('/products.json')
  .then((r) => r.json())
  .then((data) => {
    sets = data
    for (const [id, set] of Object.entries(sets)) $('set').add(new Option(set.name, id))
  })
  .catch(() => {
    $('notice').textContent = translate('Produktkatalog fehlt.', 'Product catalogue missing.')
  })
function restoreProducts() {
  if (!$('set').options.length) return
  if (busSource) $('set').value = 'sm3-en'
  if (sets[db.config?.set]) $('set').value = db.config.set
  loadProducts()
  if (db.config) {
    if (Object.hasOwn(sets[$('set').value].products, db.config.product))
      $('product').value = db.config.product
    for (const id of ['qty', 'cost', 'packs']) $(id).value = db.config[id]
  }
  $('save').disabled = false
  preview()
}
settings.onsubmit = (e) => {
  e.preventDefault()
  const config = Object.fromEntries(
    ['set', 'product', 'cost', 'qty', 'packs'].map((k) => [k, $(k).value]),
  )
  command('config', { config })
}
const value = (r) => catalog[r.id].variants[r.variant]
function updateBalance() {
  if (serverBalance) $('balance').innerHTML = balanceText(serverBalance, euro)
}
function render() {
  updateBalance()
  const ledger = $('ledger'),
    trail = $('trail')
  const existing = new Map(Array.from(ledger.children, (x) => [x.id, x]))
  const thumbs = new Map(Array.from(trail.children, (x) => [x.dataset.key, x]))
  const retained = new Set()
  for (const [index, r] of rows.entries()) {
    const c = catalog[r.id]
    const signature = [r.variant, r.pack, variantLabel(r), value(r)].join('|')
    const old = existing.get(r.key),
      thumb = thumbs.get(r.key)
    if (old?.dataset.sig === signature && (index >= 24 || thumb)) {
      retained.add(old)
      if (ledger.children[index] !== old) ledger.insertBefore(old, ledger.children[index] || null)
      if (index < 24) {
        retained.add(thumb)
        if (trail.children[index] !== thumb) trail.insertBefore(thumb, trail.children[index] || null)
      }
      continue
    }
    const pic = '<img src="/en/' + encodeURIComponent(c.id) + '.webp" alt="' + html(cardName(c)) + '">'
    const row = document.createElement('article')
    row.id = r.key
    row.dataset.sig = signature
    retained.add(row)
    row.innerHTML =
      pic +
      '<div>' +
      html(cardName(c)) +
      ' #' +
      html(c.id) +
      '<small>' +
      clock(r.t) +
      translate(' · Stapel ', ' · Pack ') +
      r.pack +
      ' · ' +
      variantLabel(r) +
      '</small></div>'
    const select = document.createElement('select')
    select.className = 'right'
    select.setAttribute('aria-label', translate('Variante ', 'Variant ') + cardName(c))
    for (const [type, price] of Object.entries(c.variants))
      select.add(new Option(displayLabel(type) + ' · ' + euro(price), type, false, type === r.variant))
    select.disabled = select.length === 1
    select.onchange = () => command('variant', { key: r.key, variant: select.value })
    if (captures.get(r.key)?.frame) addInspect(row, r)
    row.append(select)
    for (const [title, handler] of [
      ['+1', () => command('add', { id: r.id, t: r.t, variant: r.variant })],
      [translate('Entfernen', 'Remove'), () => command('remove', { key: r.key })],
    ]) {
      const btn = document.createElement('button')
      btn.textContent = title
      btn.onclick = handler
      row.append(btn)
    }
    ledger.insertBefore(row, ledger.children[index] || null)
    if (index < 24) {
      const thumb = document.createElement('button')
      thumb.innerHTML = pic + euro(value(r)) + (r.variant === 'Reverse Holo' ? '<br>Reverse' : '')
      thumb.title = cardName(c) + ' · ' + clock(r.t) + ' · ' + displayLabel(r.variant)
      thumb.onclick = () => {
        row.scrollIntoView({ block: 'center' })
        row.animate([{ background: '#386854' }, { background: 'transparent' }], 1400)
      }
      thumb.dataset.key = r.key
      retained.add(thumb)
      trail.insertBefore(thumb, trail.children[index] || null)
    }
  }
  for (const node of [...existing.values(), ...thumbs.values()]) if (!retained.has(node)) node.remove()
  if (!rows.length)
    $('trail').innerHTML = translate(
      '<p>Starte ein Pack, um die ersten Karten zu sehen.</p>',
      '<p>Open a pack to see the first cards.</p>',
    )
}
$('add').onclick = () => command('add', { id: $('addCard').value, t: sampleTime(v.currentTime) })
$('clear').onclick = () => {
  if (
    !confirm(
      translate(
        'Alle Pulls löschen? Die Kosten bleiben erhalten.',
        'Clear all pulls? Your purchase will be kept.',
      ),
    )
  )
    return
  if (!live && !linkMode) {
    v.pause()
    if (v.src) v.currentTime = 0
  }
  reset()
  captures.clear()
  command('clear')
  $('notice').textContent = ''
}
function variantLabel(r) {
  const c = catalog[r.id]
  if (
    !r.override &&
    !r.manual &&
    !['sv03.5-en', 'sm3-en'].includes(c.setKey) &&
    Object.keys(c.variants).length > 1
  )
    return translate('Folie offen · Grundpreis', 'Finish unknown · Base price')
  if (r.spectral && !r.override)
    return translate('Reverse Holo · Farbstreifen', 'Reverse Holo · Colour bands')
  if (
    c.setKey === 'sm3-en' &&
    !r.override &&
    !r.manual &&
    Object.keys(catalog[r.id].variants).length > 1
  )
    return translate('Folie offen · Grundpreis', 'Finish unknown · Base price')
  if (r.override || r.manual) return displayLabel(r.variant) + translate(' · manuell', ' · manual')
  if (Object.keys(catalog[r.id].variants).length === 1)
    return displayLabel(r.variant) + translate(' laut Set', ' according to set')
  return r.optical
    ? displayLabel(r.variant) +
        (r.supported
          ? translate(' · MEW + Schimmer', ' · MEW + reflection')
          : translate(' · MEW erkannt', ' · MEW detected'))
    : translate('Folie offen · Grundpreis', 'Finish unknown · Base price')
}
function updateVariant() {
  if (!current || !$('stampInfo')) return
  const label = variantLabel(current)
  $('stampInfo').textContent = $('finishInfo').textContent = label
  $('popupPrice').textContent = $('detailPrice').textContent = euro(value(current))
  const card = catalog[current.id]
  $('detailAvg').textContent = euro(current.variant === 'Reverse Holo' ? card.reverseAvg : card.avg)
}
$('add').disabled = true
fetch('/catalog.json')
  .then((r) => r.json())
  .then(async (data) => {
    catalog = data
    const response = await fetch('/state?view=restore&player=' + playerKey, { cache: 'no-store' })
    if (!response.ok) throw Error(translate('Sitzung · HTTP ', 'Session · HTTP ') + response.status)
    const saved = await response.json()
    if (!saved) {
      await command('init')
    } else {
      applyState(saved, true)
    }
    await productsReady
    restoreProducts()
    dataReady = true
    $('recording').disabled = false
    if (live) pollSource()
    drawArchive()
    drawRanks(busSource ? 'sm3-en' : 'sv03.5-en')
    const options = Object.values(data)
    const languages = [...new Set(options.map((c) => c.lang))].sort().join(' + ')
    $('coverageInfo').textContent =
      translate('Automatische Erkennung · ', 'Automatic recognition · ') +
      languages +
      ' · ' +
      options.length.toLocaleString(locale) +
      translate(' Karten · ', ' cards · ') +
      new Set(options.map((c) => c.code)).size +
      translate(' Sets', ' sets')
    $('libraryLink').hidden = options.length <= 376
    if (options.length > 500) {
      const search = document.createElement('input')
      search.type = 'search'
      search.placeholder = translate('Name oder Set-ID', 'Name or set ID')
      search.setAttribute('aria-label', translate('Karten suchen', 'Search cards'))
      $('addCard').before(search)
      function choices() {
        const term = search.value.trim().toLowerCase()
        $('addCard').replaceChildren()
        for (const c of options) {
          if (!term || [c.id, c.original, c.name, c.setName].join(' ').toLowerCase().includes(term))
            $('addCard').add(new Option(c.id + ' · ' + cardName(c), c.id))
          if ($('addCard').length === 100) break
        }
        $('add').disabled = !$('addCard').length
      }
      search.oninput = choices
      choices()
    } else
      for (const c of options.sort((a, b) => a.id.localeCompare(b.id)))
        $('addCard').add(new Option(c.id + ' · ' + cardName(c), c.id))
    $('add').disabled = false
    render()
  })
  .catch(failure)

async function pollSource() {
  try {
    await serial(async () => {
      const r = await fetch('/state?view=control&player=' + playerKey, {
        cache: 'no-store',
        signal: AbortSignal.timeout(2500),
      })
      if (!r.ok) throw Error('OBS · HTTP ' + r.status)
      const state = await r.json()
      if (state.bridge) bridgeState(state.bridge)
      $('timing').textContent = 'OBS · ' + searchLabel(state.search)
      const previous = current
      applyState(state)
      if (
        state.display &&
        current &&
        (previous?.key !== current.key || !active || shownVariant !== current.variant)
      ) {
        const key = current.key
        const details = await fetch(
          '/prices/' +
            encodeURIComponent(current.id) +
            (current.variant === 'Reverse Holo' ? '?variant=reverse' : ''),
        )
        if (!details.ok) throw Error(translate('Preise · HTTP ', 'Prices · HTTP ') + details.status)
        const data = await details.json()
        if (current?.key === key) {
          sales[saleKey(current.id, current.variant)] = data.sales
          active = current.id
          show(data.card, current.t, state.notice, data.population)
        }
      }
      if (!state.display) {
        active = ''
        pop.hidden = true
      }
      $('state').textContent = state.display
        ? translate('OBS · Bestätigt', 'OBS · Confirmed')
        : translate('Warte auf OBS …', 'Waiting for OBS …')
    })
  } catch {
    $('state').textContent = translate('OBS · Server nicht erreichbar', 'OBS · Server unavailable')
  } finally {
    setTimeout(pollSource, 500)
  }
}
let ranks = {}
fetch('/ranks.json')
  .then((r) => r.json())
  .then((data) => {
    ranks = data
    drawRanks(busSource ? 'sm3-en' : 'sv03.5-en')
  })
  .catch(failure)
function drawRanks(code, id) {
  const rank = ranks[code]
  if (!rank && id) {
    $('rankList').replaceChildren()
    $('rankTitle').textContent =
      (catalog[id]?.setName || code) + translate(' · keine PSA-10-Rangliste', ' · No PSA 10 ranking')
    return
  }
  if (!rank || !Object.keys(catalog).length) return
  $('rankTitle').textContent =
    'PSA 10 · ' + (catalog[id]?.setName || sets[code]?.name || code) + ' · Top 10'
  $('rankList').replaceChildren()
  rank.top.forEach((item, i) => {
    const card = catalog[item.id]
    if (!card) return
    const row = document.createElement('div')
    row.className = 'rankrow' + (item.id === id ? ' found' : '')
    const name = document.createElement('span'),
      price = document.createElement('b')
    name.textContent = i + 1 + '. ' + cardName(card) + ' #' + card.number + (item.reverse ? ' RH' : '')
    row.title = name.textContent
    price.textContent = item.usd.toLocaleString(locale, { maximumFractionDigits: 0 }) + ' $'
    row.append(name, price)
    $('rankList').append(row)
  })
  const note = document.createElement('p'),
    link = document.createElement('a')
  link.textContent = 'Prices by PokeInvest'
  if (rank.url.startsWith('https://')) link.href = rank.url
  link.target = '_blank'
  link.rel = 'noopener'
  note.append(
    translate('Richtwerte · ', 'Estimates · ') +
      rank.coverage +
      '/' +
      rank.total +
      translate(' Nummern · RH = Reverse Holo', ' numbers · RH = Reverse Holo'),
    document.createElement('br'),
    link,
    ' · ' + date(rank.asOf),
  )
  $('rankList').append(note)
}
const captures = new Map()
let stack = null,
  focus = [0.5, 0.5],
  zoomScale = 4,
  request = 0
function redrawLoupe() {
  if (!stack) return
  const shot = $('shot')
  if (!shot.complete || !shot.naturalWidth) return
  const x = Math.min(497, Math.max(0, Math.floor(focus[0] * 498)))
  const y = Math.min(667, Math.max(0, Math.floor(focus[1] * 668)))
  const canvas = $('zoomCanvas'),
    ctx = canvas.getContext('2d')
  const w = canvas.width / zoomScale,
    h = canvas.height / zoomScale
  ctx.imageSmoothingEnabled = false
  ctx.drawImage(
    shot,
    Math.min(498 - w, Math.max(0, x - w / 2)),
    Math.min(668 - h, Math.max(0, y - h / 2)),
    w,
    h,
    0,
    0,
    canvas.width,
    canvas.height,
  )
  $('cross').style.left = focus[0] * 100 + '%'
  $('cross').style.top = focus[1] * 100 + '%'
  const selected = Number($('frameChoice').value)
  const source = selected < 0 ? stack.labels.charCodeAt(y * 498 + x) : selected
  $('origin').textContent =
    (selected < 0
      ? translate('Hauptquelle an dieser Stelle · ', 'Main source at this point · ')
      : translate('Einzelbild · ', 'Single frame · ')) +
    clock(stack.times[source]) +
    translate(' · Bild ', ' · Frame ') +
    (source + 1)
  $('sourceFrame').disabled = selected >= 0
  $('sourceFrame').onclick = () => {
    $('frameChoice').value = source
    switchFrame()
  }
}
function switchFrame() {
  const selected = Number($('frameChoice').value)
  const photo = $('shot')
  $('marks').hidden = !$('lines').checked
  $('viewLabel').textContent =
    selected < 0
      ? translate('Kombiniert · ', 'Composite · ') +
        stack.sources +
        translate(' Bildquellen', ' source frames')
      : translate('Einzelbild ', 'Single frame ') +
        (selected + 1) +
        translate(' · ausgerichtet', ' · aligned')
  photo.onload = () => {
    redrawLoupe()
    $('corners').replaceChildren()
    for (const [x, y] of [
      [0, 0],
      [378, 0],
      [0, 548],
      [378, 548],
    ]) {
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 120
      canvas.getContext('2d').drawImage(photo, x, y, 120, 120, 0, 0, 120, 120)
      const btn = document.createElement('button')
      btn.append(canvas)
      btn.title =
        (y ? translate('Unten', 'Bottom') : translate('Oben', 'Top')) +
        (x ? translate(' rechts', ' right') : translate(' links', ' left'))
      btn.onclick = () => {
        focus = [(x + 60) / 498, (y + 60) / 668]
        redrawLoupe()
      }
      $('corners').append(btn)
    }
  }
  photo.src = 'data:image/jpeg;base64,' + (selected < 0 ? stack.composite : stack.images[selected])
}
$('frameChoice').onchange = switchFrame
$('zoomLevel').onchange = () => {
  zoomScale = +$('zoomLevel').value
  redrawLoupe()
}
function point(e) {
  const box = $('shot').getBoundingClientRect()
  focus = [(e.clientX - box.left) / box.width, (e.clientY - box.top) / box.height]
  redrawLoupe()
}
$('shot').onpointerdown = point
$('shot').onpointermove = (e) => {
  if (e.buttons === 1) point(e)
}
$('inspection').onclose = () => {
  request++
  stack = null
  $('shot').removeAttribute('src')
}
async function inspect(key) {
  const cap = captures.get(key)
  if (!cap?.frame) return
  const { frame, entry } = cap,
    t = frame.time
  const ticket = ++request
  const dialog = $('inspection')
  $('shotTitle').textContent = cardName(catalog[entry.id]) + ' · ' + clock(t)
  $('stackStatus').textContent = translate('Bilder werden ausgerichtet …', 'Aligning frames …')
  $('stackBody').hidden = true
  if (!dialog.open) dialog.showModal()
  const shots = [
    frame,
    ...cap.pool.filter((f) => f.token && f !== frame).sort((a, b) => b.rank - a.rank),
  ].slice(0, 12)
  try {
    const response = await fetch('/inspect', {
      method: 'POST',
      body: shots.map((f) => f.token).join(','),
    })
    if (!response.ok) throw Error()
    const result = await response.json()
    if (ticket !== request) return
    stack = result
    stack.labels = atob(result.map || '')
    focus = [0.5, 0.5]
    $('stackStatus').textContent = stack.composite
      ? translate(
          'Kombination aus derselben Sichtung. Übergänge können Details verändern. Bei Auffälligkeiten das Einzelbild prüfen.',
          'Combined frames from the same sighting. Transitions can affect details. Check the original frame for anything unusual.',
        )
      : translate(
          'Zu wenige passende Bilder für eine Kombination. Die Einzelaufnahme bleibt verfügbar.',
          'Too few matching frames for a composite. You can still view the single frame.',
        )
    $('frameChoice').replaceChildren()
    if (stack.composite) $('frameChoice').add(new Option(translate('Kombination', 'Composite'), '-1'))
    stack.times.forEach((time, i) =>
      $('frameChoice').add(
        new Option(
          (i === 0 ? translate('Bestes Bild', 'Best frame') : translate('Bild ', 'Frame ') + (i + 1)) +
            ' · ' +
            clock(time),
          i,
        ),
      ),
    )
    $('stackBody').hidden = false
    const ctx = $('marks').getContext('2d')
    ctx.clearRect(0, 0, 332, 445)
    for (const [side, pair] of Object.entries(frame.guides)) {
      const horizontal = side === 'top' || side === 'bottom'
      for (const [i, d] of pair.entries()) {
        const pos = side === 'bottom' ? 445 - d : side === 'right' ? 332 - d : d
        ctx.strokeStyle = i ? '#ffcd58' : '#39f0ae'
        ctx.beginPath()
        if (horizontal) {
          ctx.moveTo(44, pos)
          ctx.lineTo(288, pos)
        } else {
          ctx.moveTo(pos, 44)
          ctx.lineTo(pos, 401)
        }
        ctx.stroke()
      }
    }
    $('shotReadings').innerHTML = resultRows(report(cap.pool))
    $('shotMeta').textContent =
      translate('Bestes Bild · ', 'Best frame · ') +
      frame.width +
      translate(' px Kartenbreite · ', ' px card width · ') +
      frame.support +
      translate(' % passende Motivbereiche · ', '% matching artwork · ') +
      frame.glare +
      translate(' % sehr helle Fläche', '% very bright area')
    switchFrame()
  } catch {
    if (ticket === request)
      $('stackStatus').textContent = translate(
        'Bilder nicht mehr verfügbar. Die Karte erneut zeigen oder die Szene abspielen.',
        'Frames no longer available. Show the card again or replay the scene.',
      )
  }
}
$('lines').onchange = () => ($('marks').hidden = !$('lines').checked)
function showProof(node, number) {
  const result = serverProof
  const lines = [
    [translate('Namensfeld', 'Name'), result.name, translate('passt', 'matches')],
    [translate('Setzeichen', 'Set symbol'), result.mark, translate('passt', 'matches')],
    [
      translate('Nummer', 'Number'),
      result.number,
      '#' + number + ' · ' + result.matches + '/' + result.reads,
    ],
  ]
  node.replaceChildren()
  for (const [label, ok, text] of lines) {
    const row = document.createElement('div'),
      status = document.createElement('span')
    status.textContent = ok
      ? text
      : label === translate('Nummer', 'Number') && result.conflict
        ? translate('Widerspruch', 'Conflict')
        : label !== translate('Namensfeld', 'Name') && !result.supported
          ? translate('nicht geprüft', 'not checked')
          : translate('offen', 'unknown')
    status.className = ok
      ? 'ok'
      : status.textContent === translate('Widerspruch', 'Conflict')
        ? 'warn'
        : ''
    row.append(label, status)
    node.append(row)
  }
  node.title = translate(
    'Optischer Vergleich mit dem Referenzdruck. Bei der Nummer zählen nur ausreichend lesbare Aufnahmen.',
    'Optical comparison with the reference print. Only legible frames count towards the number check.',
  )
}
function checkQuality(q, t, stamp, motion) {
  if (!q || !current || !$('quality')) return
  const entry = current,
    card = catalog[entry.id]
  let cap = captures.get(entry.key)
  if (!cap || cap.session !== epoch || t < cap.last || t - cap.last > 1.2) {
    cap = { entry, last: t, pool: [], session: epoch }
    captures.delete(entry.key)
    captures.set(entry.key, cap)
    if (captures.size > 40) {
      const first = captures.keys().next().value
      captures.delete(first)
      document.getElementById(first)?.querySelector('.inspect')?.remove()
    }
  }
  addSample(cap, q, t, stamp, motion, Math.round(t * 60))
  if (motion?.spectral != null)
    $('reflection').textContent = entry.spectral
      ? translate('Diagonale Farbreflexe im Textfeld', 'Diagonal colour reflections in text area')
      : translate('Warte auf eindeutigen Reflex', 'Waiting for a clear reflection')
  else if (motion)
    $('reflection').textContent =
      translate('Schimmer · ', 'Reflection · ') +
      (displayLabel(entry.reflex) || translate('nicht eindeutig', 'unclear')) +
      ' · ' +
      cap.pool.length +
      translate(' Aufnahmen', ' frames')

  const row = document.getElementById(entry.key)
  if (cap.frame && row && !row.querySelector('.inspect')) addInspect(row, entry)
  const view = $('quality')
  if (!view.querySelector('.readings')) {
    view.innerHTML =
      '<b>Centering · ' +
      translate('Vorderseite', 'Front') +
      '</b><div class="readings"></div><p class="feedback"></p><div class="proof"></div>'
    if (card.hit) addInspect(view, entry)
  }
  if (cap.frame && view.querySelector('button')) view.querySelector('button').disabled = false
  showProof(view.querySelector('.proof'), card.number)
  if (cap.painted != null && t - cap.painted < 0.36 && view.querySelector('.readings').childElementCount)
    return
  cap.painted = t
  const axes = report(cap.pool)
  const brief = (a) => (a.pct != null ? a.pct + '/' + (100 - a.pct) : '–')
  if ($('edgeSummary'))
    $('edgeSummary').textContent =
      'L/R ' + brief(axes[0]) + translate(' · O/U ', ' · T/B ') + brief(axes[1])
  view.querySelector('.readings').innerHTML = resultRows(axes)
  const hint = axes.slice(0, 2).every((a) => a.pct != null || a.direction)
    ? translate('Grobe Randschätzung', 'Approximate border widths')
    : translate('Messung läuft', 'Measuring')
  view.querySelector('.feedback').textContent = hint + translate(' · keine PSA-Note', ' · No PSA grade')
  view.querySelector('.feedback').textContent += translate(
    ' · Je Achse müssen beide Ränder sichtbar sein.',
    ' · Both edges on each axis must be visible.',
  )
  const inspectButton = view.querySelector('button')
  if (inspectButton) inspectButton.disabled = !cap.frame
}
function addInspect(parent, r) {
  const btn = document.createElement('button')
  btn.className = 'inspect'
  btn.textContent = translate('Aufnahme & Ecken', 'Image & corners')
  btn.onclick = () => inspect(r.key)
  parent.append(btn)
}
function oldSale(row) {
  return row.note || Date.now() - Date.parse(row.date) > 180 * 86400000
}
function drawArchive() {
  if (!Object.keys(catalog).length || !Object.keys(sales).length) return
  const filter = $('searchSales').value.trim().toLowerCase()
  const table = document.createElement('table')
  table.innerHTML =
    '<thead><tr><th>Set · ' +
    translate('Karte', 'Card') +
    '</th><th>Ungraded</th><th>PSA 9</th><th>PSA 10</th></tr></thead>'
  const body = table.createTBody()
  let count = 0
  for (const [id, prices] of Object.entries(sales).sort(([a], [b]) => a.localeCompare(b))) {
    const c = catalog[id.split('#')[0]]
    if (!c) continue
    count++
    const set = c.setName || c.code
    if (![cardName(c), c.original, id, c.code, set].join(' ').toLowerCase().includes(filter)) continue
    const row = body.insertRow()
    row.insertCell().textContent =
      set +
      ' · ' +
      c.lang +
      ' #' +
      c.number +
      ' · ' +
      cardName(c) +
      (id.endsWith('#reverse') ? ' · RH' : '')
    for (const tier of ['Ungraded', 'PSA 9', 'PSA 10']) {
      const cell = row.insertCell(),
        s = prices[tier]
      if (!s) {
        cell.textContent = '–'
        continue
      }
      const link = document.createElement('a')
      if (s.url?.startsWith('https://')) link.href = s.url
      link.target = '_blank'
      link.rel = 'noopener'
      link.textContent = saleText(s) + (s.note ? ' *' : '')
      link.title = s.note || s.source
      if (oldSale(s)) link.className = 'warn'
      const stamp = document.createElement('small')
      stamp.textContent = date(s.date.slice(0, 10)) + ' · ' + s.market
      cell.append(link, stamp)
    }
  }
  $('archiveLabel').textContent =
    'Last sold · ' +
    count +
    translate(' Karten · Ungraded / PSA 9 / PSA 10', ' cards · Ungraded / PSA 9 / PSA 10')
  $('soldTable').replaceChildren(table)
}
$('searchSales').oninput = drawArchive

let revision = null
async function refreshMarket() {
  try {
    const data = await fetch('/market.json').then((r) => r.json())
    const waiting = data.retryAt * 1000 > Date.now()
    $('market').textContent =
      (data.running
        ? translate('Lade Preise …', 'Loading prices …')
        : waiting
          ? translate('Abrufpause bis ', 'Paused until ') +
            new Date(data.retryAt * 1000).toLocaleTimeString(locale)
          : translate('Preisarchiv', 'Price archive')) +
      ' · ' +
      data.archive +
      translate(' Karten mit Verkäufen · PSA 9 bei ', ' cards with sales · PSA 9 for ') +
      data.psa9 +
      translate(' · PSA 10 bei ', ' · PSA 10 for ') +
      data.psa10 +
      translate(' · PSA-Bestand bei ', ' · PSA population for ') +
      data.populations +
      ' · ' +
      translate('Cardmarket bei ', 'Cardmarket for ') +
      data.cardmarketCards.toLocaleString(locale) +
      translate(' von ', ' of ') +
      data.total.toLocaleString(locale) +
      translate(' Karten', ' cards') +
      (data.transport
        ? ' · ' +
          data.transport.toUpperCase() +
          ' ' +
          data.calls24h +
          '/' +
          data.limit +
          translate(' Abrufe · ', ' requests · ') +
          data.reserved +
          translate(' für Hits reserviert', ' reserved for hits')
        : '') +
      (data.errors.length ? ' · ' + data.errors.join(', ') : '')
    if (revision !== null && revision !== data.revision) {
      const [sold, ranking, prices] = await Promise.all(
        ['/sales.json', '/ranks.json', '/catalog.json'].map((path) => fetch(path).then((r) => r.json())),
      )
      sales = sold
      ranks = ranking
      catalog = prices
      drawArchive()
      drawRanks(catalog[active]?.setKey || (busSource ? 'sm3-en' : 'sv03.5-en'), active)
      if (dataReady) {
        $('ledger').replaceChildren()
        $('trail').replaceChildren()
        render()
      }
    }
    revision = data.revision
  } catch (error) {
    failure(error)
  }
  setTimeout(refreshMarket, 30000)
}
refreshMarket()
