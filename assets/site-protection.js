/* Deterrent for ordinary copying only, not DRM. Do not suppress game actions,
   keyboard shortcuts, explicit utility Copy buttons or editable-field menus. */
(function () {
  "use strict";
  function protect(event) {
    const target = event.target;
    if (target instanceof Element &&
      (target.closest("input, textarea, select") || target.isContentEditable)) return;
    event.preventDefault();
  }
  for (const type of ["contextmenu", "selectstart", "copy"]) {
    document.addEventListener(type, protect, {capture: true});
  }
})();
