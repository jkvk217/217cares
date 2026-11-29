/* "Install app" that actually installs.
 *
 * On the directory the Install app button opens the browser's own install
 * prompt, and explains the menu when the browser has no prompt to give. The
 * About page only described that button in prose. This script makes the words
 * behave the same way on the page you are reading: the real prompt when the
 * browser offers one, otherwise the directory's own guidance next to the
 * sentence, for the same seven seconds.
 *
 * The service worker is registered here too: a browser only offers the install
 * prompt once the site has one, and a reader who lands on /about first has
 * never registered it.
 */
(function () {
  "use strict";

  var TEXT = {
    en: {
      ios: "Tap Share, then “Add to Home Screen”.",
      hint: "Open the browser menu and pick “Install app” or “Add to Home screen”.",
      installed: "It is already on your home screen."
    },
    es: {
      ios: "Toca Compartir y luego “Agregar a inicio”.",
      hint: "Abre el menú del navegador y elige “Instalar app” o “Agregar a inicio”.",
      installed: "Ya está en tu pantalla de inicio."
    }
  };

  var words = TEXT[(document.documentElement.lang || "en").indexOf("es") === 0 ? "es" : "en"];
  var deferred = null;
  var timer = null;

  function isIOS() {
    return /iPad|iPhone|iPod/.test(navigator.userAgent) ||
      (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  }

  function standalone() {
    return (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      navigator.standalone === true;
  }

  window.addEventListener("beforeinstallprompt", function (event) {
    event.preventDefault();
    deferred = event;
  });

  if ("serviceWorker" in navigator && location.protocol !== "file:") {
    navigator.serviceWorker.register("/service-worker.js").catch(function () { /* page still works */ });
  }

  document.querySelectorAll("[data-install]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();

      if (deferred) {
        deferred.prompt();
        deferred.userChoice.then(function () { deferred = null; }, function () { /* dismissed */ });
        return;
      }

      var host = link.closest("li, p") || link.parentNode;
      var note = host.querySelector(".install-note");
      if (!note) {
        note = document.createElement("span");
        note.className = "install-note";
        host.appendChild(note);
      }
      note.textContent = standalone() ? words.installed : (isIOS() ? words.ios : words.hint);
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (note.parentNode) note.parentNode.removeChild(note);
      }, 7000);
    });
  });
})();
