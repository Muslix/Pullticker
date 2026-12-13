// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
// OBS has its own browser profile. A URL override always wins over a saved choice.
function chooseLanguage(override, saved, browser) {
  return (
    [override, saved].find((s) => ['de', 'en'].includes(s)) ||
    (browser.toLowerCase().startsWith('de') ? 'de' : 'en')
  )
}

const language =
  typeof window === 'undefined'
    ? 'de'
    : chooseLanguage(
        new URLSearchParams(location.search).get('lang'),
        localStorage.getItem('pullticker.language'),
        navigator.language,
      )
const locale = language === 'de' ? 'de-DE' : 'en-GB'
function translate(de, en) {
  return language === 'de' ? de : en
}
function cardName(card) {
  return translate(card.name, card.original || card.name)
}
// Keep the stored product, variant and event keys independent of display language.
const labels = new Map([
  ['Gezählt', 'Counted'],
  ['Bereits gezählt', 'Already counted'],
  ['Vergleich / Rückblick', 'Comparison / replay'],
  ['Entfernt', 'Removed'],
  ['Einzelbooster', 'Single pack'],
  ['Andere Einheit', 'Other unit'],
  ['Unbestimmt', 'Unknown'],
  ['Seltenheit offen', 'Unknown rarity'],
  ['Textfeld', 'Text area'],
  ['Motiv', 'Artwork'],
])
function displayLabel(value) {
  return language === 'en' ? (labels.get(value) ?? value) : value
}

if (typeof document !== 'undefined') {
  document.documentElement.lang = language
  if (language === 'en') {
    for (const element of document.querySelectorAll('[data-en]'))
      element.textContent = element.dataset.en
    for (const attr of ['title', 'placeholder', 'aria-label', 'alt'])
      for (const element of document.querySelectorAll('[data-en-' + attr + ']'))
        element.setAttribute(attr, element.getAttribute('data-en-' + attr))
  }
  const selector = document.querySelector('#language')
  if (selector) {
    selector.value = language
    selector.onchange = () => {
      localStorage.setItem('pullticker.language', selector.value)
      const url = new URL(location.href)
      url.searchParams.delete('lang')
      if (url.href === location.href) location.reload()
      else location.replace(url)
    }
  }
}
if (typeof module !== 'undefined') module.exports = { chooseLanguage, translate, locale }
