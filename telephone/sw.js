// Telephone web page: shows the notifications the server phone pushes, also when the page / browser window is closed.
self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (e) { e.waitUntil(self.clients.claim()); });

function pages() {
  return self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (list) {
    return list.filter(function (c) { return c.url.indexOf(self.registration.scope) === 0; });
  });
}

self.addEventListener('push', function (e) {
  var d = {};
  try { d = e.data.json(); } catch (x) {}
  e.waitUntil(pages().then(function (list) {
    // the page on screen already shows the message / rings by itself
    if (list.some(function (c) { return c.visibilityState === 'visible'; })) return;
    var o = {
      body: d.body || 'New message', tag: d.tag || 'telephone', renotify: true,
      icon: d.image || '/developer.jpg', requireInteraction: !!d.call, vibrate: d.call ? [500, 300, 500, 300, 500] : [200, 100, 200]
    };
    if (d.image) o.image = d.image;           // the big photo inside the pop-up
    return self.registration.showNotification(d.title || 'Telephone', o);
  }));
});

self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  e.waitUntil(pages().then(function (list) {
    return list.length ? list[0].focus() : self.clients.openWindow(self.registration.scope);
  }));
});
