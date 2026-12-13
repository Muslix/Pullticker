// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
const assert = require('node:assert/strict')
const { html, balanceText, addSample, report, resultRows } = require('../web/view.js')
assert.equal(html('<a "A&B">'), '&lt;a &quot;A&amp;B&quot;&gt;')
assert.match(
  balanceText({ difference: -250, count: 1, worth: 100, spent: 350, packs: 1 }, String),
  /-2.5/,
)
const cap = { pool: [] }
for (let i = 0; i < 10; i++) {
  const q = { top: 9, bottom: 9, token: i + 1, rank: i, ...(i < 3 ? { left: 10, right: 10 } : {}) }
  assert(addSample(cap, q, i, 0, { frames: i }, i))
  assert(!addSample(cap, q, i, 0, null, i))
}
const axes = report(cap.pool)
assert.deepEqual(
  Array.from(axes.slice(0, 2), (a) => a.n),
  [3, 10],
)
assert.match(resultRows(axes), /3 von 10 messbar/)
assert.match(resultRows(axes), /10 von 10 messbar/)
assert.equal(cap.frame.token, 10)
assert.equal(cap.frame.motion.frames, 9)
for (let i = 10; i < 78; i++) addSample(cap, {}, i, null, null, i)
assert.equal(cap.pool.length, 60)
assert.equal(cap.frame, null)
console.log('Gemeinsamer Pool OK')
const { videoTarget } = require('../web/links.js')
const parse = (str) => videoTarget(str, '127.0.0.1')
assert.equal(
  parse('https://youtu.be/abCD123_4-5?t=1m5s').embed,
  'https://www.youtube-nocookie.com/embed/abCD123_4-5?start=65',
)
assert.equal(
  parse('youtube.com/watch?v=abCD123_4-5&list=example').original,
  'https://www.youtube.com/watch?v=abCD123_4-5',
)
assert.match(parse('https://www.twitch.tv/demo_channel').embed, /parent=127.0.0.1.*channel=demo_channel/)
assert.match(parse('https://www.twitch.tv/videos/123456?t=2m5s').embed, /video=v123456&time=2m5s/)
assert.match(parse('https://clips.twitch.tv/SampleClip').embed, /clip=SampleClip/)
for (const url of [
  'https://youtube.com.invalid/watch?v=abCD123_4-5',
  'https://user@twitch.tv/test',
  'javascript:alert(1)',
  'https://youtube.com/',
  'https://twitch.tv/videos/not-a-video',
  'http://127.0.0.1/',
]) {
  assert.throws(() => parse(url))
}
const { chooseLanguage } = require('../web/i18n.js')
assert.equal(chooseLanguage(null, null, 'de-CH'), 'de')
assert.equal(chooseLanguage(null, null, 'en-US'), 'en')
assert.equal(chooseLanguage(null, 'de', 'en-US'), 'de')
assert.equal(chooseLanguage('en', 'de', 'de-DE'), 'en')
const { fitFrame } = require('../web/view.js')
const wide = fitFrame({ x: 0, y: 0, width: 1, height: 1 }, 1280, 720, 742, 720)
assert.deepEqual(wide.draw, [0, 0, 1280, 720, 0, 151, 742, 417])
assert.deepEqual(wide.project([0, (151 * 540) / 720]), [0, 0])
assert.deepEqual(wide.project([556, (568 * 540) / 720]), [1280, 720])
const narrow = fitFrame({ x: 0.25, y: 0, width: 0.25, height: 1 }, 1280, 720, 742, 720)
assert.deepEqual(narrow.draw, [320, 0, 320, 720, 211, 0, 320, 720])
assert.deepEqual(narrow.project([278, 270]), [480, 360])
