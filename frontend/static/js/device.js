(function () {
  'use strict';
  var I = DL.icon, esc = DL.esc, api = DL.api;
  var code = location.pathname.split('/').filter(Boolean).pop().toUpperCase();
  var base = '/api/parent/devices/' + encodeURIComponent(code);
  var app = document.getElementById('app'), dev = null, tab = 'overview', refresh = null;
  var TABS = [['overview', 'Overview'], ['calls', 'Calls'], ['messages', 'Messages'], ['apps', 'Apps'], ['notifications', 'Notifications'], ['location', 'Location'], ['screen', 'Screen'], ['settings', 'Settings']];
  var FEATURE_OF = { calls: 'calls', messages: 'sms', apps: 'app_usage', notifications: 'notifications', location: 'location', screen: 'screen_share' };

  function stat(cls, ic, n, label) { return '<div class="glass stat ' + cls + '"><div class="ico">' + I(ic) + '</div><div><b>' + n + '</b><span>' + label + '</span></div></div>'; }
  function body() { return document.getElementById('tabbody'); }

  function header() {
    app.innerHTML = '<div class="topbar" style="margin-top:6px"><a class="icon-btn" href="/dashboard" aria-label="Back to dashboard">' + I('back') + '</a><h1 id="dname"></h1><span id="dbadge"></span></div>' +
      '<div class="tabs" id="tabs">' + TABS.map(function (t) { return '<button data-tab="' + t[0] + '">' + t[1] + '</button>'; }).join('') + '</div><div id="tabbody"></div>';
    document.getElementById('tabs').onclick = function (e) { var b = e.target.closest('[data-tab]'); if (b) { tab = b.dataset.tab; show(); } };
  }
  function paint() {
    document.getElementById('dname').innerHTML = esc(dev.label) + ' <span class="muted small" style="font-weight:500">' + esc(dev.device_id) + '</span>';
    document.getElementById('dbadge').innerHTML = DL.onlineBadge(dev.online, dev.status);
  }
  function offNotice(feature) {
    var p = dev.permissions[feature];
    if (p && !p.active) return '<div class="glass card" style="border-left:4px solid var(--gold);margin-bottom:16px"><b>' + esc(p.label) + ' is not being shared.</b><div class="muted small">' +
      (!p.parent ? 'You switched this off. Turn it on in Settings.' : 'The device user has not enabled it in the DEVICE LINK app.') + '</div></div>';
    return '';
  }

  var tabs = {
    overview: async function () {
      var d = dev, pct = d.storage_total ? Math.round((d.storage_total - d.storage_free) * 100 / d.storage_total) : null;
      var c = d.calls_24h || {}, s = d.sms_24h || {};
      body().innerHTML = '<div class="grid g-2"><div class="glass card"><div class="row" style="gap:18px"><div class="phone-mini" style="width:84px;aspect-ratio:9/18;border-radius:18px;border:2px solid var(--cyan);background:linear-gradient(160deg,#0B1F42,#087BFF55);display:grid;place-items:center">' + DL.logo(38) + '</div>' +
        '<div><h3 style="margin:0 0 4px">' + esc([d.manufacturer, d.model].filter(Boolean).join(' ') || d.name) + '</h3><div class="muted small">' + (d.android_version ? 'Android ' + esc(d.android_version) : 'Android') + (d.app_version ? ' &middot; app ' + esc(d.app_version) : '') + '</div>' +
        '<div class="muted small">Last seen ' + DL.ago(d.last_seen_at) + '</div></div></div>' +
        '<div class="grid g-stats" style="margin-top:16px;grid-template-columns:repeat(3,1fr)">' + stat('green', 'battery', d.battery_level != null ? d.battery_level + '%' : '-', d.charging ? 'Charging' : 'Battery') +
        stat('', 'hdd', d.storage_total ? DL.bytes(d.storage_free) : '-', pct != null ? 'Free of ' + DL.bytes(d.storage_total) : 'Storage') + stat('gold', 'wifi', esc(d.network_type || '-'), esc(d.network_name || 'Network')) + '</div></div>' +
        '<div class="glass card"><h3>Last 24 hours</h3><div class="list-item"><div class="ico">' + I('phone') + '</div><div class="grow">Calls</div><span class="muted small">' + (c.incoming || 0) + ' in &middot; ' + (c.outgoing || 0) + ' out &middot; ' + (c.missed || 0) + ' missed</span></div>' +
        '<div class="list-item"><div class="ico">' + I('message') + '</div><div class="grow">SMS</div><span class="muted small">' + (s.received || 0) + ' received &middot; ' + (s.sent || 0) + ' sent</span></div>' +
        '<div class="list-item"><div class="ico">' + I('pin') + '</div><div class="grow">Last location</div><span class="muted small">' + (d.location ? DL.ago(d.location.recorded_at) : 'not shared') + '</span></div></div></div>' +
        '<div class="glass card" style="margin-top:16px"><h3>This device\'s private page</h3><div class="row"><code style="flex:1;word-break:break-all">' + esc(d.url) + '</code><button class="btn ghost sm" id="cpy">' + I('copy', 16) + ' Copy</button></div>' +
        '<p class="muted small" style="margin-top:8px">Only you can open this link while logged in. The link alone is not a password.</p></div>';
      document.getElementById('cpy').onclick = function () { DL.copy(d.url); };
    },
    calls: async function () {
      var r = await api(base + '/calls?limit=100');
      body().innerHTML = offNotice('calls') + '<div class="glass card">' + (r.items.length ? '<div class="table-wrap"><table class="table"><thead><tr><th>Contact</th><th>Type</th><th>Duration</th><th>When</th></tr></thead><tbody>' + r.items.map(function (x) {
        var cls = { incoming: 'green', outgoing: 'blue', missed: 'red' }[x.direction];
        return '<tr><td><b>' + esc(x.name || x.number) + '</b>' + (x.name ? '<div class="muted small">' + esc(x.number) + '</div>' : '') + '</td><td><span class="badge ' + cls + '">' + x.direction + '</span></td><td>' + DL.dur(x.duration) + '</td><td>' + DL.when(x.at) + '</td></tr>';
      }).join('') + '</tbody></table></div>' : DL.emptyState('phone', 'No call records shared yet.')) + '</div>';
    },
    messages: async function () {
      var r = await api(base + '/sms?limit=100');
      body().innerHTML = offNotice('sms') + '<div class="glass card">' + (r.items.length ? r.items.map(function (x) {
        return '<div class="list-item"><div class="ico">' + I('message') + '</div><div class="grow"><div class="row between"><b>' + esc(x.name || x.address) + '</b><span class="muted small">' + DL.when(x.at) + '</span></div>' +
          '<div class="muted">' + esc(x.body || '(content not shared)') + '</div></div><span class="badge ' + (x.direction === 'sent' ? 'blue' : 'green') + '">' + x.direction + '</span></div>';
      }).join('') : DL.emptyState('message', 'No SMS information shared yet.')) + '</div>';
    },
    apps: async function () {
      var r = await api(base + '/apps?days=7'), total = r.items.reduce(function (a, x) { return a + x.seconds; }, 0);
      body().innerHTML = offNotice('app_usage') + '<div class="grid g-2"><div class="glass card"><h3>Last 7 days</h3><div id="don"></div></div><div class="glass card"><h3>Apps</h3>' +
        (r.items.length ? r.items.slice(0, 12).map(function (x) {
          var p = total ? Math.round(x.seconds * 100 / total) : 0;
          return '<div style="margin-bottom:12px"><div class="row between small"><span>' + esc(x.app) + '</span><b>' + DL.dur(x.seconds) + '</b></div><div class="bar"><i style="width:' + p + '%"></i></div></div>';
        }).join('') : DL.emptyState('chart', 'No app usage shared yet.')) + '</div></div>';
      if (total) DL.donut(document.getElementById('don'), r.items.slice(0, 5).map(function (x) { return { label: x.app, value: x.seconds, text: DL.dur(x.seconds) }; }), DL.dur(total), 'Total');
      else document.getElementById('don').innerHTML = DL.emptyState('chart', 'Nothing to chart yet.');
    },
    notifications: async function () {
      var r = await api(base + '/notifications?limit=100');
      body().innerHTML = offNotice('notifications') + '<div class="glass card">' + (r.items.length ? r.items.map(function (x) {
        return '<div class="list-item"><div class="ico">' + I('bell') + '</div><div class="grow"><div class="row between"><b>' + esc(x.app) + '</b><span class="muted small">' + DL.when(x.at) + '</span></div><div>' + esc(x.title || '') + '</div><div class="muted small">' + esc(x.text || '') + '</div></div></div>';
      }).join('') : DL.emptyState('bell', 'No notifications shared yet.')) + '</div>';
    },
    location: async function () {
      var r = await api(base + '/locations?limit=30'), last = r.items[0];
      body().innerHTML = offNotice('location') + '<div class="glass card">' + (last ? '<div class="row between"><div><h3 style="margin-bottom:4px">Last shared position</h3><div class="muted small">' + DL.ago(last.at) + (last.accuracy_m ? ' &middot; accurate to ~' + Math.round(last.accuracy_m) + ' m' : '') + '</div><div style="margin-top:6px"><code>' + last.latitude.toFixed(5) + ', ' + last.longitude.toFixed(5) + '</code></div></div>' +
        '<a class="btn" target="_blank" rel="noopener noreferrer" href="' + esc(DL.mapLink(last.latitude, last.longitude)) + '">' + I('pin', 18) + ' Open in map</a></div>' +
        '<h3 style="margin:20px 0 6px">History</h3>' + r.items.map(function (x) { return '<div class="list-item"><div class="ico">' + I('pin') + '</div><div class="grow"><code>' + x.latitude.toFixed(4) + ', ' + x.longitude.toFixed(4) + '</code></div><span class="muted small">' + DL.when(x.at) + '</span></div>'; }).join('')
        : DL.emptyState('pin', 'No location shared yet.')) + '</div>';
    },
    screen: async function () {
      var p = dev.permissions.screen_share, sess = dev.screen_session;
      body().innerHTML = offNotice('screen_share') + '<div class="glass card"><h3>Live screen view</h3><p class="muted small" style="margin-bottom:14px">The device user is asked to approve every session on the phone. A visible indicator stays on screen while sharing, and either side can stop at any time.</p>' +
        '<div class="row"><button class="btn success" id="sreq">' + I('monitor', 18) + ' Request screen sharing</button><button class="btn danger hidden" id="sstop">Stop session</button><span id="sstat" class="badge"></span></div>' +
        '<div class="center" style="margin-top:16px"><img id="frame" alt="Live screen" class="hidden" style="max-height:70vh;border-radius:16px;border:1px solid var(--line)"></div></div>';
      var stat_ = document.getElementById('sstat'), req = document.getElementById('sreq'), stop = document.getElementById('sstop');
      window.setScreenStatus = function (s) {
        var map = { requested: ['Waiting for approval on the phone...', 'gold'], active: ['Sharing', 'green'], declined: ['Declined on the device', 'red'], ended: ['Session ended', ''], expired: ['Request expired', ''] };
        var m = map[s] || ['', ''];
        stat_.textContent = m[0]; stat_.className = 'badge ' + m[1];
        stop.classList.toggle('hidden', !(s === 'requested' || s === 'active'));
        if (s !== 'active') document.getElementById('frame') && document.getElementById('frame').classList.add('hidden');
      };
      window.setScreenStatus(sess ? sess.status : '');
      req.onclick = function () {
        DL.withLoading(req, async function () {
          try { await api(base + '/screen/request', { method: 'POST' }); window.setScreenStatus('requested'); } catch (e) { DL.toast(e.message, 'err'); }
        });
      };
      stop.onclick = function () { DL.withLoading(stop, async function () { await api(base + '/screen/stop', { method: 'POST' }); window.setScreenStatus('ended'); }); };
    },
    settings: async function () {
      var perms = dev.permissions;
      body().innerHTML = '<div class="grid g-2"><div class="glass card"><h3>Monitoring controls</h3><p class="muted small" style="margin-bottom:10px">Data is shared only when the device user has turned a feature on in the app <b>and</b> you leave it on here.</p>' +
        Object.keys(perms).map(function (k) {
          var p = perms[k];
          return '<div class="list-item"><div class="grow"><b>' + esc(p.label) + '</b><div class="small ' + (p.device ? 'green' : 'muted') + '">' + (p.device ? 'Enabled on the phone' : 'Not enabled on the phone') + '</div></div>' +
            '<label class="switch"><input type="checkbox" data-feature="' + k + '"' + (p.parent ? ' checked' : '') + ' aria-label="' + esc(p.label) + '"><i></i></label></div>';
        }).join('') + '</div><div><div class="glass card"><h3>Device name</h3><label class="field"><input class="plain" id="lbl" maxlength="80" value="' + esc(dev.label) + '"></label><button class="btn" id="savelbl">Save name</button></div>' +
        '<div class="glass card" style="margin-top:16px;border-color:rgba(255,71,87,.4)"><h3 class="red">Remove device</h3><p class="muted small" style="margin-bottom:12px">Disconnects the phone and deletes the data stored about it. This cannot be undone.</p><button class="btn danger" id="rm">' + I('trash', 18) + ' Remove this device</button></div></div></div>';
      body().querySelectorAll('[data-feature]').forEach(function (cb) {
        cb.onchange = async function () {
          try { var r = await api(base + '/monitoring', { method: 'PUT', body: { feature: cb.dataset.feature, enabled: cb.checked } }); dev.permissions = r.permissions; DL.toast((cb.checked ? 'Enabled: ' : 'Disabled: ') + perms[cb.dataset.feature].label, 'ok'); }
          catch (e) { cb.checked = !cb.checked; DL.toast(e.message, 'err'); }
        };
      });
      document.getElementById('savelbl').onclick = function (e) {
        DL.withLoading(e.currentTarget, async function () { try { var r = await api(base, { method: 'PATCH', body: { label: document.getElementById('lbl').value } }); dev.label = r.label; paint(); DL.toast('Name saved', 'ok'); } catch (x) { DL.toast(x.message, 'err'); } });
      };
      document.getElementById('rm').onclick = async function () {
        if (!(await DL.confirm('Remove this device?', 'The phone will be disconnected and its stored data deleted.', 'Remove device', true))) return;
        try { await api(base, { method: 'DELETE' }); location.href = '/dashboard#devices'; } catch (e) { DL.toast(e.message, 'err'); }
      };
    }
  };

  async function load() { dev = await api(base); paint(); }
  async function show() {
    document.querySelectorAll('#tabs button').forEach(function (b) { b.classList.toggle('active', b.dataset.tab === tab); });
    try { await tabs[tab](); } catch (e) { body().innerHTML = '<div class="glass card">' + DL.emptyState('alert', e.message) + '</div>'; }
  }

  async function start() {
    header();
    try { await load(); } catch (e) {
      if (e.status === 401) return (location.href = '/login?next=/device/' + code);
      app.innerHTML = '<div class="glass card center" style="margin:40px auto;max-width:420px">' + DL.emptyState('alert', e.message) + '<a class="btn" href="/dashboard">Back to dashboard</a></div>'; return;
    }
    show();
    DL.connectWS('/ws/parent', function (m) {
      if (m.type === 'screen_frame' && m.device === code) {
        var f = document.getElementById('frame');
        if (f && /^[A-Za-z0-9+\/=]+$/.test(m.data)) { f.src = 'data:image/jpeg;base64,' + m.data; f.classList.remove('hidden'); }
        return;
      }
      if (m.type === 'screen_status' && m.device === code && window.setScreenStatus && tab === 'screen') { window.setScreenStatus(m.status); return; }
      if (m.device === code || m.type === 'alert') {
        clearTimeout(refresh);
        refresh = setTimeout(async function () { try { await load(); if (tab !== 'screen' && tab !== 'settings') show(); } catch (e) { } }, 700);
      }
    });
  }
  start();
})();
