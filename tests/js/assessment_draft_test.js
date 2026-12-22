// Behavioural tests for static/assessment_draft.js with a minimal in-memory DOM (no browser or npm dependency).
// Run: node tests/js/assessment_draft_test.js   (exit code 0 = all pass)
const assert = require('assert');
const path = require('path');
const draft = require(path.join(__dirname, '../../src/solo_harness/static/assessment_draft.js'));

class Store {                                             // sessionStorage stand-in
  constructor() { this.m = new Map(); }
  get length() { return this.m.size; }
  key(i) { return [...this.m.keys()][i] ?? null; }
  getItem(k) { return this.m.has(k) ? this.m.get(k) : null; }
  setItem(k, v) { this.m.set(k, String(v)); }
  removeItem(k) { this.m.delete(k); }
}
function makeForm(sessionId, assessmentId, mcqs = 4, subs = 1) {
  const attrs = { 'data-assessment-draft': '1', 'data-session-id': sessionId, 'data-assessment-id': assessmentId };
  const radios = [], areas = [];
  for (let q = 1; q <= mcqs; q++) for (const v of 'ABCD') radios.push({ type: 'radio', name: `mcq${q}_answer`, value: v, checked: false });
  for (let s = 1; s <= subs; s++) areas.push({ name: `sub${s}_response`, value: '', getAttribute: (n) => (n === 'maxlength' ? '12000' : null) });
  return {
    getAttribute: (n) => (n in attrs ? attrs[n] : null),
    setAttribute: (n, v) => { attrs[n] = String(v); },
    querySelectorAll: (sel) => (sel === 'input[type="radio"]' ? radios : sel === 'textarea' ? areas : []),
    radios, areas,
    pick(name, value) { radios.forEach((r) => { if (r.name === name) r.checked = r.value === value; }); },
    type(name, text) { areas.find((a) => a.name === name).value = text; },
  };
}
const SESSION = '11111111-1111-1111-1111-111111111111', ASSESS = '22222222-2222-2222-2222-222222222222';
const tests = [];
const test = (name, fn) => tests.push([name, fn]);

test('key is unique per session and per assessment, and absent without identifiers', () => {
  const k = draft.keyFor(SESSION, ASSESS);
  assert.notStrictEqual(k, draft.keyFor('other', ASSESS));
  assert.notStrictEqual(k, draft.keyFor(SESSION, 'other'));
  assert.ok(k.startsWith('ekagra.assessment-draft.v1:') && k.includes(SESSION) && k.includes(ASSESS));
  assert.strictEqual(draft.keyFor('', ASSESS), null);
  assert.strictEqual(draft.keyFor(SESSION, null), null);
});
test('MCQ selections, subjective text and partial answers are saved; nothing but ids and answers is stored', () => {
  const st = new Store(), f = makeForm(SESSION, ASSESS);
  f.pick('mcq1_answer', 'C'); f.pick('mcq3_answer', 'B');                      // partial: MCQ2/4 and text empty
  assert.ok(draft.save(f, st));
  let d = JSON.parse(st.getItem(draft.formKey(f)));
  assert.deepStrictEqual(d.mcq, { mcq1_answer: 'C', mcq3_answer: 'B' });
  assert.deepStrictEqual(d.text, {});
  f.type('sub1_response', 'my reasoning'); draft.save(f, st);
  d = JSON.parse(st.getItem(draft.formKey(f)));
  assert.strictEqual(d.text.sub1_response, 'my reasoning');
  assert.deepStrictEqual(Object.keys(d).sort(), ['a', 'mcq', 's', 'text', 'v']);
});
test('an emptied form removes its draft instead of storing an empty one', () => {
  const st = new Store(), f = makeForm(SESSION, ASSESS);
  f.pick('mcq1_answer', 'A'); draft.save(f, st); f.radios.forEach((r) => (r.checked = false)); draft.save(f, st);
  assert.strictEqual(st.length, 0);
});
test('a reload restores selections and text into the real controls', () => {
  const st = new Store(), f = makeForm(SESSION, ASSESS);
  f.pick('mcq2_answer', 'D'); f.type('sub1_response', 'text'); draft.save(f, st);
  const fresh = makeForm(SESSION, ASSESS);
  assert.ok(draft.restore(fresh, st));
  assert.strictEqual(fresh.radios.filter((r) => r.checked).map((r) => r.name + r.value).join(), 'mcq2_answerD');
  assert.strictEqual(fresh.areas[0].value, 'text');
});
test('restoration never overwrites an answer already present', () => {
  const st = new Store(), f = makeForm(SESSION, ASSESS);
  f.pick('mcq1_answer', 'A'); f.type('sub1_response', 'old'); draft.save(f, st);
  const fresh = makeForm(SESSION, ASSESS); fresh.pick('mcq1_answer', 'B'); fresh.type('sub1_response', 'browser-restored');
  draft.restore(fresh, st);
  assert.strictEqual(fresh.radios.find((r) => r.checked).value, 'B');
  assert.strictEqual(fresh.areas[0].value, 'browser-restored');
});
test('a draft is rejected (and removed) for another session or another assessment', () => {
  const st = new Store(), f = makeForm(SESSION, ASSESS);
  f.pick('mcq1_answer', 'A'); draft.save(f, st);
  const raw = st.getItem(draft.formKey(f));
  // a tampered/copied value sitting under a different session's key, then under a different assessment's key
  for (const other of [makeForm('other-session', ASSESS), makeForm(SESSION, 'other-assessment')]) {
    st.setItem(draft.formKey(other), raw);
    assert.strictEqual(draft.restore(other, st), false);
    assert.ok(other.radios.every((r) => !r.checked));
    assert.strictEqual(st.getItem(draft.formKey(other)), null);
  }
});
test('malformed, wrong-version and wrong-shape data is discarded safely', () => {
  const bad = ['{', 'null', '[]', '"x"', '{"v":2,"s":"S","a":"A","mcq":{},"text":{}}',
    JSON.stringify({ v: 1, s: SESSION, a: ASSESS, mcq: { mcq1_answer: 5 }, text: {} }),
    JSON.stringify({ v: 1, s: SESSION, a: ASSESS, mcq: {}, text: { sub1_response: {} } }),
    JSON.stringify({ v: 1, s: SESSION, a: ASSESS, mcq: [], text: {} })];
  for (const raw of bad) {
    const st = new Store(), f = makeForm(SESSION, ASSESS);
    st.setItem(draft.formKey(f), raw);
    assert.doesNotThrow(() => draft.restore(f, st));
    assert.ok(f.radios.every((r) => !r.checked) && f.areas[0].value === '');
    assert.strictEqual(st.length, 0, raw);
  }
});
test('unknown fields and options that no longer exist are ignored', () => {
  const st = new Store(), f = makeForm(SESSION, ASSESS);
  st.setItem(draft.formKey(f), JSON.stringify({ v: 1, s: SESSION, a: ASSESS, mcq: { mcq9_answer: 'A', mcq1_answer: 'Z' }, text: { nope: 'x' } }));
  draft.restore(f, st);
  assert.ok(f.radios.every((r) => !r.checked) && f.areas[0].value === '');
});
test('clear removes only the given draft; prune keeps just the active assessment of the session', () => {
  const st = new Store(), a = makeForm(SESSION, ASSESS), b = makeForm(SESSION, 'second'), c = makeForm('other', ASSESS);
  [a, b, c].forEach((f) => { f.pick('mcq1_answer', 'A'); draft.save(f, st); });
  draft.prune(SESSION, draft.formKey(b), st);
  assert.deepStrictEqual([...st.m.keys()].sort(), [draft.formKey(b), draft.formKey(c)].sort());
  draft.clear(draft.formKey(b), st);
  assert.deepStrictEqual([...st.m.keys()], [draft.formKey(c)]);
  draft.prune(SESSION, null, st);                                            // submitted / no active form: other sessions untouched
  assert.strictEqual(st.length, 1);
});
test('storage failures (quota, unavailable) never throw', () => {
  const broken = { get length() { throw new Error('x'); }, key() { throw new Error('x'); }, getItem() { throw new Error('x'); }, setItem() { throw new Error('x'); }, removeItem() { throw new Error('x'); } };
  const f = makeForm(SESSION, ASSESS); f.pick('mcq1_answer', 'A');
  assert.strictEqual(draft.save(f, broken), false);
  assert.strictEqual(draft.restore(f, broken), false);
  assert.doesNotThrow(() => { draft.clear('k', broken); draft.prune(SESSION, null, broken); });
});

// HTMX lifecycle: load the script into a fake document and fire events like HTMX does.
test('clearing waits for the server: kept on error/409/still-active form, cleared when the form is gone', () => {
  const listeners = {}, st = new Store();
  const live = { forms: [] };
  const doc = {
    readyState: 'complete',
    addEventListener: (t, fn) => { (listeners[t] ||= []).push(fn); },
    querySelectorAll: (sel) => (sel === 'form[data-assessment-draft]' ? live.forms : []),
    querySelector: () => ({ getAttribute: () => SESSION }),
  };
  const sandbox = { sessionStorage: st };
  const fire = (t, e = {}) => (listeners[t] || []).forEach((fn) => fn(e));
  const fs = require('fs'), vm = require('vm');
  const code = fs.readFileSync(path.join(__dirname, '../../src/solo_harness/static/assessment_draft.js'), 'utf8');
  vm.runInNewContext(code, { window: sandbox, document: doc, globalThis: sandbox });
  const f = makeForm(SESSION, ASSESS); f.matches = (s) => s === 'form[data-assessment-draft]'; f.closest = () => f;
  f.pick('mcq1_answer', 'A'); f.type('sub1_response', 'x'); live.forms = [f];
  fire('input', { target: Object.assign(f.areas[0], { tagName: 'TEXTAREA', closest: () => f }) });
  assert.ok(st.getItem(draft.formKey(f)));
  const submit = () => fire('htmx:beforeRequest', { detail: { elt: f } });
  submit(); assert.ok(st.getItem(draft.formKey(f)), 'not cleared merely because submit started');
  fire('htmx:responseError'); fire('htmx:afterSwap'); assert.ok(st.getItem(draft.formKey(f)), 'kept after HTTP error / 409');
  submit(); fire('htmx:sendError'); fire('htmx:afterSwap'); assert.ok(st.getItem(draft.formKey(f)), 'kept after network error');
  submit(); fire('htmx:afterSwap'); assert.ok(st.getItem(draft.formKey(f)), 'kept when the same form is still rendered');
  submit(); live.forms = []; fire('htmx:afterSwap'); assert.strictEqual(st.getItem(draft.formKey(f)), null, 'cleared once the server replaced the form');
  assert.strictEqual(listeners['input'].length, 1, 'listeners registered once');
  vm.runInNewContext(code, { window: sandbox, document: doc, globalThis: sandbox });   // a second load must not double-register
  assert.strictEqual(listeners['input'].length, 1);
});

// Page-load pruning: only a current-section page may remove stale drafts; an earlier read-only section must not.
function loadPage({ forms, mainAttrs, store }) {
  const doc = { readyState: 'complete', addEventListener: () => {}, querySelectorAll: () => forms,
    querySelector: () => (mainAttrs ? { getAttribute: (n) => (n in mainAttrs ? mainAttrs[n] : null) } : null) };
  const fs = require('fs'), vm = require('vm');
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../../src/solo_harness/static/assessment_draft.js'), 'utf8'),
    { window: { sessionStorage: store }, document: doc, globalThis: { sessionStorage: store } });
}
const seeded = (...forms) => { const st = new Store(); forms.forEach((f) => { f.pick('mcq1_answer', 'A'); draft.save(f, st); }); return st; };

test('viewing an EARLIER read-only section keeps the active assessment draft (regression)', () => {
  const active = makeForm(SESSION, ASSESS), st = seeded(active);
  loadPage({ forms: [], mainAttrs: { 'data-session-id': SESSION, 'data-current': '0' }, store: st });
  assert.ok(st.getItem(draft.formKey(active)), 'draft must survive a visit to an earlier section');
});
test('a CURRENT-section page without the active form removes that session\'s stale draft only', () => {
  const stale = makeForm(SESSION, ASSESS), otherSession = makeForm('another-session', ASSESS), st = seeded(stale, otherSession);
  loadPage({ forms: [], mainAttrs: { 'data-session-id': SESSION, 'data-current': '1' }, store: st });
  assert.strictEqual(st.getItem(draft.formKey(stale)), null, 'submitted/inactive assessment: draft removed');
  assert.ok(st.getItem(draft.formKey(otherSession)), 'another session is not touched');
});
test('a replaced assessment: the draft of the old one is removed and the new form is not given it', () => {
  const old = makeForm(SESSION, ASSESS), fresh = makeForm(SESSION, 'replacement'), st = seeded(old);
  loadPage({ forms: [fresh], mainAttrs: { 'data-session-id': SESSION, 'data-current': '1' }, store: st });
  assert.strictEqual(st.getItem(draft.formKey(old)), null);
  assert.ok(fresh.radios.every((r) => !r.checked));
});
test('the active form on screen restores its own draft and keeps it', () => {
  const active = makeForm(SESSION, ASSESS), st = seeded(active), fresh = makeForm(SESSION, ASSESS);
  loadPage({ forms: [fresh], mainAttrs: { 'data-session-id': SESSION, 'data-current': '1' }, store: st });
  assert.ok(st.getItem(draft.formKey(active)));
  assert.strictEqual(fresh.radios.find((r) => r.checked).name, 'mcq1_answer');
});
test('a page with no #session-main and no form changes nothing', () => {
  const active = makeForm(SESSION, ASSESS), st = seeded(active);
  loadPage({ forms: [], mainAttrs: null, store: st });
  assert.ok(st.getItem(draft.formKey(active)));
});

let failed = 0;
for (const [name, fn] of tests) {
  try { fn(); console.log('ok   ' + name); } catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
console.log(`${tests.length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
