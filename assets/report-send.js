/* One way to send a report, wherever the site is running.
 *
 * On the Sites host the message goes to /api/report, a small server function that
 * adds a private key and talks to EmailJS. On a plain static host (GitHub Pages)
 * there is no server, so the same message goes straight to EmailJS from the
 * browser with the public key. Either way the caller gets {ok} or {notConfigured}.
 */
(function () {
  "use strict";

  var ENDPOINT = "https://api.emailjs.com/api/v1.0/email/send";
  var TO = "217cares@gmail.com";

  /** The server function, when this host has one. Resolves false if it does not. */
  function viaServer(data) {
    return fetch("/api/report", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(data)
    }).then(function (res) {
      if (res.status === 404 || res.status === 405) return false;
      return res.json().catch(function () { return { error: "send_failed" }; })
        .then(function (body) {
          if (res.ok && body.ok) return { ok: true };
          return { ok: false, notConfigured: body.error === "not_configured" };
        });
    }).catch(function () { return false; });
  }

  /** EmailJS from the browser, for hosts without a server. */
  function viaEmailJs(data) {
    var config = window.EMAILJS_SITE;
    if (!config || !config.publicKey) return Promise.resolve({ ok: false, notConfigured: true });

    var payload = {
      service_id: config.service,
      template_id: config.template,
      user_id: config.publicKey,
      template_params: {
        to_email: TO,
        subject: data.subject,
        message: data.message,
        reply_to: data.email || "",
        from_name: "Illinois Help Network site"
      }
    };

    return fetch(ENDPOINT, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload)
    }).then(function (res) {
      return { ok: res.ok, notConfigured: false };
    }).catch(function () {
      return { ok: false, notConfigured: false };
    });
  }

  window.reportSend = function (data) {
    return viaServer(data).then(function (result) {
      if (result && result.ok) return result;
      // No server on this host, or it refused: send it the browser way instead.
      return viaEmailJs(data);
    });
  };
})();
