/* Global behaviour: mobile menu, auto-submitting filters, confirm + double-submit protection. */
document.addEventListener("DOMContentLoaded", function () {
  var toggle = document.querySelector(".nav-toggle");
  var links = document.getElementById("nav-links");
  if (toggle && links) {
    toggle.addEventListener("click", function () {
      var open = links.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
  }
  document.querySelectorAll("select[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () { el.form.submit(); });
  });
  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var message = form.getAttribute("data-confirm");
      if (message && !window.confirm(message)) { event.preventDefault(); return; }
      var button = form.querySelector("button[type=submit][data-loading-text]");
      if (button) {
        // Defer so the form still submits with its values; blocks a second click.
        setTimeout(function () { button.disabled = true; button.textContent = button.getAttribute("data-loading-text"); }, 0);
      }
    });
  });
});
