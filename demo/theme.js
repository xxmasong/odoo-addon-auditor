// Applies the saved colour theme before first paint and wires every
// [data-theme-toggle] button. Shares its storage key with the landing page.
;(function () {
  var key = 'site-theme'
  var root = document.documentElement
  var saved = null
  try { saved = localStorage.getItem(key) } catch (e) {}
  var theme = saved || (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark')
  root.setAttribute('data-theme', theme)
  document.addEventListener('click', function (event) {
    if (!event.target.closest('[data-theme-toggle]')) return
    theme = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light'
    var apply = function () { root.setAttribute('data-theme', theme) }
    if (document.startViewTransition && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      document.startViewTransition(apply)
    } else {
      apply()
    }
    try { localStorage.setItem(key, theme) } catch (e) {}
  })
})()
