/* Contact Us, in place.
 *
 * The directory opens its contact form as a dialog over the page. The About and
 * Privacy pages have no app.js, so their "Contact Us" links used to jump to the
 * directory. This script gives those pages the same dialog, with the directory's
 * wording in both languages, so the link behaves the way it does there.
 *
 * If JavaScript is off or this file fails to load, the links still point at
 * /#contact, which app.js opens from there.
 */
(function () {
  "use strict";

  var EMAIL = "217cares@gmail.com";

  var TEXT = {
    en: {
      title: "How can we help?",
      sub: "Send us a note — every message reaches 217 Cares.",
      label: "Your message",
      hint: "Know a pantry we're missing? Include the name, address and hours. Spot a wrong time? Tell us what changed.",
      prompt: "What can we help with?",
      subject: "Message from the 217 Cares site",
      emailLabel: "Your email — optional, only if you want a reply",
      send: "Send",
      sending: "Sending…",
      sent: "Sent — thank you. 217 Cares will check it.",
      failed: "Couldn't send just now. Copy the details, or email " + EMAIL + ".",
      notConfigured: "Sending isn't switched on yet. Copy the details, or email " + EMAIL + ".",
      copy: "Copy details",
      copied: "Copied",
      copiedNote: "Paste it wherever the pantry team will see it.",
      close: "Close the contact form",
      fallback: "Open it in your mail app instead"
    },
    es: {
      title: "¿Cómo podemos ayudarte?",
      sub: "Escríbenos — cada mensaje llega a 217 Cares.",
      label: "Tu mensaje",
      hint: "¿Conoces una despensa que falta? Incluye el nombre, la dirección y el horario. ¿Un horario está mal? Dinos qué cambió.",
      prompt: "¿En qué podemos ayudarte?",
      subject: "Mensaje desde el sitio de 217 Cares",
      emailLabel: "Tu correo — opcional, solo si quieres respuesta",
      send: "Enviar",
      sending: "Enviando…",
      sent: "Enviado — gracias. 217 Cares lo revisará.",
      failed: "No se pudo enviar ahora. Copia los detalles o escribe a " + EMAIL + ".",
      notConfigured: "El envío aún no está activado. Copia los detalles o escribe a " + EMAIL + ".",
      copy: "Copiar detalles",
      copied: "Copiado",
      copiedNote: "Pégalo donde el equipo de la despensa lo vea.",
      close: "Cerrar el formulario de contacto",
      fallback: "Abrirlo en tu app de correo"
    }
  };

  /* Same structure, ids and classes as the dialog in index.html, so the styles
   * in styles.css apply unchanged. */
  var MARKUP =
    '<div class="map-shell">' +
      '<header class="map-head">' +
        "<div>" +
          '<h2 id="report-title"></h2>' +
          '<p class="map-addr" id="report-sub"></p>' +
        "</div>" +
        '<button type="button" class="map-close" id="report-close">' +
          '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>' +
        "</button>" +
      "</header>" +
      '<div class="report-body">' +
        '<label class="report-label" id="report-label" for="report-text"></label>' +
        '<textarea id="report-text" class="report-text" rows="7" spellcheck="true"></textarea>' +
        '<label class="report-email-label" for="report-email"></label>' +
        '<input id="report-email" class="report-email" type="email" inputmode="email" autocomplete="email" placeholder="you@example.com" />' +
        '<input id="report-website" class="report-trap" type="text" tabindex="-1" autocomplete="off" aria-hidden="true" />' +
        '<p class="report-hint" id="report-hint"></p>' +
      "</div>" +
      '<footer class="map-foot">' +
        '<p class="map-note" id="report-note" role="status" aria-live="polite"></p>' +
        '<div class="map-actions">' +
          '<button type="button" class="btn btn-ghost" id="report-copy"></button>' +
          '<button type="button" class="btn btn-primary" id="report-send"></button>' +
        "</div>" +
        '<p class="report-fallback" id="report-fallback" hidden>' +
          '<a id="report-mailto" href="#"></a>' +
        "</p>" +
      "</footer>" +
    "</div>";

  var words = TEXT[(document.documentElement.lang || "en").indexOf("es") === 0 ? "es" : "en"];
  var els = null;
  var openedAt = 0;

  function build() {
    var dialog = document.createElement("dialog");
    dialog.className = "map-dialog report-dialog";
    dialog.id = "report-dialog";
    dialog.setAttribute("aria-labelledby", "report-title");
    dialog.innerHTML = MARKUP;
    document.body.appendChild(dialog);

    var q = function (selector) { return dialog.querySelector(selector); };
    els = {
      dialog: dialog,
      title: q("#report-title"),
      sub: q("#report-sub"),
      close: q("#report-close"),
      label: q("#report-label"),
      hint: q("#report-hint"),
      text: q("#report-text"),
      email: q("#report-email"),
      emailLabel: q(".report-email-label"),
      trap: q("#report-website"),
      note: q("#report-note"),
      copy: q("#report-copy"),
      send: q("#report-send"),
      fallback: q("#report-fallback"),
      mailto: q("#report-mailto")
    };

    els.title.textContent = words.title;
    els.sub.textContent = words.sub;
    els.label.textContent = words.label;
    els.hint.textContent = words.hint;
    els.emailLabel.textContent = words.emailLabel;
    els.copy.textContent = words.copy;
    els.send.textContent = words.send;
    els.mailto.textContent = words.fallback;
    els.close.setAttribute("aria-label", words.close);

    els.close.addEventListener("click", function () { dialog.close(); });
    els.copy.addEventListener("click", copyDetails);
    els.send.addEventListener("click", send);
    dialog.addEventListener("close", function () {
      document.body.classList.remove("has-dialog");
    });
  }

  function open() {
    if (!els) build();
    els.note.textContent = "";
    els.text.value = words.prompt + "\n\n";
    els.copy.textContent = words.copy;
    els.email.value = "";
    els.fallback.hidden = true;
    els.send.disabled = false;
    els.send.textContent = words.send;
    openedAt = Date.now();
    document.body.classList.add("has-dialog");
    if (!els.dialog.open) els.dialog.showModal();
    els.text.focus();
  }

  function copyDetails() {
    els.note.textContent = words.copiedNote;
    els.copy.textContent = words.copied;
    setTimeout(function () { els.copy.textContent = words.copy; }, 2500);
    navigator.clipboard.writeText(els.text.value).catch(function () {
      els.text.focus();
      els.text.select();
    });
  }

  function fail(notConfigured) {
    els.note.textContent = notConfigured ? words.notConfigured : words.failed;
    els.fallback.hidden = false;
    els.mailto.href = "mailto:" + EMAIL +
      "?subject=" + encodeURIComponent(words.subject) +
      "&body=" + encodeURIComponent(els.text.value);
  }

  function send() {
    var text = els.text.value.trim();
    if (text.length < 5) {
      els.text.focus();
      return;
    }
    els.send.disabled = true;
    els.send.textContent = words.sending;
    els.note.textContent = "";
    els.fallback.hidden = true;

    fetch("/api/report", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        message: text,
        email: els.email.value.trim(),
        subject: words.subject,
        elapsed: Date.now() - openedAt,
        website: els.trap.value
      })
    }).then(function (res) {
      return res.json().catch(function () { return { error: "send_failed" }; })
        .then(function (payload) { return { ok: res.ok, body: payload }; });
    }).then(function (result) {
      if (result.ok && result.body.ok) {
        els.note.textContent = words.sent;
        els.email.value = "";
        return;
      }
      fail(result.body.error === "not_configured");
    }).catch(function () {
      fail(false);
    }).then(function () {
      els.send.disabled = false;
      els.send.textContent = words.send;
    });
  }

  document.querySelectorAll('a[href*="#contact"]').forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();
      open();
    });
  });
})();
