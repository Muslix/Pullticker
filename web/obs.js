// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
const bridgeMessages = {
  starting: translate('Verbinde …', 'Connecting …'),
  stopping: translate('Wird beendet …', 'Stopping …'),
  running: translate('Verbunden', 'Connected'),
  waiting: translate('Quelle liefert noch kein Bild', 'Waiting for source to render'),
  reconnecting: translate(
    'Verbindung unterbrochen, versuche es erneut …',
    'Connection lost, retrying …',
  ),
  failed: translate('OBS, Passwort und Quelle prüfen.', 'Check OBS, password and source.'),
  busy: translate('Eine OBS-Brücke läuft bereits.', 'An OBS bridge is already running.'),
}
let lastBridge,
  lastOpened = false
function bridgeState({ status, source }) {
  if (status === lastBridge) return
  lastBridge = status
  const active = ['starting', 'running', 'waiting', 'reconnecting', 'stopping'].includes(status)
  if (active && !lastOpened) {
    $('obsSetup').open = true
    lastOpened = true
  }
  $('obsStart').hidden = active
  $('obsStop').hidden = !active
  $('obsStop').disabled = status === 'stopping'
  $('obsList').disabled = $('obsPassword').disabled = $('obsCrop').disabled = active
  $('obsSource').disabled = $('obsStart').disabled = active || !$('obsSource').value
  $('obsMessage').textContent = (bridgeMessages[status] || '') + (active && source ? ' · ' + source : '')
}
if (live) {
  $('obsSetup').hidden = false
  async function obsCommand(op) {
    const password = $('obsPassword')
    try {
      const response = await fetch('/obs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Player': playerKey },
        body: JSON.stringify({
          op,
          password: op === 'stop' ? '' : password.value,
          source: $('obsSource').value,
          crop: $('obsCrop').value,
        }),
      })
      if (!response.ok) throw Error()
      const data = await response.json()
      if (data.sources) {
        $('obsSource').replaceChildren(...data.sources.map((name) => new Option(name, name)))
        $('obsStart').disabled = $('obsSource').disabled = !data.sources.length
        $('obsMessage').textContent = data.sources.length
          ? ''
          : translate('Keine Quellen in OBS.', 'No sources in OBS.')
      } else if (data.status === 'failed' || data.status === 'busy') {
        $('obsMessage').textContent = bridgeMessages[data.status]
      } else bridgeState(data)
    } catch {
      $('obsMessage').textContent = bridgeMessages.failed
    } finally {
      if (op !== 'list') password.value = ''
    }
  }
  $('obsList').onclick = () => obsCommand('list')
  $('obsStop').onclick = () => obsCommand('stop')
  $('obsForm').onsubmit = (event) => {
    event.preventDefault()
    if (!$('obsStart').disabled) obsCommand('start')
  }
}
