(function () {
  'use strict';
  var I = DL.icon, esc = DL.esc, api = DL.api, user = null, view = 'overview', ws = null, timer = null;
  var app = document.getElementById('app');
  var NAV = [['overview', 'home', 'Dashboard'], ['devices', 'device', 'My Devices'], ['add', 'plus', 'Add Device'],
    ['reports', 'chart', 'Reports'], ['alerts', 'bell', 'Alerts'], ['settings', 'settings', 'Settings']];
  var TITLES = { overview: 'Overview', devices: 'My devices', add: 'Add a device', reports: 'Usage reports', alerts: 'Alerts', settings: 'Account settings' };

  function shell() {
    app.innerHTML = '<aside class="side" id="side"><div class="brand">' + DL.logo(34) + '<div>DEVICE LINK<small>LEARN &bull; MONITOR &bull; PROTECT</small></div></div>' +
      NAV.map(function (n) { return '<button class="nav-item" data-view="' + n[0] + '">' + I(n[1]) + n[2] + (n[0] === 'alerts' ? '<span class="count hidden" id="alertcount"></span>' : '') + '</button>'; }).join('') +
      '<div class="spacer"></div><button class="nav-item" id="logout">' + I('logout') + 'Logout</button></aside><div class="scrim" id="scrim"></div>' +
      '<main class="main"><div class="topbar"><button class="icon-btn menu-btn" id="menu" aria-label="Menu">' + I('menu') + '</button><h1 id="title"></h1>' +
      '<span class="badge" id="live" title="Live updates"><i class="dot"></i>Live</span>' +
      '<div class="glass userchip"><span class="avatar">' + DL.initial(user.full_name) + '</span><span class="name">' + esc(user.full_name) + '</span></div></div><div id="content"></div></main>';
    var side = document.getElementById('side'), scrim = document.getElementById('scrim');
    function toggle(o) { side.classList.toggle('open', o); scrim.classList.toggle('open', o); }
    document.getElementById('menu').onclick = function () { toggle(true); };
    scrim.onclick = function () { toggle(false); };
    side.addEventListener('click', function (e) {
      var b = e.target.closest('[data-view]'); if (b) { location.hash = b.dataset.view; toggle(false); }
    });
    document.getElementById('logout').onclick = function (e) {
      DL.withLoading(e.currentTarget, async function () { try { await api('/api/auth/logout', { method: 'POST' }); } catch (x) { } location.href = '/login'; });
    };
  }

  function stat(cls, ic, n, label) { return '<div class="glass stat ' + cls + '"><div class="ico">' + I(ic) + '</div><div><b>' + n + '</b><span>' + label + '</span></div></div>'; }
  function content() { return document.getElementById('content'); }

  function deviceCard(d) {
    var pct = d.storage_total ? Math.round((d.storage_total - d.storage_free) * 100 / d.storage_total) : null;
    return '<a class="glass device-card" href="/device/' + esc(d.device_id) + '"><div class="row between"><b>' + esc(d.label) + '</b>' + DL.onlineBadge(d.online, d.status) + '</div>' +
      '<div class="muted small">' + esc([d.manufacturer, d.model].filter(Boolean).join(' ') || 'Android device') + (d.android_version ? ' &middot; Android ' + esc(d.android_version) : '') + '</div>' +
      '<div class="row small"><span>' + I('battery', 16) + ' ' + (d.battery_level != null ? d.battery_level + '%' : '-') + '</span><span>' + I('hdd', 16) + ' ' + (pct != null ? pct + '% used' : '-') + '</span><span>' + I('wifi', 16) + ' ' + esc(d.network_type || '-') + '</span></div>' +
      '<div class="muted small">' + esc(d.device_id) + ' &middot; last seen ' + DL.ago(d.last_seen_at) + '</div></a>';
  }

  function alertRow(a) {
    var cls = { danger: 'red', warning: 'gold', info: 'blue' }[a.severity] || 'blue';
    return '<div class="list-item"><div class="ico">' + I(a.severity === 'info' ? 'bell' : 'alert') + '</div><div class="grow"><div>' + esc(a.message) + '</div><div class="muted small">' + DL.ago(a.created_at) + (a.device_id ? ' &middot; ' + esc(a.device_id) : '') + '</div></div>' +
      (a.read ? '' : '<span class="badge ' + cls + '">New</span>') + '</div>';
  }

  var views = {
    overview: async function () {
      var d = await api('/api/parent/overview'), c = d.counts;
      setAlertCount(c.alerts);
      var apps = d.usage_today, total = apps.reduce(function (a, x) { return a + x.seconds; }, 0);
      content().innerHTML = '<p class="muted" style="margin:-10px 0 18px">Welcome, ' + esc(user.full_name.split(' ')[0]) + '. Here is how your devices are doing.</p>' +
        '<div class="grid g-stats">' + stat('', 'device', c.devices, 'Devices') + stat('green', 'check', c.online, 'Online') + stat('red', 'x', c.offline, 'Offline') + stat('gold', 'bell', c.alerts, 'Alerts') + '</div>' +
        '<div class="grid g-2" style="margin-top:16px"><div class="glass card"><h3>App usage today</h3><div id="don"></div></div>' +
        '<div class="glass card"><div class="row between"><h3>Recent alerts</h3><a href="#alerts" class="small">View all</a></div>' +
        (d.recent_alerts.length ? d.recent_alerts.map(alertRow).join('') : DL.emptyState('bell', 'No alerts yet. You are all caught up.')) + '</div></div>' +
        '<div class="row between" style="margin:22px 0 12px"><h3>Connected devices</h3><a class="btn sm" href="#add">' + I('plus', 16) + ' Add device</a></div>' +
        (d.devices.length ? '<div class="grid g-3">' + d.devices.map(deviceCard).join('') + '</div>' :
          '<div class="glass card">' + DL.emptyState('device', 'No devices yet. Create a pairing code to connect your first phone.') + '<div class="center"><a class="btn" href="#add">Add your first device</a></div></div>');
      if (total) DL.donut(document.getElementById('don'), apps.map(function (a) { return { label: a.app, value: a.seconds, text: DL.dur(a.seconds) }; }), DL.dur(total), 'Total today');
      else document.getElementById('don').innerHTML = DL.emptyState('chart', 'No usage data yet. It appears once a device shares app usage.');
    },
    devices: async function () {
      var d = await api('/api/parent/devices');
      content().innerHTML = d.devices.length ? '<div class="grid g-3">' + d.devices.map(deviceCard).join('') + '</div>' :
        '<div class="glass card">' + DL.emptyState('device', 'You have no connected devices.') + '<div class="center"><a class="btn" href="#add">Add a device</a></div></div>';
    },
    add: async function () {
      var d = await api('/api/parent/pairing-codes');
      content().innerHTML = '<div class="grid g-2"><div class="glass card"><h3>1. Create a pairing code</h3><p class="muted small" style="margin-bottom:14px">Enter this one-time code in the DEVICE LINK Android app. It works once and expires automatically.</p>' +
        '<label class="field"><span class="lbl">Who is this phone for? (optional)</span><input class="plain" id="plabel" maxlength="80" placeholder="e.g. Amina\'s phone"></label>' +
        '<label class="field"><span class="lbl">Code valid for</span><select class="plain" id="phours"><option value="1">1 hour</option><option value="24" selected>24 hours</option><option value="72">3 days</option><option value="168">7 days</option></select></label>' +
        '<label class="check" style="align-items:flex-start;margin-bottom:14px;line-height:1.4"><input type="checkbox" id="pauth" style="margin-top:3px"><span>I own this device or I am the parent or legal guardian of the person who uses it, and that person knows about and agrees to DEVICE LINK being installed. I understand that I must not monitor anyone without authority. (<a href="/terms" target="_blank" rel="noopener">Terms</a>)</span></label>' +
        '<button class="btn block" id="mk" disabled>' + I('key', 18) + ' Generate pairing code</button></div>' +
        '<div class="glass card"><h3>2. Install and pair</h3><ol class="muted" style="padding-left:20px;display:grid;gap:8px"><li>Install the DEVICE LINK app on the Android phone.</li><li>Read the introduction and choose which permissions to grant.</li><li>Enter the pairing code when asked.</li><li>The phone appears here and gets its own page, like <b>/device/DL000001</b>.</li></ol><p class="small muted" style="margin-top:12px">A platform administrator may need to approve new devices first.</p></div></div>' +
        '<div class="glass card" style="margin-top:16px"><h3>Your pairing codes</h3><div class="table-wrap" id="codes"></div></div>';
      function codes(items) {
        document.getElementById('codes').innerHTML = items.length ? '<table class="table"><thead><tr><th>Code</th><th>For</th><th>Status</th><th>Expires</th><th></th></tr></thead><tbody>' + items.map(function (c) {
          var cls = { active: 'green', used: 'blue', expired: '', revoked: 'red' }[c.status];
          return '<tr><td><code>' + esc(c.hint) + '</code></td><td>' + esc(c.label || '-') + '</td><td><span class="badge ' + cls + '">' + c.status + '</span></td><td>' + DL.when(c.expires_at) + '</td><td>' +
            (c.status === 'active' ? '<button class="btn danger sm" data-revoke="' + c.id + '">Revoke</button>' : '') + '</td></tr>';
        }).join('') + '</tbody></table>' : DL.emptyState('key', 'No pairing codes yet.');
      }
      codes(d.items);
      document.getElementById('pauth').onchange = function () { document.getElementById('mk').disabled = !this.checked; };
      document.getElementById('mk').onclick = function (e) {
        DL.withLoading(e.currentTarget, async function () {
          var r = await api('/api/parent/pairing-codes', { method: 'POST', body: { label: document.getElementById('plabel').value.trim() || null, expires_hours: +document.getElementById('phours').value, confirm_authorised: document.getElementById('pauth').checked } });
          DL.modal({ title: 'Your pairing code', html: '<div class="codebox">' + esc(r.code) + '</div><p class="muted small">Shown only once. Enter it in the app within ' + document.getElementById('phours').selectedOptions[0].text + '.</p>',
            actions: [{ label: 'Copy code', cls: 'gold', onClick: function () { DL.copy(r.code); } }, { label: 'Done', cls: 'success', onClick: function (c) { c(); } }] });
          codes((await api('/api/parent/pairing-codes')).items);
          document.getElementById('mk').disabled = !document.getElementById('pauth').checked;
        });
      };
      document.getElementById('codes').onclick = function (e) {
        var b = e.target.closest('[data-revoke]'); if (!b) return;
        DL.withLoading(b, async function () { await api('/api/parent/pairing-codes/' + b.dataset.revoke, { method: 'DELETE' }); DL.toast('Pairing code revoked', 'ok'); codes((await api('/api/parent/pairing-codes')).items); });
      };
    },
    reports: async function () {
      var devs = (await api('/api/parent/devices')).devices;
      content().innerHTML = '<div class="row" style="margin-bottom:16px"><select class="plain" id="rdev" style="max-width:240px"><option value="">All devices</option>' + devs.map(function (d) { return '<option value="' + esc(d.device_id) + '">' + esc(d.label) + '</option>'; }).join('') + '</select>' +
        '<select class="plain" id="rdays" style="max-width:160px"><option value="7">Last 7 days</option><option value="14">Last 14 days</option><option value="30">Last 30 days</option></select></div><div id="rep"></div>';
      async function load() {
        var r = await api('/api/parent/reports/usage?days=' + document.getElementById('rdays').value + '&device=' + encodeURIComponent(document.getElementById('rdev').value));
        var rep = document.getElementById('rep');
        rep.innerHTML = '<div class="grid g-stats">' + stat('', 'clock', DL.dur(r.total_seconds), 'Total screen time') + stat('green', 'phone', r.calls.incoming + r.calls.outgoing, 'Calls made / received') + stat('red', 'phone', r.calls.missed, 'Missed calls') + stat('gold', 'message', r.sms.received + r.sms.sent, 'SMS messages') + '</div>' +
          '<div class="grid g-2" style="margin-top:16px"><div class="glass card"><h3>Daily screen time</h3><div id="bars"></div></div><div class="glass card"><h3>Top apps</h3><div id="topapps"></div></div></div>';
        DL.barChart(document.getElementById('bars'), r.days.map(function (x) { return x.date.slice(5); }), r.days.map(function (x) { return x.seconds; }));
        document.getElementById('topapps').innerHTML = r.apps.length ? r.apps.map(function (a) {
          return '<div style="margin-bottom:12px"><div class="row between small"><span>' + esc(a.app) + '</span><b>' + DL.dur(a.seconds) + ' &middot; ' + a.percent + '%</b></div><div class="bar"><i style="width:' + a.percent + '%"></i></div></div>';
        }).join('') : DL.emptyState('chart', 'No app usage has been shared for this period.');
      }
      document.getElementById('rdev').onchange = load; document.getElementById('rdays').onchange = load; load();
    },
    alerts: async function () {
      var d = await api('/api/parent/alerts');
      content().innerHTML = '<div class="glass card"><div class="row between" style="margin-bottom:8px"><h3>All alerts</h3><button class="btn success sm" id="readall">' + I('check', 16) + ' Mark all as read</button></div>' +
        (d.items.length ? d.items.map(alertRow).join('') : DL.emptyState('bell', 'No alerts yet.')) + '</div>';
      document.getElementById('readall').onclick = function (e) {
        DL.withLoading(e.currentTarget, async function () { await api('/api/parent/alerts/read-all', { method: 'POST' }); DL.toast('All alerts marked as read', 'ok'); render(); });
      };
    },
    settings: async function () {
      var meRes = await api('/api/auth/me'), me = meRes.user, acc = meRes.acceptance;
      content().innerHTML = '<div class="grid g-2"><div class="glass card"><h3>Profile</h3>' +
        '<label class="field"><span class="lbl">Full name</span><input class="plain" id="sname" value="' + esc(me.full_name) + '" maxlength="120"></label>' +
        '<label class="field"><span class="lbl">Email</span><input class="plain" value="' + esc(me.email) + '" disabled></label><div class="form-msg" id="m1"></div><button class="btn" id="saveprof">Save changes</button></div>' +
        '<div class="glass card"><h3>Change password</h3><label class="field"><span class="lbl">Current password</span><input class="plain" type="password" id="cp" autocomplete="current-password"></label>' +
        '<label class="field"><span class="lbl">New password</span><input class="plain" type="password" id="np" autocomplete="new-password"></label><div class="form-msg" id="m2"></div><button class="btn gold" id="savepw">Update password</button></div></div>' +
        '<div class="glass card" style="margin-top:16px"><h3>Privacy</h3><p class="muted small">Your devices and their data are visible only to you. Remove a device from its page to delete everything stored about it. Account type: <b>' + esc(me.account_type) + '</b>.</p></div>' +
        '<div class="glass card" style="margin-top:16px"><h3>Terms and Privacy Policy</h3>' + (acc ? '<p class="muted small">You accepted Terms of Service v' + esc(acc.terms_version) + ' and Privacy Policy v' + esc(acc.privacy_version) + ' on ' + DL.when(acc.accepted_at) + '.</p>' : '') +
        '<div class="row" style="margin-top:10px"><a class="btn ghost sm" href="/terms" target="_blank" rel="noopener">Terms of Service</a><a class="btn ghost sm" href="/privacy" target="_blank" rel="noopener">Privacy Policy</a></div></div>' +
        '<div class="glass card" style="margin-top:16px;border-color:rgba(255,71,87,.4)"><h3 class="red">Delete account</h3><p class="muted small" style="margin-bottom:12px">Permanently deletes your account, your pairing codes and every device that only you own, together with the data stored for those devices.</p><button class="btn danger" id="delacct">' + I('trash', 18) + ' Delete my account</button></div>';
      document.getElementById('delacct').onclick = function () {
        DL.modal({ title: 'Delete your account?', html: '<p class="muted small" style="margin-bottom:12px">This cannot be undone. Enter your password to confirm.</p><input class="plain" type="password" id="delpw" autocomplete="current-password" placeholder="Password">',
          actions: [{ label: 'Cancel', cls: 'ghost' }, { label: 'Delete everything', cls: 'danger', onClick: async function () {
            await api('/api/auth/delete-account', { method: 'POST', body: { password: document.getElementById('delpw').value } }); location.href = '/'; } }] });
      };
      function note(id, t, ok) { var m = document.getElementById(id); m.textContent = t; m.className = 'form-msg ' + (ok ? 'ok' : 'err'); }
      document.getElementById('saveprof').onclick = function (e) {
        DL.withLoading(e.currentTarget, async function () {
          try { var r = await api('/api/auth/me', { method: 'PATCH', body: { full_name: document.getElementById('sname').value } }); user = r.user; note('m1', 'Saved.', true); } catch (x) { note('m1', x.message); }
        });
      };
      document.getElementById('savepw').onclick = function (e) {
        DL.withLoading(e.currentTarget, async function () {
          try { await api('/api/auth/change-password', { method: 'POST', body: { current_password: document.getElementById('cp').value, new_password: document.getElementById('np').value } });
            note('m2', 'Password updated. Other sessions were signed out.', true); document.getElementById('cp').value = document.getElementById('np').value = ''; } catch (x) { note('m2', x.message); }
        });
      };
    }
  };

  function setAlertCount(n) { var el = document.getElementById('alertcount'); if (!el) return; el.textContent = n; el.classList.toggle('hidden', !n); }

  async function render() {
    view = (location.hash || '#overview').slice(1); if (!views[view]) view = 'overview';
    document.getElementById('title').textContent = TITLES[view];
    document.querySelectorAll('.nav-item[data-view]').forEach(function (b) { b.classList.toggle('active', b.dataset.view === view); });
    try { await views[view](); } catch (e) {
      if (e.status === 401) return (location.href = '/login?next=/dashboard');
      content().innerHTML = '<div class="glass card">' + DL.emptyState('alert', e.message) + '</div>';
    }
  }

  function live(state) { var l = document.getElementById('live'); if (l) l.className = 'badge ' + (state ? 'green' : ''); }

  async function start() {
    try { user = (await api('/api/auth/me')).user; } catch (e) { return (location.href = '/login?next=/dashboard'); }
    shell(); render();
    window.addEventListener('hashchange', render);
    ws = DL.connectWS('/ws/parent', function (m) {
      if (m.type === 'ready') return;
      if (['overview', 'devices', 'alerts'].indexOf(view) >= 0) { clearTimeout(timer); timer = setTimeout(render, 600); }
      if (m.type === 'alert' || m.type === 'device_registered') DL.toast(m.type === 'alert' ? 'You have a new alert' : 'A device was updated', '');
    }, live);
    api('/api/parent/alerts?unread=true').then(function (r) { setAlertCount(r.items.length); }).catch(function () { });
  }
  start();
})();
