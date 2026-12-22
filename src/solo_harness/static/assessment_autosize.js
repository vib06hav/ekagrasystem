/* Auto-growing written-response box for the multi-part C3 question (textarea[data-autosize]).
 * Presentation only: it changes the element's height, never its value, name, form or submission format, and it does not
 * touch the draft-persistence script. The height follows the content between the CSS minimum and maximum and scrolls beyond the maximum. */
(function (root) {
  'use strict';
  var SELECTOR = 'textarea[data-autosize]';
  function fit(area) {
    if (!area || !area.style) return;
    var cs = root.getComputedStyle ? root.getComputedStyle(area) : null;
    var border = cs ? (parseFloat(cs.borderTopWidth) || 0) + (parseFloat(cs.borderBottomWidth) || 0) : 0;
    area.style.height = 'auto';
    area.style.height = (area.scrollHeight + border) + 'px';
    var max = cs ? parseFloat(cs.maxHeight) : NaN;
    area.style.overflowY = !isNaN(max) && area.scrollHeight + border > max ? 'auto' : 'hidden';
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = { fit: fit };      // for the node test
  if (!root || !root.document) return;
  function fitAll() { root.document.querySelectorAll(SELECTOR).forEach(fit); }
  function later() { fitAll(); [60, 250, 800].forEach(function (ms) { root.setTimeout(fitAll, ms); }); }   // after a draft restore sets the value
  root.document.addEventListener('input', function (event) { if (event.target && event.target.matches && event.target.matches(SELECTOR)) fit(event.target); });
  root.document.addEventListener('htmx:afterSwap', later);
  root.document.addEventListener('htmx:afterSettle', later);
  root.addEventListener('resize', fitAll);
  root.addEventListener('pageshow', later);
  root.addEventListener('load', later);
  if (root.document.readyState === 'loading') root.document.addEventListener('DOMContentLoaded', later); else later();
  root.__ekagraAutosize = { fit: fit, fitAll: fitAll };
})(typeof window !== 'undefined' ? window : {});
