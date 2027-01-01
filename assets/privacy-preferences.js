(function () {
  "use strict";
  var key = "gyangem.contextual-promotions";
  var show = document.getElementById("gg-prefs-show");
  var hide = document.getElementById("gg-prefs-hide");
  var status = document.getElementById("gg-prefs-status");
  if (!show || !hide || !status) return;
  function render() {
    try {
      var stored = window.localStorage.getItem(key);
      var hidden = stored === "hide";
      show.disabled = hide.disabled = false;
      show.setAttribute("aria-pressed", String(!hidden));
      hide.setAttribute("aria-pressed", String(hidden));
      status.textContent = stored === "hide" ? "Optional recommendations are hidden in this browser." :
        stored === "show" ? "Optional recommendations are shown in this browser." :
        "No preference saved. Contextual recommendations are shown by default.";
    } catch (_) {
      show.disabled = hide.disabled = true;
      status.textContent = "Browser storage is unavailable. Your preference cannot be saved.";
    }
  }
  function save(value) {
    try { window.localStorage.setItem(key, value); render(); }
    catch (_) { status.textContent = "Your preference could not be saved. Check browser storage settings."; }
  }
  show.addEventListener("click", function () { save("show"); });
  hide.addEventListener("click", function () { save("hide"); });
  window.addEventListener("storage", function (event) {
    if (event.key === key || event.key === null) render();
  });
  render();
})();
