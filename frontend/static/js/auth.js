(function () {
  'use strict';
  var I = DL.icon, card = document.getElementById('card');
  var path = location.pathname.replace(/\/+$/, '') || '/';
  document.getElementById('yr').textContent = new Date().getFullYear();
  document.title = 'DEVICE LINK - ' + ({ '/login': 'Parent login', '/register': 'Create account', '/forgot-password': 'Reset password', '/reset-password': 'Choose a new password', '/accept-terms': 'Review our policies' }[path] || 'Account');

  var bar = [['shieldcheck', 'Real-time status'], ['chart', 'Usage reports'], ['pin', 'Shared location'], ['bell', 'Smart alerts'], ['users', 'Parental control'], ['lock', 'Secure by design']];
  document.getElementById('featbar').innerHTML = bar.map(function (b) { return '<div class="it">' + I(b[0], 28) + b[1] + '</div>'; }).join('');

  function field(id, type, label, placeholder, icon, extra) {
    return '<label class="field"><span class="sr">' + label + '</span><span class="input">' + I(icon, 20).replace('<svg', '<svg class="lead"') +
      '<input id="' + id + '" name="' + id + '" type="' + type + '" placeholder="' + placeholder + '" ' + (extra || '') + '>' +
      (type === 'password' ? '<button type="button" class="trail" data-toggle="' + id + '" aria-label="Show or hide password">' + I('eye', 20) + '</button>' : '') + '</span></label>';
  }
  function head(icon, title, sub) {
    return '<div class="head"><span class="ico">' + I(icon, 38) + '</span><h2>' + title + '</h2><p>' + sub + '</p><div class="rule"></div></div>';
  }
  function msg() { return '<div class="form-msg" id="msg" role="alert"></div>'; }
  function setMsg(text, ok) { var m = document.getElementById('msg'); m.textContent = text || ''; m.className = 'form-msg ' + (text ? (ok ? 'ok' : 'err') : ''); }

  function consentBoxes() {
    return '<div class="accept-box">' +
      '<label class="check"><input type="checkbox" id="acc_t"><span>I have read and agree to the <a href="/terms" target="_blank" rel="noopener">Terms of Service</a>.</span></label>' +
      '<label class="check"><input type="checkbox" id="acc_p"><span>I have read and agree to the <a href="/privacy" target="_blank" rel="noopener">Privacy Policy</a>.</span></label></div>';
  }
  // Enables the button only while both boxes are ticked. Returns a function that re-applies the rule.
  function gate(btnId) {
    var a = document.getElementById('acc_t'), b = document.getElementById('acc_p'), btn = document.getElementById(btnId);
    function upd() { btn.disabled = !(a.checked && b.checked); }
    a.addEventListener('change', upd); b.addEventListener('change', upd); upd();
    return upd;
  }

  var views = {
    '/login': function () {
      card.innerHTML = head('users', 'Parent Login', 'Access your dashboard') +
        '<form id="f" novalidate>' + field('email', 'email', 'Email address', 'Email address', 'mail', 'autocomplete="email" required') +
        field('password', 'password', 'Password', 'Enter your password', 'lock', 'autocomplete="current-password" required') +
        '<div class="between"><label class="check"><input type="checkbox" id="remember" checked> Remember me</label><a href="/forgot-password">Forgot password?</a></div>' + msg() +
        '<button class="btn block" type="submit">Log in</button></form>' +
        '<p class="alt muted">Don\'t have an account? <a class="gold-link" href="/register">Create account</a></p>' +
        '<p class="alt"><a href="/">' + '&larr; Back to home</a></p>';
      bind('/api/auth/login', function () {
        return { email: val('email'), password: val('password'), remember: document.getElementById('remember').checked };
      }, function () { location.href = DL.safeNext('/dashboard'); });
    },
    '/register': function () {
      card.innerHTML = head('user', 'Create Account', 'Join DEVICE LINK today') +
        '<form id="f" novalidate>' + field('full_name', 'text', 'Full name', 'Full name', 'user', 'autocomplete="name" required maxlength="120"') +
        field('email', 'email', 'Email address', 'Email address', 'mail', 'autocomplete="email" required') +
        field('password', 'password', 'Password', 'Password (8+ characters, letters and a number)', 'lock', 'autocomplete="new-password" required') +
        field('confirm', 'password', 'Confirm password', 'Confirm password', 'lock', 'autocomplete="new-password" required') +
        '<div class="radio-row"><label><input type="radio" name="acct" value="parent" checked> Parent / Guardian</label><label><input type="radio" name="acct" value="individual"> Individual user</label></div>' +
        consentBoxes() + msg() +
        '<button class="btn gold block" id="submitbtn" type="submit" disabled>Register account</button></form>' +
        '<p class="alt muted">Already have an account? <a href="/login">Login</a></p>';
      var pv = {};
      DL.api('/api/policies/current').then(function (c) { pv = { terms: c.terms && c.terms.version, privacy: c.privacy && c.privacy.version }; }).catch(function () { });
      var upd = gate('submitbtn');
      bind('/api/auth/register', function () {
        return { full_name: val('full_name'), email: val('email'), password: val('password'), confirm_password: val('confirm'),
          account_type: document.querySelector('input[name=acct]:checked').value,
          accept_terms: document.getElementById('acc_t').checked, accept_privacy: document.getElementById('acc_p').checked,
          terms_version: pv.terms || null, privacy_version: pv.privacy || null };
      }, function () { location.href = '/dashboard'; }, false, upd);
    },
    '/accept-terms': async function () {
      card.innerHTML = head('shieldcheck', 'Review our policies', 'Please accept to continue') + '<p class="muted small center">Loading...</p>';
      var me, cur;
      try { me = await DL.api('/api/auth/me'); } catch (e) { return location.replace('/login?next=/accept-terms'); }
      if (me.policy_accepted) return location.replace(DL.safeNext('/dashboard'));
      try { cur = await DL.api('/api/policies/current'); } catch (e) { card.innerHTML = head('alert', 'Unavailable', 'Please try again shortly'); return; }
      var changes = ['terms', 'privacy'].filter(function (k) { return cur[k] && cur[k].version !== '1.0' && cur[k].change_summary; }).map(function (k) {
        return '<div><b>' + (k === 'terms' ? 'Terms of Service' : 'Privacy Policy') + ' v' + DL.esc(cur[k].version) + ':</b> ' + DL.esc(cur[k].change_summary) + '</div>'; }).join('');
      card.innerHTML = head('shieldcheck', 'Review our policies', 'Hello ' + DL.esc(me.user.full_name.split(' ')[0]) + ', please accept to continue') +
        '<p class="small muted" style="margin-bottom:12px">' + (me.acceptance ? 'We have updated our documents. ' : '') + 'Accepting them does not switch on any monitoring feature. Each feature is a separate choice made on the device.</p>' +
        (changes ? '<div class="accept-changes">' + changes + '</div>' : '') +
        '<form id="f" novalidate>' + consentBoxes() + msg() + '<button class="btn success block" id="submitbtn" type="submit" disabled>Accept and continue</button></form>' +
        '<p class="alt"><button type="button" class="btn ghost sm" id="lo">Log out instead</button></p>';
      var upd = gate('submitbtn');
      bind('/api/auth/accept-policies', function () {
        return { accept_terms: document.getElementById('acc_t').checked, accept_privacy: document.getElementById('acc_p').checked,
          terms_version: cur.terms.version, privacy_version: cur.privacy.version };
      }, function () { location.href = DL.safeNext('/dashboard'); }, false, upd);
      document.getElementById('lo').onclick = function (e) { DL.withLoading(e.currentTarget, async function () { try { await DL.api('/api/auth/logout', { method: 'POST' }); } catch (x) { } location.href = '/login'; }); };
    },
    '/forgot-password': function () {
      card.innerHTML = head('key', 'Forgot Password', 'We will email you a reset link') +
        '<form id="f" novalidate>' + field('email', 'email', 'Email address', 'Email address', 'mail', 'autocomplete="email" required') + msg() +
        '<button class="btn block" type="submit">Send reset link</button></form>' +
        '<div id="devlink"></div><p class="alt"><a href="/login">&larr; Back to login</a></p>';
      bind('/api/auth/forgot-password', function () { return { email: val('email') }; }, function (res) {
        setMsg(res.message, true);
        if (res.dev_reset_link) {
          document.getElementById('devlink').innerHTML = '<p class="small muted center" style="margin-top:12px">Local testing (no email server): <a href="' + DL.esc(res.dev_reset_link) + '">open reset link</a></p>';
        }
      }, true);
    },
    '/reset-password': function () {
      var token = new URLSearchParams(location.search).get('token') || '';
      card.innerHTML = head('lock', 'New Password', 'Choose a strong password') +
        '<form id="f" novalidate>' + field('password', 'password', 'New password', 'New password', 'lock', 'autocomplete="new-password" required') +
        field('confirm', 'password', 'Confirm password', 'Confirm new password', 'lock', 'autocomplete="new-password" required') + msg() +
        '<button class="btn success block" type="submit">Save password</button></form>';
      bind('/api/auth/reset-password', function () {
        if (val('password') !== val('confirm')) throw new Error('Passwords do not match');
        return { token: token, password: val('password') };
      }, function () { setMsg('Password updated. Redirecting to login...', true); setTimeout(function () { location.href = '/login'; }, 1400); }, true);
    }
  };

  function val(id) { return document.getElementById(id).value.trim ? (id.indexOf('password') >= 0 || id === 'confirm' ? document.getElementById(id).value : document.getElementById(id).value.trim()) : ''; }

  function bind(url, build, done, keepForm, after) {
    var form = document.getElementById('f'), btn = form.querySelector('button[type=submit]');
    form.addEventListener('submit', function (e) {
      e.preventDefault(); setMsg('');
      var body;
      try { body = build(); } catch (err) { return setMsg(err.message); }
      DL.withLoading(btn, async function () {
        try { done(await DL.api(url, { method: 'POST', body: body })); }
        catch (err) { setMsg(err.message); }
      }).then(function () { if (after) after(); });
    });
    card.addEventListener('click', function (e) {
      var t = e.target.closest('[data-toggle]'); if (!t) return;
      var inp = document.getElementById(t.getAttribute('data-toggle')), show = inp.type === 'password';
      inp.type = show ? 'text' : 'password'; t.innerHTML = I(show ? 'eyeoff' : 'eye', 20);
    });
  }

  (views[path] || views['/login'])();

  // Already signed in? Skip the login/register screens.
  if (path === '/login' || path === '/register') {
    DL.api('/api/auth/me').then(function () { location.replace(DL.safeNext('/dashboard')); }).catch(function () { });
  }
})();
