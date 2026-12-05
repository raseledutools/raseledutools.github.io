// Telephone web page: shows the notifications the server phone pushes, also when the page / browser window is closed.
self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (e) { e.waitUntil(self.clients.claim()); });

function pages() {
  return self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (list) {
    return list.filter(function (c) { return c.url.indexOf(self.registration.scope) === 0; });
  });
}

var RING = [900, 300, 900, 300, 900, 300, 900];     // long phone-like vibration for a call

self.addEventListener('push', function (e) {
  var d = {};
  try { d = e.data.json(); } catch (x) {}
  e.waitUntil(pages().then(function (list) {
    // the call was answered / declined / cancelled: replace the ringing pop-up by a quiet one and remove it
    if (d.close) {
      return self.registration.showNotification(d.title || 'Call ended', { body: d.body || '', tag: d.tag || 'call', silent: true })
        .then(function () { return new Promise(function (ok) { setTimeout(ok, 1500); }); })
        .then(function () { return self.registration.getNotifications({ tag: d.tag || 'call' }); })
        .then(function (ns) { ns.forEach(function (n) { n.close(); }); });
    }
    // a page that is open (even hidden in another tab) rings by itself: wake it up so it fetches the call at once
    list.forEach(function (c) { try { c.postMessage({ t: d.call ? 'call' : 'msg' }); } catch (x) {} });
    // the page on screen already shows the message / rings by itself
    if (list.some(function (c) { return c.visibilityState === 'visible'; })) return;
    var o = {
      body: d.body || 'New message', tag: d.tag || 'telephone', renotify: true, silent: false,
      icon: d.image || '/developer.jpg', requireInteraction: !!d.call,
      vibrate: d.call ? RING : [200, 100, 200], data: { call: !!d.call, id: d.id || '' }
    };
    if (d.call) { o.tag = 'call'; o.actions = [{ action: 'answer', title: '📞 Answer' }]; }
    if (d.image) o.image = d.image;           // the big photo inside the pop-up
    return self.registration.showNotification(d.title || 'Telephone', o);
  }));
});

self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  e.waitUntil(pages().then(function (list) {
    if (list.length) { list[0].postMessage({ t: 'call' }); return list[0].focus(); }
    return self.clients.openWindow(self.registration.scope);
  }));
});
