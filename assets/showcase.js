/* Showcase page: adds the fonts listed in data/batch10_results.json to the POJ grid, loads each preview font only
   when its card is on screen, and runs the name search and the category filter. Used by showcase.html and zh-tw/showcase.html. */
(function () {
  'use strict';
  var zh = /^zh/.test(document.documentElement.lang);
  var root = zh ? '../' : '';
  var esc = window.POJEscapeHtml;
  var grid = document.querySelector('#section-poj-only .showcase-grid');
  var input = document.getElementById('showcase-text-input');
  var search = document.getElementById('font-search');
  var category = document.getElementById('font-category');
  var status = document.getElementById('font-count');
  var track = 'all';
  var ZH_CATEGORY = { 'Sans Serif': '無襯線體', 'Serif': '襯線體', 'Display': '展示字體', 'Handwriting': '手寫體', 'Monospace': '等寬字體' };
  var T = zh ? {
    by: function (d) { return '由 ' + d + ' 設計'; }, only: '僅 POJ', ok: ' 組音節全數通過',
    outline: '檢視 HarfBuzz 實測排版輪廓樣張（NFC 與 NFD 比對）', full: '在新分頁開啟完整樣張', repo: '專案庫 ↗',
    note: function () { return '方式 B + A · Batch 10 · 原生白話字（POJ）支援升級'; },
    count: function (n, all) { return n === all ? '共 ' + all + ' 套字型' : '符合 ' + n + ' 套，共 ' + all + ' 套字型'; },
    none: '沒有符合的字型。', failed: '無法載入其餘字型清單，請重新整理頁面。'
  } : {
    by: function (d) { return 'by ' + d; }, only: 'POJ Only', ok: ' Clusters OK',
    outline: 'View HarfBuzz Outline Specimen (NFC vs NFD)', full: 'Open full-size specimen', repo: 'Repo ↗',
    note: function (c) { return 'Technique B + A · Batch 10 · Native POJ upgrade (' + c + ')'; },
    count: function (n, all) { return n === all ? all + ' fonts' : n + ' of ' + all + ' fonts match'; },
    none: 'No font matches.', failed: 'The rest of the font list could not be loaded. Please reload the page.'
  };

  function size(kb) { return kb >= 1000 ? (kb / 1024).toFixed(1) + ' MB' : Math.round(kb) + ' KB'; }

  function cardHtml(f) {
    var name = esc(f.family), img = esc(root + f.img_rel), repo = 'https://github.com/PehoejiFont/' + encodeURIComponent(f.repo);
    var ttf = repo + '/raw/' + f.commit + '/' + f.ttf_path.split('/').map(encodeURIComponent).join('/');
    return '<div class="font-card" data-script="poj-only">' +
      '<div class="font-header"><div><span class="font-title">' + name + '</span>' +
      '<span class="font-designer">' + esc(T.by(f.designer)) + '</span></div>' +
      '<div class="font-badges"><span class="font-badge poj-only">' + T.only + '</span>' +
      '<span class="font-badge">' + esc(zh ? ZH_CATEGORY[f.category] || f.category : f.category) + '</span>' +
      '<span class="font-badge">' + esc(f.license) + '</span>' +
      '<span class="font-badge success">✓ ' + esc(f.verified_clusters) + T.ok + '</span></div></div>' +
      '<div class="font-preview" id="prev-' + esc(f.slug) + '" data-font="' + name + ' POJ" style="font-size:30px;"></div>' +
      '<details class="font-outline"><summary>' + T.outline + '</summary>' +
      '<div><img loading="lazy" src="' + img + '" alt="HarfBuzz specimen for ' + name + '"></div>' +
      '<a class="specimen-link" href="' + img + '" target="_blank" rel="noopener">' + T.full + '</a></details>' +
      '<div class="font-meta"><span>' + esc(T.note(f.category)) + '</span><div class="font-actions">' +
      '<a class="btn-download" href="' + esc(root + 'assets/fonts/poj/' + f.woff2_name) + '" download>WOFF2 (' + size(f.woff2_size_kb) + ')</a>' +
      '<a class="btn-download" href="' + esc(ttf) + '">TTF (' + size(f.ttf_size_kb) + ')</a>' +
      '<a class="btn-download" href="' + esc(repo) + '" target="_blank" rel="noopener">' + T.repo + '</a>' +
      '</div></div></div>';
  }

  // ── Preview fonts load when a card has been on screen for a moment, so fast scrolling past a card costs nothing ──
  var waiting = new Map();
  var seen = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (e.isIntersecting && !waiting.has(e.target)) {
        waiting.set(e.target, setTimeout(function () {
          waiting.delete(e.target);
          seen.unobserve(e.target);
          e.target.style.fontFamily = '"' + e.target.getAttribute('data-font') + '", sans-serif';
        }, 150));
      } else if (!e.isIntersecting && waiting.has(e.target)) {
        clearTimeout(waiting.get(e.target));
        waiting.delete(e.target);
      }
    });
  }, { rootMargin: '100px 0px' });

  function lazyFont(preview) {
    if (!preview.hasAttribute('data-font')) {
      preview.setAttribute('data-font', preview.style.fontFamily.split(',')[0].replace(/["']/g, '').trim());
      preview.style.fontFamily = '';
    }
    seen.observe(preview);
  }

  // ── Search and filters ──
  var cards = [];
  function categoryOf(text) {
    if (/Sans Serif|無襯線/.test(text)) return 'Sans Serif';
    if (/Monospace|等寬/.test(text)) return 'Monospace';
    if (/Handwriting|手寫/.test(text)) return 'Handwriting';
    if (/Display|展示/.test(text)) return 'Display';
    return /Serif|襯線/.test(text) ? 'Serif' : '';
  }
  function fold(s) { return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim(); }
  function index() {
    cards = Array.prototype.map.call(document.querySelectorAll('.font-card'), function (el) {
      var badges = Array.prototype.map.call(el.querySelectorAll('.font-badge'), function (b) { return b.textContent; });
      return { el: el, track: el.getAttribute('data-script'), text: fold(el.querySelector('.font-header > div').textContent),
        cat: badges.map(categoryOf).filter(Boolean)[0] || '' };
    });
  }
  function apply() {
    var words = fold(search.value).split(' '), cat = category.value, shown = 0, perTrack = {};
    cards.forEach(function (c) {
      var ok = (track === 'all' || c.track === track) && (!cat || c.cat === cat) &&
        words.every(function (w) { return c.text.indexOf(w) !== -1; });
      c.el.hidden = !ok;
      if (ok) { shown += 1; perTrack[c.track] = true; }
    });
    document.querySelectorAll('.showcase-section').forEach(function (s) { s.style.display = perTrack[s.getAttribute('data-group')] ? '' : 'none'; });
    status.textContent = shown ? T.count(shown.toLocaleString('en'), cards.length.toLocaleString('en')) : T.none;
  }
  window.filterTrack = function (name, btn) {
    document.querySelectorAll('[data-track-filter]').forEach(function (b) { b.classList.remove('primary'); });
    if (btn) btn.classList.add('primary');
    track = name;
    apply();
  };
  search.addEventListener('input', apply);
  category.addEventListener('change', apply);

  document.querySelectorAll('.font-preview').forEach(lazyFont);
  index();
  apply();

  fetch(root + 'data/batch10_results.json')
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (d) {
      var box = document.createElement('div');
      box.innerHTML = d.verified.map(cardHtml).join('');
      box.querySelectorAll('.font-preview').forEach(function (p) { p.textContent = input.value; });
      var all = Array.prototype.slice.call(grid.children).concat(Array.prototype.slice.call(box.children));
      var key = new Map(all.map(function (c) { return [c, c.querySelector('.font-title').textContent]; }));
      all.sort(function (a, b) { return key.get(a).localeCompare(key.get(b), 'en', { numeric: true }); });
      var frag = document.createDocumentFragment();
      all.forEach(function (c) { frag.appendChild(c); });
      grid.appendChild(frag);
      window.previews = document.querySelectorAll('.font-preview');   // the page's text, size and spacing controls use this list
      window.updateSize();
      window.updateSpacing();
      window.previews.forEach(lazyFont);
      index();
      apply();
      if (/^#prev-/.test(location.hash)) {
        var target = document.getElementById(location.hash.slice(1));
        if (target) target.scrollIntoView({ block: 'center' });
      }
    })
    .catch(function () { status.textContent = T.failed; });
})();
