/* DEVICE LINK shared helpers. Everything device-supplied is escaped with DL.esc before it touches innerHTML. */
(function () {
  'use strict';
  var ICONS = {
    home: 'M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M9 22V12h6v10',
    user: 'M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8',
    users: 'M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M23 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75',
    mail: 'M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M22 6l-10 7L2 6',
    lock: 'M5 11h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2z M7 11V7a5 5 0 0 1 10 0v4',
    eye: 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6',
    eyeoff: 'M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94 M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19 M1 1l22 22',
    phone: 'M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z',
    message: 'M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z',
    bell: 'M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9 M13.73 21a2 2 0 0 1-3.46 0',
    pin: 'M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z M12 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6',
    monitor: 'M2 3h20v14H2z M8 21h8 M12 17v4',
    settings: 'M4 21v-7 M4 10V3 M12 21v-9 M12 8V3 M20 21v-5 M20 12V3 M1 14h6 M9 8h6 M17 16h6',
    logout: 'M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4 M16 17l5-5-5-5 M21 12H9',
    chart: 'M18 20V10 M12 20V4 M6 20v-6',
    check: 'M20 6L9 17l-5-5',
    x: 'M18 6L6 18 M6 6l12 12',
    copy: 'M9 9h13v13H9z M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1',
    plus: 'M12 5v14 M5 12h14',
    battery: 'M1 6h18v12H1z M23 10v4',
    hdd: 'M22 12H2 M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z M6 16h.01 M10 16h.01',
    wifi: 'M5 12.55a11 11 0 0 1 14.08 0 M1.42 9a16 16 0 0 1 21.16 0 M8.53 16.11a6 6 0 0 1 6.95 0 M12 20h.01',
    clock: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 6v6l4 2',
    key: 'M21 2l-2 2 M11.39 11.61a5.5 5.5 0 1 1-7.78 7.78 5.5 5.5 0 0 1 7.78-7.78z M11.39 11.61L15.5 7.5 M15.5 7.5l3 3L22 7l-3-3',
    list: 'M8 6h13 M8 12h13 M8 18h13 M3 6h.01 M3 12h.01 M3 18h.01',
    search: 'M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z M21 21l-4.35-4.35',
    trash: 'M3 6h18 M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6 M10 11v6 M14 11v6 M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2',
    menu: 'M3 12h18 M3 6h18 M3 18h18',
    arrow: 'M5 12h14 M12 5l7 7-7 7',
    back: 'M19 12H5 M12 19l-7-7 7-7',
    alert: 'M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z M12 9v4 M12 17h.01',
    device: 'M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z M12 18h.01',
    refresh: 'M23 4v6h-6 M1 20v-6h6 M3.51 9a9 9 0 0 1 14.85-3.36L23 10 M1 14l4.64 4.36A9 9 0 0 0 20.49 15',
    shield: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z',
    shieldcheck: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9 12l2 2 4-4',
    activity: 'M22 12h-4l-3 9L9 3l-3 9H2',
    play: 'M5 3l14 9-14 9z',
    link: 'M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71 M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71',
    barchart: 'M12 20V10 M18 20V4 M6 20v-4'
  };

  function icon(name, size) {
    var s = size || 20;
    return '<svg viewBox="0 0 24 24" width="' + s + '" height="' + s + '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + (ICONS[name] || ICONS.alert) + '"/></svg>';
  }

  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function ApiError(message, status) { this.message = message; this.status = status; }
  ApiError.prototype = Object.create(Error.prototype);

  async function api(path, opts) {
    opts = opts || {};
    var o = { method: opts.method || 'GET', credentials: 'same-origin', headers: { 'X-Requested-With': 'DeviceLink' } };
    if (opts.body !== undefined) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(opts.body); }
    var res;
    try { res = await fetch(path, o); } catch (e) { throw new ApiError('Network error. Check your connection and try again.', 0); }
    var data = null;
    try { data = await res.json(); } catch (e) { /* empty body */ }
    if (res.status === 403 && data && data.detail === 'policy_acceptance_required') {
      if (location.pathname !== '/accept-terms') location.href = '/accept-terms?next=' + encodeURIComponent(location.pathname);
      throw new ApiError('Please review and accept the updated Terms and Privacy Policy.', 403);
    }
    if (!res.ok) {
      var msg = data && typeof data.detail === 'string' ? data.detail : 'Something went wrong (' + res.status + ').';
      throw new ApiError(msg, res.status);
    }
    return data;
  }

  async function withLoading(btn, fn) {
    if (btn) { btn.classList.add('loading'); btn.disabled = true; }
    try { return await fn(); } finally { if (btn) { btn.classList.remove('loading'); btn.disabled = false; } }
  }

  function toast(msg, type) {
    var host = document.getElementById('toasts');
    if (!host) { host = document.createElement('div'); host.id = 'toasts'; host.setAttribute('role', 'status'); document.body.appendChild(host); }
    var t = document.createElement('div');
    t.className = 'toast ' + (type || '');
    t.textContent = msg;
    host.appendChild(t);
    setTimeout(function () { t.remove(); }, 4200);
  }

  function modal(opts) {
    var back = document.createElement('div');
    back.className = 'modal-back';
    back.innerHTML = '<div class="modal glass" role="dialog" aria-modal="true"><h3>' + esc(opts.title) + '</h3><div class="mbody">' + (opts.html || '') + '</div><div class="actions"></div></div>';
    var actions = back.querySelector('.actions');
    function close() { back.remove(); document.removeEventListener('keydown', onKey); }
    function onKey(e) { if (e.key === 'Escape') close(); }
    (opts.actions || [{ label: 'Close', cls: 'ghost' }]).forEach(function (a) {
      var b = document.createElement('button');
      b.className = 'btn ' + (a.cls || ''); b.textContent = a.label; b.type = 'button';
      b.addEventListener('click', function () {
        if (!a.onClick) return close();
        withLoading(b, function () { return Promise.resolve(a.onClick(close, back)); }).catch(function (e) { toast(e.message || 'Failed', 'err'); });
      });
      actions.appendChild(b);
    });
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    document.addEventListener('keydown', onKey);
    document.body.appendChild(back);
    var first = back.querySelector('input,select,button'); if (first) first.focus();
    return { close: close, el: back };
  }

  function confirmBox(title, text, label, danger) {
    return new Promise(function (resolve) {
      modal({
        title: title, html: '<p class="muted">' + esc(text) + '</p>',
        actions: [
          { label: 'Cancel', cls: 'ghost', onClick: function (c) { c(); resolve(false); } },
          { label: label || 'Confirm', cls: danger ? 'danger' : 'success', onClick: function (c) { c(); resolve(true); } }
        ]
      });
    });
  }

  function ago(iso) {
    if (!iso) return 'never';
    var s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
    if (s < 45) return 'just now';
    if (s < 3600) return Math.round(s / 60) + ' min ago';
    if (s < 86400) return Math.round(s / 3600) + ' h ago';
    if (s < 604800) return Math.round(s / 86400) + ' d ago';
    return new Date(iso).toLocaleDateString();
  }
  function when(iso) {
    return iso ? new Date(iso).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '-';
  }
  function dur(sec) {
    sec = Math.round(sec || 0);
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
    if (h) return h + 'h ' + (m < 10 ? '0' : '') + m + 'm';
    if (m) return m + 'm';
    return sec + 's';
  }
  function bytes(n) {
    if (n == null) return '-';
    var g = n / 1073741824;
    return g >= 1 ? g.toFixed(g >= 100 ? 0 : 1) + ' GB' : Math.round(n / 1048576) + ' MB';
  }
  function initial(name) { return esc((name || '?').trim().charAt(0).toUpperCase()); }

  function copy(text) {
    var done = function () { toast('Copied to clipboard', 'ok'); };
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text).then(done);
    var t = document.createElement('textarea'); t.value = text; t.style.position = 'fixed'; t.style.opacity = '0';
    document.body.appendChild(t); t.select();
    try { document.execCommand('copy'); done(); } catch (e) { toast('Copy failed - select the text manually', 'err'); }
    t.remove();
  }

  /* ---------------- charts (inline SVG, no libraries) ---------------- */
  var uid = 0;
  function lineChart(el, labels, series) {
    var W = 600, H = 220, L = 34, R = 12, T = 14, B = 28, id = 'lc' + (++uid);
    var max = 1; series.forEach(function (s) { s.values.forEach(function (v) { if (v > max) max = v; }); });
    max = Math.ceil(max / 4) * 4 || 4;
    var n = labels.length, step = n > 1 ? (W - L - R) / (n - 1) : 0;
    function X(i) { return L + i * step; }
    function Y(v) { return T + (H - T - B) * (1 - v / max); }
    var out = '<svg class="chart" viewBox="0 0 ' + W + ' ' + H + '" role="img"><defs>';
    series.forEach(function (s, k) { out += '<linearGradient id="' + id + k + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + s.color + '" stop-opacity=".35"/><stop offset="1" stop-color="' + s.color + '" stop-opacity="0"/></linearGradient>'; });
    out += '</defs>';
    for (var g = 0; g <= 4; g++) {
      var gy = Y(max * g / 4);
      out += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + gy + '" y2="' + gy + '" stroke="rgba(120,190,255,.14)"/><text x="' + (L - 6) + '" y="' + (gy + 4) + '" text-anchor="end">' + Math.round(max * g / 4) + '</text>';
    }
    labels.forEach(function (l, i) { out += '<text x="' + X(i) + '" y="' + (H - 8) + '" text-anchor="middle">' + esc(l) + '</text>'; });
    series.forEach(function (s, k) {
      var pts = s.values.map(function (v, i) { return X(i) + ',' + Y(v); });
      if (!pts.length) return;
      out += '<polygon points="' + X(0) + ',' + Y(0) + ' ' + pts.join(' ') + ' ' + X(n - 1) + ',' + Y(0) + '" fill="url(#' + id + k + ')"/>';
      out += '<polyline points="' + pts.join(' ') + '" fill="none" stroke="' + s.color + '" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>';
      s.values.forEach(function (v, i) { out += '<circle cx="' + X(i) + '" cy="' + Y(v) + '" r="3" fill="' + s.color + '"/>'; });
    });
    out += '</svg><div class="legend">' + series.map(function (s) { return '<span><i style="background:' + s.color + '"></i>' + esc(s.name) + '</span>'; }).join('') + '</div>';
    el.innerHTML = out;
  }

  function barChart(el, labels, values, color) {
    var W = 600, H = 200, L = 10, B = 26, T = 10, n = labels.length;
    var max = Math.max.apply(null, values.concat([1])), bw = (W - L * 2) / n;
    var out = '<svg class="chart" viewBox="0 0 ' + W + ' ' + H + '" role="img">';
    values.forEach(function (v, i) {
      var h = (H - B - T) * v / max, x = L + i * bw + bw * .18;
      out += '<rect x="' + x + '" y="' + (H - B - h) + '" width="' + bw * .64 + '" height="' + Math.max(h, 2) + '" rx="6" fill="' + (color || '#087BFF') + '" opacity=".9"><title>' + esc(labels[i]) + ': ' + dur(v) + '</title></rect>';
      out += '<text x="' + (x + bw * .32) + '" y="' + (H - 8) + '" text-anchor="middle">' + esc(labels[i]) + '</text>';
    });
    el.innerHTML = out + '</svg>';
  }

  var PALETTE = ['#00D9FF', '#087BFF', '#D4AF37', '#00D68F', '#FF4757', '#9B8CFF'];
  function donut(el, segs, centerTop, centerBottom) {
    var total = segs.reduce(function (a, s) { return a + s.value; }, 0), r = 62, c = 2 * Math.PI * r, off = 0;
    var out = '<div class="row" style="gap:18px"><svg viewBox="0 0 160 160" width="160" height="160" role="img"><circle cx="80" cy="80" r="' + r + '" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="16"/>';
    if (total) segs.forEach(function (s, i) {
      var len = c * s.value / total;
      out += '<circle cx="80" cy="80" r="' + r + '" fill="none" stroke="' + (s.color || PALETTE[i % PALETTE.length]) + '" stroke-width="16" stroke-dasharray="' + len + ' ' + (c - len) + '" stroke-dashoffset="' + (-off) + '" transform="rotate(-90 80 80)"/>';
      off += len;
    });
    out += '<text x="80" y="78" text-anchor="middle" style="fill:#EAF2FF;font:800 20px var(--font)">' + esc(centerTop) + '</text><text x="80" y="98" text-anchor="middle">' + esc(centerBottom || '') + '</text></svg>';
    out += '<div class="grow" style="display:grid;gap:7px;min-width:140px">' + segs.map(function (s, i) {
      return '<div class="row between small" style="gap:10px"><span><i class="dot" style="color:' + (s.color || PALETTE[i % PALETTE.length]) + ';margin-right:8px"></i>' + esc(s.label) + '</span><b>' + esc(s.text || '') + '</b></div>';
    }).join('') + '</div></div>';
    el.innerHTML = out;
  }

  /* ---------------- realtime ---------------- */
  function connectWS(path, onMessage, onState) {
    var ws, closed = false, tries = 0, pingTimer;
    function open() {
      ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + path);
      ws.onopen = function () { tries = 0; if (onState) onState(true); clearInterval(pingTimer); pingTimer = setInterval(function () { if (ws.readyState === 1) ws.send('ping'); }, 25000); };
      ws.onmessage = function (e) { if (e.data === 'pong') return; try { onMessage(JSON.parse(e.data)); } catch (err) { /* ignore */ } };
      ws.onclose = function (e) {
        clearInterval(pingTimer); if (onState) onState(false);
        if (closed || e.code === 4401 || e.code === 4403) return;
        setTimeout(open, Math.min(30000, 1000 * Math.pow(2, tries++)));
      };
    }
    open();
    return { close: function () { closed = true; clearInterval(pingTimer); if (ws) ws.close(); } };
  }

  function logo(size) { return '<img src="/static/img/logo.svg" alt="" width="' + (size || 34) + '">'; }
  function safeNext(def) {
    var n = new URLSearchParams(location.search).get('next');
    return n && /^\/[A-Za-z0-9_\-\/]*$/.test(n) && n.indexOf('//') !== 0 ? n : def;
  }
  function onlineBadge(online, status) {
    if (status === 'pending') return '<span class="badge gold"><i class="dot"></i>Pending approval</span>';
    if (status === 'suspended') return '<span class="badge red"><i class="dot"></i>Suspended</span>';
    return online ? '<span class="badge green"><i class="dot"></i>Online</span>' : '<span class="badge"><i class="dot"></i>Offline</span>';
  }
  function emptyState(ic, text) { return '<div class="empty">' + icon(ic, 42) + '<div>' + esc(text) + '</div></div>'; }
  function mapLink(lat, lng) { return 'https://www.openstreetmap.org/?mlat=' + encodeURIComponent(lat) + '&mlon=' + encodeURIComponent(lng) + '#map=16/' + encodeURIComponent(lat) + '/' + encodeURIComponent(lng); }

  window.DL = {
    icon: icon, esc: esc, api: api, withLoading: withLoading, toast: toast, modal: modal, confirm: confirmBox,
    ago: ago, when: when, dur: dur, bytes: bytes, initial: initial, copy: copy, lineChart: lineChart, barChart: barChart,
    donut: donut, connectWS: connectWS, logo: logo, safeNext: safeNext, onlineBadge: onlineBadge, emptyState: emptyState,
    mapLink: mapLink, PALETTE: PALETTE
  };
})();
