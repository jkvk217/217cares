/* Always open at the top of the page.
 *
 * Browsers restore the previous scroll position on reload, and phones reopen a
 * home-screen app wherever it was left. A pantry directory is not something you
 * want to land halfway down, and the same rule is applied on every page so it
 * behaves the same on iOS, Android and desktop.
 *
 * The one exception is a link that names a listing (#salvation-army): those come
 * from the share pages, and the directory then jumps to that card.
 */
(function () {
  "use strict";

  try {
    if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  } catch (e) { /* older browser: nothing to disable */ }

  function toTop() {
    if (!location.hash) window.scrollTo(0, 0);
  }

  toTop();

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", toTop);
  }
  window.addEventListener("load", toTop);

  // Returning from the back/forward cache keeps the old position.
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) toTop();
  });
})();
