document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('.disease-nav').forEach(function (nav) {
    var content = nav.nextElementSibling
    if (!content) return

    nav.querySelectorAll('[data-tab-target]').forEach(function (button) {
      button.addEventListener('click', function () {
        var target = button.getAttribute('data-tab-target')

        nav.querySelectorAll('[data-tab-target]').forEach(function (btn) {
          btn.classList.toggle('active', btn === button)
        })

        content.querySelectorAll('[data-tab-panel]').forEach(function (panel) {
          panel.hidden = panel.getAttribute('data-tab-panel') !== target
        })
      })
    })
  })
})
