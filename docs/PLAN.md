# The rules, written before rainfall was compared with any harvest

Written on 1 January 2027, when the harvest file had only been opened to count records and the
rainfall maps were still downloading. Anything changed later is listed at the bottom, with the reason.

## The question

Drought insurance for farmers often pays on a rainfall number, not on the harvest. When a crop really
failed, how often would that insurance have paid nothing?

## The harvests

- Source: HarvestStat Africa v1.2. Crops: maize, sorghum and millet.
- One **record** is one region, one crop, one season and one farming system, followed over the years.
- Left out: irrigated, dam, flood-recession and off-season crops, because they do not live on that
  season's rain; and rows the dataset's own authors flag as doubtful.
- A record needs at least 15 usable seasons harvested between 1982 and 2024.
- The file sometimes holds the same harvest twice. Kenya's "Annual" rows are its two seasons added
  together, so they are used only where the separate seasons are missing. Zimbabwe's "Communal" farms are
  part of "All", so "All" is used where both exist.

## What counts as a crop failure

- **Normal yield** for a season is the middle value (median) of the other seasons within five years
  either side. At least five such seasons are needed. The season itself is never part of its own normal.
- **Crop failure**: yield at least 30% below normal. **Severe failure**: at least 50% below.

## The insurance

- Rainfall: CHIRPS v3.0 monthly maps, averaged over the region's area.
- Season rain: the total from the planting month up to the month before the harvest ends.
- **Main contract**: pays when season rain is among the driest 1 in 5 for that region, judged against all
  its other years from 1981 to 2024. Full payment at the driest 1 in 20, sliding in between.
- "Paid nothing" means season rain was above the 1-in-5 line.
- Two other common designs are reported beside it, never instead of it: the driest three-month stretch of
  the season, and a 1-in-10 line.

## How it is judged

- **Main number**: of all crop failures, the share where the contract paid nothing.
- **Luck**: a contract that pays at random 1 year in 5 would miss 80%. The main number only means
  something next to that.
- Also reported: how often it paid when the harvest was normal or better.
- Neighbouring regions share the same drought, so they are not separate pieces of evidence. Ranges come
  from redrawing whole country-years, not single regions.
- Countries with many regions could dominate, so the average with every country counted equally is shown too.

## Checks that must pass first

1. Rainfall taken from a wrong, random year must bring the miss rate back to about 80%.
2. Famous droughts must show up as dry in the rainfall: the Sahel in 1984, southern Africa in 1992 and 2016.
3. The region averages must agree with a second, separate calculation.

## Countries kept unseen

With countries in alphabetical order, every second one is locked away. Any improved contract is designed
on the open countries and tried on the locked ones once, at the end.

## Known limits, stated now

- Crops also fail from pests, war, floods and missing fertiliser. A rainfall contract is not meant to pay
  for those, so a miss is not always the contract's mistake. Failures that hit at least half of a
  country's records in the same year are reported separately, since those are more likely to be weather.
- This tests common contract designs. It does not test any company's real product.
- Harvest figures are regional averages from national statistics. One farmer's loss can be much worse.
- Yield is per planted hectare reported. Land abandoned early may not show up as a loss.

## Designing a better rule (added 2 January 2027, before any idea was tried)

The result for the main contract on the open countries was already known (69.6% missed). The locked
countries had not been tested.

- **Same price, roughly**: every rule must pay in the driest 1 year in 5 of its own number, exactly like
  the main contract. A rule that pays more often would miss less without being any smarter.
- **Rainfall only**, from the same maps, so the comparison is about the rule and not about extra data.
- **Ideas to try**: cap each month's rain, because a flood in one month does not repair a dry one; look
  only at the months that are normally wettest; use the worst single month; mix in the rain of the whole
  country, to smooth satellite errors; and learn how much each part of the season matters.
- **How they are judged**: one country is left out, the idea is chosen and fitted on the other eleven,
  then tried on the one left out. This is repeated for every country.
- **To be chosen**, a rule must miss fewer failures both in the total and with every country counted
  equally. If several are close, the simplest one wins.
- If nothing is clearly better, that is the finding, and it will be reported.

## Adding satellite greenness (added 2 January 2027, before the data was downloaded)

Rainfall rules alone were not clearly better (see `DESIGN.md`). One more source is allowed.

- **Data**: NOAA STAR vegetation health, weekly province averages over cropland, 1982 to 2024. Three
  numbers: greenness (VCI), heat stress (TCI) and the two together (VHI).
- **When**: averaged over the whole season, or over its second half only.
- **Rules to try**: each of those six numbers alone; each mixed half and half with season rain; and each
  used as "either one is bad". Also the two learned models, given rain and greenness together.
- **Same bar as before**: every rule pays in the worst 1 year in 5 of its own number. Rules are chosen
  without the country they are tried on.
- All rules, the main contract included, are compared on exactly the same harvests: those with greenness
  data. The satellite record has gaps, so that is fewer harvests than before.
- **Success** means the rule chosen blind misses fewer failures, in total and with countries equal, and
  the whole 95% range of the improvement is above zero. Only then does it go to the locked countries.
- Known weakness: greenness is by province, which is coarser than some harvest regions.

## The final test on the locked countries (written 2 January 2027, before any locked result was seen)

Run once. Two questions, both answered whatever they turn out to be:

1. **Does the main finding hold?** Share of crop failures where the main contract paid nothing, next to
   luck. The open countries gave 69.6% against 80.7%.
2. **Does plant health catch country-wide failures better than rain?** The plant rule is health (VHI) over
   the second half of the season, paying in the worst 17% of years, in full at the worst 4.25%, which
   made it pay about as often as rain in the open countries. It succeeds only if it misses fewer
   country-wide failures and the whole 95% range of the improvement is above zero. If it pays clearly
   more often than rain here, that is reported and the win does not count.

"Clearly more often" means more than 2 percentage points more seasons paid, fixed before the run.
Country-wide failures are marked using all of a country's harvests, then counted where satellite data
exists, exactly as in the open countries.

No rule, line or definition may change after this.

## Changes after this was written

- The section above was added.
- Design finished on 2 January 2027: no rule was clearly better, so the main contract is unchanged. See
  `DESIGN.md`. The locked countries were still untested then.
- Satellite plant health also failed the overall bar. One lead from looking inside the numbers became
  question 2 of the final test. This departs from the rule above, which sent plant health to the locked
  countries only if it succeeded overall. It is tested there as a separate, narrower question.
- The final test was run once on 2 January 2027. See `FINAL.md`.
- After the final test, a check was added for a weakness the plan had missed: the season months in the harvest
  data are not exact growing dates. Nothing else changed. See the end of `FINAL.md`.
