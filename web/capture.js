// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
/* The user picks a tab every time. Never start a capture from a URL alone. */
if (linkMode) {
  const open = $('openVideo'),
    start = $('shareTab'),
    stop = $('stopShare'),
    hint = $('shareHint')
  const supported = !!navigator.mediaDevices?.getDisplayMedia
  const inline = $('inlineVideo')
  let stream = null,
    frame = null
  inline.hidden = !supported || typeof window.CropTarget?.fromElement !== 'function'
  if (!inline.hidden) {
    hint.textContent = translate(
      '„Hier abspielen“ benötigt die Freigabe dieses Pullticker-Tabs. Alternativ Video in einem neuen Tab öffnen. Nur erlaubte Inhalte verwenden.',
      'To play here, share this Pullticker tab. Alternatively, open the video in a new tab. Only share content you may use.',
    )
  }
  inline.onclick = () => {
    try {
      capture(videoTarget($('videoLink').value, location.hostname))
    } catch (error) {
      hint.textContent = error.message
    }
  }
  $('linkSettings').hidden = false
  $('fileSettings').hidden = true
  $('speed').hidden = true
  $('linkBtn').classList.add('chosen')
  $('mewBtn').classList.remove('chosen')
  v.controls = false
  v.muted = true
  start.disabled = !supported
  if (!supported)
    hint.textContent = translate(
      'Tabfreigabe erfordert einen kompatiblen Browser auf localhost. Alternativ OBS oder eigene Aufnahmen nutzen.',
      'Tab sharing requires a compatible browser on localhost. You can also use OBS or your own recording.',
    )
  $('linkSettings').onsubmit = (event) => {
    event.preventDefault()
    if (open.disabled) return
    try {
      const target = videoTarget($('videoLink').value, location.hostname)
      window.open('/link-player#' + encodeURIComponent(target.original), '_blank', 'noopener,noreferrer')
      $('videoLink').value = ''
      if (supported)
        hint.textContent = translate(
          'Video starten, dann hier „Tab freigeben“ wählen und den Videotab auswählen.',
          'Start playback, then click “Share tab” here and select the video tab.',
        )
    } catch (error) {
      hint.textContent = error.message
    }
  }
  function finishCapture() {
    if (frame) {
      frame.remove()
      frame = null
      document.body.classList.remove('inline')
      $('stage').append($('balance'), $('ranking'), $('pop'))
    }
    inline.disabled = start.disabled = open.disabled = false
    if (!stream) return
    for (const track of stream.getTracks()) track.stop()
    stream = null
    v.srcObject = null
    reset()
    if (dataReady) command('seek')
    stop.hidden = true
    $('state').textContent = translate('Freigabe beendet', 'Sharing stopped')
    hint.textContent = translate('Keine Tabfreigabe aktiv.', 'No tab is being shared.')
  }
  stop.onclick = finishCapture
  window.addEventListener('pagehide', finishCapture)
  start.onclick = () => capture()
  async function capture(target) {
    if (stream || !supported || start.disabled) return
    inline.disabled = start.disabled = open.disabled = true
    let selected
    try {
      selected = await navigator.mediaDevices.getDisplayMedia({
        video: { displaySurface: 'browser', frameRate: { ideal: 15, max: 30 } },
        audio: false,
        preferCurrentTab: !!target,
        selfBrowserSurface: target ? 'include' : 'exclude',
        surfaceSwitching: 'exclude',
        monitorTypeSurfaces: 'exclude',
      })
      const track = selected.getVideoTracks()[0]
      if (track?.getSettings().displaySurface !== 'browser')
        throw Error(
          translate(
            'Nur einzelne Browsertabs werden unterstützt. Bitte den Videotab auswählen.',
            'Only individual browser tabs are supported. Select the video tab.',
          ),
        )
      if (target) {
        frame = document.createElement('iframe')
        frame.title = translate('Videoplayer', 'Video player')
        frame.allow = 'autoplay; encrypted-media; picture-in-picture'
        frame.referrerPolicy = 'strict-origin-when-cross-origin'
        // Never capture the controls, the ledger or our own preview.
        $('linkInfo').append($('balance'), $('pop'), $('ranking'))
        $('stage').append(frame)
        document.body.classList.add('inline')
        $('stage').scrollIntoView({ block: 'center' })
        try {
          await track.cropTo(await CropTarget.fromElement(frame))
        } catch {
          throw Error(
            translate('Bitte diesen Pullticker-Tab freigeben.', 'Please share this Pullticker tab.'),
          )
        }
        const url = new URL(target.embed)
        url.searchParams.set('autoplay', url.hostname.endsWith('twitch.tv') ? 'true' : '1')
        frame.src = url.href
        $('videoLink').value = ''
      }
      stream = selected
      track.addEventListener('ended', finishCapture, { once: true })
      if (track.readyState === 'ended') return finishCapture()
      reset()
      if (dataReady) command('seek')
      v.srcObject = stream
      await v.play()
      if (stream !== selected) return
      stop.hidden = false
      hint.textContent = translate(
        'Tabfreigabe aktiv · ohne Ton. Die Bildausschnitte werden lokal analysiert.',
        'Sharing tab without audio. Frames are analysed locally.',
      )
    } catch (error) {
      if (!stream) selected?.getTracks().forEach((t) => t.stop())
      finishCapture()
      hint.textContent =
        error.name === 'NotAllowedError'
          ? translate('Keine Freigabe erteilt.', 'Sharing permission denied.')
          : error.message
    }
  }
}
