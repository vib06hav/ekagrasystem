// Behavioural test for static/assessment_autosize.js with a minimal fake textarea (no browser or npm dependency).
// Run: node tests/js/assessment_autosize_test.js   (exit code 0 = all pass)
const assert = require('assert');
const path = require('path');
const { fit } = require(path.join(__dirname, '../../src/solo_harness/static/assessment_autosize.js'));
global.window = undefined;
function area(content, minPx, maxPx) {
  const a = { value: content, style: {}, _min: minPx, _max: maxPx };
  Object.defineProperty(a, 'scrollHeight', { get() { return Math.max(a._min, Math.ceil(a.value.length / 60) * 26 + 32); } });
  return a;
}
const tests = [];
const test = (name, fn) => tests.push([name, fn]);
global.getComputedStyleStub = null;
function run(a) {
  global.window = { getComputedStyle: () => ({ borderTopWidth: '1px', borderBottomWidth: '1px', maxHeight: String(a._max) + 'px' }) };
  // the module reads window through its closure root; emulate by calling fit with the same shape
  const root = global.window;
  const saved = require.cache[require.resolve('../../src/solo_harness/static/assessment_autosize.js')];
  delete require.cache[require.resolve('../../src/solo_harness/static/assessment_autosize.js')];
  global.window = root; const m = require(path.join(__dirname, '../../src/solo_harness/static/assessment_autosize.js'));
  m.fit(a); return a;
}
test('a short answer keeps the box at its content height (CSS min-height supplies the 13.5rem floor)', () => {
  const a = run(area('Part 1: short', 216, 700)); assert.strictEqual(a.style.height, (216 + 2) + 'px'); assert.strictEqual(a.style.overflowY, 'hidden');
});
test('a long answer makes the box grow with its content', () => {
  const short = run(area('x'.repeat(100), 216, 2000)); const long = run(area('x'.repeat(1200), 216, 2000));
  assert.ok(parseFloat(long.style.height) > parseFloat(short.style.height));
});
test('beyond the maximum height the box scrolls instead of growing', () => {
  const a = run(area('x'.repeat(6000), 216, 700)); assert.strictEqual(a.style.overflowY, 'auto');
});
test('the value is never modified', () => {
  const text = 'Part 1: a\nPart 2: b'; assert.strictEqual(run(area(text, 216, 700)).value, text);
});
let failed = 0;
for (const [name, fn] of tests) { try { fn(); console.log('ok   ' + name); } catch (e) { failed++; console.log('FAIL ' + name + '\n  ' + e.message); } }
process.exit(failed ? 1 : 0);
