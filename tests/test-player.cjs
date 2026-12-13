// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const run = require('node:crypto').randomUUID()
const base = 'http://127.0.0.1:' + (process.env.PULLTICKER_PORT || 8767)
;(async () => {
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--autoplay-policy=no-user-gesture-required'],
  })
  try {
    const context = await browser.newContext({ locale: 'de-DE', viewport: { width: 1500, height: 1000 } })
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', (err) => {
      errors.push(err.message)
      console.error(err.message)
    })
    page.on('console', (m) => {
      if (m.type() === 'error') console.log(m.text())
    })
    const seed = await page.request.post(base + '/session', {
      headers: { 'X-Player': run },
      data: { op: 'init', db: { events: [{ id: 'missing', t: 0 }], manual: [] } },
    })
    assert.ok(seed.ok())
    await page.goto(base + '/?burning&player=' + run, { waitUntil: 'domcontentloaded' })
    await page.waitForFunction(() => dataReady && !!roi && !!document.querySelector('#addCard').value)
    assert.match(await page.textContent('#missing'), /1 gespeicherte/)
    await page.fill('#cost', '32.50')
    await page.click('#save')
    await page.waitForFunction(() => serverBalance.spent === 3250)
    await page.click('#add')
    await page.waitForFunction(() => serverBalance.count === 1)
    await page.getByText('+1', { exact: true }).click()
    await page.waitForFunction(() => serverBalance.count === 2)
    await page.getByText('Entfernen', { exact: true }).first().click()
    await page.waitForFunction(() => serverBalance.count === 1)
    const overlayURL = await page.locator('#overlayLink').evaluate((el) => el.href)
    const overlay = await browser.newPage({ locale: 'de-DE' })
    await overlay.goto(overlayURL)
    await overlay.waitForFunction(() =>
      document.querySelector('#counts').textContent.includes('1 Karte'),
    )
    await overlay.waitForFunction(() => document.querySelector('section').hidden)
    assert.ok(await overlay.locator('aside').isVisible())
    assert.match(await overlay.textContent('#counts'), /1 Karte/)
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.waitForFunction(() => dataReady && serverBalance.count === 1)
    assert.equal(await page.locator('#overlayLink').evaluate((el) => el.href), overlayURL)
    assert.equal(await page.evaluate(() => Number($('cost').value)), 32.5)
    assert.match(await page.textContent('#missing'), /1 gespeicherte/)
    // Two local test recordings must never share an opening. No private media needed.
    await page.evaluate(async () => {
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 128
      const stream = canvas.captureStream(10)
      const recorder = new MediaRecorder(stream)
      const parts = []
      const stopped = new Promise((resolve) => (recorder.onstop = resolve))
      recorder.ondataavailable = (event) => parts.push(event.data)
      recorder.start()
      canvas.getContext('2d').fillRect(5, 5, 80, 80)
      await new Promise((resolve) => setTimeout(resolve, 250))
      recorder.stop()
      await stopped
      stream.getTracks().forEach((track) => track.stop())
      window.pick = async (name) => {
        const files = new DataTransfer()
        files.items.add(new File(parts, name, { type: 'video/webm', lastModified: 1 }))
        $('recording').files = files.files
        await $('recording').onchange()
        return [playerKey, serverBalance.count, serverBalance.spent, $('overlayLink').href]
      }
    })
    const first = await page.evaluate(() => pick('a.webm'))
    assert.deepEqual(first, [run, 1, 3250, overlayURL])
    const second = await page.evaluate(() => pick('b.webm'))
    assert.notEqual(second[0], run)
    assert.deepEqual(second.slice(1, 3), [0, null])
    assert.notEqual(second[3], overlayURL)
    assert.deepEqual(await page.evaluate(() => pick('a.webm')), first)
    await page.goto(base + '/?obs&player=obs-' + run, { waitUntil: 'domcontentloaded' })
    await page.waitForFunction(() => dataReady)
    await page.click('#add')
    await page.waitForFunction(() => serverBalance.count === 1)
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.waitForFunction(() => dataReady && serverBalance.count === 1)
    assert.ok(await page.evaluate(() => db.manual[0].t > 1e9))
    await page.setViewportSize({ width: 1440, height: 960 })
    await page.evaluate(() => {
      pop.className = 'hit'
      pop.hidden = false
      pop.innerHTML = '★ Test' + '<div>PSA 10 · 123,45 €</div>'.repeat(10)
    })
    const [stage, balance, hit] = await Promise.all(
      ['#stage', '#balance', '#pop'].map((s) => page.locator(s).boundingBox()),
    )
    assert.ok(hit.x >= balance.x + balance.width || hit.y >= balance.y + balance.height)
    assert.ok(hit.y + hit.height <= stage.y + stage.height)
    assert.ok(await page.locator('#pop').evaluate((el) => el.scrollHeight <= el.clientHeight))
    await page.selectOption('#language', 'en')
    await page.waitForFunction(
      () => document.documentElement.lang === 'en' && dataReady && serverBalance.count === 1,
    )
    assert.equal(await page.textContent('#save'), 'Apply')
    assert.match(await page.textContent('#balance'), /Card value/)
    assert.equal(await page.textContent('#clear'), 'Start over')
    if (await page.locator('#libraryLink').isVisible()) {
      const inventory = await page.context().newPage()
      await inventory.goto(base + '/sets')
      await inventory.waitForFunction(() => document.querySelector('tbody tr'))
      assert.equal(await inventory.textContent('h1'), 'Set catalogue')
      await inventory.close()
    }
    await page.selectOption('#language', 'de')
    await page.waitForFunction(() => document.documentElement.lang === 'de' && dataReady)
    await overlay.goto(base + '/overlay?demo=1&lang=en')
    assert.match(await overlay.textContent('#name'), /Aurora/)
    assert.match(await overlay.textContent('#counts'), /32 cards/)
    await overlay.goto(base + '/overlay?demo=1')
    assert.match(await overlay.textContent('#name'), /Polarlicht/)
    assert.match(await overlay.textContent('#credit'), /Pullticker/)
    for (const path of ['/source.zip', '/LICENSE', '/NOTICE']) {
      const response = await page.request.get(base + path)
      assert.equal(response.status(), 200)
    }
    await page
      .context()
      .route('https://www.youtube-nocookie.com/**', (route) =>
        route.fulfill({ contentType: 'text/html', body: '<title>Test</title>' }),
      )
    await page.addInitScript(() => {
      window.CropTarget = { fromElement: async (el) => el }
      Object.defineProperty(navigator.mediaDevices, 'getDisplayMedia', {
        value: async (options) => {
          window.testOptions = options
          const canvas = document.createElement('canvas')
          canvas.width = 742
          canvas.height = 720
          const stream = canvas.captureStream(10)
          const track = stream.getVideoTracks()[0]
          window.testTrack = track
          track.cropTo = async (el) => {
            if (window.rejectCrop) throw new Error('not this tab')
            window.cropped = el.tagName
          }
          track.getSettings = () => ({ displaySurface: window.fakeSurface || 'monitor' })
          const ctx = canvas.getContext('2d')
          let n = 0
          const timer = setInterval(() => {
            ctx.fillStyle = n++ % 2 ? '#113344' : '#334455'
            ctx.fillRect(0, 0, canvas.width, canvas.height)
          }, 80)
          track.addEventListener('ended', () => clearInterval(timer))
          return stream
        },
      })
    })
    await page.goto(base + '/?links&player=link-' + run, { waitUntil: 'domcontentloaded' })
    await page.waitForFunction(() => dataReady && !!roi)
    await page.fill('#videoLink', 'https://invalid.example/watch')
    await page.click('#openVideo')
    assert.match(await page.textContent('#shareHint'), /Unterstützt/)
    await page.fill('#videoLink', 'https://youtu.be/abCD123_4-5?t=65')
    const popup = page.context().waitForEvent('page')
    await page.click('#openVideo')
    const tab = await popup
    await tab.waitForFunction(() => document.querySelector('iframe')?.src.includes('start=65'))
    assert.equal(new URL(tab.url()).hash, '')
    assert.equal(await page.evaluate(() => v.srcObject), null)
    await tab.close()
    await page.click('#shareTab')
    await page.waitForFunction(() => $('shareHint').textContent.includes('einzelne Browsertabs'))
    assert.equal(await page.evaluate(() => window.testTrack.readyState), 'ended')
    await page.evaluate(() => (window.fakeSurface = 'browser'))
    await page.click('#shareTab')
    await page.waitForFunction(() => frameCount >= 2, null, { timeout: 6000 })
    assert.equal(await page.evaluate(() => window.testOptions.audio), false)
    await page.click('#stopShare')
    assert.equal(await page.evaluate(() => window.testTrack.readyState), 'ended')
    assert.equal(await page.evaluate(() => v.srcObject), null)
    await page.fill('#videoLink', 'https://youtu.be/abCD123_4-5?t=65')
    await page.evaluate(() => (window.rejectCrop = true))
    await page.click('#inlineVideo')
    await page.waitForFunction(() => $('shareHint').textContent.includes('diesen Pullticker-Tab'))
    assert.equal(await page.evaluate(() => window.testTrack.readyState), 'ended')
    assert.equal(await page.locator('#stage iframe').count(), 0)
    await page.evaluate(() => (window.rejectCrop = false))
    await page.click('#inlineVideo')
    await page.waitForFunction(() => window.cropped === 'IFRAME' && frameCount >= 2)
    assert.match(await page.locator('#stage iframe').getAttribute('src'), /start=65/)
    assert.equal(await page.locator('#linkInfo #balance').count(), 1)
    await page.click('#stopShare')
    assert.equal(await page.locator('#stage iframe').count(), 0)
    assert.equal(await page.locator('#stage #balance').count(), 1)
    assert.equal(await page.textContent('#error'), '')
    assert.deepEqual(errors, [])
    console.log('Player, Overlay, Persistenz und Kartenprüfung OK')
  } finally {
    await browser.close()
  }
})().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
