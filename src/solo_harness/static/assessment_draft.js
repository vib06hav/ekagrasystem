/* Client-side draft protection for the count-driven (C1/C2/C3) assessment form.
 *
 * Unsubmitted answers are kept in this browser tab's sessionStorage so an accidental reload or navigation does not
 * lose them. Nothing is sent to the server, logged, placed in a URL or cookie, kept beyond this tab, or passed to Tutor/Judge.
 * Limitation: sessionStorage belongs to the tab. Closing the tab or browser (or opening the study in another tab or
 * browser) starts with an empty form, and a draft is never recoverable by the study team.
 *
 * The server marks the form with data-assessment-draft, data-session-id and data-assessment-id, and renders it only
 * while that assessment is active; #session-main carries data-session-id and data-current (1 = the learner's current
 * section). Stale drafts are pruned only from a current-section page, never from an earlier read-only section. A draft is stored under one key per (session, assessment) pair and is restored only
 * into a form with the same two identifiers and a compatible structure.
 */
(function (root) {
  'use strict';
  var VERSION = 1;
  var PREFIX = 'ekagra.assessment-draft.v' + VERSION + ':';
  var FORM = 'form[data-assessment-draft]';

  function keyFor(sessionId, assessmentId) {
    if (!sessionId || !assessmentId) return null;
    return PREFIX + sessionId + ':' + assessmentId;
  }
  function formKey(form) {
    return keyFor(form.getAttribute('data-session-id'), form.getAttribute('data-assessment-id'));
  }
  function getStore() {
    try { return root.sessionStorage || null; } catch (e) { return null; }
  }
  function isPlain(value) {
    return value !== null && typeof value === 'object' && !Array.isArray(value);
  }

  /* Current answers of the form: {mcq: {fieldName: optionValue}, text: {fieldName: text}}. Partial is fine. */
  function collect(form) {
    var draft = { mcq: {}, text: {} };
    form.querySelectorAll('input[type="radio"]').forEach(function (input) {
      if (input.checked && input.name) draft.mcq[input.name] = String(input.value);
    });
    form.querySelectorAll('textarea').forEach(function (area) {
      if (area.name && area.value) draft.text[area.name] = String(area.value);
    });
    return draft;
  }

  function save(form, store) {
    store = store || getStore();
    var key = formKey(form);
    if (!store || !key) return false;
    var answers = collect(form);
    try {
      if (!Object.keys(answers.mcq).length && !Object.keys(answers.text).length) store.removeItem(key);
      else store.setItem(key, JSON.stringify({
        v: VERSION, s: form.getAttribute('data-session-id'), a: form.getAttribute('data-assessment-id'),
        mcq: answers.mcq, text: answers.text }));
    } catch (e) { return false; }                      // quota or private mode: the form simply works without a draft
    return true;
  }

  /* The stored draft for this form, or null. A draft that is malformed, of another version or for another
   * session/assessment is removed rather than trusted. */
  function load(form, store) {
    store = store || getStore();
    var key = formKey(form);
    if (!store || !key) return null;
    var raw;
    try { raw = store.getItem(key); } catch (e) { return null; }
    if (raw === null || raw === undefined) return null;
    var draft;
    try { draft = JSON.parse(raw); } catch (e) { draft = null; }
    var ok = isPlain(draft) && draft.v === VERSION && draft.s === form.getAttribute('data-session-id')
      && draft.a === form.getAttribute('data-assessment-id') && isPlain(draft.mcq) && isPlain(draft.text)
      && Object.keys(draft.mcq).every(function (k) { return typeof draft.mcq[k] === 'string'; })
      && Object.keys(draft.text).every(function (k) { return typeof draft.text[k] === 'string'; });
    if (!ok) { try { store.removeItem(key); } catch (e) {} return null; }
    return draft;
  }

  /* Put a valid draft into the form. Only fields that exist and are still empty are filled, so values restored by
   * the browser itself are never overwritten; an option or field that no longer exists is skipped. */
  function restore(form, store) {
    var draft = load(form, store);
    if (!draft) return false;
    Object.keys(draft.mcq).forEach(function (name) {
      var group = Array.prototype.filter.call(form.querySelectorAll('input[type="radio"]'), function (i) { return i.name === name; });
      if (!group.length || group.some(function (i) { return i.checked; })) return;
      group.forEach(function (i) { if (String(i.value) === draft.mcq[name]) i.checked = true; });
    });
    Object.keys(draft.text).forEach(function (name) {
      var area = Array.prototype.filter.call(form.querySelectorAll('textarea'), function (a) { return a.name === name; })[0];
      if (!area || area.value) return;
      var limit = parseInt(area.getAttribute('maxlength'), 10);
      area.value = limit > 0 ? draft.text[name].slice(0, limit) : draft.text[name];
    });
    return true;
  }

  function clear(key, store) {
    store = store || getStore();
    if (!store || !key) return;
    try { store.removeItem(key); } catch (e) {}
  }

  /* Remove every draft of this study session except `keepKey` (another assessment, or none when it is no longer active). */
  function prune(sessionId, keepKey, store) {
    store = store || getStore();
    if (!store || !sessionId) return;
    var stale = [];
    try {
      for (var i = 0; i < store.length; i++) {
        var key = store.key(i);
        if (key && key.indexOf(PREFIX + sessionId + ':') === 0 && key !== keepKey) stale.push(key);
      }
      stale.forEach(function (key) { store.removeItem(key); });
    } catch (e) {}
  }

  var api = { VERSION: VERSION, PREFIX: PREFIX, keyFor: keyFor, formKey: formKey, collect: collect, save: save,
              load: load, restore: restore, clear: clear, prune: prune };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (typeof document === 'undefined') return;

  /* ---- browser wiring: delegated listeners are registered once, so HTMX swaps never duplicate them ---- */
  if (root.__ekagraAssessmentDraft) return;
  root.__ekagraAssessmentDraft = api;
  var pendingKey = null;                                // key of a draft form whose submission is in flight

  function draftForm(node) { return node && node.closest ? node.closest(FORM) : null; }
  function activate() {
    var forms = document.querySelectorAll(FORM);
    var main = document.querySelector('#session-main');
    var sessionId = forms.length ? forms[0].getAttribute('data-session-id') : (main && main.getAttribute('data-session-id'));
    if (forms.length) prune(sessionId, formKey(forms[0]));       // only the form on screen may keep a draft
    else if (main && main.getAttribute('data-current') === '1') prune(sessionId, null);   // current section, no active form: submitted/replaced
    /* An earlier, read-only section (data-current="0") never has the active form, so it must not delete its draft. */
    forms.forEach(function (form) {
      if (form.getAttribute('data-draft-restored')) return;
      form.setAttribute('data-draft-restored', '1');
      restore(form);
    });
  }

  document.addEventListener('input', function (event) { var f = draftForm(event.target); if (f && event.target.tagName === 'TEXTAREA') save(f); });
  document.addEventListener('change', function (event) { var f = draftForm(event.target); if (f && event.target.type === 'radio') save(f); });
  document.addEventListener('htmx:beforeRequest', function (event) {
    var form = event.detail && event.detail.elt;
    pendingKey = form && form.matches && form.matches(FORM) ? formKey(form) : null;
  });
  /* Failed or rejected requests (network error, 4xx/5xx such as a 409 validation rejection) keep the draft. */
  document.addEventListener('htmx:responseError', function () { pendingKey = null; });
  document.addEventListener('htmx:sendError', function () { pendingKey = null; });
  document.addEventListener('htmx:afterSwap', function () {
    if (pendingKey) {
      /* The server answered 2xx. If the same assessment form is no longer rendered, the server accepted the
       * submission (a later review hold does not matter): drop the draft. If it is still shown, keep it. */
      var stillActive = Array.prototype.some.call(document.querySelectorAll(FORM), function (f) { return formKey(f) === pendingKey; });
      if (!stillActive) clear(pendingKey);
      pendingKey = null;
    }
    activate();
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', activate); else activate();
})(typeof window !== 'undefined' ? window : globalThis);
