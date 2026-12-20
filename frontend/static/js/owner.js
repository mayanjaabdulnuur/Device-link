(function () {
  'use strict';
  var I = DL.icon, esc = DL.esc, api = DL.api, admin = null, view = 'dashboard';
  var app = document.getElementById('app');
  var NAV = [['dashboard', 'home', 'Dashboard'], ['parents', 'users', 'Parents'], ['devices', 'device', 'Devices'], ['approvals', 'check', 'Approvals'],
    ['codes', 'key', 'Access Codes'], ['policies', 'shieldcheck', 'Legal Policies'], ['logs', 'list', 'Activity Logs'], ['settings', 'settings', 'Settings']];

  function loginScreen() {
    app.innerHTML = '<div style="min-height:100vh;display:grid;place-items:center;padding:16px"><section class="glass auth-card">' +
      '<div class="head"><span class="ico" style="color:var(--gold)">' + I('shield', 40) + '</span><h2>Owner Console</h2><p style="color:var(--gold)">System administration</p><div class="rule"></div></div>' +
      '<form id="f" novalidate><label class="field"><span class="sr">Email</span><span class="input">' + I('mail', 20).replace('<svg', '<svg class="lead"') + '<input id="em" type="email" placeholder="Administrator email" autocomplete="username" required></span></label>' +
      '<label class="field"><span class="sr">Password</span><span class="input">' + I('lock', 20).replace('<svg', '<svg class="lead"') + '<input id="pw" type="password" placeholder="Password" autocomplete="current-password" required></span></label>' +
      '<div class="form-msg err" id="msg" role="alert"></div><button class="btn gold block" type="submit">Sign in</button></form>' +
      '<p class="alt muted small" style="text-align:center;margin-top:14px">Restricted area. All sign-in attempts are logged.</p></section></div>';
    document.getElementById('f').onsubmit = function (e) {
      e.preventDefault();
      var btn = e.target.querySelector('button');
      DL.withLoading(btn, async function () {
        try { var r = await api('/api/owner/login', { method: 'POST', body: { email: document.getElementById('em').value, password: document.getElementById('pw').value } }); admin = r.admin; start(); }
        catch (x) { document.getElementById('msg').textContent = x.message; }
      });
    };
  }

  function shell() {
    app.innerHTML = '<div class="shell"><aside class="side" id="side"><div class="brand"><span style="color:var(--gold)">' + I('shield', 32) + '</span><div>OWNER CONSOLE<small>System administration</small></div></div>' +
      NAV.map(function (n) { return '<button class="nav-item" data-view="' + n[0] + '">' + I(n[1]) + n[2] + (n[0] === 'approvals' ? '<span class="count hidden" id="apcount"></span>' : '') + '</button>'; }).join('') +
      '<div class="spacer"></div><button class="nav-item" id="logout">' + I('logout') + 'Logout</button></aside><div class="scrim" id="scrim"></div>' +
      '<main class="main"><div class="topbar"><button class="icon-btn menu-btn" id="menu" aria-label="Menu">' + I('menu') + '</button><h1 id="title"></h1>' +
      '<div class="glass userchip"><span class="avatar">' + DL.initial(admin.display_name) + '</span><span class="name">' + esc(admin.display_name) + '<br><span class="muted small">Super Admin</span></span></div></div><div id="content"></div></main></div>';
    var side = document.getElementById('side'), scrim = document.getElementById('scrim');
    function toggle(o) { side.classList.toggle('open', o); scrim.classList.toggle('open', o); }
    document.getElementById('menu').onclick = function () { toggle(true); };
    scrim.onclick = function () { toggle(false); };
    side.addEventListener('click', function (e) { var b = e.target.closest('[data-view]'); if (b) { location.hash = b.dataset.view; toggle(false); } });
    document.getElementById('logout').onclick = function (e) { DL.withLoading(e.currentTarget, async function () { try { await api('/api/owner/logout', { method: 'POST' }); } catch (x) { } location.href = '/owner-console'; }); };
  }

  function content() { return document.getElementById('content'); }
  function stat(cls, ic, n, label) { return '<div class="glass stat ' + cls + '"><div class="ico">' + I(ic) + '</div><div><b>' + n + '</b><span>' + label + '</span></div></div>'; }
  function logRow(r) {
    return '<div class="list-item"><div class="ico" style="' + (r.category === 'security' ? 'background:rgba(212,175,55,.2);color:var(--gold)' : '') + '">' + I(r.category === 'security' ? 'shield' : 'activity') + '</div><div class="grow"><div><b>' + esc(r.action) + '</b> <span class="muted">by ' + esc(r.actor) + '</span></div><div class="muted small">' + esc(r.target || '') + (r.ip ? ' &middot; ' + esc(r.ip) : '') + '</div></div><span class="muted small">' + DL.ago(r.at) + '</span></div>';
  }
  function search(id, ph) { return '<div class="row" style="margin-bottom:14px"><span class="input" style="max-width:340px;flex:1">' + I('search', 20).replace('<svg', '<svg class="lead"') + '<input id="' + id + '" placeholder="' + ph + '" aria-label="' + ph + '"></span></div>'; }
  function debounce(fn) { var t; return function () { clearTimeout(t); t = setTimeout(fn, 300); }; }

  function deviceRow(d, withActions) {
    var act = '';
    if (withActions) {
      if (d.status === 'pending') act = '<button class="btn success sm" data-act="approve" data-id="' + d.device_id + '">Approve</button> <button class="btn danger sm" data-act="reject" data-id="' + d.device_id + '">Reject</button>';
      else if (d.status === 'active') act = '<button class="btn gold sm" data-act="suspend" data-id="' + d.device_id + '">Suspend</button> <button class="btn danger sm" data-act="remove" data-id="' + d.device_id + '">Remove</button>';
      else act = '<button class="btn success sm" data-act="reactivate" data-id="' + d.device_id + '">Reactivate</button> <button class="btn danger sm" data-act="remove" data-id="' + d.device_id + '">Remove</button>';
    }
    return '<tr><td><b>' + esc(d.device_id) + '</b></td><td>' + esc(d.name) + '<div class="muted small">' + esc([d.manufacturer, d.model].filter(Boolean).join(' ')) + '</div></td><td>' + esc(d.owner_email || '-') + '</td><td>' + DL.onlineBadge(d.online, d.status) + '</td><td>' + DL.ago(d.last_seen_at) + '</td><td style="white-space:nowrap">' + act + '</td></tr>';
  }
  async function deviceAction(btn, reload) {
    var act = btn.dataset.act, id = btn.dataset.id;
    var labels = { approve: 'Approve device?', reject: 'Reject device?', suspend: 'Suspend device?', remove: 'Remove device?', reactivate: 'Reactivate device?' };
    var dang = act === 'reject' || act === 'remove' || act === 'suspend';
    var text = { approve: 'The device will start sharing data with its parent.', reject: 'The registration is deleted.', suspend: 'The phone is disconnected and blocked until reactivated.', remove: 'The device and all its data are deleted permanently.', reactivate: 'The phone can connect again.' }[act];
    if (!(await DL.confirm(labels[act], text, act.charAt(0).toUpperCase() + act.slice(1), dang))) return;
    await DL.withLoading(btn, async function () {
      try { await api('/api/owner/devices/' + id + (act === 'remove' ? '' : '/' + act), { method: act === 'remove' ? 'DELETE' : 'POST' }); DL.toast('Done', 'ok'); reload(); } catch (e) { DL.toast(e.message, 'err'); }
    });
  }

  var views = {
    dashboard: async function () {
      var s = await api('/api/owner/stats');
      setPending(s.pending);
      content().innerHTML = '<div class="grid g-stats">' + stat('', 'device', s.devices_total, 'Total devices') + stat('green', 'activity', s.online, 'Online') + stat('red', 'x', s.offline, 'Offline') + stat('gold', 'users', s.parents, 'Parents') + stat('', 'check', s.pending, 'Pending approval') + '</div>' +
        '<div class="grid g-2" style="margin-top:16px"><div class="glass card"><h3>Device activity (7 days)</h3><div id="ch"></div></div><div class="glass card"><div class="row between"><h3>Recent activity</h3><a href="#logs" class="small">All logs</a></div>' +
        (s.recent.length ? s.recent.map(logRow).join('') : DL.emptyState('activity', 'Nothing yet.')) + '</div></div>';
      DL.lineChart(document.getElementById('ch'), s.chart.labels, [{ name: 'Connections', color: '#00D68F', values: s.chart.connections }, { name: 'New devices', color: '#087BFF', values: s.chart.registrations }]);
    },
    parents: async function () {
      content().innerHTML = search('q', 'Search name or email') + '<div class="glass card"><div class="table-wrap" id="tbl"></div></div>';
      async function load() {
        var r = await api('/api/owner/parents?q=' + encodeURIComponent(document.getElementById('q').value));
        document.getElementById('tbl').innerHTML = r.items.length ? '<table class="table"><thead><tr><th>Name</th><th>Email</th><th>Type</th><th>Devices</th><th>Status</th><th>Last login</th><th></th></tr></thead><tbody>' + r.items.map(function (u) {
          return '<tr><td><b>' + esc(u.full_name) + '</b></td><td>' + esc(u.email) + '</td><td>' + esc(u.account_type) + '</td><td>' + u.devices + '</td><td><span class="badge ' + (u.is_active ? 'green' : 'red') + '">' + (u.is_active ? 'Active' : 'Suspended') + '</span></td><td>' + DL.ago(u.last_login_at) + '</td><td style="white-space:nowrap">' +
            '<button class="btn ' + (u.is_active ? 'gold' : 'success') + ' sm" data-toggle="' + u.id + '" data-on="' + (u.is_active ? 0 : 1) + '">' + (u.is_active ? 'Suspend' : 'Activate') + '</button> <button class="btn danger sm" data-del="' + u.id + '" data-email="' + esc(u.email) + '">Delete</button></td></tr>';
        }).join('') + '</tbody></table>' : DL.emptyState('users', 'No parent accounts found.');
      }
      document.getElementById('q').oninput = debounce(load);
      document.getElementById('tbl').onclick = async function (e) {
        var t = e.target.closest('[data-toggle]'), d = e.target.closest('[data-del]');
        if (t) DL.withLoading(t, async function () { try { await api('/api/owner/parents/' + t.dataset.toggle, { method: 'PATCH', body: { is_active: t.dataset.on === '1' } }); DL.toast('Account updated', 'ok'); load(); } catch (x) { DL.toast(x.message, 'err'); } });
        if (d && await DL.confirm('Delete account?', d.dataset.email + ' and all devices only they own will be permanently deleted.', 'Delete account', true))
          DL.withLoading(d, async function () { try { await api('/api/owner/parents/' + d.dataset.del, { method: 'DELETE' }); DL.toast('Account deleted', 'ok'); load(); } catch (x) { DL.toast(x.message, 'err'); } });
      };
      load();
    },
    devices: async function () {
      content().innerHTML = '<div class="row" style="margin-bottom:14px">' + search('q', 'Search ID, name or owner').replace('margin-bottom:14px', 'margin:0;flex:1') + '<select class="plain" id="st" style="max-width:170px"><option value="">All statuses</option><option value="active">Active</option><option value="pending">Pending</option><option value="suspended">Suspended</option></select></div><div class="glass card"><div class="table-wrap" id="tbl"></div></div>';
      async function load() {
        var r = await api('/api/owner/devices?status=' + document.getElementById('st').value + '&q=' + encodeURIComponent(document.getElementById('q').value));
        document.getElementById('tbl').innerHTML = r.items.length ? '<table class="table"><thead><tr><th>ID</th><th>Device</th><th>Owner</th><th>Status</th><th>Last seen</th><th></th></tr></thead><tbody>' + r.items.map(function (d) { return deviceRow(d, true); }).join('') + '</tbody></table>' : DL.emptyState('device', 'No devices found.');
      }
      document.getElementById('q').oninput = debounce(load); document.getElementById('st').onchange = load;
      document.getElementById('tbl').onclick = function (e) { var b = e.target.closest('[data-act]'); if (b) deviceAction(b, load); };
      load();
    },
    approvals: async function () {
      content().innerHTML = '<div class="glass card"><h3>Devices waiting for approval</h3><div class="table-wrap" id="tbl"></div></div>';
      async function load() {
        var r = await api('/api/owner/devices?status=pending'); setPending(r.items.length);
        document.getElementById('tbl').innerHTML = r.items.length ? '<table class="table"><thead><tr><th>ID</th><th>Device</th><th>Owner</th><th>Status</th><th>Registered</th><th></th></tr></thead><tbody>' + r.items.map(function (d) { return deviceRow(d, true).replace(DL.ago(d.last_seen_at), DL.ago(d.registered_at)); }).join('') + '</tbody></table>' : DL.emptyState('check', 'No devices are waiting for approval.');
      }
      document.getElementById('tbl').onclick = function (e) { var b = e.target.closest('[data-act]'); if (b) deviceAction(b, load); };
      load();
    },
    codes: async function () {
      var parents = (await api('/api/owner/parents')).items.filter(function (p) { return p.is_active; });
      content().innerHTML = '<div class="glass card"><h3>Generate access code for a parent</h3><div class="row"><select class="plain" id="pu" style="max-width:300px">' + parents.map(function (p) { return '<option value="' + p.id + '">' + esc(p.full_name) + ' (' + esc(p.email) + ')</option>'; }).join('') + '</select>' +
        '<select class="plain" id="ph" style="max-width:150px"><option value="1">1 hour</option><option value="24" selected>24 hours</option><option value="168">7 days</option><option value="720">30 days</option></select>' +
        '<button class="btn" id="mk"' + (parents.length ? '' : ' disabled') + '>' + I('key', 18) + ' Generate</button></div></div>' +
        '<div class="glass card" style="margin-top:16px"><h3>All access codes</h3><div class="table-wrap" id="tbl"></div></div>';
      async function load() {
        var r = await api('/api/owner/credentials');
        document.getElementById('tbl').innerHTML = r.items.length ? '<table class="table"><thead><tr><th>Code</th><th>Parent</th><th>Label</th><th>Created by</th><th>Status</th><th>Expires</th><th></th></tr></thead><tbody>' + r.items.map(function (c) {
          var cls = { active: 'green', used: 'blue', expired: '', revoked: 'red' }[c.status];
          return '<tr><td><code>' + esc(c.hint) + '</code></td><td>' + esc(c.owner_email) + '</td><td>' + esc(c.label || '-') + '</td><td>' + esc(c.created_by) + '</td><td><span class="badge ' + cls + '">' + c.status + '</span></td><td>' + DL.when(c.expires_at) + '</td><td>' + (c.status === 'active' ? '<button class="btn danger sm" data-rev="' + c.id + '">Revoke</button>' : '') + '</td></tr>';
        }).join('') + '</tbody></table>' : DL.emptyState('key', 'No access codes yet.');
      }
      document.getElementById('mk').onclick = function (e) {
        DL.withLoading(e.currentTarget, async function () {
          try {
            var r = await api('/api/owner/credentials', { method: 'POST', body: { user_id: +document.getElementById('pu').value, expires_hours: +document.getElementById('ph').value } });
            DL.modal({ title: 'Access code', html: '<div class="codebox">' + esc(r.code) + '</div><p class="muted small">Shown once. Give it to the parent to enter in the app.</p>', actions: [{ label: 'Copy', cls: 'gold', onClick: function () { DL.copy(r.code); } }, { label: 'Done', cls: 'success', onClick: function (c) { c(); } }] });
            load();
          } catch (x) { DL.toast(x.message, 'err'); }
        });
      };
      document.getElementById('tbl').onclick = function (e) {
        var b = e.target.closest('[data-rev]'); if (!b) return;
        DL.withLoading(b, async function () { try { await api('/api/owner/credentials/' + b.dataset.rev, { method: 'DELETE' }); DL.toast('Code revoked', 'ok'); load(); } catch (x) { DL.toast(x.message, 'err'); } });
      };
      load();
    },
    policies: async function () {
      var r = await api('/api/owner/policies'), st = r.stats;
      var label = { terms: 'Terms of Service', privacy: 'Privacy Policy' };
      content().innerHTML = (r.contact_configured ? '' : '<div class="glass card" style="border-left:4px solid var(--gold);margin-bottom:16px"><b>CONTACT_EMAIL is not set.</b><div class="muted small">The published documents currently show "[contact email not configured yet]". Set the CONTACT_EMAIL environment variable on Render (and OPERATOR_NAME if you want your name shown).</div></div>') +
        '<div class="grid g-stats">' + stat('green', 'check', st.users_current, 'Accepted current versions') + stat('gold', 'alert', st.users_pending, 'Must accept again') + stat('', 'users', st.users_total, 'Accounts') + '</div>' +
        '<div class="glass card" style="margin-top:16px"><h3>Published versions</h3><div class="table-wrap"><table class="table"><thead><tr><th>Document</th><th>Version</th><th>Published</th><th>Type</th><th>Status</th><th>What changed</th><th></th></tr></thead><tbody>' +
        r.items.map(function (p) {
          return '<tr><td><a href="/' + p.doc_type + '?version=' + encodeURIComponent(p.version) + '" target="_blank" rel="noopener">' + label[p.doc_type] + '</a></td><td><b>' + esc(p.version) + '</b></td><td>' + DL.when(p.published_at) + '</td><td>' + (p.material ? '<span class="badge gold">Material</span>' : '<span class="badge">Minor</span>') + '</td><td>' + (p.is_current ? '<span class="badge green">Current</span>' : '<span class="badge">Older</span>') + '</td><td class="small">' + esc(p.change_summary || '-') + '</td><td><button class="btn ghost sm" data-tpl="' + p.id + '">Use as template</button></td></tr>';
        }).join('') + '</tbody></table></div></div>' +
        '<div class="glass card" style="margin-top:16px;max-width:900px"><h3>Publish a new version</h3><p class="muted small" style="margin-bottom:12px">Published versions are never edited. A <b>material</b> change makes every user review and accept the new version before they can use the dashboard again. Formatting: <code>## Heading</code>, <code>- bullet</code>, blank line between paragraphs, <code>**bold**</code>, and the placeholders <code>{{CONTACT_EMAIL}}</code> and <code>{{OPERATOR_NAME}}</code>.</p>' +
        '<div class="row"><select class="plain" id="pdt" style="max-width:200px"><option value="terms">Terms of Service</option><option value="privacy">Privacy Policy</option></select><input class="plain" id="pver" placeholder="Version, e.g. 1.1" style="max-width:170px" maxlength="20"></div>' +
        '<label class="field" style="margin-top:12px"><span class="lbl">Title</span><input class="plain" id="ptitle" maxlength="150" value="Terms of Service"></label>' +
        '<label class="field"><span class="lbl">Summary of what changed (shown to users)</span><input class="plain" id="psum" maxlength="500"></label>' +
        '<label class="field"><span class="lbl">Full text</span><textarea class="plain" id="pbody" rows="14" style="width:100%;padding:12px;font-family:ui-monospace,monospace;font-size:.85rem"></textarea></label>' +
        '<label class="check" style="margin-bottom:12px"><input type="checkbox" id="pmat" checked> Material change - require all users to accept again</label><div class="form-msg" id="pm"></div>' +
        '<button class="btn success" id="ppub">' + I('check', 18) + ' Publish version</button></div>';
      document.getElementById('pdt').onchange = function () { document.getElementById('ptitle').value = label[this.value]; };
      content().onclick = async function (e) {
        var t = e.target.closest('[data-tpl]'); if (!t) return;
        var d = await api('/api/owner/policies/' + t.dataset.tpl);
        document.getElementById('pdt').value = d.doc_type; document.getElementById('ptitle').value = d.title; document.getElementById('pbody').value = d.body;
        document.getElementById('pbody').scrollIntoView({ behavior: 'smooth' }); DL.toast('Text loaded - edit it and choose a new version number', 'ok');
      };
      document.getElementById('ppub').onclick = function (e) {
        var btn = e.currentTarget, body = { doc_type: document.getElementById('pdt').value, version: document.getElementById('pver').value.trim(), title: document.getElementById('ptitle').value,
          change_summary: document.getElementById('psum').value || null, body: document.getElementById('pbody').value, material: document.getElementById('pmat').checked };
        DL.confirm('Publish this version?', body.material ? 'All users must review and accept it before continuing.' : 'Users will not be asked to accept again.', 'Publish', false).then(function (ok) {
          if (!ok) return;
          DL.withLoading(btn, async function () {
            try { await api('/api/owner/policies', { method: 'POST', body: body }); DL.toast('Published', 'ok'); render(); }
            catch (x) { var m = document.getElementById('pm'); m.textContent = x.message; m.className = 'form-msg err'; }
          });
        });
      };
    },
    logs: async function () {
      content().innerHTML = '<div class="tabs" id="lt"><button data-c="" class="active">All</button><button data-c="security">Security</button><button data-c="activity">Activity</button></div><div class="glass card" id="lg"></div>';
      async function load(c) { var r = await api('/api/owner/logs?limit=100&category=' + c); document.getElementById('lg').innerHTML = r.items.length ? r.items.map(logRow).join('') : DL.emptyState('list', 'No log entries.'); }
      document.getElementById('lt').onclick = function (e) {
        var b = e.target.closest('button'); if (!b) return;
        this.querySelectorAll('button').forEach(function (x) { x.classList.toggle('active', x === b); }); load(b.dataset.c);
      };
      load('');
    },
    settings: async function () {
      var s = (await api('/api/owner/settings')).settings;
      function sw(k, label, hint) { return '<div class="list-item"><div class="grow"><b>' + label + '</b><div class="muted small">' + hint + '</div></div><label class="switch"><input type="checkbox" id="s_' + k + '"' + (s[k] === 'true' ? ' checked' : '') + ' aria-label="' + label + '"><i></i></label></div>'; }
      function num(k, label, hint) { return '<label class="field"><span class="lbl">' + label + ' <span class="muted">- ' + hint + '</span></span><input class="plain" type="number" id="s_' + k + '" value="' + esc(s[k]) + '"></label>'; }
      content().innerHTML = '<div class="glass card" style="max-width:640px"><h3>Platform settings</h3>' + sw('allow_registration', 'Open registration', 'Allow new parents to create accounts') +
        sw('require_device_approval', 'Require device approval', 'New phones wait for an administrator to approve them') + '<div style="height:12px"></div>' +
        num('max_devices_per_parent', 'Devices per parent', 'maximum') + num('low_battery_threshold', 'Low battery alert', 'percent') + num('data_retention_days', 'Data retention', 'days before old records are deleted') +
        '<div class="form-msg" id="m"></div><button class="btn success" id="save">' + I('check', 18) + ' Save settings</button></div>';
      document.getElementById('save').onclick = function (e) {
        DL.withLoading(e.currentTarget, async function () {
          var body = { allow_registration: document.getElementById('s_allow_registration').checked, require_device_approval: document.getElementById('s_require_device_approval').checked };
          ['max_devices_per_parent', 'low_battery_threshold', 'data_retention_days'].forEach(function (k) { body[k] = document.getElementById('s_' + k).value; });
          try { await api('/api/owner/settings', { method: 'PUT', body: { settings: body } }); DL.toast('Settings saved', 'ok'); } catch (x) { var m = document.getElementById('m'); m.textContent = x.message; m.className = 'form-msg err'; }
        });
      };
    }
  };

  function setPending(n) { var el = document.getElementById('apcount'); if (el) { el.textContent = n; el.classList.toggle('hidden', !n); } }

  async function render() {
    view = (location.hash || '#dashboard').slice(1); if (!views[view]) view = 'dashboard';
    document.getElementById('title').textContent = NAV.filter(function (n) { return n[0] === view; })[0][2];
    document.querySelectorAll('.nav-item[data-view]').forEach(function (b) { b.classList.toggle('active', b.dataset.view === view); });
    try { await views[view](); } catch (e) {
      if (e.status === 401) return location.reload();
      content().innerHTML = '<div class="glass card">' + DL.emptyState('alert', e.message) + '</div>';
    }
  }

  function start() { shell(); render(); window.addEventListener('hashchange', render); api('/api/owner/stats').then(function (s) { setPending(s.pending); }).catch(function () { }); }

  api('/api/owner/me').then(function (r) { admin = r.admin; start(); }).catch(function () { loginScreen(); });
})();
