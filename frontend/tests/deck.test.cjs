const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

function load(name, mocks = {}, globals = {}) {
  const file = path.join(__dirname, '../src', name + '.ts');
  const source = fs.readFileSync(file, 'utf8').replaceAll('import.meta.env', '({})');
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2021,
  }}).outputText;
  const exports = {};
  vm.runInNewContext(code, { exports, require: n => mocks[n] ?? require(n),
    ...globals }, { filename: file });
  return exports;
}

const vue = {
  ref: value => ({ value }),
  computed: fn => ({ get value() { return fn(); } }),
  unref: value => (value && typeof value === 'object' && 'value' in value ? value.value : value),
  watch: () => {},
  onMounted: cb => cb(),
  onBeforeUnmount: () => {},
};

function deckGlobals() {
  return {
    window: { innerHeight: 800, addEventListener() {}, removeEventListener() {}, scrollTo() {} },
    document: { hidden: false, addEventListener() {}, removeEventListener() {} },
    requestAnimationFrame: () => 1,
    cancelAnimationFrame: () => {},
    ResizeObserver: class { observe() {} disconnect() {} },
  };
}

test('useCardDeck maps scroll progress into staggered reveals and reduced fallback', () => {
  const { useCardDeck } = load('composables/useCardDeck', { vue }, deckGlobals());
  const section = { value: null };
  const reduced = { value: false };
  const deck = useCardDeck({ count: 3, section, reduced });

  assert.equal(deck.progress.value, 0);
  assert.equal(deck.phase.value, 'gathered');
  assert.deepEqual(Array.from(deck.deck.value, card => card.isFront), [false, false, false]);
  assert.deepEqual(Array.from(deck.deck.value, card => card.rotation), [180, 180, 180]);

  deck.progress.value = 0.4;
  const reveals = Array.from(deck.deck.value, card => card.reveal);
  assert.ok(reveals[0] > reveals[1], 'first card reveals before the second');
  assert.ok(reveals[1] > reveals[2], 'stagger keeps the third card last');
  assert.equal(deck.phase.value, 'spread');

  deck.progress.value = 0.9;
  assert.ok(deck.deck.value.every(card => card.isFront && card.rotation === 0));

  deck.toggleFlip(1);
  assert.equal(deck.deck.value[1].isFront, false);
  assert.equal(deck.deck.value[1].rotation, 180);
  assert.equal(deck.phase.value, 'flipped');

  deck.revealAll();
  assert.ok(deck.deck.value.every(card => card.isFront));

  const still = useCardDeck({ count: 2, section, reduced: { value: true } });
  assert.deepEqual(Array.from(still.deck.value, card => card.reveal), [1, 1]);
  assert.deepEqual(Array.from(still.deck.value, card => card.rotation), [0, 0]);
  assert.equal(still.phase.value, 'spread');
});

test('useScrollChoreography tracks the active chapter, phase, and instant jumps', () => {
  const rects = {
    a: { top: 50, bottom: 300 },
    b: { top: 200, bottom: 900 },
    c: { top: 1100, bottom: 1500 },
  };
  const jumps = [];
  const elements = {};
  for (const id of ['a', 'b', 'c']) {
    elements[id] = {
      getBoundingClientRect: () => rects[id],
      scrollIntoView: options => jumps.push(options),
    };
  }
  const listeners = {};
  const globals = {
    window: {
      innerHeight: 800,
      scrollY: 0,
      addEventListener(type, cb) { listeners[type] = cb; },
      removeEventListener() {},
    },
    document: { documentElement: { scrollHeight: 1600 }, getElementById: id => elements[id] },
    requestAnimationFrame: fn => { fn(0); return 1; },
    cancelAnimationFrame: () => {},
    CSS: { escape: value => value },
  };

  const { useScrollChoreography } = load('composables/useScrollChoreography', { vue }, globals);
  const choreography = useScrollChoreography({
    sectionIds: ['a', 'b', 'c'],
    reduced: { value: false },
  });

  assert.equal(choreography.state.value.activeId, 'b');
  assert.equal(choreography.state.value.index, 1);
  assert.equal(choreography.state.value.phase, 'hold');

  rects.a = { top: -800, bottom: -100 };
  rects.b = { top: -700, bottom: -50 };
  rects.c = { top: 200, bottom: 900 };
  listeners.scroll();
  assert.equal(choreography.state.value.activeId, 'c');
  assert.equal(choreography.state.value.index, 2);

  rects.a = { top: 1200, bottom: 1500 };
  rects.b = { top: 1600, bottom: 1900 };
  rects.c = { top: 2000, bottom: 2300 };
  listeners.scroll();
  assert.equal(choreography.state.value.activeId, 'a');
  assert.equal(choreography.state.value.index, 0);

  choreography.goToChapter(1);
  assert.equal(jumps.at(-1).behavior, 'smooth');

  const reduced = useScrollChoreography({
    sectionIds: ['a', 'b', 'c'],
    reduced: { value: true },
  });
  assert.equal(reduced.state.value.phase, 'hold');
  reduced.goToChapter(2);
  assert.equal(jumps.at(-1).behavior, 'instant');
});

test('card visibility projection never exposes self-only faces to public viewers', () => {
  const { canViewCardPart, projectCardFaces } = load('components/deck/visibility');
  assert.equal(canViewCardPart({ visibleScope: 'public' }, 'public'), true);
  assert.equal(canViewCardPart({ visibleScope: 'self' }, 'public'), false);
  assert.equal(canViewCardPart({ visibleScope: 'self' }, 'self'), true);

  const item = {
    face: { primaryLabel: '公开名称', keyFacts: ['¥28'], visibleScope: 'public' },
    back: { detailGroups: ['仅本人细节'], visibleScope: 'self' },
  };
  const publicView = projectCardFaces(item, 'public');
  assert.equal(publicView.face.primaryLabel, '公开名称');
  assert.equal(publicView.back, null);

  const selfView = projectCardFaces(item, 'self');
  assert.deepEqual(selfView.back.detailGroups, ['仅本人细节']);
});