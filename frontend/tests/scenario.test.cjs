const test = require("node:test");
const assert = require("node:assert/strict");

const {
  SCENARIO_PRESETS,
  presetByKey,
  resolveScenario,
} = require("../src/scenario.ts");

test("team-building preset has a complete candidate set and tristate facts", () => {
  const preset = presetByKey("team_building");
  assert.ok(preset);
  assert.equal(preset.rows.length, 13);
  assert.ok(preset.rows.some((row) => row.attributes?.some((item) => item.state === "unknown")));
  assert.equal(SCENARIO_PRESETS.filter((item) => item.key === "team_building").length, 1);
});

test("persisted scenario takes precedence over dish-like candidate names", () => {
  assert.equal(resolveScenario("team_building", ["荤菜"], ["番茄牛腩"]), "team_building");
  assert.equal(resolveScenario(undefined, ["荤菜", "菜品"], ["番茄牛腩"]), "dining");
  assert.equal(resolveScenario("unexpected", [], []), "generic");
});