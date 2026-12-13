// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
const linkText = typeof module === 'undefined' ? translate : require('./i18n.js').translate
/* Only generate official player URLs from a supported ID. Never fetch a pasted URL on the server. */
function videoTarget(text, parent) {
  const clean = text.trim()
  const u = new URL(clean.includes('://') ? clean : 'https://' + clean)
  if (u.protocol !== 'https:' || u.username || u.password || u.port)
    throw Error(
      linkText(
        'Bitte einen HTTPS-Link ohne Zugangsdaten einfügen.',
        'Paste an HTTPS link without credentials.',
      ),
    )
  const host = u.hostname
  const path = u.pathname.split('/').filter(Boolean)
  const youtube = [
    'www.youtube.com',
    'youtube.com',
    'm.youtube.com',
    'youtu.be',
    'www.youtube-nocookie.com',
  ]
  if (youtube.includes(host)) {
    const id =
      host === 'youtu.be'
        ? path[0]
        : path[0] === 'watch'
          ? u.searchParams.get('v')
          : ['shorts', 'live', 'embed'].includes(path[0])
            ? path[1]
            : null
    if (!id || !/^[a-zA-Z0-9_-]{11}$/.test(id))
      throw Error(
        linkText(
          'Bitte den Link zu einem einzelnen YouTube-Video einfügen.',
          'Paste a link to a single YouTube video.',
        ),
      )
    const embed = new URL('https://www.youtube-nocookie.com/embed/' + id)
    const original = new URL('https://www.youtube.com/watch?v=' + id)
    const time = (u.searchParams.get('t') || u.searchParams.get('start') || '').match(
      /^(?:(\d{1,3})h)?(?:(\d{1,4})m)?(?:(\d{1,6})s?)?$/,
    )
    const t = time ? Number(time[1] || 0) * 3600 + Number(time[2] || 0) * 60 + Number(time[3] || 0) : 0
    if (t) {
      embed.searchParams.set('start', t)
      original.searchParams.set('t', t)
    }
    return { embed: embed.href, original: original.href, platform: 'YouTube' }
  }
  if (['www.twitch.tv', 'twitch.tv', 'm.twitch.tv', 'clips.twitch.tv'].includes(host)) {
    const clip = host === 'clips.twitch.tv' ? path[0] : path[1] === 'clip' ? path[2] : null
    const embed = new URL(clip ? 'https://clips.twitch.tv/embed' : 'https://player.twitch.tv/')
    embed.searchParams.set('parent', parent)
    embed.searchParams.set('autoplay', 'false')
    let original
    if (clip && /^[\w-]{3,120}$/.test(clip)) {
      embed.searchParams.set('clip', clip)
      original = 'https://clips.twitch.tv/' + clip
    } else if (!clip && path[0] === 'videos' && /^\d{1,20}$/.test(path[1] || '')) {
      embed.searchParams.set('video', 'v' + path[1])
      original = 'https://www.twitch.tv/videos/' + path[1]
      const time = u.searchParams.get('t')
      if (time && /^(?:\d{1,3}h)?(?:\d{1,4}m)?(?:\d{1,6}s)?$/.test(time)) {
        embed.searchParams.set('time', time)
        original += '?t=' + time
      }
    } else if (
      !clip &&
      path.length === 1 &&
      /^\w{1,25}$/.test(path[0]) &&
      !['videos', 'directory', 'settings', 'downloads', 'login'].includes(path[0])
    ) {
      embed.searchParams.set('channel', path[0])
      original = 'https://www.twitch.tv/' + path[0]
    } else
      throw Error(
        linkText(
          'Bitte einen Twitch-Kanal, ein Video oder einen Clip einfügen.',
          'Paste a Twitch channel, video or clip.',
        ),
      )
    return { embed: embed.href, original, platform: 'Twitch' }
  }
  throw Error(
    linkText('Unterstützt werden YouTube- und Twitch-Links.', 'YouTube and Twitch links are supported.'),
  )
}
if (typeof module !== 'undefined') module.exports = { videoTarget }
