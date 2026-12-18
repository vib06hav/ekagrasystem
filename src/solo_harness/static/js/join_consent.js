/* Join flow: Welcome -> Study Information & Consent -> Participant details -> Error Detection introduction ->
   Study overview -> Your Learning Journey -> POST /join (Learning Phase).
   Nothing is submitted (and no session or tracking is created) until the participant has explicitly consented,
   entered their details, and completed the onboarding steps. Direct navigation past Welcome without consent is blocked. */
(function () {
  'use strict';
  var modal = document.getElementById('consent-modal');
  var ack = document.getElementById('consent-ack');
  var confirmButton = document.getElementById('consent-confirm');
  var cancelButton = document.getElementById('consent-cancel');
  var closeButton = document.getElementById('consent-close');
  var welcomeStep = document.getElementById('welcome-step');
  var startButton = document.getElementById('start-details');
  var backButton = document.getElementById('back-to-welcome');
  var detailsStep = document.getElementById('id-entry');
  var introStep = document.getElementById('intro-step');
  var overviewStep = document.getElementById('overview-step');
  var structureStep = document.getElementById('structure-step');
  var structureContinue = document.getElementById('structure-continue');
  var backToDetails = document.getElementById('back-to-details');
  var introContinue = document.getElementById('intro-continue');
  var backToIntro = document.getElementById('back-to-intro');
  var overviewContinue = document.getElementById('overview-continue');
  var backToOverview = document.getElementById('back-to-overview');
  var consentTimestampInput = document.getElementById('consent-acknowledged-at');
  var idInput = document.getElementById('participant-code');
  var idError = document.getElementById('participant-code-error');
  var form = document.getElementById('join-form');
  var body = document.getElementById('consent-body');
  var title = document.getElementById('consent-title');
  var foot = modal ? modal.querySelector('.modal-foot') : null;
  var scrollCue = document.getElementById('consent-scroll-cue');
  if (!modal || !ack || !confirmButton || !welcomeStep || !detailsStep || !introStep || !overviewStep || !structureStep || !introContinue || !overviewContinue || !structureContinue || !form || !idInput) return;

  var consentTimestamp = consentTimestampInput && consentTimestampInput.value ? consentTimestampInput.value : '';
  var acknowledged = Boolean(ack.checked && consentTimestamp);
  var hasConsent = function () { return Boolean(acknowledged && ack.checked && consentTimestamp); };
  var updateScrollCue = function () {
    if (!body || !scrollCue) return;
    var remaining = body.scrollHeight - body.clientHeight - body.scrollTop;
    var atBottom = remaining <= 24;
    if (foot) foot.classList.toggle('has-more-below', !atBottom);
    if (ack.checked) {
      scrollCue.textContent = 'Acknowledgement checked. Select "I agree - continue" to proceed.';
      scrollCue.classList.add('is-ready');
    } else if (atBottom) {
      scrollCue.textContent = 'Please check the acknowledgement box in Section 04 above to continue.';
      scrollCue.classList.remove('is-ready');
    } else {
      scrollCue.textContent = 'Scroll down to Section 04 at the end of this document to check the acknowledgement box.';
      scrollCue.classList.remove('is-ready');
    }
  };
  var sync = function () { confirmButton.disabled = !ack.checked; updateScrollCue(); };

  var persistConsentState = function (consented, ts) {
    if (typeof window.fetch !== 'function') return;
    try {
      window.fetch('/join/consent', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({
          acknowledged: consented ? 'yes' : 'no',
          consent_acknowledged_at: consented ? ts : null
        })
      }).catch(function () {});
    } catch (e) {}
  };

  var steps = { welcome: welcomeStep, details: detailsStep, intro: introStep, overview: overviewStep, structure: structureStep };
  var show = function () {
    if (typeof modal.showModal === 'function') modal.showModal(); else modal.setAttribute('open', '');
    if (body) body.scrollTop = 0;
    if (title) title.focus();
    updateScrollCue();
    if (typeof window.requestAnimationFrame === 'function') {
      window.requestAnimationFrame(function () { if (body) body.scrollTop = 0; updateScrollCue(); });
    }
  };
  var hide = function () {
    if (typeof modal.close === 'function') modal.close(); else { modal.removeAttribute('open'); onClosed(); }
  };
  var showStep = function (name) {
    if (name !== 'welcome' && !hasConsent()) {
      Object.keys(steps).forEach(function (key) { steps[key].hidden = key !== 'welcome'; });
      show();
      return;
    }
    Object.keys(steps).forEach(function (key) { steps[key].hidden = key !== name; });
    var target = steps[name].querySelector('h1, h2');
    if (target) target.focus();
    if (name === 'details') idInput.focus();
  };

  var onClosed = function () {
    if (acknowledged) return;
    ack.checked = false;
    consentTimestamp = '';
    if (consentTimestampInput) consentTimestampInput.value = '';
    sync(); // closing without acknowledging leaves nothing recorded and stays on Welcome
    persistConsentState(false, null);
  };

  var ageInput = document.getElementById('participant-age');
  var genderInput = document.getElementById('participant-gender');
  var educationInput = document.getElementById('participant-education');
  var check = function (input, ok) {
    if (!input) return true;
    var err = document.getElementById(input.id + '-error');
    if (err) err.hidden = ok;
    input.setAttribute('aria-invalid', ok ? 'false' : 'true');
    return ok;
  };
  var ageOk = function () {
    var v = ageInput ? ageInput.value.trim() : '';
    var n = Number(v);
    return v !== '' && /^\d+$/.test(v) && n >= 5 && n <= 120;
  };
  var idValid = function () { return check(idInput, idInput.value.trim() !== ''); };
  // Validates every demographics field (all shown), returning the first invalid input or null.
  var firstInvalid = function () {
    var results = [
      [idInput, idValid()],
      [ageInput, check(ageInput, ageOk())],
      [genderInput, check(genderInput, !genderInput || genderInput.value !== '')],
      [educationInput, check(educationInput, !educationInput || educationInput.value !== '')]
    ];
    for (var i = 0; i < results.length; i++) if (!results[i][1]) return results[i][0];
    return null;
  };

  // Prevent tampering with hidden attributes or hash-jumping past consent
  if (typeof MutationObserver === 'function') {
    var guardObserver = new MutationObserver(function () {
      if (!hasConsent() && (!detailsStep.hidden || !introStep.hidden || !overviewStep.hidden || !structureStep.hidden)) {
        showStep('welcome');
      }
    });
    [detailsStep, introStep, overviewStep, structureStep].forEach(function (el) {
      guardObserver.observe(el, { attributes: true, attributeFilter: ['hidden'] });
    });
  }

  startButton.addEventListener('click', function () {
    if (hasConsent()) {
      showStep('details');
    } else {
      show();
    }
  });
  if (backButton) backButton.addEventListener('click', function () { showStep('welcome'); });
  if (backToDetails) backToDetails.addEventListener('click', function () { showStep('details'); });
  introContinue.addEventListener('click', function () { showStep('overview'); });
  if (backToIntro) backToIntro.addEventListener('click', function () { showStep('intro'); });
  overviewContinue.addEventListener('click', function () { showStep('structure'); });
  if (backToOverview) backToOverview.addEventListener('click', function () { showStep('overview'); });

  idInput.addEventListener('input', function () { if (idError && !idError.hidden) idValid(); });
  if (ageInput) ageInput.addEventListener('input', function () { var e = document.getElementById('participant-age-error'); if (e && !e.hidden) check(ageInput, ageOk()); });
  [genderInput, educationInput].forEach(function (el) { if (el) el.addEventListener('change', function () { check(el, el.value !== ''); }); });
  ack.addEventListener('change', sync);

  // Continue on the details step validates demographics and advances to the Lesson Introduction.
  // Final POST /join submission only occurs from Step 5 (structureContinue) once consent + details are complete.
  var submitting = false;
  form.addEventListener('submit', function (event) {
    if (submitting && hasConsent() && firstInvalid() === null) return;
    event.preventDefault();
    if (!hasConsent()) { showStep('welcome'); return; }
    var bad = firstInvalid();
    if (bad) { bad.focus(); return; }
    showStep('intro');
  });

  confirmButton.addEventListener('click', function () {
    if (!ack.checked) return;
    acknowledged = true;
    consentTimestamp = new Date().toISOString();
    if (consentTimestampInput) consentTimestampInput.value = consentTimestamp;
    persistConsentState(true, consentTimestamp);
    hide();
    showStep('details');
  });

  structureContinue.addEventListener('click', function () {
    if (!hasConsent()) { showStep('welcome'); return; }
    var bad = firstInvalid();
    if (bad) { showStep('details'); bad.focus(); return; }
    submitting = true;
    if (typeof form.requestSubmit === 'function') form.requestSubmit(); else form.submit();
  });

  if (body) body.addEventListener('scroll', updateScrollCue, { passive: true });
  window.addEventListener('resize', updateScrollCue);
  [cancelButton, closeButton].forEach(function (button) { if (button) button.addEventListener('click', hide); });
  modal.addEventListener('close', onClosed); // also covers the Escape key
  sync();
})();
