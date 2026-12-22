/* Illinois Help Network — offline shell for the site */
var VERSION = "217cares-v126";
// The pages link the EmailJS scripts as ?v=<this number>, so a cached page asks
// for a different URL after each release. BUILD keeps the shell list in step.
var BUILD = VERSION.replace("217cares-v", "");
var SHELL = [
  "./",
  "index.html",
  "food.html",
  "es/index.html",
  "assets/styles.css",
  "assets/app.js",
  "assets/scroll-top.js",
  "assets/theme.js",
  "assets/lang-sync.js",
  "assets/home-city.js",
  "assets/home-search.js",
  "assets/contact.js",
  "assets/install.js",
  "assets/emailjs-config.js?v=" + BUILD,
  "assets/report-send.js?v=" + BUILD,
  "assets/resources.js",
  "resources.html",
  "assets/logo.png",
  "assets/favicon-32.png",
  "assets/favicon-192.png",
  "assets/apple-touch-icon.png",
  "assets/icon-192.png",
  "assets/icon-512.png",
  "manifest.webmanifest",
  "data/pantries.json",
  "data/calendar.json",
  "data/resources.json"
];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(VERSION).then(function (cache) {
      return cache.addAll(SHELL);
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (key) {
        return key !== VERSION;
      }).map(function (key) {
        return caches.delete(key);
      }));
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener("fetch", function (event) {
  var request = event.request;
  if (request.method !== "GET") return;

  var url = new URL(request.url);
  if (url.origin !== self.location.origin) return; // map tiles and CDN assets go straight to the network

  // The hours file: freshest copy wins, the cached one is the offline fallback.
  if (url.pathname.indexOf("/data/pantries.json") !== -1) {
    event.respondWith(
      fetch(request).then(function (response) {
        var copy = response.clone();
        caches.open(VERSION).then(function (cache) {
          cache.put("data/pantries.json", copy);
        });
        return response;
      }).catch(function () {
        return caches.match("data/pantries.json").then(function (hit) {
          if (!hit) {
            return new Response('{"pantries":[]}', { headers: { "Content-Type": "application/json" } });
          }
          // Tell the page these rows came from the cache so it can say so.
          return hit.text().then(function (body) {
            return new Response(body, {
              headers: { "Content-Type": "application/json", "X-217-From-Cache": "1" }
            });
          });
        });
      })
    );
    return;
  }

  // Everything else: network first so a new deploy shows up straight away,
  // with the cached copy as the offline fallback.
  event.respondWith(
    fetch(request).then(function (response) {
      if (response && response.status === 200 && response.type === "basic") {
        var copy = response.clone();
        caches.open(VERSION).then(function (cache) {
          cache.put(request.mode === "navigate" ? "index.html" : request, copy);
        });
      }
      return response;
    }).catch(function () {
      return caches.match(request, { ignoreSearch: true }).then(function (hit) {
        if (hit) return hit;
        if (request.mode === "navigate") return caches.match("index.html");
        return Response.error();
      });
    })
  );
});
