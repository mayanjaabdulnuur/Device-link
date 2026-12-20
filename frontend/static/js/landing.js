(function () {
  var I = DL.icon;
  function set(id, html) { var e = document.getElementById(id); if (e) e.innerHTML = html; }
  set('burger', I('menu'));
  set('p1', I('battery', 18)); set('p2', I('hdd', 18)); set('p3', I('pin', 18));
  set('f1', I('shieldcheck', 18)); set('f2', I('check', 18));
  document.getElementById('yr').textContent = new Date().getFullYear();

  var strip = [['activity', 'Real-time status'], ['phone', 'Calls and messages'], ['pin', 'Shared location'], ['chart', 'App usage reports'], ['users', 'Parental control']];
  set('strip', strip.map(function (s) { return '<div class="it">' + I(s[0], 30) + s[1] + '</div>'; }).join(''));

  var feats = [
    ['device', 'Device information', 'Model, Android version and app version for every connected phone.'],
    ['battery', 'Battery and storage', 'Know when a phone is low on power or running out of space.'],
    ['wifi', 'Network status', 'See whether a device is on Wi-Fi or mobile data, and when it was last online.'],
    ['chart', 'App usage reports', 'Daily and weekly screen time with a clear breakdown by app.'],
    ['phone', 'Call and SMS activity', 'Permitted call-log and SMS information, only where Android allows it.'],
    ['bell', 'Notifications', 'Notification summaries the device user has chosen to share.'],
    ['pin', 'Location sharing', 'The last shared position with a link to the map.'],
    ['monitor', 'Live screen sharing', 'Start a session only when the device user approves it on the phone.']
  ];
  set('featgrid', feats.map(function (f) { return '<div class="glass"><div class="ico">' + I(f[0], 24) + '</div><h3>' + f[1] + '</h3><p>' + f[2] + '</p></div>'; }).join(''));

  function ticks(items) { return items.map(function (t) { return '<li>' + I('check', 20) + '<span>' + t + '</span></li>'; }).join(''); }
  set('sectick', ticks(['Passwords stored with salted, memory-hard hashing', 'Separate sessions for parents and the administrator', 'Pairing codes that expire, work once and can be revoked', 'Rate limiting, input validation and an audit log of security events', 'Every device has its own secret token, never the URL']));
  set('suptick', ticks(['Monitoring status is always visible on the phone', 'The device user turns each feature on, and you can turn it off', 'Live screen sharing needs approval on the phone every time', 'Remove a device at any time and its data goes with it']));

  var b = document.getElementById('burger'), m = document.getElementById('menu');
  b.addEventListener('click', function () { var o = m.classList.toggle('open'); b.setAttribute('aria-expanded', o); });
  m.addEventListener('click', function (e) { if (e.target.tagName === 'A') m.classList.remove('open'); });
})();
