/* EmailJS identifiers used when the site is served without its server function.
 *
 * These three are public by design: EmailJS puts them in browser code on purpose,
 * and access is limited by the allowed origins configured in the EmailJS dashboard.
 * The private key is never here — it stays on the server, which is why the Worker
 * adds it by itself.
 *
 * Empty until the values are filled in; with no publicKey the form falls back to
 * the server function only.
 */
window.EMAILJS_SITE = {
  service: "",
  template: "",
  publicKey: ""
};
