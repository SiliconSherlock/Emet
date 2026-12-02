/* Emet: the light/dark button in the header of every page.
 *
 * With no choice made, the site follows the device's light or dark setting
 * (style.css). The button sets data-theme="light" or "dark" on <html> and
 * remembers that one word in this browser's storage, so every page opens the
 * same way. It touches nothing else: it reads no page text and makes no
 * network requests. It runs in <head> so a page never flashes the wrong
 * colours. The reader pane on the front page follows along through the
 * color-scheme property style.css sets on the page around it.
 */
(function () {
  "use strict";
  var KEY = "emet-theme";
  var root = document.documentElement;

  function saved() {
    try {
      var value = window.localStorage.getItem(KEY);
      return value === "light" || value === "dark" ? value : null;
    } catch (e) {
      return null;
    }
  }

  function current() {
    return root.getAttribute("data-theme") ||
      (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  }

  function label(button) {
    var next = current() === "dark" ? "light" : "dark";
    button.textContent = next === "dark" ? "\u263E" : "\u2600";  /* moon, sun */
    button.setAttribute("aria-label", "Switch to " + next + " mode");
    button.title = "Switch to " + next + " mode";
  }

  var choice = saved();
  if (choice) root.setAttribute("data-theme", choice);

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("theme-toggle");
    if (!button) return;
    label(button);
    button.hidden = false;
    button.addEventListener("click", function () {
      var next = current() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { window.localStorage.setItem(KEY, next); } catch (e) { /* storage off: this page only */ }
      label(button);
    });
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function () {
      label(button);
    });
  });
}());
