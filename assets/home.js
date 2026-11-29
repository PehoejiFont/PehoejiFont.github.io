/* Homepage specimen plate: shows the same POJ text in fonts this project fixed.
   Rotates on its own until the visitor presses "Next font" (never with reduced motion). */
(function () {
  'use strict';
  var FONTS = [
    ['Alice POJ', 'Alice'],
    ['Bricolage Grotesque POJ', 'Bricolage Grotesque'],
    ['Besley POJ', 'Besley'],
    ['Calistoga POJ', 'Calistoga'],
    ['Baskervville POJ', 'Baskervville'],
    ['Atkinson Hyperlegible Next POJ', 'Atkinson Hyperlegible Next'],
    ['Bangers POJ', 'Bangers'],
    ['Be Vietnam Pro POJ', 'Be Vietnam Pro'],
    ['Archivo Black POJ', 'Archivo Black'],
    ['Arima POJ', 'Arima']
  ];
  var plate = document.getElementById('plate');
  if (!plate) return;
  var word = plate.querySelector('.plate-word');
  var line = plate.querySelector('.plate-line');
  var name = plate.querySelector('[data-font-name]');
  var next = plate.querySelector('.plate-next');
  var i = 0;
  var timer = null;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Load every font up front so swaps never flash a fallback face.
  if (document.fonts && document.fonts.load) {
    FONTS.forEach(function (f) { document.fonts.load('40px "' + f[0] + '"', word.textContent); });
  }

  function apply(n) {
    var f = FONTS[n];
    var stack = '"' + f[0] + '", "GenYo Site", serif';
    word.style.fontFamily = stack;
    line.style.fontFamily = stack;
    name.textContent = f[1];
  }
  function show(n, animate) {
    i = (n + FONTS.length) % FONTS.length;
    if (!animate || reduce) { apply(i); return; }
    plate.classList.add('is-fading');
    setTimeout(function () { apply(i); plate.classList.remove('is-fading'); }, 350);
  }
  function stop() { if (timer) { clearInterval(timer); timer = null; } }

  show(0, false);
  if (!reduce) timer = setInterval(function () { show(i + 1, true); }, 3200);
  next.addEventListener('click', function () { stop(); show(i + 1, true); });
  plate.addEventListener('focusin', stop);
})();
