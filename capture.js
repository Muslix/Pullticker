// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
/* The user picks a tab every time. Never start a capture from a URL alone. */
if (linkMode) {
  const open = $('openVideo'),
    start = $('shareTab'),
    stop = $('stopShare'),
    hint = $('shareHint')
  const supported = !!navigator.mediaDevices?.getDisplayMedia
  let stream = null
  $('linkSettings').hidden = false
  $('fileSettings').hidden = true
  $('speed').hidden = true
  $('linkBtn').classList.add('chosen')
  $('mewBtn').classList.remove('chosen')
  v.controls = false
  v.muted = true
  start.disabled = !supported
  if (!supported)
    hint.textContent =
      'Tabfreigabe erfordert einen kompatiblen Browser auf localhost. Alternativ OBS oder eigene Aufnahmen nutzen.'
  $('linkSettings').onsubmit = (event) => {
    event.preventDefault()
    try {
      const target = videoTarget($('videoLink').value, location.hostname)
      window.open('/link-player#' + encodeURIComponent(target.original), '_blank', 'noopener,noreferrer')
      $('videoLink').value = ''
      if (supported)
        hint.textContent = 'Video starten, dann hier „Tab freigeben“ wählen und den Videotab auswählen.'
    } catch (error) {
      hint.textContent = error.message
    }
  }
  function finishCapture() {
    if (!stream) return
    for (const track of stream.getTracks()) track.stop()
    stream = null
    v.srcObject = null
    reset()
    if (dataReady) command('seek')
    stop.hidden = true
    start.disabled = false
    open.disabled = false
    $('state').textContent = 'Freigabe beendet'
    hint.textContent = 'Keine Tabfreigabe aktiv.'
  }
  stop.onclick = finishCapture
  window.addEventListener('pagehide', finishCapture)
  start.onclick = async () => {
    if (stream || !supported) return
    start.disabled = true
    let selected
    try {
      selected = await navigator.mediaDevices.getDisplayMedia({
        video: { displaySurface: 'browser', frameRate: { ideal: 15, max: 30 } },
        audio: false,
        selfBrowserSurface: 'exclude',
        surfaceSwitching: 'exclude',
        monitorTypeSurfaces: 'exclude',
      })
      const track = selected.getVideoTracks()[0]
      if (track?.getSettings().displaySurface !== 'browser')
        throw Error('Nur einzelne Browsertabs werden unterstützt. Bitte den Videotab auswählen.')
      stream = selected
      track.addEventListener('ended', finishCapture, { once: true })
      reset()
      if (dataReady) command('seek')
      v.srcObject = stream
      await v.play()
      stop.hidden = false
      open.disabled = true
      hint.textContent = 'Tabfreigabe aktiv · ohne Ton. Die Bildausschnitte werden lokal analysiert.'
    } catch (error) {
      selected?.getTracks().forEach((t) => t.stop())
      finishCapture()
      start.disabled = false
      hint.textContent = error.name === 'NotAllowedError' ? 'Keine Freigabe erteilt.' : error.message
    }
  }
}
