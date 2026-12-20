(function () {
  'use strict';
  var esc = DL.esc, type = location.pathname.replace(/\/+$/, '') === '/privacy' ? 'privacy' : 'terms';
  var doc = document.getElementById('doc'), toc = document.getElementById('toc');
  document.getElementById('yr').textContent = new Date().getFullYear();
  document.getElementById('nav-' + type).classList.remove('ghost');

  function inline(t) { return esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>'); }
  function render(text) {
    var out = '', list = false, heads = [];
    text.split('\n').forEach(function (raw) {
      var line = raw.replace(/\s+$/, '');
      if (/^- /.test(line)) { if (!list) { out += '<ul>'; list = true; } out += '<li>' + inline(line.slice(2)) + '</li>'; return; }
      if (list) { out += '</ul>'; list = false; }
      if (/^## /.test(line)) { var t = line.slice(3), id = 's' + (heads.length + 1); heads.push([id, t]); out += '<h2 id="' + id + '">' + inline(t) + '</h2>'; }
      else if (line.trim()) out += '<p>' + inline(line) + '</p>';
    });
    if (list) out += '</ul>';
    return { html: out, heads: heads };
  }

  fetch('/api/policies/' + type + (location.search.indexOf('version=') >= 0 ? location.search : ''), { credentials: 'same-origin' })
    .then(function (r) { if (!r.ok) throw new Error('not found'); return r.json(); })
    .then(function (d) {
      var r = render(d.body);
      document.title = 'DEVICE LINK - ' + d.title;
      var other = type === 'terms' ? ['privacy', 'Privacy Policy'] : ['terms', 'Terms of Service'];
      doc.innerHTML = '<h1>' + esc(d.title) + '</h1><div class="legal-meta"><span class="badge blue">Version ' + esc(d.version) + '</span><span>Published ' + new Date(d.published_at).toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' }) + '</span>' +
        (d.is_current ? '<span class="badge green">Current</span>' : '<span class="badge gold">Older version</span>') + '</div>' +
        (d.change_summary && d.version !== '1.0' ? '<div class="accept-changes"><b>What changed:</b> ' + esc(d.change_summary) + '</div>' : '') + r.html +
        '<div class="switch-doc"><a class="btn ghost sm" href="/' + other[0] + '">Read the ' + other[1] + '</a><button class="btn ghost sm" id="prt" type="button">Print or save as PDF</button><a class="btn sm" href="/register">Create account</a></div>';
      toc.innerHTML = r.heads.map(function (h) { return '<a href="#' + h[0] + '">' + esc(h[1]) + '</a>'; }).join('');
      document.getElementById('prt').onclick = function () { window.print(); };
      if (location.hash) { var el = document.getElementById(location.hash.slice(1)); if (el) el.scrollIntoView(); }
    })
    .catch(function () { doc.innerHTML = '<div class="empty">' + DL.icon('alert', 42) + '<div>This document could not be loaded. Please refresh the page.</div></div>'; });
})();
