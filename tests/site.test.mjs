// The page's own sums and sentences, checked against the published results. Run: node --test tests/site.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { build, byCountry, harvest, label, rainWords, sum, tally, verdict, worst, yieldWords } from "../web/model.js";

const read = (path) => JSON.parse(readFileSync(new URL(`../${path}`, import.meta.url), "utf8"));
const model = build(read("web/data/map.json"), read("web/data/harvests.json"));
const halves = [read("docs/results/open.json"), read("docs/results/locked.json").question_1];
const all = { crop: "", country: null, contract: "five" };

test("the whole map adds up to the published result", () => {
  const years = tally(model, all), failed = halves.map((h) => h.contracts.main.failed);
  assert.equal(sum(years, "failed"), failed[0].failures + failed[1].failures);
  assert.equal(sum(years, "unpaid"), failed.reduce((t, f) => t + Math.round(f.missed * f.failures), 0));
});

test("every country's total matches its published row", () => {
  for (const half of halves) for (const row of half.by_country) {
    const country = model.map.countries.findIndex((c) => c.n === row.country.split(",")[0]);
    const years = tally(model, { ...all, country });
    assert.equal(sum(years, "failed"), row.failures);
    assert.equal(sum(years, "unpaid"), Math.round(row.missed * row.failures));
  }
});

test("crops and countries split the total without losing any", () => {
  const whole = tally(model, all), crops = ["Maize", "Sorghum", "Millet"].map((crop) => tally(model, { ...all, crop }));
  for (const [i, year] of whole.entries()) {
    assert.equal(crops.reduce((t, c) => t + c[i].failed, 0), year.failed);
    const places = byCountry(model, { ...all, year: 1982 + i });
    for (const key of ["harvests", "failed", "unpaid"]) assert.equal(sum(places, key), year[key]);
  }
});

test("a region takes the colour of its worst harvest", () => {
  const rank = { fine: 1, extra: 2, paid: 3, unpaid: 4 };
  for (const [region, records] of model.byRegion.entries()) for (const year of [1984, 2005, 2022]) {
    const states = records.map((r) => harvest(model, r, year, "five")).filter(Boolean).map((h) => rank[h.state]);
    const shown = worst(model, region, year, "", "five");
    assert.equal(shown ? rank[shown.state] : 0, Math.max(0, ...states));
  }
});

test("paying in more years never misses more failures", () => {
  const missed = ["ten", "five", "three"].map((contract) => sum(tally(model, { ...all, contract }), "unpaid"));
  assert.ok(missed[0] > missed[1] && missed[1] > missed[2]);
});

test("sentences say the right thing at the edges", () => {
  assert.equal(rainWords(1, 43), "the driest of 43 years");
  assert.equal(rainWords(43, 43), "the wettest of 43 years");
  assert.equal(rainWords(11, 43), "the 11th driest of 43 years");
  assert.equal(rainWords(42, 43), "the 2nd wettest of 43 years");
  assert.equal(rainWords(21, 44), "the 21st driest of 44 years");
  assert.equal(yieldWords(-12), "12% above normal");
  assert.equal(yieldWords(0), "about normal");
  assert.match(verdict({ state: "paid", pay: 63 }), /paid 63% of the cover/);
});

test("no region has two harvests with the same name", () => {
  for (const records of model.byRegion) {
    const names = records.map((r) => label(model, r));
    assert.equal(new Set(names).size, names.length, names.join(" / "));
  }
});
