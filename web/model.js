// The rules the page shares: what each harvest came to, and how to say it. No drawing here.

export const FIRST = 1982, LAST = 2024;
export const SEVERITY = { fine: 1, extra: 2, paid: 3, unpaid: 4 };

export function build(map, harvests) {
  const [firstRain] = harvests.years;
  const byRegion = map.regions.map(() => []);
  for (const record of harvests.records) {
    record.at = new Map(record.y.map((year, i) => [year, i]));
    record.seasonAt = (i) => harvests.seasons[typeof record.s === "number" ? record.s : record.s[i]];
    byRegion[record.r].push(record);
  }
  return { map, records: harvests.records, byRegion, firstRain };
}

/** Everything known about one harvest, or null when that year has no record. */
export function harvest(model, record, year, contract) {
  const i = record.at.get(year);
  if (i === undefined) return null;
  const season = record.seasonAt(i), k = year - model.firstRain;
  const pay = season[contract][k], failed = record.failed[i] === 1;
  const state = failed ? (pay > 0 ? "paid" : "unpaid") : pay > 0 ? "extra" : "fine";
  return { state, failed, pay, season, loss: record.loss[i], kg: record.kg[i], normal: record.normal[i],
    mm: season.mm[k], rank: season.rank[k] };
}

/** A harvest's name, with its season or kind of farm added where the crop alone would fit two harvests. */
export function label(model, record) {
  const twins = model.byRegion[record.r].filter((r) => r !== record && r.crop === record.crop);
  if (!twins.length) return record.crop;
  const extra = twins.some((r) => r.season !== record.season) ? [record.season] : [];
  if (twins.some((r) => r.season === record.season) && record.farm) extra.push(record.farm);
  return [record.crop, ...extra].join(", ");
}

/** The worst harvest of a region in a year: what colours the map. */
export function worst(model, region, year, crop, contract) {
  let best = null;
  for (const record of model.byRegion[region]) {
    if (crop && record.crop !== crop) continue;
    const h = harvest(model, record, year, contract);
    if (h && (!best || SEVERITY[h.state] > SEVERITY[best.state] || (h.state === best.state && h.loss > best.loss)))
      best = { ...h, record };
  }
  return best;
}

/** Failures and unpaid failures for every year, within the chosen crop and country. */
export function tally(model, { crop, country, contract }) {
  const years = Array.from({ length: LAST - FIRST + 1 }, () => ({ harvests: 0, failed: 0, unpaid: 0 }));
  for (const record of model.records) {
    if (crop && record.crop !== crop) continue;
    if (country !== null && model.map.regions[record.r].c !== country) continue;
    for (const year of record.y) {
      const h = harvest(model, record, year, contract), t = years[year - FIRST];
      t.harvests += 1;
      if (h.failed) { t.failed += 1; if (h.state === "unpaid") t.unpaid += 1; }
    }
  }
  return years;
}

/** The same counts for every country, but for one year only. */
export function byCountry(model, { crop, contract, year }) {
  const out = model.map.countries.map((c, i) => ({ i, n: c.n, harvests: 0, failed: 0, unpaid: 0 }));
  for (const record of model.records) {
    const h = !crop || record.crop === crop ? harvest(model, record, year, contract) : null;
    if (!h) continue;
    const c = out[model.map.regions[record.r].c];
    c.harvests += 1;
    if (h.failed) { c.failed += 1; if (h.state === "unpaid") c.unpaid += 1; }
  }
  return out;
}

export const sum = (years, key) => years.reduce((total, y) => total + y[key], 0);

export function ordinal(n) {
  const tail = n % 100 > 10 && n % 100 < 14 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[n % 10] ?? "th";
  return n + tail;
}

export function rainWords(rank, years) {
  const wet = years - rank + 1;
  if (rank === 1) return `the driest of ${years} years`;
  if (wet === 1) return `the wettest of ${years} years`;
  return rank <= wet ? `the ${ordinal(rank)} driest of ${years} years` : `the ${ordinal(wet)} wettest of ${years} years`;
}

export function yieldWords(loss) {
  if (loss > 0) return `${loss}% below normal`;
  return loss < 0 ? `${-loss}% above normal` : "about normal";
}

export function verdict(h) {
  return {
    unpaid: "The crop failed. The insurance paid nothing.",
    paid: `The crop failed. The insurance paid ${h.pay}% of the cover.`,
    extra: `No crop failure, but the insurance paid ${h.pay}% of the cover.`,
    fine: "No crop failure, and no payout.",
  }[h.state];
}

export const count = (n, one, many) => `${n.toLocaleString("en-GB")} ${n === 1 ? one : many}`;
export const tonnes = (kg) => (kg / 1000).toFixed(2);
